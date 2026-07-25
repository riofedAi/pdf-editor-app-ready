# Spécification Technique — App Mobile Édition PDF (React Native + Expo)

> **Objectif** : Moteur d'édition PDF fidèle (formules mathématiques, tableaux, mise en page complexe) sans dépendance à un modèle IA spécialisé.
> **Date** : 23 juillet 2026 — Cotonou (BJ)

---

## 1. Choix de la librairie PDF pour React Native

### 1.1 Comparaison des 3 approches

| Critère | `react-native-pdf` (PDFium natif) | `react-native-blob-util` + PDFium natif (binding custom) | `react-native-webview` + PDF.js |
|---|---|---|---|
| **Moteur de rendu** | PDFium (C++) via JNI / iOS bindings natifs | PDFium compilé en natif, contrôlé manuellement | PDF.js (JS pur, Mozilla) dans un WebView |
| **Fidélité du rendu** | ⭐⭐⭐⭐⭐ Excellent — préserve texte + vecteurs nativement | ⭐⭐⭐⭐⭐ Excellent (même moteur) | ⭐⭐⭐ Bon — rendu via toile Canvas, parfois moins précis sur polices fines |
| **Performance** | ⭐⭐⭐⭐ Rapide — rendu natif, pas d'Overhead WebView | ⭐⭐⭐ Rapide mais demande plus de maintenance | ⭐⭐ Plus lent — interprétation JS + rendu Canvas |
| **Overlay / Annotations** | Possible via `View` positionnée au-dessus du composant `Pdf` | Plus flexible (accès bas niveau au rendu) mais complexe | Possible via WebView messaging — latence plus élevée |
| **Support Expo (Go)** | ✅ Oui (via `expo prebuild` ou `eas build`) | ❌ Non — nécessite un module natif custom non supporté par Expo Go | ✅ Oui — WebView est intégré à Expo |
| **Support annotations natives** | Limitée (pas d'API d'édition intégrée) | Totalement contrôlable | Limitée (dépend de PDF.js) |
| **Taille du bundle** | +~3-5 Mo (PDFium natif) | +~3-5 Mo (PDFium natif) | +~1 Mo (PDF.js) — plus léger |
| **Maintenance / Maturité** | Active (v7.0.2 — oct. 2025) | Dépend du mainteneur du binding | Très mature (Mozilla) |
| **Dépendance IA / OCR** | Aucune | Aucune | Aucune |

### 1.2 Recommandation pour ce projet : `react-native-pdf`

**Choix final** : `react-native-pdf` (version 7.x) via `expo prebuild` / `eas build`.

**Justification technique** :
- Préserve la structure native du PDF (texte + vecteurs) via PDFium sans conversion image.
- Rendu natif rapide et fidèle, essentiel pour les formules mathématiques et tableaux complexes.
- Les overlays d'édition (annotations, surlignages, dessins) sont réalisés par des calques `View` React Native positionnés au-dessus du rendu PDFium — aucun re-render du document source n'est nécessaire.
- Ne nécessite pas d'embarquer LibreOfficeKit ni d'utiliser un modèle IA.

**Inconvénients acceptés** :
- Nécessite un build natif (`eas build`) — pas compatible avec Expo Go pur sans `prebuild`.
- L'édition avancée (modification du contenu texte du PDF) reste limitée — c'est un **overlay d'annotations**, pas un éditeur de contenu PDF natif (ce qui correspond au besoin décrit : préservation fidèle de la mise en page, pas réécriture du PDF).

**Alternative à écarter** : `react-native-webview` + PDF.js est trop lent pour des documents complexes (mathématiques, tableaux) et le rendu Canvas ne préserve pas la précision vectorielle nécessaire.

---

## 2. Architecture des dossiers Expo

