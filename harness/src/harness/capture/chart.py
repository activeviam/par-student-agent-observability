"""Lire les graphiques Plotly affichés, directement dans l'objet JavaScript de Plotly.

Plotly garde les données tracées sur l'élément du graphique (`gd.data`, `gd.layout`) :
c'est plus fiable que de lire le SVG, qui ne contient que des pixels.
"""

from playwright.sync_api import Page

from .. import config
from ..observation import PlotlyChart, PlotlyTrace

_JS_CHARTS = """(selector) => {
  const len = (a) => (a && a.length) || 0;
  return Array.from(document.querySelectorAll(selector)).map((gd) => ({
    barmode: (gd.layout && gd.layout.barmode) || null,
    traces: (gd.data || []).map((t) => ({
      type: t.type || null,
      name: t.name || null,
      n_points: Math.max(len(t.x), len(t.y), len(t.values), len(t.labels)),
    })),
  }));
}"""


def read_charts(page: Page) -> list[PlotlyChart]:
    raw = page.evaluate(_JS_CHARTS, config.PLOTLY_CHART)
    return [
        PlotlyChart(barmode=c["barmode"], traces=[PlotlyTrace(**t) for t in c["traces"]])
        for c in raw
    ]
