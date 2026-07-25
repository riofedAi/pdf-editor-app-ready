# PDF Editor App — Ready to Deploy

Projet complet : application mobile React Native + Expo d'édition PDF avec backend Flask.

---

## Architecture rapide

- **Mobile** : `react-native-pdf` (PDFium natif) + overlays vectoriels (annotations)
- **Conversion DOC/PPT/XLSX** : `LibreOffice headless` (serveur) + `python-mammoth` (fallback)
- **Sécurité** : stockage temporaire UUID, purge automatique 15 min, pas de persistance sensible
- **Aucune IA embarquée** — priorité au rendu natif et fidèle des formules mathématiques et tableaux

---

## Déploiement rapide

### Option A : Local (développement immédiat)

```bash
# 1. Installer LibreOffice (local)
sudo apt install libreoffice-core libreoffice-writer fonts-dejavu

# 2. Lancer
chmod +x run-local.sh
./run-local.sh
```

Le backend détecte automatiquement LibreOffice dans le PATH.

---

### Option B : Docker (local ou serveur)

```bash
docker-compose up --build
```

Le service `lo-converter` (LibreOffice headless) et `app` (Flask) tournent séparément.

---

### Option C : Railway (recommandé pour le cloud)

1. Créer un compte sur https://railway.app
2. Lier le dépôt GitHub contenant ce projet
3. Railway détecte automatiquement `railway.toml` et `Dockerfile.backend`
4. Configurer la variable `MAX_CONTENT_LENGTH` (50 Mo) dans le dashboard Railway
5. Le backend est accessible via HTTPS sur le domaine Railway fourni

**Note importante Railway** : le filesystem est éphémère. Les fichiers uploadés sont conservés pendant la durée de vie du conteneur (suffisant pour la conversion + téléchargement, car purge auto après 15 min). Pour une persistance longue, ajoutez un stockage externe (S3 / Cloudflare R2).

---

### Option D : Render (alternative au cloud)

Utiliser `docker-compose.yml` ou `Dockerfile.backend` directement dans le dashboard Render.

**Attention** : le free tier de Render a un cold start de 30-60 secondes après inactivité et un filesystem éphémère. Utiliser le plan payant ($7/mois minimum) pour une expérience utilisateur acceptable.

---

## Fichiers clés du projet

| Fichier | Rôle |
|---|---|
| `backend-flask-serieux.py` | Backend Flask avec LibreOffice headless + mammoth fallback + purge sécurisée |
| `run-local.sh` | Script pour lancer localement (détecte LibreOffice automatiquement) |
| `Dockerfile.backend` | Image Docker combinée (Flask + LibreOffice) |
| `Dockerfile.lo` | Image Docker LibreOffice headless uniquement |
| `docker-compose.yml` | Orchestration Flask + LibreOffice séparés |
| `railway.toml` | Configuration de déploiement Railway |
| `spec-technique-pdf-editor.md` | Spécification complète de l'architecture |
| `FAISABILITE_APK_RENDER.md` | Analyse : pourquoi LibreOffice n'est pas embarqué dans l'APK |
| `requirements.txt` | Dépendances Python |
| `INSTALL_LOCAL.md` | Guide d'installation locale (Linux, macOS, Windows) |

---

## Points de sécurité

- Aucun fichier n'est versionné dans `uploads/` (répertoire temporaire non persisté)
- Noms de fichiers aléatoires (`job_..._uuid`) sur disque
- Purge automatique toutes les 5 minutes pour tout fichier > 15 minutes
- Limite de taille : 50 Mo par upload
- Validation des extensions autorisées (`pdf`, `docx`, `pptx`, `xlsx`)

---

## Recommandation de production

Pour un projet sérieux :
- **Mobile** : `react-native-pdf` + calques `AnnotationLayer`
- **Conversion** : `LibreOffice headless` dans un conteneur Docker (Railway payant, VPS, ou serveur dédié)
- **Pas d'embarquement LibreOffice dans l'APK** — impossible techniquement (voir `FAISABILITE_APK_RENDER.md`)
- **Pas de chatbot IA embarqué** dans la V1 — priorité au moteur d'édition fiable et rapide
