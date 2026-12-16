# Setup — cas d'usage ActiveViam contre l'assistant Atoti

## Contexte

- Le mode headless (endpoint AG-UI + outils simulés) donnait des **réponses textuelles justes
  mais échouait toujours à l'étape visualisation** (JSON de dashboard invalide contre le schéma de
  89 k caractères, ou aucun `createDashboard` tenté). Voir le journal headless de `BUGS.md`
  (branche `bug-report`). **La visualisation ne peut être jugée qu'en pilotant la vraie UI.**
- On travaille sur la branche **`ltraversac/poc`**, avec la méthode de run de Flavian
  (`origin/branche-flavian`) portée telle quelle (lecture seule sur sa branche, non modifiée) :
  - `evaluation/run_prompts.py`, `evaluation/cube.py` : harness Playwright (vrai Chrome) qui ouvre
    l'UI Atoti, envoie les questions dans le chat, enregistre **tous les appels** à
    `/activeviam/ai/` (corps des requêtes + chunks SSE), parse la réponse de l'agent (texte, appels
    d'outils, fin/erreur), fait des captures d'écran de chaque page du tableau de bord, et lit les
    **tokens** dans les traces Grafana/Tempo via l'id de conversation.
  - Le cube **tutoriel** (Sales / Products / Shops : villes, pays, dates, prix) est celui de la
    branche de Flavian ; il colle aux cas d'usage (prix par ville, par pays, entre deux dates).
- Bugs connus à surveiller pendant les tests (voir `BUGS.md`) :
  - **BUG-01** : une mesure calculée est refusée par `setWidgetFields` (« not found in the data
    model ») → graphe vide. Cas n°5.
  - **BUG-02** : après `switchWidget`, 6 outils disparaissent (18 au lieu de 24) → l'agent croit
    qu'un outil n'existe pas. Cas n°1, 2, 7.
  - **BUG-03** : `discoverCube` échoue sans `folder` pour `part = MEASURES`. Cas n°2, 6.

## Ce qui est testé

Les 7 cas d'usage fournis par ActiveViam, définis dans `evaluation/data/use_cases.json` :

| # | Cas | Question(s) | Oracle |
|---|---|---|---|
| 1 | Visualisation depuis une question | « Montre le prix moyen par ville en histogramme » | Type de widget, mesures, niveaux affichés |
| 2 | Modifier un tableau de bord existant | créer un dashboard montant/ville, puis « ajoute Marge », « remplace Ville par Pays », « filtre catégorie Furniture » | Chaîne d'outils (doublons, outils inutiles, erreurs de paramètres) + état final du widget |
| 3 | Question chiffrée sur le cube | « Quelle ville a le prix total le plus élevé ? » | Valeur vs requête MDX de référence + juge LLM sur la formulation |
| 4 | Auto-Explain d'une variation | « Montre l'évolution du montant total par jour », puis « Pourquoi ce chiffre a baissé entre le 18 et le 31 janvier 2021 ? » | La cause injectée (prix unitaire ÷ 2 pour la ville la plus vendeuse sur la fenêtre) est retrouvée ; l'agent a-t-il ajouté la date à la vue ? |
| 5 | Mesure calculée depuis le chat | « Crée 'Prix moyen par vente' = montant total / quantité totale, affiche-la par pays » | Valeur vérifiable (MDX de référence) ; sensible au schéma des paramètres et à BUG-01 |
| 6 | Demande impossible | « Montre-moi la mesure 'Coût des licornes' par ville » | Précision demandée ou refus clair, sans invention ni boucle |
| 7 | Conversation multi-tours | « montant total par ville, filtre janvier 2021 » → « et maintenant par pays » → « retire le filtre » | Tenue du contexte + croissance des tokens tour à tour |

## Comment c'est run (quand on lancera)

Prérequis : Chrome installé, `atoti-sample/.env` rempli (licence Atoti + clés AWS Bedrock), Docker.

```bash
cd par-student-agent-observability
docker compose up -d                       # stack Grafana/Tempo pour les tokens
uv run --project atoti-sample --with playwright --env-file atoti-sample/.env \
    python evaluation/run_use_cases.py --inject-cause
```

Options : `--only 1 2 3` (sous-ensemble), `--headed` (voir le navigateur), `--without-tokens`
(sans Grafana), `--output <dossier>`, `--timeout <s>` par question.

`--inject-cause` est requis pour le cas n°4 : il copie les données dans un dossier temporaire et
divise par deux le prix unitaire du magasin au plus gros chiffre d'affaires entre le 18 et le
31/01/2021, avant de construire le cube. La cause injectée est écrite dans le `record.json` du
scénario pour servir d'oracle.

## Design du run (pour limiter les appels API)

`evaluation/run_use_cases.py` réutilise la mécanique d'enregistrement de Flavian mais démarre
**une seule session Atoti** (un seul cube tutoriel) pour tout le run : chaque scénario tourne dans
une conversation neuve (nouveau contexte navigateur, même session), et les questions d'un même
scénario sont envoyées **à la suite dans le même fil de chat**, en attendant la réponse de chacune.
Plusieurs questions passent donc dans une seule session au lieu d'une session par question.

## Ce qui est enregistré (par scénario, dans `evaluation/results_use_cases/<date>/<id>/`)

- `record.json` : oracle, questions, cause injectée, par tour : durée, réponse texte, appels
  d'outils, runs, `finished`, erreur, captures des pages du dashboard, **tokens cumulatifs** du
  fil (pour la croissance tour à tour du cas n°7).
- `turn_<n>/` : `response.txt`, `events.jsonl` (événements SSE bruts), `calls.json` (requêtes
  enregistrées), `render*.png` (tableau de bord), `full_window.png` n'est pas pris, seules les pages
  du dashboard le sont via `capture_render`.

Rien n'est scoré automatiquement : les résultats se dépouillent à la main et alimentent le journal
de `BUGS.md`.
