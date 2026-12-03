"""L'observation : tout ce qu'on a vu pendant un run, enregistré en JSON.

C'est le contrat entre la capture (qui la remplit) et les évaluateurs (qui la lisent).
Les évaluateurs ne touchent jamais au navigateur : on peut donc les relancer sur des runs
enregistrés, sans rappeler l'agent.
"""

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import config


@dataclass
class WidgetState:
    """Le widget sélectionné : son type et le contenu de son panneau Fields."""

    widget_type: str | None                                   # ex. "plotly-clustered-bar-chart"
    fields: dict[str, list[str]] = field(default_factory=dict)  # ex. {"Y axis": ["Product"], "Values": ["Amount.MEAN"]}

    @property
    def measures(self) -> list[str]:
        return [
            tile
            for section in config.MEASURE_SECTIONS
            for tile in self.fields.get(section, [])
            if tile not in config.IGNORED_TILES
        ]

    @property
    def levels(self) -> list[str]:
        return [
            tile
            for section, tiles in self.fields.items()
            if section not in config.MEASURE_SECTIONS
            for tile in tiles
            if tile not in config.IGNORED_TILES
        ]


@dataclass
class PlotlyTrace:
    type: str | None    # "bar", "scatter", "pie"...
    name: str | None    # en général le nom de la mesure
    n_points: int       # nombre de points tracés


@dataclass
class PlotlyChart:
    barmode: str | None
    traces: list[PlotlyTrace] = field(default_factory=list)


@dataclass
class Observation:
    scenario_id: str
    repetition: int
    prompt: str
    started_at: str

    answer_text: str = ""
    app_error: bool = False             # l'interface a affiché "An error occurred"
    timed_out: bool = False             # pas de réponse dans le délai
    harness_error: str | None = None    # notre code a planté (pas la faute de l'agent)

    duration_s: float | None = None             # mesurée par le harnais
    reported_duration_s: float | None = None    # "Answered in 22.5s"
    tools_ms: int | None = None                 # "358ms in tools"

    widget_before: WidgetState | None = None
    widget_after: WidgetState | None = None
    charts: list[PlotlyChart] = field(default_factory=list)

    def save(self, path: Path) -> None:
        Path(path).write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "Observation":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        for key in ("widget_before", "widget_after"):
            if data.get(key) is not None:
                data[key] = WidgetState(**data[key])
        data["charts"] = [
            PlotlyChart(barmode=c["barmode"], traces=[PlotlyTrace(**t) for t in c["traces"]])
            for c in data.get("charts", [])
        ]
        return cls(**data)
