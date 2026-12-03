"""Point d'entrée des évaluateurs.

Pour ajouter une famille de vérifications (phase 2 : LLM juge, phase 3 : tool calls),
il suffit d'écrire un module avec une fonction `evaluate(scenario, obs) -> list[Check]`
et de l'ajouter à la liste EVALUATORS.
"""

from ..observation import Observation
from ..scenario import Scenario
from . import behaviour, widget
from .base import FAIL, Check

EVALUATORS = [behaviour.evaluate, widget.evaluate]


def evaluate(scenario: Scenario, obs: Observation) -> list[Check]:
    if obs.harness_error:
        return []
    return [c for evaluator in EVALUATORS for c in evaluator(scenario, obs)]


def outcome(obs: Observation, checks: list[Check]) -> str:
    """Issue d'un run : pass, fail (faute de l'agent), app_error ou harness_error."""
    if obs.harness_error:
        return "harness_error"
    if obs.app_error or obs.timed_out:
        return "app_error"
    if any(c.status == FAIL for c in checks):
        return "fail"
    return "pass"
