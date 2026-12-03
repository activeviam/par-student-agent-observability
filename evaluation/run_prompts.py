r"""Send the selected Text2Vis prompts to the Atoti AI assistant and record what comes back.

The assistant's dashboard tools live in the Atoti UI, so the UI is driven with a real browser (the installed Chrome).
For each prompt, a separate Atoti session is started with a single cube, built from the `Table Data` of the row: the
assistant has no other data, and the table itself is taken out of the prompt. This records the chat answer, a
screenshot of the dashboard page, the tokens and the duration.
Nothing is scored here.

The chat API of Atoti 6.2.3 does not report the tokens: they are read from the traces of the local Grafana stack
(`docker-compose.yml`), which must be running and receive the telemetry of the Atoti server.

Needs Google Chrome, Docker for the Grafana stack, and `atoti-sample/.env` filled in from `.env.example`. The LLM calls
are billed. From the root of the repository:

    docker compose up -d
    uv run --project atoti-sample --with playwright --env-file atoti-sample/.env python evaluation/run_prompts.py --only 1158

Without `--only`, every selected prompt is sent, except the ones needing a web search.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Final

from atoti_sample.telemetry import setup_telemetry, shutdown_telemetry
from playwright.sync_api import Browser, Page, sync_playwright

from cube import CUBE_NAME, parse_table, session_with_only_cube

PROMPT_IDS: Final = (1562, 347, 1158, 1657, 951, 525, 507, 1104, 235, 1112, 1960)

_HERE: Final = Path(__file__).parent
SELECTION_PATH: Final = _HERE / "data" / "text2vis_selection.json"
RESULTS_DIRECTORY: Final = _HERE / "results"
DATASET_URL: Final = (
    "https://huggingface.co/datasets/mizanurr/Text2Vis/resolve/main/Text2Vis.csv"
)

CHAT_PATH: Final = "/activeviam/ai/"
# Silence on the network needed, once the agent has answered, to consider that no other request will follow.
QUIET_SECONDS: Final = 3.0
RENDER_TIMEOUT_SECONDS: Final = 60.0
# The spans are exported and indexed in batches, some time after the answer.
TRACES_TIMEOUT_SECONDS: Final = 90.0
TRACES_POLL_SECONDS: Final = 6.0

# --- Selectors of the Atoti UI (5.2.30) ---
CHAT_TAB: Final = '[role=tab][id$="tab-aiAssistant"]'
CHAT_PANEL: Final = '[role=tabpanel][id$="panel-aiAssistant"]'
CHAT_INPUT: Final = f"{CHAT_PANEL} textarea"
CHAT_SEND: Final = f"{CHAT_PANEL} .ant-sender-actions-list button"
PAGE_TAB: Final = '[role=tab][id*="tab-p-"]'
PAGE_PANEL: Final = '[role=tabpanel][id*="tabpanel-p-"]'
WIDGET: Final = '[class*="-WidgetWithMissingFilterHierarchiesAlert"]'
SPINNER: Final = ".ant-spin-spinning"

# Copies every call to the chat API, streamed chunks included, without altering what the UI receives.
_RECORDER_SCRIPT: Final = """
(() => {
  const calls = (window.__atotiChatCalls = []);
  const originalFetch = window.fetch;
  window.fetch = async function (input, init) {
    const url = typeof input === "string" ? input : (input.url ?? String(input));
    if (!url.includes("%s")) return originalFetch.apply(this, arguments);
    const call = {
      url, method: init?.method ?? input.method ?? "GET",
      requestBody: typeof init?.body === "string" ? init.body : null,
      startedAt: performance.now(), status: null, contentType: null, chunks: [], endedAt: null, error: null,
    };
    calls.push(call);
    let response;
    try {
      response = await originalFetch.apply(this, arguments);
    } catch (error) {
      call.error = String(error);
      call.endedAt = performance.now();
      throw error;
    }
    call.status = response.status;
    call.contentType = response.headers.get("content-type");
    (async () => {
      try {
        const reader = response.clone().body?.getReader();
        const decoder = new TextDecoder();
        while (reader) {
          const { done, value } = await reader.read();
          if (done) break;
          call.chunks.push({ at: performance.now(), text: decoder.decode(value, { stream: true }) });
        }
      } catch (error) {
        call.error = String(error);
      }
      call.endedAt = performance.now();
    })();
    return response;
  };
})();
""" % CHAT_PATH


# --- Dataset ---


def load_selection(path: Path = SELECTION_PATH) -> list[dict[str, str]]:
    """Return the selected rows with all their columns, in the order of ``PROMPT_IDS``.

    The rows are downloaded once, then read from the local copy so that every run uses the same prompts.
    """
    if not path.exists():
        with urllib.request.urlopen(DATASET_URL, timeout=120) as response:
            text = response.read().decode("utf-8-sig")
        rows = select_rows(read_csv(text), PROMPT_IDS)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    return select_rows(json.loads(path.read_text(encoding="utf-8")), PROMPT_IDS)


def read_csv(text: str, /) -> list[dict[str, str]]:
    csv.field_size_limit(2**31 - 1)
    return list(csv.DictReader(io.StringIO(text, newline="")))


def select_rows(
    rows: Iterable[dict[str, str]], ids: Sequence[int], /
) -> list[dict[str, str]]:
    by_id: dict[str, list[dict[str, str]]] = {str(i): [] for i in ids}
    for row in rows:
        matches = by_id.get(row["ID"].strip())
        if matches is not None:
            matches.append(row)
    invalid = {i: len(matches) for i, matches in by_id.items() if len(matches) != 1}
    if invalid:
        raise ValueError(
            f"Expected exactly one row per ID, got these counts instead: {invalid}"
        )
    return [by_id[str(i)][0] for i in ids]


def needs_web(row: dict[str, str], /) -> bool:
    """Whether answering needs an online search, which the assistant has no tool for."""
    return row["web_data"].strip() == "1"


def without_table(prompt: str, table: str, /) -> str:
    """Return the prompt with its data table replaced by a reference to the cube."""
    reference = f'(the datatable is the "{CUBE_NAME}" cube)'
    return prompt.replace(table.strip(), reference)


# --- Answer of the agent ---


@dataclass
class AgentAnswer:
    """What the calls recorded in the browser say about one prompt."""

    text: str = ""
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    runs: int = 0
    error: str | None = None
    finished: bool = False
    ended_at: float | None = None
    events: list[dict[str, Any]] = field(default_factory=list)


def parse_sse(chunks: Iterable[dict[str, Any]], /) -> list[tuple[float, str]]:
    """Return the ``(arrival time, data)`` pairs of the complete events of a server-sent event stream."""
    events: list[tuple[float, str]] = []
    data: list[str] = []
    pending = ""
    for chunk in chunks:
        # A "\r" ending a chunk may be the first half of a "\r\n" split over two chunks.
        pending += chunk["text"]
        *lines, pending = pending.split("\n")
        for raw_line in lines:
            line = raw_line.removesuffix("\r")
            if line == "":
                if data:
                    events.append((chunk["at"], "\n".join(data)))
                data = []
            elif line.startswith("data:"):
                data.append(line.removeprefix("data:").removeprefix(" "))
    return events


def read_answer(calls: Sequence[dict[str, Any]], /) -> AgentAnswer:
    answer = AgentAnswer()
    texts: dict[str, str] = {}
    tools: dict[str, dict[str, Any]] = {}
    terminal_events = 0
    open_runs: set[str] = set()
    waiting_for_ui = False

    for index, call in enumerate(calls):
        if call["error"]:
            answer.error = f"network: {call['error']}"
        elif call["status"] is not None and call["status"] >= 400:
            body = "".join(chunk["text"] for chunk in call["chunks"])
            answer.error = f"HTTP {call['status']}: {body[:500]}"
        if not (call["contentType"] or "").startswith("text/event-stream"):
            continue

        for at, data in parse_sse(call["chunks"]):
            try:
                event = json.loads(data)
            except json.JSONDecodeError:
                answer.events.append({"call": index, "at": at, "unparsable": data})
                continue
            answer.events.append({"call": index, "at": at, "event": event})
            match event.get("type"):
                case "RUN_STARTED":
                    open_runs.add(str(event.get("runId")))
                    answer.runs += 1
                    waiting_for_ui = False
                case "TEXT_MESSAGE_CONTENT" | "TEXT_MESSAGE_CHUNK":
                    message_id = str(event.get("messageId"))
                    texts[message_id] = texts.get(message_id, "") + (
                        event.get("delta") or ""
                    )
                case "TOOL_CALL_START" | "TOOL_CALL_CHUNK" | "TOOL_CALL_ARGS":
                    tool = tools.setdefault(
                        str(event.get("toolCallId")), {"name": None, "arguments": ""}
                    )
                    tool["name"] = event.get("toolCallName") or tool["name"]
                    tool["arguments"] += event.get("delta") or ""
                case "RUN_FINISHED" | "RUN_ERROR" as kind:
                    terminal_events += 1
                    answer.ended_at = at
                    if kind == "RUN_ERROR":
                        # `RUN_ERROR` carries no run ID and ends the run of its stream.
                        open_runs.clear()
                        answer.error = (
                            f"RUN_ERROR {event.get('code')}: {event.get('message')}"
                        )
                    else:
                        open_runs.discard(str(event.get("runId")))
                        outcome = event.get("outcome") or {}
                        waiting_for_ui = outcome.get("type") == "interrupt"

    answer.text = "\n\n".join(text for text in texts.values() if text)
    answer.tool_calls = list(tools.values())
    answer.finished = terminal_events > 0 and not open_runs and not waiting_for_ui
    return answer


# --- Tokens ---


def _get_json(url: str, /) -> Any:
    with urllib.request.urlopen(url, timeout=30) as response:
        return json.load(response)


def _tempo_url(grafana_url: str, path: str, /, **parameters: object) -> str:
    query = f"?{urllib.parse.urlencode(parameters)}" if parameters else ""
    return f"{grafana_url}/api/datasources/proxy/uid/tempo/api/{path}{query}"


def check_tempo(grafana_url: str, /) -> str | None:
    """Return why the traces cannot be read, or ``None`` when they can."""
    try:
        _get_json(_tempo_url(grafana_url, "search", q="{}", limit=1))
    except (OSError, ValueError) as error:
        return f"{type(error).__name__}: {error}"
    return None


def _spans(trace: dict[str, Any], /) -> Iterable[dict[str, Any]]:
    for resource in trace.get("batches") or trace.get("trace", {}).get("resourceSpans", []):
        for scope in resource.get("scopeSpans", []):
            for span in scope.get("spans", []):
                attributes = {
                    attribute["key"]: next(iter(attribute["value"].values()), None)
                    for attribute in span.get("attributes", [])
                }
                yield {
                    "id": span["spanId"],
                    "name": span["name"],
                    "attributes": attributes,
                }


def count_tokens(spans: Iterable[dict[str, Any]], /) -> dict[str, Any] | None:
    """Sum the tokens of the LLM calls, or return ``None`` when there is none.

    Each LLM call appears twice in the traces: once from the AWS SDK instrumentation and once from Spring AI.
    Only the former, which matches the calls made to Bedrock, is counted. The latter is a cross-check.
    """
    sources: dict[str, dict[str, dict[str, Any]]] = {"aws": {}, "spring": {}}
    for span in spans:
        attributes = span["attributes"]
        if attributes.get("gen_ai.operation.name") != "chat":
            continue
        source = (
            "aws" if attributes.get("gen_ai.provider.name") == "aws.bedrock" else "spring"
        )
        sources[source][span["id"]] = attributes

    def total(source: str, kind: str, /) -> int | None:
        values = [
            int(attributes[f"gen_ai.usage.{kind}_tokens"])
            for attributes in sources[source].values()
            if f"gen_ai.usage.{kind}_tokens" in attributes
        ]
        # Not 0: no call reported its tokens, for example because they were all refused.
        return sum(values) if values else None

    calls = sources["aws"].values()
    if not calls:
        return None
    counts = [total("aws", "input"), total("aws", "output")]
    return {
        "input": counts[0],
        "output": counts[1],
        "total": None if None in counts else sum(counts),
        "llm_calls": len(calls),
        "llm_calls_without_usage": sum(
            "gen_ai.usage.input_tokens" not in attributes
            or "gen_ai.usage.output_tokens" not in attributes
            for attributes in calls
        ),
        "models": sorted({str(a.get("gen_ai.request.model")) for a in calls}),
        "cross_check_spring_ai": {
            "input": total("spring", "input"),
            "output": total("spring", "output"),
            "llm_calls": len(sources["spring"]),
        },
    }


def fetch_tokens(
    grafana_url: str, conversation_id: str, started_at: datetime, /
) -> dict[str, Any] | None:
    """Return the tokens of a conversation, waiting for its spans to be complete.

    There is one conversation per prompt, so this is exact even when something else uses the assistant.
    """
    deadline = time.perf_counter() + TRACES_TIMEOUT_SECONDS
    previous: dict[str, Any] | None = None
    while True:
        search = _get_json(
            _tempo_url(
                grafana_url,
                "search",
                q=f'{{ span.gen_ai.conversation.id = "{conversation_id}" }}',
                start=int(started_at.timestamp()) - 60,
                end=int(time.time()) + 60,
                limit=100,
            )
        )
        spans = [
            span
            for trace in search.get("traces") or []
            for span in _spans(
                _get_json(_tempo_url(grafana_url, f"traces/{trace['traceID']}"))
            )
        ]
        tokens = count_tokens(spans)
        if tokens is not None and tokens == previous:
            return tokens
        if time.perf_counter() > deadline:
            return tokens
        previous = tokens
        time.sleep(TRACES_POLL_SECONDS)


def conversation_id_of(calls: Iterable[dict[str, Any]], /) -> str | None:
    for call in calls:
        try:
            thread_id = json.loads(call["requestBody"] or "{}").get("threadId")
        except (json.JSONDecodeError, AttributeError):
            continue
        if thread_id:
            return str(thread_id)
    return None


# --- Browser ---


def recorded_calls(page: Page, /) -> list[dict[str, Any]]:
    return page.evaluate("() => window.__atotiChatCalls ?? []")


def wait_for_answer(
    page: Page, /, *, first_call: int, timeout: float
) -> tuple[AgentAnswer, list[dict[str, Any]]]:
    """Wait until the agent has answered, which can take several requests: the UI runs the dashboard tools itself."""
    deadline = time.perf_counter() + timeout
    while True:
        calls = recorded_calls(page)[first_call:]
        answer = read_answer(calls)
        pending = any(call["endedAt"] is None for call in calls)
        if calls and not pending:
            now = page.evaluate("() => performance.now()")
            quiet = now - max(call["endedAt"] for call in calls) >= QUIET_SECONDS * 1000
            if quiet:
                if not answer.finished and answer.error is None:
                    answer.error = "The stream ended before the agent had finished."
                return answer, calls
        if time.perf_counter() > deadline:
            reason = f"Timeout: no complete answer after {timeout:g} s."
            answer.error = f"{reason} ({answer.error})" if answer.error else reason
            return answer, calls
        page.wait_for_timeout(250)


def wait_for_stable_render(page: Page, /) -> bool:
    """Wait until the dashboard has stopped changing. Return whether it did before the timeout."""
    deadline = time.perf_counter() + RENDER_TIMEOUT_SECONDS
    panel = page.locator(f"{PAGE_PANEL}:visible").first
    previous = None
    while time.perf_counter() < deadline:
        current = panel.screenshot()
        if current == previous and panel.locator(f"{SPINNER}:visible").count() == 0:
            return True
        previous = current
        page.wait_for_timeout(1000)
    return False


def capture_render(page: Page, directory: Path, /) -> list[dict[str, Any]]:
    """Save one screenshot per dashboard page, starting with the one displayed when the agent finished."""
    tabs = page.locator(PAGE_TAB)
    count = tabs.count()
    active = next(
        (i for i in range(count) if tabs.nth(i).get_attribute("aria-selected") == "true"),
        0,
    )
    pages: list[dict[str, Any]] = []
    for position in [active, *(i for i in range(count) if i != active)]:
        if position != active:
            tabs.nth(position).click()
        stable = wait_for_stable_render(page)
        panel = page.locator(f"{PAGE_PANEL}:visible").first
        name = "render.png" if position == active else f"render_page_{position + 1}.png"
        panel.screenshot(path=directory / name)
        widgets = panel.locator(WIDGET)
        total = widgets.count()
        empty = widgets.filter(has=page.locator('[class*="Skeleton"]')).count()
        pages.append(
            {
                "page": position + 1,
                "displayed_at_end": position == active,
                "screenshot": name,
                "stable": stable,
                "widgets": total,
                "empty_widgets": empty,
            }
        )
    return pages


def run_prompt(
    browser: Browser, row: dict[str, str], directory: Path, /, *, options: argparse.Namespace
) -> dict[str, Any]:
    directory.mkdir(parents=True)
    prompt = without_table(row[options.field], row["Table Data"])
    started_at = datetime.now().astimezone()
    record: dict[str, Any] = {
        "id": row["ID"],
        "field": options.field,
        "prompt": prompt,
        "cube": None,
        "started_at": started_at.isoformat(),
        "error": None,
        "duration_seconds": None,
        "duration_with_render_seconds": None,
        "tokens": None,
        "tokens_error": None,
        "pages": [],
        "dataset_row": row,
    }
    calls: list[dict[str, Any]] = []
    answer = AgentAnswer()
    # A new session and a new context per prompt: no cube, conversation, draft or cache shared between prompts.
    try:
        dataframe = parse_table(row["Table Data"])
        record["cube"] = {"name": CUBE_NAME, "columns": list(dataframe.columns), "rows": len(dataframe)}
        with session_with_only_cube(dataframe) as session:
            try:
                with browser.new_context(
                    viewport={"width": 1600, "height": 950}
                ) as context:
                    context.add_init_script(_RECORDER_SCRIPT)
                    page = context.new_page()
                    page.goto(f"{session.url.rstrip('/')}/#/dashboard/unsaved")
                    page.locator(CHAT_TAB).click()
                    page.locator(CHAT_INPUT).fill(prompt)
                    if page.locator(CHAT_INPUT).input_value() != prompt:
                        raise RuntimeError("The chat input does not contain the exact prompt.")
                    # Excludes the calls the UI makes when opening the chat (conversation, disclaimer).
                    page.wait_for_function(
                        "() => window.__atotiChatCalls.every((call) => call.endedAt !== null)"
                    )
                    first_call = len(recorded_calls(page))

                    started = time.perf_counter()
                    started_in_page = page.evaluate("() => performance.now()")
                    page.locator(CHAT_SEND).click()
                    answer, calls = wait_for_answer(
                        page, first_call=first_call, timeout=options.timeout
                    )
                    # Time of the last event received, so that the time spent checking that nothing follows is not counted.
                    # Without any final event (timeout, cut stream), time until the calls stopped or the wait was abandoned.
                    ended_at = answer.ended_at
                    if ended_at is None:
                        ends = [call["endedAt"] for call in calls]
                        ended_at = (
                            max(ends)
                            if ends and None not in ends
                            else page.evaluate("() => performance.now()")
                        )
                    record["duration_seconds"] = round((ended_at - started_in_page) / 1000, 3)
                    record["error"] = answer.error
                    record["displayed_chat"] = page.locator(CHAT_PANEL).inner_text()
                    record["pages"] = capture_render(page, directory)
                    record["duration_with_render_seconds"] = round(
                        time.perf_counter() - started, 3
                    )
                    page.screenshot(path=directory / "full_window.png")
            except Exception as error:
                record["error"] = "; ".join(
                    filter(None, [record["error"], f"{type(error).__name__}: {error}"])
                )
            # Before the session is closed, so that its last spans are exported.
            record["conversation_id"] = conversation_id_of(calls)
            if record["conversation_id"] and not options.without_tokens:
                try:
                    record["tokens"] = fetch_tokens(
                        options.grafana_url, record["conversation_id"], started_at
                    )
                    if record["tokens"] is None:
                        record["tokens_error"] = "No LLM call found in the traces."
                    elif record["tokens"]["llm_calls_without_usage"]:
                        record["tokens_error"] = "Lower bound: some LLM calls report no usage."
                    elif not answer.finished:
                        record["tokens_error"] = "Possibly incomplete: the agent did not finish."
                except (OSError, ValueError, KeyError) as error:
                    record["tokens_error"] = f"{type(error).__name__}: {error}"
    except Exception as error:  # One failing prompt must not stop the following ones.
        record["error"] = "; ".join(
            filter(None, [record["error"], f"{type(error).__name__}: {error}"])
        )

    details = asdict(answer)
    events = details.pop("events")
    for name in ("tool_calls", "runs", "finished"):
        record[name] = details[name]
    (directory / "response.txt").write_text(answer.text, encoding="utf-8")
    with (directory / "events.jsonl").open("w", encoding="utf-8") as file:
        for event in events:
            file.write(json.dumps(event, ensure_ascii=False) + "\n")
    write_json(directory / "calls.json", calls)
    write_json(directory / "record.json", record)
    return record


def write_json(path: Path, value: object, /) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


# --- Command line ---


def parse_options() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument(
        "--only", type=int, nargs="+", metavar="ID", help="run only these IDs, including the ones set aside"
    )
    parser.add_argument(
        "--field",
        default="Prompt Atoti",
        help="dataset column to send (default: Prompt Atoti, the prompt adapted to Atoti; Prompt is the original)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="folder receiving one subfolder per ID (default: a new dated folder in results)",
    )
    parser.add_argument("--timeout", type=float, default=360.0, help="seconds per prompt")
    parser.add_argument("--grafana-url", default="http://localhost:3000")
    parser.add_argument(
        "--without-tokens", action="store_true", help="run even if Grafana is stopped"
    )
    parser.add_argument("--headed", action="store_true", help="show the browser")
    options = parser.parse_args()
    options.grafana_url = options.grafana_url.rstrip("/")
    unknown = set(options.only or ()) - set(PROMPT_IDS)
    if unknown:
        parser.error(f"IDs outside the selection: {sorted(unknown)}")
    return options


def main() -> int:
    # The Windows console defaults to cp1252, which cannot print some answers.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    options = parse_options()
    rows = load_selection()
    if options.field not in rows[0]:
        print(f"Unknown column {options.field!r}. Available: {list(rows[0])}")
        return 2
    if options.only:
        rows = [row for row in rows if int(row["ID"]) in options.only]
    else:
        set_aside = [row["ID"] for row in rows if needs_web(row)]
        rows = [row for row in rows if not needs_web(row)]
        if set_aside:
            print(f"Set aside, needs a web search: {', '.join(set_aside)}")

    if not options.without_tokens and (problem := check_tempo(options.grafana_url)):
        # Checked before sending anything: the LLM calls are billed and their tokens would be lost.
        print(f"Cannot read the traces, nothing was sent ({problem}).")
        print("Start Grafana with `docker compose up -d`, or pass --without-tokens.")
        return 2

    run_directory = options.output or RESULTS_DIRECTORY / datetime.now().strftime(
        "%Y%m%d-%H%M%S"
    )
    existing = [row["ID"] for row in rows if (run_directory / row["ID"]).exists()]
    if existing:
        print(f"Nothing was sent: {run_directory} already has {', '.join(existing)}.")
        return 2
    print(f"{len(rows)} prompt(s) -> {run_directory}")
    # Must run before starting the sessions so that their servers inherit the `OTEL_*` variables.
    setup_telemetry()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=not options.headed)
        for row in rows:
            record = run_prompt(
                browser, row, run_directory / row["ID"], options=options
            )
            print(
                f"[{record['id']}] duration={record['duration_seconds']}s "
                f"tokens={record['tokens'] and record['tokens']['total']} "
                f"error={record['error'] or record['tokens_error']}",
                flush=True,
            )
        browser.close()
    shutdown_telemetry()
    return 0


if __name__ == "__main__":
    sys.exit(main())
