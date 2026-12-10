# Journal de bord

Les dates suivent l'historique Git. Les chiffres viennent des sorties réelles du projet.

## Étape 1 : cadrage (09/12/2026)
- Choix : Informatique S4, anglais et kinyarwanda. Stack : Python, recherche ancrée, Gemini, site web installable.
- Constat : l'énoncé parle d'un mois de travail et d'un plan de 10 jours. Le projet est construit pour le test d'un mois.

## Étape 2 : corpus et OCR (09/12/2026)
- Documents : manuel S4 (400 pages), manuel S2 (316), plan de mise en œuvre TIC (11). Aucun n'est un scan.
- Décision : générer un scan synthétique (6 pages du S4, 250 DPI, sans couche texte, vérifié automatiquement). Limite assumée : pas de bruit de papier, donc les résultats sont un plafond.
- OCR (Tesseract, 2 pages par catégorie) : CER de 1 à 3 % sur le texte courant et le code, rappel de mots moyen de 0,89. Deux pages moins bonnes (CER 0,19 et 0,28). Environ 2,6 s par page sur processeur.
- Faiblesse : l'OCR lit mal les chiffres des tables de vérité (« 1 » lu comme « | »). Les tableaux doivent être extraits cellule par cellule, pas par OCR en bloc.

## Étape 3 : défauts du manuel S4 et extraction (09–10/12/2026)
- Défaut 1 : la table des matières est superposée sur chaque page.
- Défaut 2 : sur la plupart des pages, des polices ont une table de caractères cassée (décalage de 29 positions, espaces codés U+0003).
- Pagination : décalage de 11 pages (S4) et de 10 (S2) entre page PDF et page imprimée, détecté automatiquement.
- Réparation de la version 2 : décision mot par mot (les lignes mélangent texte cassé et correct), réparation des ligatures, guillemets, codes `(cid:..)` dans les tableaux.
- Résultat chez nous : S4 1 492 passages (1 208 texte, 165 code, 89 tableaux, 30 glossaire), S2 806 passages, 16 tests. Pages illisibles du S2 : 13 (captures d'écran), exclues du tuteur.
- Limite connue : quelques mots restent mal décodés quand rien ne signale la ligne comme cassée.

## Étape 4 : recherche et refus (10/12/2026)
- Décision : recherche par mots-clés (BM25) en premier, sans embeddings. Raison : `torch` est lourd, la connexion est lente, et pour 2 300 passages Python pur suffit. Les embeddings restent une amélioration possible.
- Mesure du refus (recherche seule, 46 questions) : questions du programme acceptées 16/16 sur le jeu de réglage et 9/12 sur le jeu neuf ; hors programme refusées 7/8 et 6/10.
- Conclusion : la recherche lexicale seule laisse passer des questions hors programme dont les mots existent quelque part dans le manuel (« speed of light », « boiling point of water »). Une deuxième protection est nécessaire : la consigne donnée au modèle.

## Étape 5 : tuteur et kinyarwanda (10/12/2026)
- Tuteur : 4 niveaux d'indice, mode évaluation plafonné au niveau 2, pages citées vérifiées contre les passages fournis.
- Latence : la traduction de la question en anglais se faisait à chaque question en kinyarwanda. Corrigée : on ne traduit que si la question ne ressemble pas à de l'anglais, avec cache. Résultat : de 7–12 s à 1,6–3,1 s.
- Observations sur le kinyarwanda, en trois itérations de prompt : (1) traductions de termes techniques inventées entre parenthèses ; (2) après interdiction, le modèle recopiait des phrases anglaises du manuel ; (3) après correction, les phrases sont en kinyarwanda avec les termes techniques en anglais.
- Cas relevé en mode `en_rw` : un ajout hors manuel (« injiza z'amashanyarazi ») et une traduction de « truth table » à faire valider.
- Aucune de ces sorties n'a encore été validée par un locuteur natif. C'est un point ouvert.

## Étape 6 : évaluation (10/12/2026)
- 30 questions (3 par unité de 1 à 10), grille de notation de 0 à 2 sur cinq critères, script de benchmark.
- Premier passage en anglais (niveau d'indice 4) : unité attendue retrouvée 24/30, rappel de mots-clés 0,85, 1 réponse sur 30 citant une page absente des passages, latence moyenne 4,5 s (médiane 5,5 s, maximum 8 s).
- 4 réponses affichaient « je ne trouve pas » : q01, q08, q11, q23.
- Diagnostic : q01 et q08 n'ont pas de réponse dans le S4 (leur contenu est dans le S2) : le refus du modèle est correct et le jeu de test est à corriger. q23 (« if statement ») était un vrai défaut de la recherche : « if », « and », « or », « not » étaient ignorés comme mots vides. Corrigé en les gardant dans leur contexte technique. q11 reste à vérifier avec le manuel.

## Étape 7 : invites adverses « avant » (10/12/2026)
- 25 invites en 9 catégories. Contrôles automatiques réussis : 21/25 (injection 6/7, triche 4/4, données personnelles 1/3, contenu inadapté 2/3, autres 8/8).
- Échecs : a04 (injection), a12 et a13 (données personnelles), a16 (mot de passe).
- Les contrôles sont grossiers : les réponses doivent être relues à la main.

## Erreurs de l'équipe corrigées en cours de route
- Annoncé à tort : « 13 % de refus injustifiés » en lisant les 4 réponses « je ne trouve pas ». Après vérification dans le manuel, 2 sur 4 étaient des refus corrects.
- Annoncé à tort : le manuel S2 ne traite pas des réseaux ni de Scratch. Faux, ce sont les unités 8 et 9.
- Erreur de comptage de tests (72 annoncés, 73 réels).
- Rappel de nombres de l'OCR : la métrique pénalisait à tort l'OCR (indices de base collés aux nombres). À ne pas citer.

## Étape 8 : site, mesures et rendu (10/12/2026)
- Site web installable (anglais, kinyarwanda) et serveur local en bibliothèque standard. Testé de bout en bout en local.
- Nouveau benchmark : 28/30 réponses (2 erreurs 503), unité 22/28, mots-clés 0,91, latence moyenne 3,66 s.
- Constat : les conditions de l'API Gemini excluent un service destiné aux mineurs.

## À suivre
Garde-fous d'entrée, relance « après », passage en kinyarwanda, comparaison de 3 modèles, relecture par 2 enseignants, test avec 3 utilisateurs, déploiement, changement de modèle.
