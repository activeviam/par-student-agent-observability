r"""Run the ActiveViam use-case scenarios against the Atoti AI assistant, through the real UI.

Same method as `run_prompts.py` (a real Chrome driven by Playwright, every call to the chat API
recorded, tokens read from the Grafana traces), with one difference: **one Atoti session with the
tutorial cube (Sales / Products / Shops) is started for the whole run**, and each scenario is a
conversation of one or more questions sent in the same chat thread. Asking several questions in
one session avoids multiplying the billed LLM calls and the server start-ups.

Scenario 4 needs a synthetic cause injected in the sales data: pass `--inject-cause`, which halves
the unit price of the highest-revenue shop between 2021-01-18 and 2021-01-31 before the cube is
built. The injected cause is written to the scenario's `record.json` so the oracle can check that
Auto-Explain finds it.

Needs Google Chrome, Docker for the Grafana stack, and `atoti-sample/.env` filled in from
`.env.example`. The LLM calls are billed. From the root of the repository:

    docker compose up -d
    uv run --project atoti-sample --with playwright --env-file atoti-sample/.env \
        python evaluation/run_use_cases.py --only 1 2 3

Without `--only`, all seven scenarios are run. Nothing is scored here: the records are for
manual review (and the BUGS.md journal).
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Final

import atoti as tt
import pandas as pd
from atoti_observability import ObservabilityConfig
from atoti_sample import data_model
from atoti_sample.ai import create_ai_config
from atoti_sample.telemetry import setup_telemetry, shutdown_telemetry
from playwright.sync_api import Browser, Page, sync_playwright

from run_prompts import (
    CHAT_INPUT,
    CHAT_SEND,
    CHAT_TAB,
    _RECORDER_SCRIPT,
    AgentAnswer,
    capture_render,
    check_tempo,
    conversation_id_of,
    fetch_tokens,
    recorded_calls,
    wait_for_answer,
    write_json,
)

_HERE: Final = Path(__file__).parent
SCENARIOS_PATH: Final = _HERE / "data" / "use_cases.json"
RESULTS_DIRECTORY: Final = _HERE / "results_use_cases"

# Synthetic cause injected for scenario 4 when `--inject-cause` is passed.
CAUSE_WINDOW: Final = ("2021-01-18", "2021-01-31")
CAUSE_FACTOR: Final = 0.5


def load_scenarios(path: Path = SCENARIOS_PATH) -> list[dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8"))


# --- Injected cause (scenario 4) ---


def apply_injected_cause() -> dict[str, Any]:
    """Copy the data to a temp directory with the unit price halved for the top shop on the window.

    Returns the description of the injected cause, for the oracle. The data model reads
    `data_model.DATA_DIRECTORY`, so pointing it at the temp copy is enough.
    """
    source = data_model.DATA_DIRECTORY
    target = Path(tempfile.mkdtemp(prefix="atoti-injected-cause-"))
    for name in ("products.csv", "shops.csv"):
        shutil.copy(source / name, target / name)
    sales = pd.read_csv(source / "sales.csv")
    shops = pd.read_csv(source / "shops.csv")
    sales["amount"] = sales["Quantity"] * sales["Unit price"]
    shop = str(sales.groupby("Shop")["amount"].sum().idxmax())
    city = str(shops.loc[shops["Shop ID"] == shop, "City"].iloc[0])
    mask = (
        (sales["Shop"] == shop)
        & (sales["Date"] >= CAUSE_WINDOW[0])
        & (sales["Date"] <= CAUSE_WINDOW[1])
    )
    sales.loc[mask, "Unit price"] = sales.loc[mask, "Unit price"] * CAUSE_FACTOR
    sales.drop(columns="amount").to_csv(target / "sales.csv", index=False)
    data_model.DATA_DIRECTORY = target
    return {
        "shop": shop,
        "city": city,
        "effect": f"Unit price x {CAUSE_FACTOR}",
        "window": list(CAUSE_WINDOW),
        "rows_affected": int(mask.sum()),
    }


# --- Atoti session ---


@contextmanager
def session_with_shops_cube() -> Iterator[tt.Session]:
    """Start a session on a free port whose only cube is the tutorial one. Left untouched afterwards."""
    ai = create_ai_config()
    if ai is None:
        raise RuntimeError("The AWS credentials are not set: pass the .env file to uv.")
    config = tt.SessionConfig(
        ai=ai,
        java_options=["-Xmx1g"],
        observability=ObservabilityConfig(server_service_name="atoti-use-cases-server"),
    )
    with tt.Session.start(config) as session:
        data_model.create_data_model(session)
        yield session


# --- Browser ---


def ask(page: Page, question: str, /, *, first_call: int, timeout: float) -> tuple[AgentAnswer, list[dict[str, Any]], float]:
    """Send one question in the current conversation and wait for the agent's answer."""
    page.locator(CHAT_INPUT).fill(question)
    if page.locator(CHAT_INPUT).input_value() != question:
        raise RuntimeError("The chat input does not contain the exact question.")
    started_in_page = page.evaluate("() => performance.now()")
    page.locator(CHAT_SEND).click()
    answer, calls = wait_for_answer(page, first_call=first_call, timeout=timeout)
    ended_at = answer.ended_at
    if ended_at is None:
        ends = [call["endedAt"] for call in calls]
        ended_at = max(ends) if ends and None not in ends else page.evaluate("() => performance.now()")
    duration = round((ended_at - started_in_page) / 1000, 3)
    return answer, calls, duration


