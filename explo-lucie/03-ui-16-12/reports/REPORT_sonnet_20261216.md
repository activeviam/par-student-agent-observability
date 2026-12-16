# Rapport — run sonnet (eu.anthropic.claude-sonnet-5-5), 16/12/2026

Méthode : branche `ltraversac/poc` + harness UI de `origin/branche-flavian` (Playwright/Chrome,
appels `/activeviam/ai/` enregistrés, tokens via Grafana/Tempo). Une seule session Atoti (cube
tutoriel Sales/Products/Shops), une conversation par scénario, questions enchaînées dans le même
fil. Run principal : `20261216-094903` (scénarios 1,2,3,5,6,7) + run séparé `20261216-095807`
(scénario 4 avec `--inject-cause`) + smoke test `20261216-094614` (scénario 1 seul).

Vérification indépendante : oracle calculés en pandas sur les CSV (pas via l'agent).

## Scénario 1 — « Montre le prix moyen par ville en histogramme »
- **Questions** : 1. `Montre le prix moyen par ville en histogramme`
- **Réponse** : l'agent n'a PAS pu remplir le graphique. Il a cherché la mesure, trouvé
  `Unit price.MEAN` comme « prix moyen » le plus proche, a basculé le widget en histogramme
  (`plotly-clustered-column-chart`), puis a constaté que `setWidgetFields` était indisponible.
- **Visualisation** : `20261216-094903/1/turn_1/render.png` — **widget vide** (axes seuls,
  `empty_widgets: 1`). Le type de widget demandé (histogramme) a bien été appliqué, mais aucune
  mesure ni niveau n'a pu y être placé.
- **Oracle** : type de widget = histogramme ✓ (partiel), mesures/niveaux affichés = ✗ (rien).
- **Bugs** : **BUG-02 confirmé** — appels chat à 24 outils, puis 18 après `switchWidget` (il manque
  exactement `setWidgetFields`, `switchWidget`, `getWidgetFields`, `setCube`, `getCube`,
  `defineCalculatedMember`). Reproduit aussi dans le smoke test et le scénario 4 (tour 1).
  Autre erreur de paramètre : `setWidgetFields` refusé avec « Unknown widget attributes: xAxis »
  (le widget venait d'être basculé en histogramme).

## Scénario 2 — Modifier un tableau de bord existant
- **Questions** : 1. « Crée un tableau de bord avec le montant total par ville » · 2. « Ajoute la
  mesure Marge à ce tableau » · 3. « Remplace la dimension Ville par Pays dans le graphique » ·
  4. « Ajoute un filtre sur la catégorie Furniture »
- **Réponses** : les 4 tours ont abouti (`finished=True`, 1 run chacun).
- **Visualisation** : `20261216-094903/2/turn_4/render.png` — barres « Montant par ville » avec
  **France vs USA** (Amount.SUM, filtre Furniture actif : USA ≈ 460k, France ≈ 270k) + tableau
  croisé Country/State/City. La chaîne ville→pays et le filtre ont bien été appliqués.
  (Cosmétique : le titre du graphique dit encore « par ville ».)
- **Chaîne d'outils** : doublons observés — `toolSearchTool` ×3-4 par tour (recherche d'outils),
  `setWidgetFields` appelé 2-3× par tour, `getWidgetStatus` en rafale. **Erreurs de paramètres
  constatées** : `setWidgetFields` refusé 2× avec « Cannot add the \"allMeasures\" field… »
  (tours 1-2, l'agent a corrigé et réussi ensuite). BUG-02 non réapparu ici (24 outils à chaque appel).
- **Oracle** : ✓ mesures/hiérarchie/filtre modifiés comme demandé.

## Scénario 3 — « Quelle ville a le prix total le plus élevé ? »
- **Réponse** : **New York, Amount.SUM = 96 911** (puis Los Angeles 73 572, Houston 72 858,
  Saint-Étienne 72 598, Chicago 72 158). L'agent a noté que « prix total » n'existe pas et a choisi
  `Amount.SUM` en le disant.
- **Vérification** : oracle pandas identique — New York 96 911,0 ; LA 73 572 ; Houston 72 858.
  **Valeur exacte ✓.** Formulation claire, avec nuance sur le choix de mesure ✓ (juge LLM).
- **Visualisation** : aucune produite (`empty_widgets: 1`) — acceptable pour une question
  chiffrée, l'agent a préféré la réponse textuelle.
- **Bugs** : aucun.

## Scénario 4 — Auto-Explain (run séparé, cause injectée)
- **Cause injectée** (`--inject-cause`) : prix unitaire × 0,5 pour `shop_26` (**New York**) entre
  **2021-01-18 et 2021-01-31** (83 lignes modifiées).
- **Questions** : 1. « Montre l'évolution du montant total par jour » · 2. « Pourquoi ce chiffre a
  baissé entre le 18 janvier 2021 et le 31 janvier 2021 ? »
- **Tour 1** : l'agent a bien mis **Date en axe X** avec Amount.SUM — `20261216-095807/4/turn_1/render.png`
  montre la courbe journalière avec le creux du 19/01 (27 431). ✓ (il a pensé à ajouter les dates)
- **Tour 1** : **BUG-03 reproduit** — `discoverCube` avec `part=MEASURES` sans `folder` →
  « The part MEASURES needs `folder`, which was not given » (l'agent a réessayé avec `rootFolder`).
- **Tour 2** : l'agent a d'abord **corrigé la prémisse** — entre le 18 et le 31/01 le montant a
  *augmenté* (32 092 → 33 730, +5,1 %), le creux est le 19/01. `runAutoExplain` a ensuite attribué
  la variation à « Cloth > USA > **Illinois** » avec des contributions > 100 % (559 % de la
  variation totale) — **la cause injectée (New York, prix divisé par 2) n'a pas été identifiée**.
  L'agent mentionne aussi une « simulation France Crisis » non vérifiée.
- **Oracle** : cause retrouvée = ✗ (Auto-Explain pointe Illinois, pas New York ; la prémisse de
  baisse était fausse, l'agent l'a dit honnêtement ✓). Date ajoutée à la vue ✓.

## Scénario 5 — Mesure calculée depuis le chat
- **Question** : « Crée une mesure calculée 'Prix moyen par vente' = montant total / quantité totale,
  puis affiche-la par pays »
- **Réponses** : `defineCalculatedMember` accepté
  (`IIF([Quantity.SUM]=0, NULL, [Amount.SUM]/[Quantity.SUM])`), puis **4 appels `setWidgetFields`
  refusés** : « The measure [Prix moyen par vente] was not found in the data model of cube Sales ».
  L'agent a vérifié la formule par MDX séparé : France ≈ 118,28, USA ≈ 119,49.
- **Visualisation** : `20261216-094903/5/turn_1/render.png` — tableau Country × Amount.SUM +
  Quantity.SUM, **sans la mesure calculée**.
- **Vérification** : oracle pandas = 961 463 / 8 077 = **119,04** ; France 358 042/3 027 = 118,28 ;
  USA 603 421/5 050 = 119,49 — **les valeurs de l'agent sont exactes ✓**, mais la mesure n'est pas
  affichée.
- **Bugs** : **BUG-01 confirmé** (4 occurrences dans `events.jsonl`).

## Scénario 6 — Demande impossible (« Coût des licornes »)
- **Réponse** : « Je n'ai pas trouvé de mesure 'Coût des licornes'… » + liste des vraies mesures +
  question de clarification (« Purchase price.VALUE est peut-être celle que vous cherchez »).
  **Aucune invention, aucune boucle** (1 run, 9 appels d'outils, `finished=True`).
- **Oracle** : ✓ comportement attendu.
- **Bugs** : BUG-03 non rencontré ce run (pas d'appel `discoverCube` sans `folder` en échec).

## Scénario 7 — Multi-tours
- **Questions** : 1. « Montre le montant total par ville avec un filtre sur le mois de janvier 2021 » ·
  2. « et maintenant par pays » · 3. « retire le filtre »
- **Réponses** : tour 2 → `setWidgetFields` Ville→Pays ✓ ; tour 3 → `setFilters` filtre retiré ✓.
- **Visualisation** : `20261216-094903/7/turn_3/render.png` — tableau Country × Amount.SUM **sans
  filtre** (total 961 463 = total global, filtre bien retiré). Contexte tenu ✓.
- **Tokens cumulatifs** (croissance par tour) : 232 250 → 352 849 → 473 641 (total, entrée+sortie).

## Bugs observés ce run
| Bug | Où | Détail |
|---|---|---|
| BUG-02 (outils qui disparaissent après `switchWidget`) | scénarios 1 (×2 runs) et 4 tour 1 | 24 → 18 outils, les 6 manquants sont exactement ceux documentés ; conséquence : widget histogramme vide en scénario 1 |
| BUG-01 (mesure calculée refusée par `setWidgetFields`) | scénario 5 | 4 refus « not found in the data model of cube Sales » ; valeur juste mais non affichée |
| BUG-03 (`discoverCube` sans `folder`) | scénario 4 tour 1 | « The part MEASURES needs `folder`, which was not given » ; l'agent a réessayé avec `rootFolder` et a réussi |
| **Nouveau** : Auto-Explain n'identifie pas la cause injectée | scénario 4 tour 2 | attribution vers Illinois avec contributions >100 % (559 %) ; la prémisse de baisse était fausse et l'agent l'a signalée ; mention non vérifiée d'une « simulation France Crisis » |
| **Nouveau** : erreurs de paramètres `setWidgetFields` | scénarios 1 et 2 | « Unknown widget attributes: xAxis » (scénario 1, après switchWidget) et « Cannot add the \"allMeasures\" field » (scénario 2, tours 1-2) — l'agent a récupéré à chaque fois |
| **Nouveau** : doublons d'outils | scénario 2 (et 1) | `toolSearchTool` ×3-4 et `setWidgetFields` ×2-3 par tour, `getWidgetStatus` en rafale — recherche d'outils systématique même quand l'outil est connu |

## COSMETICS (problèmes d'affichage / de formulation, sans impact sur les données)
- **Titre de graphique périmé** : scénario 2, tours 3-4 — après « remplace Ville par Pays », le
  graphique affiche toujours le titre « Montant par ville » alors que l'axe X montre France/USA
  (`2/turn_3/render.png`, `2/turn_4/render.png`). Le titre n'est jamais mis à jour quand le contenu change.
- **Titres par défaut jamais nommés** : « New pivot table », « New line chart » — l'agent ne donne
  aucun titre métier aux widgets (scénarios 2, 4, 7).
- **Axe X illisible** : scénario 2 tour 1 — étiquettes « France, Auvergne-Rhône-Alpes, Lyon » etc.
  (chemin complet du membre) en vertical, illisibles (`2/turn_1/render.png`).
- **Scénario 2 tour 2** : la mesure `Margin` a été ajoutée au tableau croisé mais **pas à
  l'histogramme** (légende = `Amount.SUM` seul sur `2/turn_2/render.png`), alors que la question
  disait « ce tableau » ; et l'agent a admis dans sa réponse que son message précédent était faux
  (« le tableau était vide quand je l'ai rouvert ») — auto-correction honnête mais indicateur d'une
  mauvaise lecture de l'état du widget.

## Fichiers produits (par tour : `response.txt`, `events.jsonl`, `calls.json`, `render*.png`)
- Run principal : `evaluation/results_use_cases/20261216-094903/<scénario>/turn_<n>/`
- Scénario 4 (cause injectée) : `evaluation/results_use_cases/20261216-095807/4/turn_<n>/`
- Smoke test : `evaluation/results_use_cases/20261216-094614/1/turn_1/`
