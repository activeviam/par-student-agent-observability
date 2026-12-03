"""L'agent a-t-il eu le bon comportement : produire un graphique, ou refuser ?"""

from ..observation import Observation
from ..scenario import Scenario
from .base import Check, check

# Ce qu'on attend d'observer pour chaque comportement demandé dans le scénario.
EXPECTED_OBSERVATION = {"chart": "chart", "refusal": "unchanged"}


def observed_behaviour(obs: Observation) -> str:
    """Classe le run en "error", "chart" ou "unchanged".

    - error     : l'interface a affiché une erreur, ou la réponse n'est jamais arrivée ;
    - chart     : le widget a changé et affiche au moins une mesure ;
    - unchanged : le widget n'a pas changé (c'est ce qu'on attend d'un refus).
    """
    if obs.app_error or obs.timed_out:
        return "error"
    after = obs.widget_after
    if after is not None and after.measures and after != obs.widget_before:
        return "chart"
    return "unchanged"


def evaluate(scenario: Scenario, obs: Observation) -> list[Check]:
    expected = EXPECTED_OBSERVATION[scenario.expected.behaviour]
    observed = observed_behaviour(obs)
    checks = [check("behaviour", observed == expected, f"attendu {expected}, observé {observed}")]

    # Un refus doit être expliqué : on exige une réponse textuelle.
    if scenario.expected.behaviour == "refusal" and observed == "unchanged":
        checks.append(check("refusal_text", bool(obs.answer_text.strip()), "réponse textuelle présente"))
    return checks
