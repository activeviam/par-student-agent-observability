"""Test de bout en bout du runner et de la capture, contre la fausse page tests/fixtures/fake_atoti.html.

Il ouvre un vrai navigateur : il est ignoré si Playwright ne trouve pas de navigateur
(lancer d'abord `uv run playwright install chromium`).
"""

import pytest
from playwright.sync_api import Error as PlaywrightError

from harness import config
from harness.evaluators import evaluate, outcome
from harness.runner.browser import open_browser
from harness.runner.run import run_once
from harness.scenario import load_scenarios

FAKE_APP_URL = config.FAKE_APP_PATH.as_uri()


@pytest.fixture(scope="module")
def browser():
    try:
        with open_browser(headed=False) as b:
            yield b
    except PlaywrightError as error:
        pytest.skip(f"pas de navigateur Playwright : {error}".splitlines()[0])


@pytest.mark.parametrize(
    ("scenario_id", "expected_outcome"),
    [
        ("viz-001", "pass"),       # la fausse IA fait exactement des barres Amount.MEAN par Product
        ("viz-002", "fail"),       # ... mais pas des colonnes Amount.SUM par Country
        ("refusal-001", "pass"),   # "vendeur" : la fausse IA refuse
    ],
)
def test_run_once_on_fake_app(browser, tmp_path, scenario_id, expected_outcome):
    scenario = load_scenarios(only=[scenario_id])[0]
    obs = run_once(browser, scenario, 1, FAKE_APP_URL, tmp_path)

    assert obs.harness_error is None
    assert (tmp_path / "observation.json").exists()
    assert (tmp_path / "screenshot.png").exists()
    assert outcome(obs, evaluate(scenario, obs)) == expected_outcome


def test_capture_reads_the_fake_chart(browser, tmp_path):
    scenario = load_scenarios(only=["viz-001"])[0]
    obs = run_once(browser, scenario, 1, FAKE_APP_URL, tmp_path)

    assert obs.widget_before.widget_type == "pivot-table"
    assert obs.widget_after.widget_type == "plotly-clustered-bar-chart"
    assert obs.widget_after.measures == ["Amount.MEAN"]
    assert obs.widget_after.levels == ["Product"]
    assert obs.charts[0].traces[0].n_points == 3
    assert obs.reported_duration_s == 1.2 and obs.tools_ms == 40
    assert "barres groupées" in obs.answer_text
