"""Scénarios de test : un fichier YAML par scénario, chargé dans des dataclasses.

Exemple de fichier :

    id: viz-001
    prompt: "Fais un graphique en barres horizontales du montant moyen par produit"
    tags: {category: viz, difficulty: 1, answerable: true}
    expected:
      behaviour: chart                     # chart | refusal
      widget_types: [plotly-clustered-bar-chart]
      measures: {exact: [Amount.MEAN]}     # exact | includes | any_of
      levels: {any_of: [Product]}
    repetitions: 3
    timeout_s: 120
"""

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from . import config

BEHAVIOURS = ("chart", "refusal")
MATCH_MODES = ("exact", "includes", "any_of")


@dataclass
class FieldExpectation:
    """Ce qu'on attend d'une liste de champs (mesures ou niveaux).

    - exact    : exactement ces valeurs, ni plus ni moins (l'ordre ne compte pas) ;
    - includes : au moins toutes ces valeurs (d'autres sont tolérées) ;
    - any_of   : au moins une de ces valeurs.
    """

    mode: str
    values: list[str]

    def matches(self, actual: list[str]) -> bool:
        expected, got = set(self.values), set(actual)
        if self.mode == "exact":
            return got == expected
        if self.mode == "includes":
            return expected <= got
        return bool(expected & got)  # any_of

    def describe(self) -> str:
        return f"{self.mode} {sorted(self.values)}"


@dataclass
class Expected:
    behaviour: str
    widget_types: list[str] | None = None
    measures: FieldExpectation | None = None
    levels: FieldExpectation | None = None


@dataclass
class Scenario:
    id: str
    prompt: str
    expected: Expected
    tags: dict = field(default_factory=dict)
    repetitions: int = 1
    timeout_s: int = config.DEFAULT_ANSWER_TIMEOUT_S


def _parse_field_expectation(raw, where: str) -> FieldExpectation | None:
    if raw is None:
        return None
    if not isinstance(raw, dict) or len(raw) != 1:
        raise ValueError(f"{where} : écrire par exemple {{exact: [Amount.SUM]}}")
    mode, values = next(iter(raw.items()))
    if mode not in MATCH_MODES:
        raise ValueError(f"{where} : mode {mode!r} inconnu, choisir parmi {MATCH_MODES}")
    return FieldExpectation(mode=mode, values=[str(v) for v in values])


def load_scenario(path: Path) -> Scenario:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    for key in ("id", "prompt", "expected"):
        if key not in raw:
            raise ValueError(f"{path} : champ obligatoire manquant : {key}")

    exp = raw["expected"]
    if exp.get("behaviour") not in BEHAVIOURS:
        raise ValueError(f"{path} : expected.behaviour doit valoir {BEHAVIOURS}")

    return Scenario(
        id=str(raw["id"]),
        prompt=str(raw["prompt"]),
        tags=raw.get("tags") or {},
        repetitions=int(raw.get("repetitions", 1)),
        timeout_s=int(raw.get("timeout_s", config.DEFAULT_ANSWER_TIMEOUT_S)),
        expected=Expected(
            behaviour=exp["behaviour"],
            widget_types=exp.get("widget_types"),
            measures=_parse_field_expectation(exp.get("measures"), f"{path} : expected.measures"),
            levels=_parse_field_expectation(exp.get("levels"), f"{path} : expected.levels"),
        ),
    )


def load_scenarios(directory: Path = config.SCENARIOS_DIR, only: list[str] | None = None) -> list[Scenario]:
    """Charge tous les *.yaml du dossier (sous-dossiers compris), triés par id."""
    scenarios = [load_scenario(p) for p in sorted(Path(directory).rglob("*.yaml"))]

    ids = [s.id for s in scenarios]
    duplicates = {i for i in ids if ids.count(i) > 1}
    if duplicates:
        raise ValueError(f"ids de scénario en double : {sorted(duplicates)}")

    if only:
        unknown = set(only) - set(ids)
        if unknown:
            raise ValueError(f"scénarios introuvables : {sorted(unknown)}")
        scenarios = [s for s in scenarios if s.id in only]
    return sorted(scenarios, key=lambda s: s.id)
