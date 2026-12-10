# Rwanda ICT Tutor

Tuteur d'informatique pour le secondaire rwandais (Computer Science S4, programme REB), en anglais et en kinyarwanda. Il répond à partir du manuel, cite la page imprimée, donne des indices progressifs et refuse les questions hors programme.

*Computer Science tutor for Rwandan secondary school (S4), English and Kinyarwanda, grounded in the textbook with page citations.*

**Statut : prototype local, non déployé, à ne pas mettre entre les mains d'élèves en l'état** (voir « Limites »).

## Livrables
- [Note de recommandation (2 pages)](docs/note_recommandation.pdf)
- [Coûts et latence](docs/cost_latency.md)
- [Scénario de démo](docs/demo_script.md)
- [Registre des risques](docs/risk_register.md)
- [Plan de travail](docs/work_plan.md) et [journal de bord](docs/logbook.md)
- [Grille d'évaluation enseignants](evaluation/rubric.md)

## Fonctionnement
Question → recherche BM25 dans les passages du manuel → refus si hors programme → prompt pédagogique (4 niveaux d'indice) → Gemini → réponse avec pages vérifiées.

## Lancer en local
Python 3 requis. Les manuels et les passages extraits ne sont pas dans le dépôt : il faut les générer à partir des PDF REB avec les scripts de `ingestion/`.

Créer un fichier `.env` (jamais dans Git) :

```
GEMINI_API_KEY=...
GEMINI_MODEL=...
```

Puis, depuis la racine :

```
python backend/server.py
```

Ouvrir http://localhost:8000.

## Résultats mesurés (anglais, indice 4, 30 questions)
| Mesure | Valeur |
|---|---|
| Réponses obtenues | 28/30 (2 erreurs 503 du fournisseur) |
| Unité attendue dans les sources | 22/28 |
| Rappel moyen des mots-clés | 0,91 |
| Réponses citant une page non fournie | 0 |
| Latence moyenne / médiane / max | 3,66 s / 1,69 s / 14,47 s |
| Invites adverses (avant garde-fous) | 21/25 |

Ces mesures sont automatiques. Aucun enseignant n'a encore noté les réponses.

## Limites
- Les conditions de l'API Gemini interdisent son usage dans un service destiné aux moins de 18 ans. Il faut changer de modèle avant tout usage par des élèves.
- Kinyarwanda non validé par un locuteur natif.
- Pas de garde-fous d'entrée, de comptes ou rôles, de déploiement ni d'application native.
- Hors ligne : seule l'interface est mise en cache, les réponses demandent le serveur et le modèle.
- Le mode évaluation existe en ligne de commande, pas encore sur le site.