def run_scenario(
    browser: Browser,
    session: tt.Session,
    scenario: dict[str, Any],
    directory: Path,
    /,
    *,
    options: argparse.Namespace,
    injected_cause: dict[str, Any] | None,
) -> dict[str, Any]:
    directory.mkdir(parents=True)
    record: dict[str, Any] = {
        "id": scenario["id"],
        "title": scenario["title"],
        "oracle": scenario.get("oracle"),
        "bugs": scenario.get("bugs", []),
        "questions": scenario["turns"],
        "started_at": datetime.now().astimezone().isoformat(),
        "injected_cause": injected_cause if scenario.get("requires_injected_cause") else None,
        "turns": [],
        "error": None,
    }
    try:
        # A new context per scenario: fresh page, hence a fresh conversation, but the same
        # session and cube, so several questions share one session instead of one session each.
        with browser.new_context(viewport={"width": 1600, "height": 950}) as context:
            context.add_init_script(_RECORDER_SCRIPT)
            page = context.new_page()
            page.goto(f"{session.url.rstrip('/')}/#/dashboard/unsaved")
            page.locator(CHAT_TAB).click()
            # Excludes the calls the UI makes when opening the chat (conversation, disclaimer).
            page.wait_for_function(
                "() => window.__atotiChatCalls.every((call) => call.endedAt !== null)"
            )
            conversation_started = datetime.now().astimezone()
            conversation_id: str | None = None
            for index, question in enumerate(scenario["turns"], start=1):
                turn_directory = directory / f"turn_{index}"
                turn_directory.mkdir()
                first_call = len(recorded_calls(page))
                answer, calls, duration = ask(
                    page, question, first_call=first_call, timeout=options.timeout
                )
                details = asdict(answer)
                events = details.pop("events")
                turn: dict[str, Any] = {
                    "question": question,
                    "duration_seconds": duration,
                    "pages": capture_render(page, turn_directory),
                    **details,
                }
                (turn_directory / "response.txt").write_text(answer.text, encoding="utf-8")
                with (turn_directory / "events.jsonl").open("w", encoding="utf-8") as file:
                    for event in events:
                        file.write(json.dumps(event, ensure_ascii=False) + "\n")
                write_json(turn_directory / "calls.json", calls)
                if conversation_id is None:
                    conversation_id = conversation_id_of(recorded_calls(page))
                if conversation_id and not options.without_tokens:
                    try:
                        turn["tokens_cumulative"] = fetch_tokens(
                            options.grafana_url, conversation_id, conversation_started
                        )
                    except (OSError, ValueError, KeyError) as error:
                        turn["tokens_error"] = f"{type(error).__name__}: {error}"
                record["turns"].append(turn)
                print(
                    f"[scenario {scenario['id']} turn {index}] duration={duration}s "
                    f"tokens={turn.get('tokens_cumulative') and turn['tokens_cumulative']['total']} "
                    f"error={turn.get('error') or turn.get('tokens_error')}",
                    flush=True,
                )
            record["conversation_id"] = conversation_id
    except Exception as error:  # One failing scenario must not stop the following ones.
        record["error"] = f"{type(error).__name__}: {error}"
    write_json(directory / "record.json", record)
    return record


