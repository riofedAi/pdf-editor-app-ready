# Exécution Locale — LibreOffice sur votre machine (pas un serveur distant)

Oui, c'est possible. LibreOffice peut être installé sur votre ordinateur (Linux, macOS, Windows) et le Flask l'appelle directement via `subprocess`.

## 1. Installer LibreOffice (local)

**Ubuntu / Debian :**
```bash
sudo apt update && sudo apt install -y libreoffice-core libreoffice-writer libreoffice-calc libreoffice-impress
```

**macOS (Homebrew) :**
```bash
brew install --cask libreoffice
```

**Windows :**
Télécharger et installer LibreOffice depuis https://www.libreoffice.org/
Le chemin par défaut est :
`C:\Program Files\LibreOffice\program\soffice.exe`

## 2. Vérifier que LibreOffice est accessible

```bash
libreoffice --version
# ou
soffice --version
```

Si la commande n'est pas trouvée, trouvez le chemin absolu et mettez à jour `backend-flask-serieux.py` dans la variable `LIBREOFFICE_CMD`.

## 3. Lancer le backend local

```bash
# Créer l'environnement Python
python3 -m venv venv
source venv/bin/activate  # Linux / macOS
# venv\Scripts\activate  # Windows

pip install flask werkzeug python-mammoth weasyprint pypdfium2 openpyxl python-pptx

# Créer le répertoire temporaire
mkdir -p uploads

# Lancer le serveur
python backend-flask-serieux.py
```

Le serveur tourne sur `http://localhost:5000`.

## 4. Tester la conversion

```bash
curl -X POST -F "file=@test.docx" -F "operation=convert" -F "session_token=abc123" http://localhost:5000/api/v1/upload
```

Le backend utilisera LibreOffice installé **sur votre machine locale** (pas sur PythonAnywhere, pas sur un VPS distant).
