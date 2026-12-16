# Suivi des problèmes cosmétiques de l'assistant IA Atoti

Fichier séparé de `BUGS.md` : ici, les défauts d'affichage ou de formulation qui n'affectent pas
les données affichées (titres, libellés, lisibilité). Même branche (`bug-report`), mêmes règles
de mise à jour que `BUGS.md`.

## Comment contribuer

Même protocole que `BUGS.md` : une ligne par test dans le journal, une fiche par problème
récurrent numéroté COS-01, COS-02, …

## Les problèmes cosmétiques

| ID | Problème | Effet | Statut |
|---|---|---|---|
| [COS-01](#cos-01--titre-de-widget-périmé) | Le titre du graphique n'est pas mis à jour quand le contenu change | « Montant par ville » affiché alors que l'axe X montre France/USA | Ouvert |
| [COS-02](#cos-02--titres-par-défaut-jamais-nommés) | Les widgets gardent les titres par défaut | « New pivot table », « New line chart » | Ouvert |
| [COS-03](#cos-03--axe-x-illisible) | Étiquettes d'axe = chemin complet du membre | « France, Auvergne-Rhône-Alpes, Lyon » en vertical, illisible | Ouvert |

### COS-01 : titre de widget périmé

Cas 2, tours 3-4 (sonnet-5.5, 16/12/2026) : après « remplace Ville par Pays », le graphique garde
le titre « Montant par ville » (`evaluation/results_use_cases/20261216-094903/2/turn_3/render.png`).
**Persiste en 6.2.4** : même titre « Montant total par ville » avec France/USA en axe X
(`20261216-104810/2/turn_4/render.png`, filtre Furniture appliqué).

### COS-02 : titres par défaut jamais nommés

Cas 2, 4, 7 (16/12/2026) : l'agent ne donne aucun titre métier aux widgets qu'il crée.

### COS-03 : axe X illisible

Cas 2 tour 1 (sonnet-5.5) : barres par ville avec le chemin complet « Pays, Région, Ville » en
étiquette verticale (`2/turn_1/render.png`). 

### remarque récurrente : l'agent ne lit pas les valeurs affichées

Cas 2 tours 1-4, 6.2.3 et 6.2.4 (sonnet-5.5) : « Je n'ai pas lu les données affichées, donc je n'ai
pas de chiffres à vous donner » — l'agent modifie les widgets sans jamais lire le résultat rendu.

## Journal des tests

| Date et heure | Qui | Cas | Version | Modèle | COS-01 | COS-02 | COS-03 | Remarques |
|---|---|---|---|---|---|---|---|---|
| 16/12/2026 09:49 | Lucie | 2 | 6.2.3 | sonnet-5-5 | oui | oui | oui (t1) | 4 tours, voir BUGS.md |
| 16/12/2026 10:17 | Lucie | 2, 4, 6 | 6.2.3 | gpt-5.4 | non | oui | non | cas 6 : widget affiche Margin (voir BUG-06) |
| 16/12/2026 10:48 | Lucie | 2 | 6.2.4 | sonnet-5-5 | oui (t4) | oui | oui (t1) | titre toujours « par ville » avec France/USA ; « pas lu les données affichées » ×4 tours |
| 16/12/2026 10:57 | Lucie | 1, 2, 7 | 6.2.4 | gpt-5.4 | non | oui | non | titres par défaut conservés |
