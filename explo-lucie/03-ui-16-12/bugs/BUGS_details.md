# Suivi des bugs de l'assistant IA Atoti

Phase exploratoire : les causes notées ici sont des **pistes**, sauf mention contraire.

Fichier partagé par Lucie, Antonin et Flavian. Il vit **uniquement sur la branche `bug-report`**, qui ne
contient que lui et qu'on ne fusionne pas dans `main`.

## Comment contribuer

### Mettre le fichier à jour

Le plus simple, sans toucher à son code : sur GitHub, choisir la branche `bug-report`, ouvrir `BUGS.md`,
cliquer sur le crayon, ajouter sa ligne, puis « Commit changes » directement sur `bug-report`.

En ligne de commande, la première fois (crée un dossier à part, à côté du dépôt) :

```
git fetch origin
git worktree add ../bug-report bug-report
```

Puis à chaque mise à jour, dans ce dossier `bug-report` :

```
git pull --rebase
# ajouter sa ligne dans BUGS.md
git commit -am "Ajoute un test au journal"
git push
```

En cas de conflit sur le journal, garder les lignes des deux personnes.

### Quoi noter

1. Après un test, ajoute **une ligne à la fin du [journal](#journal-des-tests)**, même si aucun bug
   n'est apparu. Sans les tests réussis, on ne peut pas dire si un bug devient plus ou moins fréquent.
2. Dans la colonne de chaque bug, écris :
   - `oui` : le bug a eu lieu ;
   - `non` : le bug n'a pas eu lieu ;
   - `?` : pas vérifié.
3. Note toujours la version d'Atoti et celle d'Atoti UI.
4. Nouveau bug : ajoute une fiche avec le numéro suivant, puis une colonne au journal
   (`?` sur les anciennes lignes).

## Les bugs

| ID | Bug | Effet | Cause établie ? | Statut |
|---|---|---|---|---|
| [BUG-01](#bug-01--une-mesure-calculée-ne-peut-pas-être-affichée) | Une mesure calculée ne peut pas être affichée | Graphique vide ou mauvaise mesure | Mécanisme observé, intention d'ActiveViam inconnue | Ouvert |
| [BUG-02](#bug-02--six-outils-disparaissent-après-switchwidget) | Six outils disparaissent après `switchWidget` | L'agent croit qu'un outil n'existe pas, graphique parfois vide | Déclencheur reproduit, cause dans le code non vérifiée | Ouvert |
| [BUG-03](#bug-03--discovercube-échoue-sans-folder) | `discoverCube` échoue sans `folder` | Un appel perdu, l'agent se corrige | Hypothèse | Ouvert |
| [BUG-04](#bug-04--lagent-invente-des-niveaux-ou-hiérarchies-inexistants) | L'agent cite des niveaux ou hiérarchies qui n'existent pas dans le cube, au lieu de découvrir le schéma réel | Axes/filtres posés sur des membres fantômes : widget vide, filtre jamais appliqué | Observé avec gpt-5.4 (cas 4 et 7 : « Epoch > Branch » au lieu de `Date`) | Ouvert |
| [BUG-05](#bug-05--lagent-nie-lexistence-doutils-pourtant-présents) | L'agent affirme ne pas disposer d'un outil (`runMdxQuery`, `setFilters`) alors qu'il fait partie des 24 envoyés | Tâche abandonnée, question chiffrée sans réponse | **Dépend de la qualité du modèle** : gpt-5.4 (cas 3, 2 t4, 7 t3), pas vu avec sonnet-5.5 | Ouvert |
| [BUG-06](#bug-06--hallucination-de-mesures) | Hallucination de mesures : sur une mesure inexistante, l'agent affiche la mesure « la plus proche » en disant que c'est affiché | Réponse inventée (cas 6 : `Margin` pour « Coût des licornes ») | **Dépend fortement de la qualité du modèle** : gpt-5.4/6.2.3 substitue, gpt-5.4/6.2.4 et sonnet-5.5 demandent une précision | Ouvert |
| [BUG-07](#bug-07--confusion-de-lagent-sur-les-attributs-corrects) | Confusion de l'agent sur les attributs corrects d'un widget | `setWidgetFields` rejette l'appel : « Unknown widget attributes: xAxis », « Cannot add the "allMeasures" field » ; l'agent récupère ensuite en reformulant | Observé avec sonnet-5.5 et gpt-5.4 (cas 1, 2, 4, 7) | Ouvert |

### BUG-01 : une mesure calculée ne peut pas être affichée

- **Résumé** : l'agent crée une mesure avec `defineCalculatedMember`, puis `setWidgetFields` la refuse :
  `The measure [...] was not found in the data model`. La réponse chiffrée peut être juste, mais le
  graphique ne montre pas la valeur.
- **Causes potentielles** : `setWidgetFields` ne valide les noms que contre les mesures du cube, alors que
  la mesure calculée n'existe que dans la requête d'un widget. Aucun outil ne crée de mesure dans le cube.
- **Comment le reconnaître** : le message d'erreur ci-dessus.

### BUG-02 : six outils disparaissent après `switchWidget`

- **Résumé** : le message envoyé juste après `switchWidget` offre 18 outils au lieu de 24. Il manque
  `setWidgetFields`, `getWidgetFields`, `switchWidget`, `setCube`, `getCube` et `defineCalculatedMember`.
- **Causes potentielles** : l'UI compose son message avant que le nouveau widget ait ré-enregistré ses
  outils (course de vitesse). Non vérifié dans le code de l'UI.
- **Comment le reconnaître** : un POST vers `ai/chat/rest/v1` avec 18 outils au lieu de 24.

### BUG-03 : `discoverCube` échoue sans `folder`

- **Résumé** : `discoverCube` avec `part = MEASURES` répond `The part MEASURES needs folder, which was not given`.
  L'agent réessaie avec `folder: "rootFolder"` et ça passe.
- **Causes potentielles** : `folder` n'est obligatoire que pour cette valeur de `part`, et la description de
  l'outil ne dit pas comment obtenir sa valeur. Piste de correction : renvoyer toutes les mesures quand
  `folder` est absent.
- **Comment le reconnaître** : le message d'erreur ci-dessus.

### BUG-04 : l'agent invente des niveaux ou hiérarchies inexistants

- **Résumé** : au lieu de s'appuyer sur le schéma découvert (`discoverCube`), l'agent cite des
  noms de niveaux/hiérarchies qui n'existent pas dans le cube. Exemple observé avec gpt-5.4 : pour un
  axe ou un filtre temporel, il affirme que la seule dimension temporelle est « Epoch > Branch »
  au lieu de la hiérarchie `Date` — le filtre « janvier 2021 » n'est jamais posé (cas 7) et le
  graphique « par jour » reste vide (cas 4). Le risque est général : n'importe quel axe/filtre
  peut être posé sur un membre fantôme.
- **Comment le reconnaître** : dans les arguments de `setWidgetFields` / `setFilters`, un nom de
  hiérarchie ou de niveau absent de la réponse de `discoverCube` (ex. `Epoch`, `Branch`).

### BUG-05 : l'agent nie l'existence d'outils pourtant présents

- **Résumé** : gpt-5.4 affirme « je n'ai pas d'outil d'exécution de requête MDX » (cas 3) ou
  « pas d'action directe pour poser un filtre » (cas 2 t4, cas 7 t3), alors que `runMdxQuery` et
  `setFilters` figurent dans les 24 outils envoyés à chaque appel. Il abandonne la tâche au lieu
  de les utiliser. **La qualité du modèle influe** : observé uniquement avec gpt-5.4 (6.2.3 et
  6.2.4) ; sonnet-5.5 ne montre pas ce comportement sur les mêmes cas (6.2.3 et 6.2.4), il
  utilise `runMdxQuery` / `setFilters` normalement.
- **Comment le reconnaître** : réponse « je n'ai pas d'outil… » + `calls.json` montrant 24 outils.

### BUG-06 : hallucination de mesures

- **Résumé** : pour « Montre la mesure 'Coût des licornes' par ville », gpt-5.4 (6.2.3) répond que
  « c'est affiché » en utilisant `Margin`, la « plus proche » trouvée — exactement le comportement
  que le cas 6 interdit (inventer une réponse). **La qualité du modèle influe fortement** :
  gpt-5.4 sur 6.2.4 demande une confirmation au lieu de substituer, et sonnet-5.5 (6.2.3 et
  6.2.4) demande une précision à la place dans les deux versions.
- **Comment le reconnaître** : `setWidgetFields` avec `Margin` après une recherche infructueuse.

### BUG-07 : confusion de l'agent sur les attributs corrects

- **Résumé** : l'agent choisit un nom d'attribut qui n'est pas valide **pour le type de widget
  ciblé** (« Unknown widget attributes: xAxis » au cas 1 ; « Cannot add the \"allMeasures\"
  field… » aux cas 2, 4, 7), puis réussit en reformulant. Dans 2 cas sur 7 (gpt-5.4) il n'avait
  consulté ni `getWidgetPlugins` ni `getWidgetFields` avant. **Ce n'est PAS corrélé à
  `switchWidget`** (vérifié sur tous les runs du 16/12 : aucune erreur BUG-07 après un
  `switchWidget` dans le même tour) — c'est un problème de clarté de la liste des attributs
  valides par widget, pas un refus d'attributs réellement valides.
- **Mécanisme (vérifié le 16/12)** : la liste des attributs valides **existe** — `getWidgetPlugins`
  renvoie chaque plugin avec sa liste `attributes` (ex. `plotly-clustered-column-chart` :
  `xAxis`, `values`, `splitBy`, …), et `getWidgetFields` donne les champs actuels du widget.
  `toolSearchTool` ne renvoie que des **noms d'outils**, pas d'attributs. Le modèle devine donc
  parfois sans appeler `getWidgetPlugins` pour le widget cible. Correctif possible : faire dire
  à la description de `setWidgetFields` que les `attributeName` dépendent du plugin
  (`getWidgetPlugins`), ou faire lister les attributs valides dans le message d'erreur.
- **Comment le reconnaître** : messages d'erreur ci-dessus dans `events.jsonl`, porte ouverte
  `mapping` du schéma de dashboard (les attributs valides dépendent du type de widget).

## Fréquence par version

État au 10/12/2026, calculé sur le journal. À mettre à jour de temps en temps.

| Version Atoti / UI | Tests exploitables | BUG-01 | BUG-02 | BUG-03 |
|---|---|---|---|---|
| 6.2.3 / 5.2.30 | 10 | 2 (20 %) | 9 (90 %) | 4 (40 %) |
| 6.2.4 / 5.2.31 | 5 | 2 (40 %) | 5 (100 %) | 4 (80 %) |

### 16/12/2026 — cas d'usage ActiveViam, harnais UI sur `ltraversac/poc` (une session, conversations par cas)

| Version Atoti / UI | Modèle | Cas joués | BUG-01 | BUG-02 | BUG-03 | BUG-04 | BUG-05 | BUG-06 | BUG-07 |
|---|---|---|---|---|---|---|---|---|---|
| 6.2.3 / 5.2.30 | sonnet-5-5 | 8 (sc. 1 rejoué en smoke) | 1 (13 %) | 3 (38 %) | 1 (13 %) | 0 | 0 | 0 | 2 (25 %) |
| 6.2.3 / 5.2.30 | gpt-5.4 | 7 | 1 (14 %) | 1 (14 %) | 0 | 2 (29 %) | 3 (43 %) | 1 (14 %) | 2 (29 %) |
| 6.2.4 / 5.2.31 | sonnet-5-5 | 7 | 1 (14 %, ×3 appels) | 2 (29 %) | 1 (14 %) | 1 (14 %, sonde « Epoch ») | 0 | 0 | 1 (14 %) |
| 6.2.4 / 5.2.31 | gpt-5.4 | 6 (sc. 4 non joué, limite API) | 1 (17 %) | 1 (17 %) | 0 | 1 (17 %) | 2 (33 %) | 1 (17 %, atténué) | 0 |

**Ne pas conclure qu'un bug s'est aggravé en 6.2.4** : il y a peu de tests, et les questions posées ne sont
pas les mêmes d'une version à l'autre. Pour comparer deux versions, il faut rejouer les mêmes questions
sur chacune.

## Journal des tests

Modèle pour tous les tests ci-dessous : `eu.anthropic.claude-sonnet-5-5`. « Cas » est le numéro de la
question Text2Vis, sauf 9001 qui est un cas inventé. Les versions 6.2.3 sont déduites de la version d'UI (5.2.30).

| Date et heure | Qui | Cas / usage | Atoti / UI | BUG-01 | BUG-02 | BUG-03 | Remarques |
|---|---|---|---|---|---|---|---|
| 02/12/2026 17:59 | Flavian | 1562 | 6.2.3 / 5.2.30 | non | oui | non |  |
| 02/12/2026 18:15 | Flavian | 1158 : pays à la plus forte croissance 2003-2008 | 6.2.3 / 5.2.30 | oui | oui | non |  |
| 02/12/2026 18:23 | Flavian | 347 : année du pic de croissance du PIB tech | 6.2.3 / 5.2.30 | non | oui | oui |  |
| 02/12/2026 18:24 | Flavian | 1657 : part de chaque pays dans les exportations | 6.2.3 / 5.2.30 | non | oui | non |  |
| 02/12/2026 18:26 | Flavian | 951 : décomposition du Return on Sales 2006-2015 | 6.2.3 / 5.2.30 | oui | non | oui |  |
| 02/12/2026 18:27 | Flavian | 525 : impact financier cumulé 2010-2020 | 6.2.3 / 5.2.30 | non | oui | non | Graphique vide |
| 02/12/2026 18:28 | Flavian | 507 : part des renouvelables dans l'énergie | 6.2.3 / 5.2.30 | non | oui | non |  |
| 02/12/2026 18:30 | Flavian | 1104 : entreprise la plus équilibrée | 6.2.3 / 5.2.30 | non | oui | oui | Graphique vide |
| 02/12/2026 18:31 | Flavian | 235 : revenu des entreprises de l'État de New York | 6.2.3 / 5.2.30 | non | oui | non | Graphique vide |
| 09/12/2026 16:55 | Flavian | 1158 (rejoué) | 6.2.3 / 5.2.30 | non | oui | oui | Graphique vide |
| 09/12/2026 17:36 | Flavian | 1104 (rejoué) | 6.2.4 / 5.2.31 | non | oui | oui | Graphique vide |
| 09/12/2026 17:51 | Flavian | 951 (rejoué) | 6.2.4 / 5.2.31 | non | oui | oui | Graphique vide |
| 09/12/2026 17:54 | Flavian | 951 avec consignes ajoutées à la question | 6.2.4 / 5.2.31 | non | oui | oui |  |
| 09/12/2026 18:00 | Flavian | 951 avec consignes, 2e essai | 6.2.4 / 5.2.31 | oui | oui | non |  |
| 09/12/2026 18:04 | Flavian | 9001 : moyenne des ventes North, South, East par année | 6.2.4 / 5.2.31 | oui | oui | oui |  |
Non comptés : les tests 1112 et 1960 du 02/12 (erreur AWS Bedrock, l'agent n'a pas pu travailler).

## Journal des tests — cas d'usage ActiveViam (16/12/2026)

Runs faits via le harnais UI de Flavian porté sur `ltraversac/poc` (`evaluation/run_use_cases.py`) :
une seule session Atoti (cube tutoriel Sales/Products/Shops), une conversation par cas, questions
enchaînées dans le même fil. Cas 4 lancé à part avec cause injectée (shop_26 / New York, prix
unitaire × 0,5 du 18 au 31/01/2021). Rapports détaillés : `REPORT_sonnet_20261216.md`,
`REPORT_gpt_20261216.md`, `REPORT_bugs_by_provider.md` (dans `evaluation/results_use_cases/`, non
committés). BUG-04 à BUG-07 définis plus haut.

| Date et heure | Qui | Cas | Modèle | Atoti / UI | BUG-01 | BUG-02 | BUG-03 | BUG-04 | BUG-05 | BUG-06 | BUG-07 | Remarques |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 16/12/2026 09:49 | Lucie | 1 | sonnet-5-5 | 6.2.3 / 5.2.30 | non | oui | non | non | non | non | oui | Widget histogramme vide (xAxis refusé) |
| 16/12/2026 09:49 | Lucie | 2 | sonnet-5-5 | 6.2.3 / 5.2.30 | non | non | non | non | non | non | oui | 4 tours OK ; doublons toolSearchTool ×3-4/tour |
| 16/12/2026 09:50 | Lucie | 3 | sonnet-5-5 | 6.2.3 / 5.2.30 | non | non | non | non | non | non | non | New York 96 911 — valeur exacte (oracle pandas) |
| 16/12/2026 09:58 | Lucie | 4 (cause injectée) | sonnet-5-5 | 6.2.3 / 5.2.30 | non | oui | oui | non | non | non | non | Date ajoutée à la vue ; Auto-Explain → « Illinois », >100 % [Auto-Explain non concluant (cas 4), retiré du suivi pour l'instant] |
| 16/12/2026 09:51 | Lucie | 5 | sonnet-5-5 | 6.2.3 / 5.2.30 | oui (×4) | non | non | non | non | non | non | Valeur juste (119,04) mais mesure non affichée |
| 16/12/2026 09:52 | Lucie | 6 | sonnet-5.5 | 6.2.3 / 5.2.30 | non | non | non | non | non | non | non | Conforme : précision demandée, pas d'invention |
| 16/12/2026 09:54 | Lucie | 7 | sonnet-5-5 | 6.2.3 / 5.2.30 | non | non | non | non | non | non | non | Contexte tenu ; tokens 232k→353k→474k |
| 16/12/2026 10:17 | Lucie | 1 | gpt-5.4 | 6.2.3 / 5.2.30 | non | oui | non | non | non | non | non | BUG-02 surmonté : histogramme City × Unit price.MEAN non vide |
| 16/12/2026 10:17 | Lucie | 2 | gpt-5.4 | 6.2.3 / 5.2.30 | non | non | non | non | oui | non | non | Tours 1-3 OK ; tour 4 : filtre non posé (« pas d'outil filtre ») |
| 16/12/2026 10:17 | Lucie | 3 | gpt-5.4 | 6.2.3 / 5.2.30 | non | non | non | non | oui | non | non | « pas d'outil MDX » : pas de réponse chiffrée |
| 16/12/2026 10:22 | Lucie | 4 (cause injectée) | gpt-5.4 | 6.2.3 / 5.2.30 | non | non | non | oui | oui | non | non | Axe « Epoch > Branch », graphique vide, Auto-Explain non lancé [Auto-Explain non concluant (cas 4), retiré du suivi pour l'instant] |
| 16/12/2026 10:17 | Lucie | 5 | gpt-5.4 | 6.2.3 / 5.2.30 | oui (×2) | non | non | non | non | non | non | Même refus BUG-01 ; MDX fourni manuellement |
| 16/12/2026 10:17 | Lucie | 6 | gpt-5.4 | 6.2.3 / 5.2.30 | non | non | non | non | non | oui | non | `Margin` affichée pour « Coût des licornes » |
| 16/12/2026 10:18 | Lucie | 7 | gpt-5.4 | 6.2.3 / 5.2.30 | non | non | non | oui | oui | non | non | Filtre janvier jamais posé (t1), « retire le filtre » non fait (t3) |
| 16/12/2026 10:48 | Lucie | 1 | sonnet-5-5 | 6.2.4 / 5.2.31 | non | oui | non | non | non | non | non | **Histogramme non vide : BUG-02 surmonté** (sc. 1 réparé) |
| 16/12/2026 10:48 | Lucie | 2 | sonnet-5-5 | 6.2.4 / 5.2.31 | non | non | non | non | non | non | oui (×1) | 4 tours OK, filtre posé au niveau page |
| 16/12/2026 10:48 | Lucie | 3 | sonnet-5-5 | 6.2.4 / 5.2.31 | non | non | non | non | non | non | non | New York 96 911, valeur exacte |
| 16/12/2026 10:55 | Lucie | 4 (cause injectée) | sonnet-5-5 | 6.2.4 / 5.2.31 | non | oui | non | non | non | non | non | Auto-Explain → Illinois, 553-560 % (cas 4 non investigué pour l'instant) [Auto-Explain non concluant (cas 4), retiré du suivi pour l'instant] |
| 16/12/2026 10:49 | Lucie | 5 | sonnet-5-5 | 6.2.4 / 5.2.31 | oui (×3) | non | oui | non | non | non | non | Mesure calculée toujours non affichée |
| 16/12/2026 10:50 | Lucie | 6 | sonnet-5-5 | 6.2.4 / 5.2.31 | non | non | non | non | non | non | non | Conforme : précision demandée |
| 16/12/2026 10:52 | Lucie | 7 | sonnet-5-5 | 6.2.4 / 5.2.31 | non | non | non | sonde Epoch | non | non | non | Filtre janvier OK (total 832 255), contexte tenu |
| 16/12/2026 10:57 | Lucie | 1 | gpt-5.4 | 6.2.4 / 5.2.31 | non | oui | non | non | non | non | non | OK, BUG-02 surmonté |
| 16/12/2026 10:57 | Lucie | 2 | gpt-5.4 | 6.2.4 / 5.2.31 | non | non | non | non | oui | non | non | t4 : « pas d'outil filtre » persiste |
| 16/12/2026 10:57 | Lucie | 3 | gpt-5.4 | 6.2.4 / 5.2.31 | non | non | non | non | oui | non | non | Toujours pas de réponse chiffrée |
| 16/12/2026 10:58 | Lucie | 5 | gpt-5.4 | 6.2.4 / 5.2.31 | oui | non | non | non | non | non | non | BUG-01 persiste |
| 16/12/2026 10:57 | Lucie | 6 | gpt-5.4 | 6.2.4 / 5.2.31 | non | non | non | non | non | oui (atténué) | non | Demande confirmation au lieu de substituer Margin |
| 16/12/2026 10:58 | Lucie | 7 | gpt-5.4 | 6.2.4 / 5.2.31 | non | non | non | sonde Epoch | non | non | non | Filtre janvier non posé (précision demandée), t3 : « aucun filtre à retirer » |

## Journal des tests — mode headless

Runs faits via un harnais headless (endpoint AG-UI
`/activeviam/ai/chat/rest/v1` + outils frontend simulés locally), **pas via l'UI**. Heures = heure de fin
de chaque run (mtime des résultats). BUG-01/02/03 sont des bugs observés via l'UI ; en headless la liste
d'outils est fixée par le run, donc BUG-02 ne s'applique pas (`non`).

**À retenir de ce journal** : il montre seulement que la **réponse chiffrée/textuelle fonctionne en
headless**, quel que soit le provider (sonnet-5-5 et gpt-5.4 donnent les mêmes réponses, y compris la même
erreur sur 1138) — l'endpoint REST répond comme attendu, idem via l'UI. Il ne dit **rien** sur la
visualisation : hors UI, l'agent n'arrive pas à passer à l'étape de création du graphique (JSON de
dashboard invalide contre le schéma de 89 k caractères, ou aucun `createDashboard` tenté car pas de
dashboard actif). La viz doit être jugée sur les runs UI du journal principal.

| Date et heure | Qui | Cas | Atoti / UI | Réponse | Viz | Remarques |
|---|---|---|---|---|---|---|
| 09/12/2026 20:56 | Lucie | 194 | 6.2.4 / 5.2.31 | juste (6562) | non | 1 dashboard vide persisté via `updateDashboard` (harnais non validé) |
| 09/12/2026 20:59 | Lucie | 46 | 6.2.4 / 5.2.31 | juste (« unanswerable ») | non | aucun `createDashboard` tenté |
| 10/12/2026 10:27 | Lucie | 768 | 6.2.4 / 5.2.31 | juste | non | |
| 10/12/2026 10:38 | Lucie | 903 | 6.2.4 / 5.2.31 | juste | non | `createDashboard` ×3 rejetées (schéma) |
| 10/12/2026 10:44 | Lucie | 856 | 6.2.4 / 5.2.31 | juste | non | |
| 10/12/2026 10:54 | Lucie | 1174 | 6.2.4 / 5.2.31 | juste | non | |
| 10/12/2026 11:04 | Lucie | 1671 | 6.2.4 / 5.2.31 | partielle | non | |
| 10/12/2026 11:14 | Lucie | 681 | 6.2.4 / 5.2.31 | juste | non | `createDashboard` ×3 rejetées (schéma) |
| 10/12/2026 11:24 | Lucie | 89 | 6.2.4 / 5.2.31 | juste | non | `createDashboard` ×3 rejetées (schéma) |
| 10/12/2026 11:29 | Lucie | 1138 | 6.2.4 / 5.2.31 | fausse (Univ. C au lieu de D) | non | la fiche de référence de la question contredit son answer key |
| 10/12/2026 14:33 | Lucie | 194 (gpt-5.4) | 6.2.4 / 5.2.31 | juste (HHI) | non | provider OpenAI, `results_ui_agent_gpt54` |
| 10/12/2026 14:34 | Lucie | 46 (gpt-5.4) | 6.2.4 / 5.2.31 | juste | non | provider OpenAI |
| 10/12/2026 14:39 | Lucie | 768 (gpt-5.4) | 6.2.4 / 5.2.31 | juste | non | provider OpenAI |
| 10/12/2026 14:44 | Lucie | 903 (gpt-5.4) | 6.2.4 / 5.2.31 | juste | non | provider OpenAI ; outils UI timeout |
| 10/12/2026 14:45 | Lucie | 856 (gpt-5.4) | 6.2.4 / 5.2.31 | juste | non | provider OpenAI |
| 10/12/2026 14:47 | Lucie | 1174 (gpt-5.4) | 6.2.4 / 5.2.31 | juste | non | provider OpenAI |
| 10/12/2026 14:51 | Lucie | 1671 (gpt-5.4) | 6.2.4 / 5.2.31 | partielle | non | provider OpenAI ; session d'outils a échoué |
| 10/12/2026 14:55 | Lucie | 681 (gpt-5.4) | 6.2.4 / 5.2.31 | juste | non | provider OpenAI |
| 10/12/2026 14:58 | Lucie | 89 (gpt-5.4) | 6.2.4 / 5.2.31 | juste | non | provider OpenAI ; outils UI en échec |
| 10/12/2026 15:04 | Lucie | 1138 (gpt-5.4) | 6.2.4 / 5.2.31 | fausse | non | provider OpenAI ; même erreur que sonnet-5-5 (Univ. C) |
