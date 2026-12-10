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

### BUG-01 : une mesure calculée ne peut pas être affichée

- **Résumé** : l'agent crée une mesure avec `defineCalculatedMember`, puis `setWidgetFields` la refuse :
  `The measure [...] was not found in the data model`. La réponse chiffrée peut être juste, mais le
  graphique ne montre pas la valeur.
- **Causes potentielles** : `setWidgetFields` ne valide les noms que contre les mesures du cube, alors que
  la mesure calculée n'existe que dans la requête d'un widget. Aucun outil ne crée de mesure dans le cube.
- **Comment le reconnaître** : le message d'erreur ci-dessus.
- **Détail** : rapport 01 de Flavian (pas encore partagé sur GitHub).

### BUG-02 : six outils disparaissent après `switchWidget`

- **Résumé** : le message envoyé juste après `switchWidget` offre 18 outils au lieu de 24. Il manque
  `setWidgetFields`, `getWidgetFields`, `switchWidget`, `setCube`, `getCube` et `defineCalculatedMember`.
- **Causes potentielles** : l'UI compose son message avant que le nouveau widget ait ré-enregistré ses
  outils (course de vitesse). Non vérifié dans le code de l'UI.
- **Comment le reconnaître** : dans `calls.json`, un POST vers `ai/chat/rest/v1` avec 18 outils.
  Reproduit sans LLM avec un script de Flavian, `probe_tool_gap.py` (pas encore partagé).
- **Détail** : rapport 02 de Flavian (pas encore partagé sur GitHub).

### BUG-03 : `discoverCube` échoue sans `folder`

- **Résumé** : `discoverCube` avec `part = MEASURES` répond `The part MEASURES needs folder, which was not given`.
  L'agent réessaie avec `folder: "rootFolder"` et ça passe.
- **Causes potentielles** : `folder` n'est obligatoire que pour cette valeur de `part`, et la description de
  l'outil ne dit pas comment obtenir sa valeur. Piste de correction : renvoyer toutes les mesures quand
  `folder` est absent.
- **Comment le reconnaître** : le message d'erreur ci-dessus.
- **Détail** : pas encore de rapport.

## Fréquence par version

État au 10/12/2026, calculé sur le journal. À mettre à jour de temps en temps.

| Version Atoti / UI | Tests exploitables | BUG-01 | BUG-02 | BUG-03 |
|---|---|---|---|---|
| 6.2.3 / 5.2.30 | 10 | 2 (20 %) | 9 (90 %) | 4 (40 %) |
| 6.2.4 / 5.2.31 | 5 | 2 (40 %) | 5 (100 %) | 4 (80 %) |

**Ne pas conclure qu'un bug s'est aggravé en 6.2.4** : il y a peu de tests, et les questions posées ne sont
pas les mêmes d'une version à l'autre. Pour comparer deux versions, il faut rejouer les mêmes questions
sur chacune.

## Journal des tests

Modèle pour tous les tests ci-dessous : `eu.anthropic.claude-sonnet-5-5`. « Cas » est le numéro de la
question Text2Vis (`evaluation/data/text2vis_selection.json` sur `branche-flavian`), sauf 9001 qui est un
cas inventé. Les chemins `results_true/` sont dans le dossier `evaluation/` de cette même branche.
Les versions 6.2.3 sont déduites de la version d'UI (5.2.30) relevée dans les traces.

| Date et heure | Qui | Cas / usage | Atoti / UI | BUG-01 | BUG-02 | BUG-03 | Traces et remarques |
|---|---|---|---|---|---|---|---|
| 02/12/2026 17:59 | Flavian | 1562 | 6.2.3 / 5.2.30 | non | oui | non | `results/20261202-175908/1562` |
| 02/12/2026 18:15 | Flavian | 1158 : pays à la plus forte croissance 2003-2008 | 6.2.3 / 5.2.30 | oui | oui | non | `results_true/1158` |
| 02/12/2026 18:23 | Flavian | 347 : année du pic de croissance du PIB tech | 6.2.3 / 5.2.30 | non | oui | oui | `results_true/347` |
| 02/12/2026 18:24 | Flavian | 1657 : part de chaque pays dans les exportations | 6.2.3 / 5.2.30 | non | oui | non | `results_true/1657` |
| 02/12/2026 18:26 | Flavian | 951 : décomposition du Return on Sales 2006-2015 | 6.2.3 / 5.2.30 | oui | non | oui | `results_true/951` |
| 02/12/2026 18:27 | Flavian | 525 : impact financier cumulé 2010-2020 | 6.2.3 / 5.2.30 | non | oui | non | `results_true/525`, graphique vide |
| 02/12/2026 18:28 | Flavian | 507 : part des renouvelables dans l'énergie | 6.2.3 / 5.2.30 | non | oui | non | `results_true/507` |
| 02/12/2026 18:30 | Flavian | 1104 : entreprise la plus équilibrée | 6.2.3 / 5.2.30 | non | oui | oui | `results_true/1104`, graphique vide |
| 02/12/2026 18:31 | Flavian | 235 : revenu des entreprises de l'État de New York | 6.2.3 / 5.2.30 | non | oui | non | `results_true/235`, graphique vide |
| 09/12/2026 16:55 | Flavian | 1158 (rejoué) | 6.2.3 / 5.2.30 | non | oui | oui | `results/20261209-165512/1158`, graphique vide |
| 09/12/2026 17:36 | Flavian | 1104 (rejoué) | 6.2.4 / 5.2.31 | non | oui | oui | `results/20261209-173623/1104`, graphique vide |
| 09/12/2026 17:51 | Flavian | 951 (rejoué) | 6.2.4 / 5.2.31 | non | oui | oui | `results/20261209-175100/951`, graphique vide |
| 09/12/2026 17:54 | Flavian | 951 avec consignes ajoutées à la question | 6.2.4 / 5.2.31 | non | oui | oui | `results/20261209-175437-guided/951` |
| 09/12/2026 18:00 | Flavian | 951 avec consignes, 2e essai | 6.2.4 / 5.2.31 | oui | oui | non | `results/20261209-180001-guided/951` |
| 09/12/2026 18:04 | Flavian | 9001 : moyenne des ventes North, South, East par année | 6.2.4 / 5.2.31 | oui | oui | oui | `results/20261209-180446-guided/9001` |

Non comptés : les tests 1112 et 1960 du 02/12 (erreur AWS Bedrock, l'agent n'a pas pu travailler), les
essais de `probe_tool_gap.py` (sans LLM) et la conversation manuelle du 09/12 citée dans le rapport 01.

Les traces sous `results/` sont pour la plupart ignorées par git : elles n'existent que sur la machine de la
personne qui a lancé le test.