```
pdf-editor-app/
├── app/                          # Expo Router (file-based routing depuis Expo SDK 48+)
│   ├── (tabs)/                  # Navigation par onglets
│   │   ├── index.tsx            # Vue d'accueil / liste des PDFs récents
│   │   └── library.tsx          # Bibliothèque de documents
│   ├── viewer/[id].tsx          # Écran de rendu PDF (PDFium + overlays)
│   ├── editor/[id].tsx          # Écran d'annotation / surlignage
│   ├── convert/[file].tsx       # Écran de conversion DOC/XLS/PPT → PDF
│   └── settings.tsx             # Paramètres (purge auto, backend URL)
│
├── components/                  # Composants réutilisables
│   ├── pdf/
│   │   ├── PDFViewer.tsx        # Wrapper react-native-pdf + gestion overlays
│   │   ├── AnnotationLayer.tsx  # Calques SVG / Canvas de dessin
│   │   └── PageNavigator.tsx    # Contrôles de pagination
│   ├── convert/
│   │   ├── UploadZone.tsx       # Zone de dépôt/glisser-déposer
│   │   └── ConversionStatus.tsx # Progression + purge
│   └── ui/
│       └── SecureFileItem.tsx
│
├── hooks/                        # Logique réutilisable
│   ├── usePDFAnnotation.ts      # État des annotations + persistance locale
│   ├── useFileUpload.ts          # Upload temporaire vers Flask
│   └── useSecureStorage.ts       # Nettoyage des fichiers temporaires
│
├── services/                     # Couche réseau et logique métier
│   ├── api.ts                    # Client Axios / fetch vers Flask
│   ├── pdfEngine.ts              # Abstraction du rendu PDFium
│   └── conversion.ts             # Logique mammoth.js / python-mammoth
│
├── lib/                          # Utilitaires purs
│   └── secureTemp.ts             # Génération d'ID de session + noms de fichiers sécurisés
│
├── assets/                       # Ressources statiques
│   └── fonts/                    # Polices nécessaires pour le rendu mathématique
│
├── backend/                      # Serveur Flask (déployé séparément ou via Docker)
│   ├── app.py                    # Points d'entrée API
│   ├── services/
│   │   ├── converter.py          # Mammoth (docx→html) + Weasyprint / Weasyprint (html→pdf)
│   │   ├── compression.py        # Compression PDF (PyMuPDF / pypdfium2)
│   │   └── purge.py              # Purge automatique des uploads
│   ├── uploads/                  # Répertoire temporaire (NON versionné)
│   └── requirements.txt
│
├── constants/
│   └── Config.ts                 # URLs du backend, timeouts, limites fichier
│
├── types/
│   └── pdf.ts                    # Types TypeScript (Annotation, PageRect, etc.)
│
└── package.json / app.json
```

### 2.1 Principes d'architecture

- **Séparation stricte** : Le rendu natif (`PDFViewer`) est isolé des overlays (`AnnotationLayer`).
- **Pas de chatbot** : Aucune dépendance IA embarquée dans la V1.
- **Temporaire par défaut** : Tout fichier uploadé vers le backend est stocké dans `uploads/` avec un nom aléatoire et supprimé automatiquement après traitement.
- **Local-first** : Le rendu et la lecture se font entièrement en local via PDFium. Seules les conversions de formats non supportés ou les opérations lourdes passent par Flask.

---

## 3. Schéma de l'API Flask

### 3.1 Endpoints

```
POST   /api/v1/upload              → Réception du fichier (DOC/XLS/PPT/PDF)
GET    /api/v1/status/<job_id>     → État du traitement
GET    /api/v1/download/<job_id>   → Téléchargement du résultat
POST   /api/v1/compress            → Compression PDF
POST   /api/v1/convert             → Conversion DOC/XLS/PPT → PDF
DELETE /api/v1/purge/<job_id>      → Suppression manuelle (optionnel)
```

### 3.2 Format des requêtes / réponses

```json
// POST /api/v1/upload
{
  "operation": "convert|compress|preview",
  "file": "<multipart/form-data>",
  "format_source": "docx|pptx|xlsx|pdf",
  "format_target": "pdf|html",
  "session_token": "tmp_abc123"
}

// Réponse immédiate (synchrone ou asynchrone selon taille)
{
  "job_id": "conv_20260723_143052_7f8a",
  "status": "processing|completed|failed",
  "file_url": "/api/v1/download/conv_20260723_143052_7f8a",
  "expires_at": "2026-07-23T14:35:52Z",
  "message": "Fichier reçu, conversion en cours..."
}
```

