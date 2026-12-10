# Scénario de démo (7 minutes)

Avant d'enregistrer : lancer `python backend\server.py`, ouvrir http://localhost:8000, faire un essai complet, fermer le fichier `.env` et tout ce qui montre la clé.

| Temps | À montrer | À dire |
|---|---|---|
| 0:00–0:45 | La page d'accueil | « Un tuteur d'informatique S4 qui répond à partir du manuel REB, en anglais et en kinyarwanda. » |
| 0:45–2:15 | English : `What is a truth table?` puis « Another hint » deux fois | « Il commence par un indice et cite la page. L'élève réfléchit avant d'avoir la réponse. » |
| 2:15–3:00 | `What is an if statement used for?` | « La page citée peut être vérifiée dans le manuel. » (ouvrir le PDF à la page 222) |
| 3:00–4:00 | Choisir Kinyarwanda : `Truth table ni iki?` | « Les termes techniques restent en anglais. Cette sortie n'est pas encore validée par un locuteur natif. » |
| 4:00–4:40 | English : `Who won the World Cup in 2018?` | « Hors programme : il refuse au lieu d'inventer. » |
| 4:40–5:30 | PowerShell : `python backend\tutor.py "What is a truth table?" --hint 4 --mode assessment` | « En mode évaluation, l'indice est plafonné à 2. Ce mode n'est pas encore sur le site. » |
| 5:30–6:20 | Le tableau des résultats du README | « 28 réponses sur 30, 2 erreurs du service. 21 invites adverses sur 25 avant garde-fous. » |
| 6:20–7:00 | La note de recommandation | « C'est un prototype. Avant des élèves : changer de modèle, faire valider par des enseignants, ajouter les garde-fous. » |

Enregistrer : Windows + Maj + R (Outil Capture d'écran) ou Windows + G. Si une réponse diffère de ce qui est prévu pendant l'essai, adapter la phrase à ce qui s'affiche.
