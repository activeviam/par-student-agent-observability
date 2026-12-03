"""Exécuter un scénario une fois : ouvrir, lire l'état initial, demander, lire l'état final."""

from datetime import datetime
from pathlib import Path

from playwright.sync_api import Browser

from .. import config
from ..capture.chart import read_charts
from ..capture.widget import read_widget_state
from ..observation import Observation
from ..scenario import Scenario
from .browser import open_dashboard
from .chat import send_and_wait


def run_once(browser: Browser, scenario: Scenario, repetition: int, url: str, out_dir: Path) -> Observation:
    """Joue le scénario et enregistre observation.json et screenshot.png dans out_dir.

    Toute exception est attrapée et notée comme `harness_error` : un bug du harnais
    ne doit pas être compté comme une erreur de l'agent.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    obs = Observation(
        scenario_id=scenario.id,
        repetition=repetition,
        prompt=scenario.prompt,
        started_at=datetime.now().isoformat(timespec="seconds"),
    )

    context = None
    page = None
    try:
        context, page = open_dashboard(browser, url)
        obs.widget_before = read_widget_state(page)

        answer = send_and_wait(page, scenario.prompt, scenario.timeout_s)
        obs.answer_text = answer.text
        obs.app_error = answer.app_error
        obs.timed_out = answer.timed_out
        obs.duration_s = answer.duration_s
        obs.reported_duration_s = answer.reported_duration_s
        obs.tools_ms = answer.tools_ms

        page.wait_for_timeout(config.SETTLE_DELAY_S * 1000)  # laisser le widget se redessiner
        obs.widget_after = read_widget_state(page)
        obs.charts = read_charts(page)
    except Exception as error:  # noqa: BLE001 — on veut tout attraper ici
        obs.harness_error = f"{type(error).__name__}: {error}".splitlines()[0]
    finally:
        if page is not None:
            try:
                page.screenshot(path=out_dir / "screenshot.png")
            except Exception:  # noqa: BLE001
                pass
        if context is not None:
            context.close()

    obs.save(out_dir / "observation.json")
    return obs