### 3.3 Logique du backend (extraits `app.py`)

```python
from flask import Flask, request, jsonify, send_file
from werkzeug.utils import secure_filename
import uuid, os, time, threading
from services.converter import convert_docx_to_pdf  # mammoth + weasyprint
from services.compression import compress_pdf        # pypdfium2 / PyMuPDF

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 25 * 1024 * 1024  # 25 Mo max
app.config['UPLOAD_FOLDER'] = '/tmp/pdf-editor-uploads'

# Purge automatique en arrière-plan (toutes les 5 min)
PURGE_INTERVAL = 300  # secondes
FILE_MAX_AGE = 900     # 15 minutes

@app.route('/api/v1/upload', methods=['POST'])
def upload():
    if 'file' not in request.files:
        return jsonify({"error": "Aucun fichier"}), 400
    
    file = request.files['file']
    session_token = request.form.get('session_token', str(uuid.uuid4()))
    
    # Sécurisation du nom
    original_filename = secure_filename(file.filename)
    ext = original_filename.rsplit('.', 1)[-1].lower() if '.' in original_filename else ''
    job_id = f"{request.form.get('operation', 'conv')}_{int(time.time())}_{uuid.uuid4().hex[:6]}"
    
    # Nom aléatoire sur disque (pas d'injection de chemin)
    safe_name = f"{job_id}.{ext}"
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], safe_name)
    file.save(file_path)
    
    # Traitement asynchrone (thread) pour ne pas bloquer la requête
    def process():
        try:
            result_path = process_file(file_path, request.form)
            # Marquer comme terminé (stockage en mémoire ou petit JSON)
            jobs[job_id] = {"status": "completed", "path": result_path, "created": time.time()}
        except Exception as e:
            jobs[job_id] = {"status": "failed", "error": str(e), "created": time.time()}
    
    threading.Thread(target=process).start()
    
    return jsonify({
        "job_id": job_id,
        "status": "processing",
        "session_token": session_token,
        "expires_at": (datetime.utcnow() + timedelta(seconds=FILE_MAX_AGE)).isoformat() + "Z"
    })

@app.route('/api/v1/download/<job_id>')
def download(job_id):
    job = jobs.get(job_id)
    if not job or job['status'] != 'completed':
        return jsonify({"error": "Job non terminé ou expiré"}), 404
    
    return send_file(job['path'], as_attachment=True, download_name=f"result_{job_id}.pdf")
```

---

## 4. Stratégie de stockage temporaire sécurisée

### 4.1 Principes

1. **Isolation par session** : Chaque upload reçoit un `job_id` aléatoire (UUID hex court) et un `session_token`. Aucun nom de fichier utilisateur n'est utilisé comme chemin disque.
2. **Répertoire temporaire dédié** : `uploads/` est monté dans un volume temporaire (`/tmp` ou conteneur éphémère) et **non persisté** dans le dépôt Git.
3. **Durée de vie stricte** : 15 minutes (`FILE_MAX_AGE = 900s`) — après cela, le fichier est supprimé automatiquement, même en cas d'échec.
4. **Purge automatique** : Un thread en arrière-plan (`purge_service`) scanne le répertoire toutes les 5 minutes et supprime tout fichier dont le `ctime` dépasse la limite.
5. **Pas de données sensibles en clair** : Les noms de fichiers sur disque sont des identifiants aléatoires — pas de métadonnées dans le chemin.

### 4.2 Implémentation de la purge (`services/purge.py`)

```python
import os, time
from threading import Thread

class AutoPurgeService:
    def __init__(self, upload_folder, max_age_seconds=900, interval=300):
        self.upload_folder = upload_folder
        self.max_age = max_age_seconds
        self.interval = interval
        self.running = True
    
    def start(self):
        Thread(target=self._loop, daemon=True).start()
    
    def _loop(self):
        while self.running:
            time.sleep(self.interval)
            self._purge()
    
    def _purge(self):
        now = time.time()
        for entry in os.listdir(self.upload_folder):
            path = os.path.join(self.upload_folder, entry)
            try:
                if os.path.isfile(path) and (now - os.path.getctime(path)) > self.max_age:
                    os.remove(path)
            except Exception:
                pass  # Ne pas interrompre le thread
```