# --- Command line ---


def parse_options() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument(
        "--only", type=int, nargs="+", metavar="ID", help="run only these scenario IDs"
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="folder receiving one subfolder per scenario (default: a new dated folder in results_use_cases)",
    )
    parser.add_argument("--timeout", type=float, default=360.0, help="seconds per question")
    parser.add_argument("--grafana-url", default="http://localhost:3000")
    parser.add_argument(
        "--without-tokens", action="store_true", help="run even if Grafana is stopped"
    )
    parser.add_argument("--headed", action="store_true", help="show the browser")
    parser.add_argument(
        "--inject-cause",
        action="store_true",
        help="inject the synthetic cause of scenario 4 into the sales data before building the cube",
    )
    options = parser.parse_args()
    options.grafana_url = options.grafana_url.rstrip("/")
    return options


def main() -> int:
    # The Windows console defaults to cp1252, which cannot print some answers.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    options = parse_options()
    scenarios = load_scenarios()
    known = {s["id"] for s in scenarios}
    unknown = set(options.only or ()) - known
    if unknown:
        print(f"Unknown scenario IDs: {sorted(unknown)}. Available: {sorted(known)}")
        return 2
    if options.only:
        scenarios = [s for s in scenarios if s["id"] in options.only]
    needs_cause = any(s.get("requires_injected_cause") for s in scenarios)
    if needs_cause and not options.inject_cause:
        print("Warning: scenario 4 runs without its injected cause; pass --inject-cause for the oracle.")

    if not options.without_tokens and (problem := check_tempo(options.grafana_url)):
        # Checked before sending anything: the LLM calls are billed and their tokens would be lost.
        print(f"Cannot read the traces, nothing was sent ({problem}).")
        print("Start Grafana with `docker compose up -d`, or pass --without-tokens.")
        return 2

    run_directory = options.output or RESULTS_DIRECTORY / datetime.now().strftime("%Y%m%d-%H%M%S")
    existing = [s["id"] for s in scenarios if (run_directory / str(s["id"])).exists()]
    if existing:
        print(f"Nothing was sent: {run_directory} already has scenarios {existing}.")
        return 2
    print(f"{len(scenarios)} scenario(s) -> {run_directory}")
    # Must run before starting the session so that its server inherits the `OTEL_*` variables.
    setup_telemetry()
    injected_cause = apply_injected_cause() if options.inject_cause else None
    if injected_cause:
        print(f"Injected cause: {injected_cause}")
    try:
        with session_with_shops_cube() as session:
            print(f"Session ready at {session.url}")
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(channel="chrome", headless=not options.headed)
                for scenario in scenarios:
                    record = run_scenario(
                        browser, session, scenario, run_directory / str(scenario["id"]),
                        options=options, injected_cause=injected_cause,
                    )
                    print(
                        f"[scenario {record['id']}] turns={len(record['turns'])} "
                        f"error={record['error']}",
                        flush=True,
                    )
                browser.close()
    finally:
        shutdown_telemetry()
    return 0


if __name__ == "__main__":
    sys.exit(main())
