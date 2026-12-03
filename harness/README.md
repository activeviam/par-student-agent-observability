# harness : banc d'essai de l'assistant IA d'Atoti UI

Phase 1 (approche déterministe qui analyse le graphique) : on pose une question fixe à l'assistant, puis on vérifie de façon **déterministe** ce qui s'affiche : le bon comportement (graphique ou refus), le bon type de widget,
les bonnes mesures et les bons niveaux, et un graphique non vide.

Le harnais traite Atoti UI en boîte noire : il pilote le navigateur avec Playwright et lit la page.

## Organisation

```
harness/
├── scenarios/            un fichier YAML par scénario (viz/, refusal/)
├── src/harness/
│   ├── config.py         URL, délais, et tous les sélecteurs de la page Atoti UI
│   ├── scenario.py       chargement des YAML
│   ├── observation.py    ce qu'on a vu pendant un run (enregistré en JSON)
│   ├── runner/           1. exécuter : ouvrir le navigateur, envoyer le prompt, attendre
│   ├── capture/          2. capturer : lire le widget (type, Fields) et le graphique Plotly
│   ├── evaluators/       3. évaluer : comparer l'observation au scénario (pass / fail / skip)
│   ├── report.py         results.json + report.md
│   └── cli.py            commandes list / run / evaluate / inspect
├── tests/                tests du harnais (dont une fausse page Atoti UI)
└── runs/                 résultats (hors Git)
```

Les évaluateurs ne touchent jamais au navigateur : on peut réévaluer un run enregistré
autant de fois qu'on veut, sans rappeler l'agent (donc gratuitement).

## Installation (une seule fois)

Prérequis : [uv](https://docs.astral.sh/uv/) (déjà utilisé par `atoti-sample`).

```bash
cd harness
uv sync                                  # crée .venv et installe playwright, pyyaml, pytest
uv run playwright install chromium       # télécharge le navigateur de Playwright
```

Sous Linux, s'il manque des bibliothèques système : `uv run playwright install --with-deps chromium`.
Si le téléchargement est bloqué (proxy d'entreprise), utiliser le Chrome déjà installé :
définir la variable d'environnement `HARNESS_BROWSER_CHANNEL=chrome`.

Vérifier que tout marche (aucun serveur nécessaire) :

```bash
uv run pytest
```

## Lancer

### 1. Répétition générale sur la fausse page (ni Atoti, ni LLM)

```bash
uv run harness run --fake --only viz-001,viz-002,refusal-001 --reps 1 --headed
```

Résultat attendu : `viz-001 pass`, `viz-002 fail` (la fausse IA fait toujours le même graphique),
`refusal-001 pass`. Ça prouve que le navigateur, la capture et le rapport fonctionnent.

### 2. Contre le vrai Atoti

Dans un premier terminal, lancer l'application (voir le README racine) :

```bash
cd atoti-sample
uv run --env-file .env atoti-sample      # attendre "Session ready at http://localhost:9090"
```

Dans un second terminal :

```bash
cd harness
uv run harness list                                   # voir les scénarios
uv run harness inspect                                # étape de contrôle, voir ci-dessous
uv run harness run --only viz-001 --reps 1 --headed   # un seul essai, navigateur visible
uv run harness run --reps 1                           # toute la suite, un essai chacun
uv run harness run                                    # toute la suite, avec les répétitions des YAML
```

`harness inspect` ouvre Atoti UI dans une fenêtre. Tu utilises l'assistant à la main, et à chaque
appui sur Entrée dans le terminal, le harnais affiche ce qu'il lit (type de widget, tuiles Fields,
mesures, niveaux, graphiques). C'est le moyen le plus rapide de vérifier que les sélecteurs marchent
et de connaître le nom exact des niveaux à mettre dans les scénarios.

### 3. Lire les résultats

Chaque `run` crée un dossier `runs/<date>_<heure>/` :

- `report.md` : le rapport lisible (taux de réussite, intervalle de confiance, détail des échecs) ;
- `results.json` : les mêmes résultats pour une machine ;
- `<scénario>/rep-<n>/observation.json` et `screenshot.png` : ce que le harnais a vu, et une capture d'écran.

Après avoir corrigé un scénario ou un évaluateur, réévaluer le dernier run sans rappeler l'agent :

```bash
uv run harness evaluate                  # ou : uv run harness evaluate runs/<dossier>
```

## Écrire un scénario

```yaml
id: viz-001
prompt: "Fais un graphique en barres horizontales du montant moyen (Amount.MEAN) par produit."
tags: {category: viz, difficulty: 1, answerable: true}   # pour découper le rapport seulement
expected:
  behaviour: chart                       # chart | refusal
  widget_types: [plotly-clustered-bar-chart, plotly-stacked-bar-chart]   # optionnel
  measures: {exact: [Amount.MEAN]}       # optionnel ; exact | includes | any_of
  levels: {any_of: [Product]}            # optionnel ; mêmes modes
repetitions: 3
timeout_s: 120                           # optionnel
```

- `exact` : exactement ces valeurs ; `includes` : au moins celles-ci ; `any_of` : au moins une.
- Les clés de widget sont celles d'Atoti UI : `plotly-clustered-bar-chart`, `plotly-clustered-column-chart`,
  `plotly-stacked-bar-chart`, `plotly-line-chart`, `plotly-area-chart`, `plotly-pie-chart`,
  `plotly-donut-chart`, `plotly-scatter-plot`, `pivot-table`, `table`, `kpi`...
- Les noms de mesures et de niveaux sont ceux affichés dans le panneau Fields (vérifier avec `harness inspect`).

## Comment le harnais juge

| Vérification | Réussie si |
| --- | --- |
| `behaviour` | graphique attendu : le widget a changé et affiche au moins une mesure ; refus attendu : le widget n'a pas changé |
| `refusal_text` | refus : l'agent a écrit une explication |
| `widget_type` | le type du widget sélectionné est dans `widget_types` |
| `measures`, `levels` | les tuiles du panneau Fields correspondent aux attentes |
| `chart_rendered` | le graphique Plotly a au moins un point |

Issue d'un run : `pass`, `fail` (faute de l'agent), `app_error` (« An error occurred » ou délai dépassé),
`harness_error` (bug du harnais). Les deux dernières sont comptées à part dans le rapport.

## Si ça coince

- **Le harnais ne trouve pas un élément** (`harness_error` avec `TimeoutError`) : la page a peut-être
  changé. Tous les sélecteurs sont dans `src/harness/config.py`. Ouvrir la page dans Chrome, clic droit ›
  Inspecter, et comparer.
- **La page d'accueil n'est pas un dashboard** : le harnais clique sur « New dashboard » (texte réglable
  dans `config.py`). Si ce n'est pas le bon bouton, le changer, ou passer directement l'URL d'un dashboard
  avec `--url`.
- **Un niveau n'est jamais reconnu** : regarder dans `observation.json` le contenu de `widget_after.fields`
  et utiliser exactement ce nom dans le scénario.

## Limites connues (phase 1)

- Un seul message par scénario (pas encore de conversation à plusieurs tours).
- On lit le widget **sélectionné**. Si l'agent crée un nouveau widget au lieu de modifier celui qui est
  sélectionné, le run sera classé « unchanged ». À vérifier sur les captures d'écran.
- `chart_rendered` ne vérifie que les graphiques Plotly (pas les tableaux).
- Pas encore de tokens, de LLM juge (phase 2) ni d'analyse des appels d'outils (phase 3).