### 4.3 Sécurité additionnelle

- **Limite de taille** (`MAX_CONTENT_LENGTH`) : 25 Mo par fichier pour éviter le DoS.
- **Validation du type MIME** : Vérification côté serveur (pas uniquement extension) via `python-magic` ou inspection de l'en-tête du fichier.
- **Pas d'exécution de code** : Les fichiers `.docx` sont ouverts en lecture seule (`rb`) par `python-mammoth`; jamais exécutés comme scripts.
- **Encapsulation Docker** (recommandé) : Le service Flask tourne dans un conteneur avec un volume `tmpfs` monté sur `/tmp/pdf-editor-uploads` — disparition automatique au redémarrage du conteneur.

---

## 5. Conversion DOC/XLS/PPT → PDF (sans IA, sans LibreOfficeKit)

### 5.1 Stratégie recommandée

| Format source | Moteur léger | Sortie intermédiaire | Conversion PDF finale |
|---|---|---|---|
| DOCX | `python-mammoth` (binding Python de mammoth.js) | HTML sémantique propre | `Weasyprint` (Python, léger, basé sur WebKit) ou `weasyprint` |
| XLSX | `openpyxl` (lecture) + `jinja2` (gabarit HTML) | HTML de tableau | `Weasyprint` |
| PPTX | `python-pptx` (extraction texte + images) + reconstruction HTML basique | HTML simplifié | `Weasyprint` |
| PDF (compression) | `pypdfium2` (binding Python PDFium) | PDF compressé | Direct |

**Pourquoi pas LibreOfficeKit ?**
- Trop lourd (~200 Mo+) pour une app mobile solo.
- Nécessite un processus serveur lourd et un temps de démarrage long.
- `python-mammoth` + `Weasyprint` suffisent pour 90 % des documents simples et moyens ; pour les documents très complexes, l'utilisateur est informé que la conversion est approximative (mise en page simplifiée) et qu'il doit utiliser le rendu natif PDF pour la lecture fidèle.

### 5.2 Flux de conversion

```
DOCX (upload temporaire)
  ↓ python-mammoth.convert_to_html()
HTML propre (styles mappés)
  ↓ Jinja2 (injection d'un CSS de mise en page basique)
HTML + CSS
  ↓ Weasyprint
PDF (stocké temporairement)
  ↓ Réponse au client
  ↓ Purge automatique après 15 min
```

---

## 6. Récapitulatif des choix V1 (sans chatbot IA)

| Composant | Choix V1 | Justification |
|---|---|---|
| **Rendu PDF** | `react-native-pdf` (PDFium natif) | Fidélité vectorielle, pas d'OCR, pas d'IA |
| **Overlay / Édition** | `AnnotationLayer` (View + SVG React Native) | Pas de re-render du PDF source |
| **Conversion DOC** | `python-mammoth` → `Weasyprint` | Léger, sans LibreOfficeKit, sans IA |
| **Compression** | `pypdfium2` | Moteur PDFium natif côté serveur |
| **Backend** | Flask + Python | Opérations lourdes centralisées, purge automatique |
| **Stockage temporaire** | `/tmp` + UUID + purge 15 min | Sécurisé, éphémère, sans persistance |
| **Pas de chatbot** | Aucun composant IA embarqué | Priorité au moteur d'édition fiable et rapide |

---

## 7. Prochaines étapes suggérées

1. **Prototype du rendu** : Configurer `react-native-pdf` dans un projet Expo avec `expo prebuild`, tester le rendu d'une formule mathématique (PDF LaTeX) et d'un tableau complexe.
2. **Overlay d'annotation** : Implémenter un calque `View` transparent au-dessus du rendu avec gestion du toucher (`PanResponder`) pour le dessin de rectangles (surlignage) et de lignes libres.
3. **Intégration Flask locale** : Déployer le backend dans Docker avec volume `tmpfs`, tester l'upload d'un `.docx` via `python-mammoth`.
4. **Mesure de performance** : Comparer la vitesse de rendu d'un PDF de 50 pages (mathématique) entre `react-native-pdf` et une alternative WebView pour valider le choix.
