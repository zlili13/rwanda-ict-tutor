# Coûts et latence : scénario de 10 000 élèves

## Latence mesurée (28 réponses en anglais)
Moyenne 3,66 s, médiane 1,69 s, maximum 14,47 s, 1 appel modèle par question. Mesure faite depuis un poste de développement, sans charge. Le kinyarwanda peut ajouter un appel de traduction.

## Hypothèses (à remplacer par des mesures)
- 10 000 élèves, 40 questions par élève et par mois, soit 400 000 questions par mois.
- 2 500 jetons en entrée et 250 en sortie par question (estimation, non mesurée).
- Année scolaire de 9 mois.

## Coût du modèle (tarif payant, USD)
| Modèle | Prix entrée / sortie par million | Par question | Par mois | Par élève et par mois | Par an |
|---|---|---|---|---|---|
| Gemini 3.1 Flash-Lite | 0,25 / 1,50 | 0,0010 | 400 | 0,040 | 3 600 |
| Gemini 3.5 Flash-Lite | 0,30 / 2,50 | 0,0014 | 550 | 0,055 | 4 950 |

Sources, consultées le 10/12/2026 : tarif 3.1 sur https://ai.google.dev/gemini-api/docs/pricing (officiel) ; tarif 3.5 sur https://fastero.com/blog/gemini-api-pricing (source tierce, à confirmer).

Ces montants servent d'ordre de grandeur. Ils excluent l'hébergement, le réseau, les traductions, les jetons de réflexion éventuels et le support humain.

## Charge au pic
Hypothèse : 5 % des élèves (500) posent une question par minute, soit environ 8 requêtes par seconde. Avec 3,66 s par réponse, il faut environ 31 appels simultanés. Le serveur actuel en autorise 4 (environ 1 requête par seconde) : il suffit pour une démonstration, pas pour ce volume.

## Condition d'usage
Les conditions de l'API Gemini (https://ai.google.dev/terms) exigent 18 ans et interdisent un service destiné aux mineurs ou susceptible d'être utilisé par eux. Ce chiffrage est donc une référence de coût, pas une architecture de production. Le coût d'un modèle autorisé pour des élèves reste à mesurer.
