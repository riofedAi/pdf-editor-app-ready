#!/bin/bash
# run-local.sh — Lancer le backend en local avec LibreOffice installé sur la machine
# Usage : ./run-local.sh

set -e

echo "[LOCAL] Vérification de LibreOffice..."
if command -v libreoffice &> /dev/null || command -v soffice &> /dev/null; then
    echo "[LOCAL] LibreOffice détecté : $(libreoffice --version 2>/dev/null || soffice --version 2>/dev/null || echo 'OK')"
else
    echo "[LOCAL] ATTENTION : LibreOffice non trouvé dans le PATH."
    echo "[LOCAL] Installez-le : sudo apt install libreoffice-core"
    echo "[LOCAL] Ou utilisez Docker : docker-compose up --build"
fi

echo "[LOCAL] Création du répertoire temporaire..."
mkdir -p uploads temp_conversion

echo "[LOCAL] Démarrage du backend Flask sur http://localhost:5000 ..."
python3 backend-flask-serieux.py
