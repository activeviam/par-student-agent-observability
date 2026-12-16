"""Text2Vis benchmark of the REAL Atoti chat agent with the full frontend tool
surface (as close to the app chat bar as possible, headless).

Drives the session's AG-UI chat endpoint and passes the atoti-ui frontend tools
in the run's `tools` array; tool calls are executed by FrontendToolExecutor
(content REST for saved dashboards, local state for the active dashboard).

Usage:
    uv run python run_ui_agent_benchmark.py [question_id ...]
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from frontend_tools_v2 import AUTH, TOOLS, FrontendToolExecutor

ROOT = Path(__file__).parent.parent
QUESTIONS_FILE = ROOT / "data" / "text2vis_test2_sample.json"
# Override with --out <dir> so reruns never overwrite previous results.
RESULTS_DIR = Path(__file__).parent / "results_ui_agent_v2"
BASE = "http://localhost:9090"
CHAT = f"{BASE}/activeviam/ai/chat/rest/v1"

MAX_ROUNDS = 12


async def mcp_snapshot() -> str:
    async with httpx.AsyncClient(timeout=120, headers=AUTH) as hc:
        async with streamable_http_client(f"{BASE}/mcp", http_client=hc) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                res = await s.call_tool("listDashboards", {"pathToFolder": [], "maxDepth": 4})
                lst = "".join(c.text for c in res.content if hasattr(c, "text"))
                res2 = await s.call_tool("queryDashboards", {"pathToFolder": []})
                q = "".join(c.text for c in res2.content if hasattr(c, "text"))
                return lst + "\n" + q[:6000]


async def run_question(client: httpx.AsyncClient, q: dict) -> dict:
    qid = q["ID"]
    cube = f"Text2Vis_{qid}"
    user_msg = (
        f"The relevant cube is `{cube}`.\n\n"
        f"Question: {q['Question']}\n\n"
        f"Reference chart type: {q.get('Chart Type', '')}. "
        "Always also produce the reference visualization: create a dashboard, add a widget of the "
        "reference chart type, set its cube and field mapping, and verify the widget shows data. "
        "Then give the final answer."
    )
    start = time.time()
    r = await client.post(f"{CHAT}/conversation", json={})
    r.raise_for_status()
    thread_id = r.json()["conversationId"]

    executor = FrontendToolExecutor()
    messages = [{"role": "user", "content": user_msg}]
    events, tool_calls, texts = [], [], []
    run_id = 0

    for round_ in range(MAX_ROUNDS):
        run_id += 1
        pending = []
        round_text_len = len("".join(texts))
        async with client.stream(
            "POST", CHAT,
            json={"threadId": thread_id, "runId": f"run-{qid}-{run_id}",
                  "messages": messages, "tools": TOOLS, "context": [], "state": {}},
            timeout=600,
        ) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                if not line.startswith("data:"):
                    continue
                payload = line[5:].strip()
                if not payload:
                    continue
                try:
                    ev = json.loads(payload)
                except json.JSONDecodeError:
                    continue
                events.append(ev)
                t = ev.get("type", "")
                if t == "TEXT_MESSAGE_CONTENT":
                    texts.append(ev.get("delta", ""))
                elif t == "TOOL_CALL_START":
                    pending.append({"id": ev.get("toolCallId"), "name": ev.get("toolCallName"), "args": ""})
                    tool_calls.append(ev.get("toolCallName"))
                elif t == "TOOL_CALL_ARGS":
                    for p in pending:
                        if p["id"] == ev.get("toolCallId"):
                            p["args"] += ev.get("delta", "")
                elif t == "TOOL_CALL_RESULT":
                    pass  # server-side tools resolve themselves
                elif t == "RUN_FINISHED":
                    break

        frontend_calls = [p for p in pending if p["name"] in {t["name"] for t in TOOLS}]
        got_text = len("".join(texts)) > round_text_len
        if not frontend_calls and got_text:
            break  # clean final answer round
        if not frontend_calls and round_ >= 2:
            break  # avoid looping forever on empty rounds
        tool_msgs = [{
            "role": "assistant",
            "toolCalls": [{"id": p["id"], "type": "function",
                           "function": {"name": p["name"], "arguments": p["args"] or "{}"}}
                          for p in frontend_calls],
        }]
        for p in frontend_calls:
            try:
                args = json.loads(p["args"]) if p["args"] else {}
            except json.JSONDecodeError:
                args = {}
            result = await executor.execute(p["name"], args)
            # v2: no 20k truncation — the dashboard schema alone is ~89k chars.
            tool_msgs.append({"role": "tool", "toolCallId": p["id"], "content": result[:200000]})
        messages = messages + tool_msgs

    dash = await mcp_snapshot()
    active = json.dumps(executor.active_dashboard)[:4000] if executor.active_dashboard else ""
    return {
        "question_id": qid,
        "status": "success",
        "duration_seconds": round(time.time() - start, 1),
        "thread_id": thread_id,
        "tool_calls": tool_calls,
        "final_answer": "".join(texts)[:4000],
        "dashboard_snapshot": dash[:6000],
        "active_dashboard": active,
        "saved_dashboards": {k: json.dumps(v)[:2000] for k, v in executor.saved.items()},
        "n_events": len(events),
    }


async def amain() -> None:
    global RESULTS_DIR
    argv = sys.argv[1:]
    args = []
    i = 0
    while i < len(argv):
        if argv[i] == "--out":
            RESULTS_DIR = Path(argv[i + 1])
            i += 2
        elif argv[i].startswith("--"):
            i += 1
        else:
            args.append(argv[i])
            i += 1
    questions = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))
    if args:
        wanted = {int(a) for a in args}
        questions = [q for q in questions if q["ID"] in wanted]
    RESULTS_DIR.mkdir(exist_ok=True)
    async with httpx.AsyncClient(headers=AUTH, timeout=600) as client:
        for q in questions:
            print(f"=== Question {q['ID']} ({q.get('complexity')}/{q.get('domain')}): {q['Question'][:70]}...", flush=True)
            try:
                result = await run_question(client, q)
            except Exception as e:  # noqa: BLE001
                result = {"question_id": q["ID"], "status": f"error: {type(e).__name__}: {e}"}
            out = RESULTS_DIR / str(q["ID"])
            out.mkdir(exist_ok=True)
            (out / "execution.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
            print(f"    -> {result['status']} in {result.get('duration_seconds', '?')}s, tools={len(result.get('tool_calls', []))}", flush=True)


def main() -> None:
    asyncio.run(amain())


if __name__ == "__main__":
    main()
