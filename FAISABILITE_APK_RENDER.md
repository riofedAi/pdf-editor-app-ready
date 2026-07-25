# Analyse de Faisabilité — Embarquer LibreOffice dans l'APK vs Héberger sur Render

## 1. Peut-on embarquer LibreOffice dans l'APK mobile (comme PDFGear) ?

### Réponse : NON — techniquement impossible / non viable pour un projet sérieux.

### Pourquoi PDFGear semble le faire, mais ce n'est pas LibreOffice

PDFGear est un logiciel **propriétaire** (pas open source, pas de code source public) [1]. Il n'utilise **pas** LibreOffice embarqué. Il utilise un **moteur natif propriétaire** (probablement basé sur PDFium ou un moteur C++ optimisé) intégré directement dans l'APK.

| Comparaison | LibreOffice | PDFGear (moteur natif) | Votre projet (React Native + Expo) |
|---|---|---|---|
| **Nature** | Suite bureautique open source (200-300 Mo) | Moteur propriétaire C++ optimisé | `react-native-pdf` (PDFium natif) |
| **Embarquable dans APK ?** | ❌ Non — nécessite un système Linux complet (bibliothèques système, polices, processus) | ✅ Oui — code natif compilé en binaire | ✅ Oui — `react-native-pdf` est un binding natif |
| **Taille de l'app** | +200-300 Mo minimum | Intégré dans le binaire natif (~10-20 Mo) | +~3-5 Mo (PDFium) |
| **Sandbox mobile (iOS/Android)** | ❌ Impossible — pas d'accès au système de fichiers système, pas de `fork()` libre | ✅ Fonctionne dans le sandbox natif | ✅ Fonctionne |
| **Conversion DOCX → PDF** | Nécessite libreoffice en mode headless (processus externe) | Utilise son propre moteur de rendu | Fait côté serveur (Flask) |
| **Préservation formules** | ✅ Fidèle (même rendu que Word) | ✅ Fidèle (moteur propriétaire) | ✅ Fidèle (`PDFium` natif côté mobile, LibreOffice côté serveur) |

### Conclusion technique

Vous **ne pouvez pas** mettre LibreOffice dans un APK Android ou un bundle iOS, même avec `expo prebuild` ou `eas build`. LibreOffice dépend de :
- Un noyau Linux fonctionnel
- Des bibliothèques système (`glibc`, `libcairo`, etc.)
- Un répertoire de polices système
- Un accès au disque et au processus (`fork`, `exec`)

Le sandbox mobile interdit tout cela. Même si vous compiliez un binaire statique, la taille rendrait l'APK inutilisable (>300 Mo).

**PDFGear a résolu ce problème** en développant (ou en licenciant) un **moteur natif propriétaire** spécifique au PDF — pas en embarquant LibreOffice.

---

## 2. Héberger le backend sur Render.com — Faisabilité

### Réponse : OUI, c'est faisable. Mais le free tier a des limitations critiques pour votre usage.

### Avantages de Render pour ce projet

- **Déploiement Docker natif** : votre `docker-compose.yml` (Flask + LibreOffice headless) fonctionne directement.
- **Pas d'installation système** : LibreOffice tourne dans son conteneur `Dockerfile.lo`.
- **HTTPS automatique** : Render fournit un certificat SSL.
- **Variables d'environnement** : configuration du backend (`UPLOAD_FOLDER`, limites) sans modifier le code.

### Limitations du free tier de Render (à connaître avant de déployer)

| Limitation | Impact sur votre app PDF |
|---|---|
| **Spin down après 15 min d'inactivité** | Si personne n'utilise l'app, le service dort. La prochaine requête attend **30-60 secondes** (cold start). Un utilisateur qui upload un DOCX attendra 1 minute avant même que la conversion commence. |
| **Filesystem éphémère** | Les fichiers uploadés dans `/uploads` sont **perdus** au redémarrage ou au redeploy. Pour votre architecture (temporaire 15 min, purge auto), c'est acceptable — mais si le service redémarre pendant une conversion, le fichier source disparaît et la conversion échoue. |
| **750 minutes de build/mois** | Chaque `git push` ou `docker-compose build` consomme du temps. Avec LibreOffice (gros image), le build peut prendre 3-5 minutes. Vous pouvez épuiser la limite rapidement. |
| **Pas de persistance de disque** | Vous ne pouvez pas stocker de fichiers à long terme. Votre purge automatique (15 min) est compatible avec cela, mais le service doit rester actif pendant la conversion. |
| **CPU limité (0.1 CPU)** | LibreOffice headless est gourmand en CPU. Une conversion de DOCX complexe peut prendre 10-30 secondes sur un CPU faible. Avec le cold start additionnel, l'expérience utilisateur est mauvaise. |

### Recommandation pour Render

- **Pour le développement / test** : le free tier suffit. Vous verrez que tout fonctionne.
- **Pour un projet sérieux / production** : passez au **plan payant de Render** (à partir de $7/mois pour un service web persistant, sans spin down, avec disque persistant optionnel).
- **Alternative plus robuste** : utilisez un **VPS** (DigitalOcean, Hetzner, OVH) où vous contrôlez totalement le conteneur Docker et le disque. C'est plus fiable pour un service de conversion qui doit rester rapide.

---

## 3. Architecture recommandée corrigée (local + serveur, jamais embarqué)

```
Mobile (Expo / React Native)
  ├── Rendu PDF natif : react-native-pdf (PDFium)  →  Aucune formule cassée
  ├── Annotations : Overlay vectoriel (RN View)     →  Aucune re-render du PDF
  └── Conversion : Appel API vers le backend        →  Pas de LibreOffice dans l'APK

Serveur (Local / Docker / Render / VPS)
  ├── LibreOffice headless (Dockerfile.lo)         →  Fidélité Word/Excel/PPT
  ├── Mammoth fallback (docs simples)              →  Rapide si LibreOffice échoue
  ├── Purge automatique 15 min                      →  Sécurité
  └── Stockage temporaire UUID                      →  Pas d'injection de chemin
```

---

## 4. Conclusion et décision

| Option | Faisable ? | Recommandation |
|---|---|---|
| **LibreOffice embarqué dans l'APK** | ❌ Non | Impossible techniquement. PDFGear utilise un moteur propriétaire, pas LibreOffice. |
| **Serveur local (votre machine)** | ✅ Oui | Idéal pour le développement. `run-local.sh` est prêt. |
| **Render.com (free tier)** | ⚠️ Limité | Fonctionne mais cold start (60s) et filesystem éphémère rendent l'expérience utilisateur médiocre. Utiliser pour test uniquement. |
| **Render.com (payant) ou VPS / Docker** | ✅ Oui | Solution sérieuse recommandée. Le conteneur `Dockerfile.lo` + `docker-compose.yml` est prêt. |

**Votre projet reste cohérent** : le rendu fidèle des formules est garanti par `PDFium` natif (mobile) et `LibreOffice headless` (serveur), sans aucune IA embarquée, sans embarquer LibreOffice dans l'APK.

---

## Références

[1] Reddit r/opensource — PDFGear n'est pas open source : https://www.reddit.com/r/opensource/comments/1auim4h/is_pdfgear_open_source/
