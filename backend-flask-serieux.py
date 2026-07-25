# Backend Flask — Version Sérieuse (Production)
# LibreOffice Headless + Mammoth Fallback + Purge Automatique
#
# Note : LibreOffice headless NE fonctionne PAS sur PythonAnywhere gratuit
# (pas d'accès système / sudo). Utilisez un serveur personnel, un VPS,
# ou un conteneur Docker (recommandé).

import os, uuid, time, threading, tempfile, subprocess
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, send_file
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50 Mo
app.config['UPLOAD_FOLDER'] = os.path.abspath(
    os.path.join(os.path.dirname(__file__), 'uploads')
)
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Stockage temporaire en mémoire
jobs = {}

# ===================================================================
# PURGE AUTOMATIQUE (toutes les 5 min, suppression après 15 min)
# ===================================================================
class AutoPurgeService:
    def __init__(self, folder, max_age=900, interval=300):
        self.folder, self.max_age, self.interval = folder, max_age, interval
        self.running = True
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while self.running:
            time.sleep(self.interval)
            self._purge()

    def _purge(self):
        now = time.time()
        for entry in os.listdir(self.folder):
            path = os.path.join(self.folder, entry)
            try:
                if os.path.isfile(path) and (now - os.path.getctime(path)) > self.max_age:
                    os.remove(path)
            except Exception:
                pass

purge_service = AutoPurgeService(app.config['UPLOAD_FOLDER'])

# ===================================================================
# CONFIGURATION LOCAL — Modifier selon votre installation
# ===================================================================
# Si LibreOffice est installé localement, le backend l'utilise directement.
# Si non, il bascule sur mammoth (fallback) ou vous pouvez utiliser Docker.
LIBREOFFICE_CMD = os.environ.get("LIBREOFFICE_CMD", "libreoffice")

# Vérification asynchrone : on NE BLOQUE PAS le démarrage de Flask
# (LibreOffice peut mettre 10-20s à initialiser son profil au 1er appel,
#  ce qui ferait timeout le healthcheck Railway)
LIBREOFFICE_AVAILABLE = None  # None = check en cours, True/False = résultat

def _check_libreoffice_async():
    global LIBREOFFICE_AVAILABLE
    try:
        subprocess.run([LIBREOFFICE_CMD, "--version"], capture_output=True, timeout=15)
        LIBREOFFICE_AVAILABLE = True
    except Exception as exc:
        print(f"[INIT] LibreOffice indisponible : {exc}")
        LIBREOFFICE_AVAILABLE = False
    print(f"[INIT] LibreOffice détecté : {LIBREOFFICE_AVAILABLE} (commande: {LIBREOFFICE_CMD})")

threading.Thread(target=_check_libreoffice_async, daemon=True).start()
print("[INIT] Backend Flask démarré (check LibreOffice en arrière-plan)")

