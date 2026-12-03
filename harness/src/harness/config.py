"""Réglages du harnais.

Tout ce qui dépend de l'interface d'Atoti UI (les sélecteurs CSS) est regroupé ici :
si une version d'Atoti change sa page, c'est le seul fichier à modifier.
"""

import os
from pathlib import Path

# --- Où trouver l'application et où écrire les résultats -----------------------------------

ATOTI_URL = os.environ.get("HARNESS_ATOTI_URL", "http://localhost:9090/#/dashboard/unsaved")

HARNESS_DIR = Path(__file__).resolve().parents[2]  # le dossier harness/
SCENARIOS_DIR = HARNESS_DIR / "scenarios"
RUNS_DIR = HARNESS_DIR / "runs"

# Fausse page Atoti UI (option --fake) : pour tester le harnais sans serveur ni LLM.
FAKE_APP_PATH = HARNESS_DIR / "tests" / "fixtures" / "fake_atoti.html"

# --- Navigateur ----------------------------------------------------------------------------

# Laisser vide pour le Chromium téléchargé par `playwright install chromium`.
# Mettre "chrome" (ou "msedge") pour utiliser le navigateur déjà installé sur la machine.
BROWSER_CHANNEL = os.environ.get("HARNESS_BROWSER_CHANNEL") or None

VIEWPORT = {"width": 1600, "height": 1000}

# --- Délais --------------------------------------------------------------------------------

PAGE_LOAD_TIMEOUT_S = 60        # chargement d'Atoti UI
DEFAULT_ANSWER_TIMEOUT_S = 120  # réponse de l'agent (modifiable par scénario)
SETTLE_DELAY_S = 1.5            # pause après la réponse, le temps que le widget se redessine

# --- Sélecteurs de l'interface (relevés sur Atoti UI fourni avec atoti 6.2.3) -------------------
# On évite les classes "css-xxxx" : elles sont générées et changent à chaque version.

# Onglets du panneau de droite (ils n'ont pas de texte, seulement une icône, d'où l'id).
AI_TAB = '[role="tab"][id$="-tab-aiAssistant"]'
FIELDS_TAB = '[role="tab"][id$="-tab-contentEditor"]'
FIELDS_PANEL = '[id$="-panel-contentEditor"]'

# Chat de l'assistant.
CHAT_PLACEHOLDER = "Ask me about your data"   # début du texte d'aide de la zone de saisie
AI_BUBBLE = '.ant-bubble[role="ai"]'          # une bulle de réponse de l'agent
FINAL_STEP = "li.ant-timeline-item-last"       # dernière étape d'une réponse = le texte final
ANSWERED_TEXT = "Answered in"                  # pied de réponse : "Answered in 22.5s · 358ms in tools"
ERROR_TEXT = "An error occurred"

# Liste des types de widgets : la ligne sélectionnée porte la clé du widget courant.
SELECTED_WIDGET_TYPE = '[role="row"][aria-selected="true"][data-key]'

# Graphiques Plotly (classe posée par Plotly lui-même, stable).
PLOTLY_CHART = ".js-plotly-plot"

# Sections du panneau Fields qui contiennent des mesures ; les autres contiennent des niveaux.
MEASURE_SECTIONS = ("Values",)
# Tuiles qui ne sont ni une mesure ni un niveau (ex. "Measures" dans "Split by").
IGNORED_TILES = ("Measures",)

# Si la page d'accueil n'est pas directement un dashboard, texte du bouton à cliquer.
NEW_DASHBOARD_TEXT = "New dashboard"
