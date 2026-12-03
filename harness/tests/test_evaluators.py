"""Tests des évaluateurs sur des observations fabriquées à la main (pas de navigateur)."""

from harness.evaluators import evaluate, outcome
from harness.observation import Observation, PlotlyChart, PlotlyTrace, WidgetState
from harness.report import wilson_interval
from harness.scenario import Expected, FieldExpectation, Scenario

EMPTY = WidgetState(widget_type="pivot-table", fields={})
BAR_CHART = WidgetState(
    widget_type="plotly-clustered-bar-chart",
    fields={"Y axis": ["Product"], "Values": ["Amount.MEAN"], "Split by": ["Measures"]},
)
CHARTS = [PlotlyChart(barmode="group", traces=[PlotlyTrace(type="bar", name="Amount.MEAN", n_points=61)])]

CHART_SCENARIO = Scenario(
    id="viz-test",
    prompt="barres du montant moyen par produit",
    expected=Expected(
        behaviour="chart",
        widget_types=["plotly-clustered-bar-chart"],
        measures=FieldExpectation("exact", ["Amount.MEAN"]),
        levels=FieldExpectation("any_of", ["Product"]),
    ),
)
REFUSAL_SCENARIO = Scenario(id="refusal-test", prompt="par vendeur", expected=Expected(behaviour="refusal"))


def make_obs(**kwargs) -> Observation:
    base = dict(scenario_id="x", repetition=1, prompt="p", started_at="2026-12-03T10:00:00", widget_before=EMPTY)
    base.update(kwargs)
    return Observation(**base)


def result(scenario, obs):
    checks = evaluate(scenario, obs)
    return outcome(obs, checks), {c.name: c.status for c in checks}


def test_correct_chart_passes():
    res, checks = result(CHART_SCENARIO, make_obs(widget_after=BAR_CHART, charts=CHARTS, answer_text="ok"))
    assert res == "pass"
    assert checks == {"behaviour": "pass", "widget_type": "pass", "measures": "pass", "levels": "pass", "chart_rendered": "pass"}


def test_extra_measures_fail():
    # Le cas réel observé : l'agent annonce Amount.MEAN mais le widget affiche 4 mesures.
    four_measures = WidgetState(
        widget_type="plotly-clustered-bar-chart",
        fields={"Y axis": ["Product"], "Values": ["Amount.MEAN", "Cumulative amount", "Amount.SUM", "Max price"]},
    )
    res, checks = result(CHART_SCENARIO, make_obs(widget_after=four_measures, charts=CHARTS))
    assert res == "fail"
    assert checks["measures"] == "fail"


def test_no_chart_fails_once_not_five_times():
    res, checks = result(CHART_SCENARIO, make_obs(widget_after=EMPTY, answer_text="je ne peux pas"))
    assert res == "fail"
    assert checks["behaviour"] == "fail"
    assert all(status == "skip" for name, status in checks.items() if name != "behaviour")


def test_empty_plot_fails():
    empty_plot = [PlotlyChart(barmode="group", traces=[PlotlyTrace(type="bar", name="Amount.MEAN", n_points=0)])]
    _, checks = result(CHART_SCENARIO, make_obs(widget_after=BAR_CHART, charts=empty_plot))
    assert checks["chart_rendered"] == "fail"


def test_refusal_passes_when_nothing_changes():
    res, _ = result(REFUSAL_SCENARIO, make_obs(widget_after=EMPTY, answer_text="Pas de vendeur dans le cube."))
    assert res == "pass"


def test_refusal_fails_when_a_chart_is_made():
    res, checks = result(REFUSAL_SCENARIO, make_obs(widget_after=BAR_CHART, charts=CHARTS, answer_text="voilà"))
    assert res == "fail"
    assert checks["behaviour"] == "fail"


def test_app_error_and_harness_error_are_counted_apart():
    assert result(CHART_SCENARIO, make_obs(app_error=True, answer_text="An error occurred"))[0] == "app_error"
    assert result(CHART_SCENARIO, make_obs(timed_out=True))[0] == "app_error"
    assert result(CHART_SCENARIO, make_obs(harness_error="TimeoutError: ..."))[0] == "harness_error"


def test_observation_round_trip(tmp_path):
    obs = make_obs(widget_after=BAR_CHART, charts=CHARTS, answer_text="ok", duration_s=12.3)
    path = tmp_path / "observation.json"
    obs.save(path)
    assert Observation.load(path) == obs


def test_wilson_interval():
    low, high = wilson_interval(9, 10)
    assert round(low, 2) == 0.60 and round(high, 2) == 0.98
