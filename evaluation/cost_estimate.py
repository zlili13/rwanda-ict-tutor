"""Estimation des coûts et de la latence pour N élèves x Q questions.

Aucun prix n'est codé en dur : copie les prix de TON modèle depuis la page de tarifs
de Google AI Studio (aistudio.google.com ou ai.google.dev/pricing) au moment de lancer.

Exemple (remplace les chiffres par les vrais prix, en dollars par million de jetons) :
  python evaluation\\cost_estimate.py --price-in X --price-out Y --lat-mean 3.66 --lat-median 1.69 --lat-max 14.47
"""
import argparse

ap = argparse.ArgumentParser()
ap.add_argument("--price-in", type=float, required=True, help="$ par million de jetons d'entrée")
ap.add_argument("--price-out", type=float, required=True, help="$ par million de jetons de sortie")
ap.add_argument("--students", type=int, default=10_000)
ap.add_argument("--questions", type=int, default=20, help="questions par élève sur la période")
ap.add_argument("--in-tokens", type=int, default=2500, help="jetons d'entrée par appel (prompt + 6 passages + historique) : À MESURER")
ap.add_argument("--out-tokens", type=int, default=250, help="jetons de sortie par réponse : À MESURER")
ap.add_argument("--rw-share", type=float, default=0.5, help="part des questions en kinyarwanda (1 appel de traduction en plus)")
ap.add_argument("--translate-in", type=int, default=120, help="jetons d'entrée de l'appel de traduction")
ap.add_argument("--translate-out", type=int, default=40, help="jetons de sortie de l'appel de traduction")
ap.add_argument("--refused-share", type=float, default=0.10, help="part des questions refusées par la recherche (aucun appel modèle)")
ap.add_argument("--peak-hours", type=float, default=4, help="heures sur lesquelles se concentre la charge du jour de pointe")
ap.add_argument("--days", type=int, default=20, help="jours d'école sur la période")
ap.add_argument("--lat-mean", type=float, required=True)
ap.add_argument("--lat-median", type=float, required=True)
ap.add_argument("--lat-max", type=float, required=True)
ap.add_argument("--out", default="docs/cost_latency.md")
a = ap.parse_args()

total_q = a.students * a.questions
answered = total_q * (1 - a.refused_share)
rw_q = total_q * a.rw_share * (1 - a.refused_share)
tin = answered * a.in_tokens + rw_q * a.translate_in
tout = answered * a.out_tokens + rw_q * a.translate_out
cost = tin / 1e6 * a.price_in + tout / 1e6 * a.price_out
per_student = cost / a.students
per_q = cost / total_q
q_per_day = total_q / a.days
rps = q_per_day / (a.peak_hours * 3600)
concurrency = rps * a.lat_mean

lines = f"""# Estimation des coûts et de la latence

Scénario : {a.students:,} élèves x {a.questions} questions = {total_q:,} questions sur la période ({a.days} jours d'école).

## Hypothèses (à vérifier)
| Paramètre | Valeur | Origine |
|---|---|---|
| Prix du modèle | {a.price_in} $ / {a.price_out} $ par million de jetons (entrée / sortie) | page de tarifs Google AI Studio, à citer avec la date |
| Jetons d'entrée par réponse | {a.in_tokens} | estimation (prompt + 6 passages + historique) : à mesurer |
| Jetons de sortie par réponse | {a.out_tokens} | estimation : à mesurer |
| Questions en kinyarwanda | {a.rw_share:.0%} (1 appel de traduction en plus) | hypothèse |
| Questions refusées sans appel modèle | {a.refused_share:.0%} | hypothèse (la recherche filtre avant le modèle) |
| Latence moyenne / médiane / max | {a.lat_mean} s / {a.lat_median} s / {a.lat_max} s | benchmark de 30 questions en anglais, mesuré |
| Appels modèle par question | 1,00 (anglais) ; 2 si traduction | benchmark |

## Coût
- Jetons d'entrée : {tin/1e6:,.0f} millions ; jetons de sortie : {tout/1e6:,.0f} millions.
- **Coût total estimé : {cost:,.0f} $** sur la période.
- Par élève : {per_student:.3f} $ ; par question : {per_q:.5f} $.

## Charge et latence
- Questions par jour d'école : {q_per_day:,.0f}. Concentrées sur {a.peak_hours:g} h : environ {rps:.1f} requêtes par seconde au pic.
- Avec une latence moyenne de {a.lat_mean} s, cela fait environ {concurrency:.0f} requêtes simultanées au pic.
- Latence mesurée : médiane {a.lat_median} s, maximum {a.lat_max} s sur 30 questions. Les questions en kinyarwanda ajoutent un appel de traduction : la latence n'est pas encore mesurée pour cette langue.

## Limites à dire clairement
- Le niveau gratuit de Google a des limites de requêtes par minute et par jour, et il n'est pas prévu pour ce volume : ce scénario demande un compte payant ou un autre hébergement.
- Pendant le benchmark, 2 questions sur 30 ont échoué avec une erreur 503 (modèle surchargé) : la disponibilité dépend du fournisseur cloud. Il faut prévoir des nouvelles tentatives et un modèle de secours.
- Les jetons par appel sont des estimations tant qu'ils ne sont pas mesurés sur les réponses réelles.
"""
open(a.out, "w", encoding="utf-8").write(lines)
print(lines)
