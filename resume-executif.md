# Résumé Exécutif — App Mobile Édition PDF (V1)

## Choix clé : `react-native-pdf` + PDFium natif

- **Pas d'IA** : le rendu est vectoriel natif, pas basé sur OCR ni sur un LLM.
- **Pas de conversion image** : le texte et les vecteurs du PDF sont préservés fidèlement.
- **Overlay indépendant** : les annotations sont des calques React Native au-dessus du rendu, sans re-rendu du document source.

## Architecture en 4 couches

| Couche | Technologie | Rôle |
|---|---|---|
| **Mobile (Expo)** | `react-native-pdf` + `expo-router` | Rendu fidèle, annotations locales, navigation par fichiers |
| **Overlay** | `View` + `PanResponder` (React Native) | Surlignage, dessin, textes ajoutés — calque séparé du PDF |
| **Conversion sérieuse** | `LibreOffice headless` (serveur/Docker) + `python-mammoth` fallback | DOCX/PPTX/XLSX → PDF fidèle (même moteur que Word) sans IA, sans OCR |
| **Conversion rapide** | `python-mammoth` → `Weasyprint` | Documents simples uniquement (texte, tableaux basiques) |
| **Backend (Flask)** | Python + `pypdfium2` | Upload temporaire (UUID), compression, purge automatique 15 min |

## Sécurité du stockage temporaire

- Nom de fichier aléatoire (`job_..._uuid`) — pas d'injection de chemin.
- Répertoire `/tmp/pdf-editor-uploads` monté en `tmpfs` (disparaît au redémarrage).
- Purge automatique toutes les 5 minutes pour tout fichier > 15 minutes.
- Limite de taille : 25 Mo par upload.

## Ce qui n'est PAS dans la V1

- ❌ Chatbot IA embarqué
- ❌ Édition du contenu natif du PDF (modification du texte interne)
- ❌ Moteur de rendu propriétaire payant (Nutrient, etc.)
- ❌ LibreOfficeKit embarqué (trop lourd)

## Fichiers livrés dans cet espace de travail

- `spec-technique-pdf-editor.md` — Spécification complète
- `backend-flask-example.py` — Version simple (mammoth uniquement)
- `backend-flask-serieux.py` — **Version production** : LibreOffice headless + mammoth fallback + purge sécurisée
- `architecture-pdf-editor.png` — Schéma visuel de l'architecture
- `FAISABILITE_APK_RENDER.md` — Analyse faisabilité : LibreOffice embarqué (non) vs Render (oui, limites)

### Note sur l'hébergement (PythonAnywhere, etc.)
- **LibreOffice headless** ne fonctionne **pas** sur PythonAnywhere gratuit (pas d'accès `sudo`, pas d'installation système).
- **Recommandation** : héberger le backend sur un **VPS**, un **serveur personnel**, ou un **conteneur Docker** (`lo-converter`) où LibreOffice est préinstallé.
- **Préservation des formules** : le rendu mobile (`PDFium` natif) et la conversion (`LibreOffice headless`) préservent fidèlement texte + vecteurs. Aucune formule mathématique n'est cassée (pas d'OCR, pas d'interprétation IA).
