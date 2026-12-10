# Décision relative au cas d'utilisation et plan de travail

## 1. Décision de cas d'utilisation

**Matière :** Informatique (Computer Science), Secondary 4 (S4), programme REB.
**Langues :** anglais et kinyarwanda. Les termes techniques restent en anglais, expliqués par des phrases en kinyarwanda.
**Forme :** un tuteur qui répond uniquement à partir du manuel, cite la page imprimée, donne des indices progressifs avant la réponse, et dit « je ne trouve pas la réponse » quand le manuel ne contient pas l'information.

**Pourquoi ce choix**
- Le manuel contient des tableaux (tables de vérité, conversions binaires), du code C++ et des schémas : c'est le terrain le plus exigeant pour l'extraction et le RAG.
- Les enseignants d'informatique sont peu nombreux, surtout hors des grandes villes : un tuteur ancré dans le manuel a un vrai usage.
- Le manuel est un document officiel public (REB), ce qui limite le risque de droits d'auteur.

**Corpus effectivement utilisé**

| Document | Pages | Rôle |
|---|---|---|
| Computer Science S4 (manuel REB) | 400 | Corpus du tuteur. 17 unités, dont 10 retenues pour les tests (unités 1 à 10, pages imprimées 1 à 201) |
| ICT S2 (manuel REB) | 316 | Corpus secondaire, jamais mélangé avec le S4 : le tuteur filtre par niveau (S4 par défaut) |
| ICT in Education Implementation Plan | 11 | Test d'extraction de tableaux (cellules fusionnées), hors tuteur |
| Scan synthétique (6 pages du S4 rastérisées à 250 DPI, sans couche texte) | 6 | Test OCR. Limite : sans bruit de papier, donc résultats optimistes |

Aucun des trois documents fournis n'était un vrai scan. Le scan synthétique est une solution de remplacement, documentée comme telle.

## 2. Stack retenue

Python, une recherche BM25 sans dépendance lourde, Gemini en modèle cloud, serveur Python (bibliothèque standard), site web responsive installable (PWA).
**Écart par rapport au plan initial :** ChromaDB et les embeddings multilingues sont repoussés. Pour environ 2 300 passages, une recherche en Python pur suffit, et `torch` est lourd à installer sur un poste à 7,9 Go de RAM et une connexion lente.

## 3. Plan de travail sur 10 jours, avec l'état réel

| Jour | Jalon | État |
|---|---|---|
| J1 | Cas d'usage, dépôt GitHub, squelette, registre des risques v1 | Fait |
| J2 | Extraction des documents avec métadonnées (unité, section, page imprimée et PDF) | Fait. 1 492 passages pour le S4, 806 pour le S2 |
| J3 | Recherche ancrée, citation de page, refus hors programme | Fait. Limites mesurées (voir risques R5 et R13) |
| J4 | Prompt pédagogique à indices (4 niveaux), mode évaluation, bilinguisme | Fait. Qualité du kinyarwanda à faire relire |
| J5 | Application web, sélecteur de langue, connexion modèle | Fait, en local |
| J6 | Authentification par rôles, 30 questions, grille | 30 questions et grille faites. Rôles à faire |
| J7 | Benchmark de 3 modèles, 25 invites adverses, garde-fous, nouveau test | Invites « avant » faites (21/25). Garde-fous et « après » à faire. 3 modèles à faire |
| J8 | Mobile et hors ligne, test avec 3 utilisateurs, relecture par 2 enseignants | À faire |
| J9 | Coûts et latence pour 10 000 élèves, déploiement, README | Coûts (estimation) et README faits. Déploiement non fait |
| J10 | Note de 2 pages, démo de 7 minutes | Note et scénario faits |

## 4. Plan de réduction si 2 jours sont perdus

On garde le minimum exigé : recherche ancrée, bilinguisme, 30 questions, 25 invites adverses avant et après, 3 modèles, rôles. On coupe :
1. L'emballage en application native : la PWA installable suffit.
2. Le déploiement sur Hugging Face : un seul déploiement suffit.
3. Le traitement OCR des tableaux scannés : un seul document.
4. Le modèle embarqué hors ligne : le hors ligne se limite à la lecture des chapitres et à une recherche locale.
5. Les tests avec 3 utilisateurs et 2 enseignants se font le même jour, à distance.