# ===================================================================
# CONVERSION DOCX / PPTX / XLSX → PDF (Sérieuse : LibreOffice Headless)
# ===================================================================
def convert_with_libreoffice(source_path):
    """
    Utilise LibreOffice en mode headless (pas d'IA, pas d'OCR).
    Rend le PDF avec le même moteur que Microsoft Word / Excel / PowerPoint.
    Fidélité maximale pour formules, tableaux complexes et mise en page.
    Nécessite libreoffice installé sur le serveur (ou conteneur Docker).
    """
    out_dir = tempfile.mkdtemp(prefix="lo_out_")
    cmd = [
        LIBREOFFICE_CMD, "--headless", "--norestore", "--nologo",
        "--convert-to", "pdf",
        "--outdir", out_dir,
        source_path
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    if result.returncode != 0:
        raise RuntimeError(f"LibreOffice a échoué : {result.stderr}")

    base_name = os.path.basename(source_path).rsplit(".", 1)[0]
    result_path = os.path.join(out_dir, base_name + ".pdf")
    if not os.path.exists(result_path):
        raise RuntimeError("Fichier PDF non généré par LibreOffice")
    return result_path

# ===================================================================
# FALLBACK LÉGER (documents simples uniquement)
# ===================================================================
try:
    import mammoth
    from weasyprint import HTML
    HAS_MAMMOTH = True
except Exception as err:
    print(f"[INIT] Mammoth/Weasyprint non disponible : {err}")
    HAS_MAMMOTH = False

def convert_with_mammoth(docx_path):
    """Fallback rapide pour documents simples (texte + tableaux basiques)."""
    if not HAS_MAMMOTH:
        raise RuntimeError("mammoth / weasyprint non installé")
    with open(docx_path, "rb") as f:
        result = mammoth.convert_to_html(f)
        html_body = result.value

    full_html = f"""<!DOCTYPE html>
    <html><head><meta charset="utf-8">
    <style>
        @page {{ size: A4; margin: 2cm; }}
        body {{ font-family: "Calibri", sans-serif; line-height: 1.4; }}
        table {{ border-collapse: collapse; width: 100%; }}
        th, td {{ border: 1px solid #333; padding: 4px; }}
    </style></head><body>{html_body}</body></html>"""
    out_path = docx_path.replace(".docx", "_mammoth.pdf")
    HTML(string=full_html).write_pdf(out_path)
    return out_path

# ===================================================================
# ENDPOINTS API
# ===================================================================
@app.route('/', methods=['GET'])
@app.route('/health', methods=['GET'])
@app.route('/api/v1/health', methods=['GET'])
def health():
    # Healthcheck Railway : DOIT répondre 200 immédiatement, même si LibreOffice
    # n'est pas encore prêt. On ne bloque jamais ici.
    return jsonify({
        "status": "ok",
        "engine": "libreoffice-headless + mammoth-fallback",
        "libreoffice_available": LIBREOFFICE_AVAILABLE,  # None = check en cours
        "mammoth_available": HAS_MAMMOTH
    }), 200

@app.route('/api/v1/upload', methods=['POST'])
def upload():
    if 'file' not in request.files:
        return jsonify({"error": "Aucun fichier"}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "Nom vide"}), 400

    allowed = {'pdf', 'docx', 'pptx', 'xlsx'}
    filename = secure_filename(file.filename)
    ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
    if ext not in allowed:
        return jsonify({"error": f"Extension non autorisée: .{ext}"}), 400

    # Identifiants sécurisés
    job_id = f"job_{int(time.time())}_{uuid.uuid4().hex[:8]}"
    session_token = request.form.get('session_token', uuid.uuid4().hex)
    operation = request.form.get('operation', 'convert')
    safe_name = f"{job_id}.{ext}"
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], safe_name)
    file.save(file_path)

    def process():
        try:
            if operation == 'convert':
                # Pour DOCX : essayer LibreOffice d'abord (sérieux)
                if ext == 'docx':
                    if LIBREOFFICE_AVAILABLE:
                        try:
                            result_path = convert_with_libreoffice(file_path)
                        except Exception as e:
                            result_path = convert_with_mammoth(file_path)
                    else:
                        # LibreOffice non installé localement : fallback mammoth
                        # (ou passer en Docker : voir docker-compose.yml)
                        result_path = convert_with_mammoth(file_path)
                elif ext == 'pptx':
                    result_path = convert_with_libreoffice(file_path)
                elif ext == 'xlsx':
                    result_path = convert_with_libreoffice(file_path)
                else:
                    result_path = file_path
            elif operation == 'compress':
                # Compression via pypdfium2 ou pypdf (à adapter)
                result_path = file_path.replace(f".{ext}", f"_compressed.{ext}")
                # ... logique de compression ...
            else:
                result_path = file_path

            jobs[job_id] = {
                "status": "completed",
                "path": result_path,
                "session_token": session_token,
                "created": time.time()
            }
        except Exception as exc:
            jobs[job_id] = {
                "status": "failed",
                "error": str(exc),
                "session_token": session_token,
                "created": time.time()
            }

    threading.Thread(target=process, daemon=True).start()
    return jsonify({
        "job_id": job_id,
        "status": "processing",
        "operation": operation,
        "session_token": session_token,
        "expires_at": (datetime.utcnow() + timedelta(seconds=900)).isoformat() + "Z"
    })

@app.route('/api/v1/status/<job_id>')
def status(job_id):
    job = jobs.get(job_id)
    if not job:
        return jsonify({"error": "Job expiré ou non trouvé"}), 404
    resp = {"job_id": job_id, "status": job["status"], "session_token": job.get("session_token")}
    if job["status"] == "failed":
        resp["error"] = job.get("error")
    elif job["status"] == "completed":
        resp["download_url"] = f"/api/v1/download/{job_id}"
    return jsonify(resp)

@app.route('/api/v1/download/<job_id>')
def download(job_id):
    job = jobs.get(job_id)
    if not job or job.get("status") != "completed":
        return jsonify({"error": "Non disponible"}), 404
    path = job.get("path")
    if not path or not os.path.exists(path):
        return jsonify({"error": "Fichier supprimé"}), 410
    return send_file(path, as_attachment=True, download_name=f"result_{job_id}.pdf")

@app.route('/api/v1/purge/<job_id>', methods=['DELETE'])
def purge_manual(job_id):
    deleted = False
    if job_id in jobs:
        path = jobs[job_id].get("path")
        del jobs[job_id]
        if path and os.path.exists(path):
            try:
                os.remove(path)
                deleted = True
            except Exception:
                pass
    else:
        for entry in os.listdir(app.config['UPLOAD_FOLDER']):
            if entry.startswith(job_id):
                try:
                    os.remove(os.path.join(app.config['UPLOAD_FOLDER'], entry))
                    deleted = True
                except Exception:
                    pass
    return jsonify({"deleted": deleted, "job_id": job_id})

# Pour dev local : python backend-flask-serieux.py
# Pour prod (Railway/Docker) : gunicorn (cf Dockerfile.backend)
# Pour dev local : python backend-flask-serieux.py
# Pour prod (Railway/Docker) : gunicorn (cf Dockerfile.backend)
if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
