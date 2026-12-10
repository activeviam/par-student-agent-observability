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
