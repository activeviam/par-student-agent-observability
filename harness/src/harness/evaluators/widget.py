"""Le graphique produit est-il le bon : type de widget, mesures, niveaux, données tracées ?"""

from ..observation import Observation
from ..scenario import Scenario
from .base import Check, check, skip
from .behaviour import observed_behaviour


def evaluate(scenario: Scenario, obs: Observation) -> list[Check]:
    exp = scenario.expected
    if exp.behaviour != "chart":
        return []  # rien à vérifier sur le widget pour un refus

    names = ["widget_type", "measures", "levels", "chart_rendered"]
    if observed_behaviour(obs) != "chart":
        # Déjà compté comme échec par la vérification "behaviour" : on ne le compte pas deux fois.
        return [skip(name, "pas de graphique produit") for name in names]

    after = obs.widget_after
    checks: list[Check] = []

    if exp.widget_types:
        checks.append(check(
            "widget_type",
            after.widget_type in exp.widget_types,
            f"attendu un de {exp.widget_types}, obtenu {after.widget_type}",
        ))

    if exp.measures:
        checks.append(check(
            "measures",
            exp.measures.matches(after.measures),
            f"attendu {exp.measures.describe()}, obtenu {sorted(after.measures)}",
        ))

    if exp.levels:
        checks.append(check(
            "levels",
            exp.levels.matches(after.levels),
            f"attendu {exp.levels.describe()}, obtenu {sorted(after.levels)}",
        ))

    # Un graphique Plotly doit avoir au moins un point tracé (sinon il est vide à l'écran).
    if after.widget_type and after.widget_type.startswith("plotly-"):
        n_points = sum(t.n_points for c in obs.charts for t in c.traces)
        checks.append(check("chart_rendered", n_points > 0, f"{n_points} points tracés"))

    return checks
