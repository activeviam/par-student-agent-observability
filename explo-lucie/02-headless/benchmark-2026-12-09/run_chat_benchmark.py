"""Text2Vis benchmark driving the REAL Atoti chat agent (AG-UI) of the session.

For each question: create a conversation, POST a run to
/activeviam/ai/chat/rest/v1, collect the SSE event stream, then verify via
MCP whether a dashboard was created. Results under results_chat/<id>/.

Usage:
    uv run python run_chat_benchmark.py [question_id ...]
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

ROOT = Path(__file__).parent.parent
QUESTIONS_FILE = ROOT / "data" / "text2vis_test2_sample.json"
RESULTS_DIR = Path(__file__).parent / "results_chat"
BASE = "http://localhost:9090"
CHAT = f"{BASE}/activeviam/ai/chat/rest/v1"


async def mcp_dashboard_snapshot() -> str:
    try:
        async with streamable_http_client(f"{BASE}/mcp") as (read, write):
            async with ClientSession(read, write) as s:
                await s.initialize()
                res = await s.call_tool("listDashboards", {"pathToFolder": [], "maxDepth": 4})
                txt = "".join(c.text for c in res.content if hasattr(c, "text"))
                res2 = await s.call_tool("queryDashboards", {"pathToFolder": []})
                txt2 = "".join(c.text for c in res2.content if hasattr(c, "text"))
                return txt + "\n" + txt2[:4000]
    except Exception as e:  # noqa: BLE001
        return f"[mcp verification failed: {e}]"


async def run_question(client: httpx.AsyncClient, q: dict) -> dict:
    qid = q["ID"]
    cube = f"Text2Vis_{qid}"
    user_msg = (
        f"The relevant cube is `{cube}`.\n\n"
        f"Question: {q['Question']}\n\n"
        f"Reference chart type: {q.get('Chart Type', '')}. "
        "If the question asks for a visualization, create it as a dashboard in Atoti, "
        "then give the final answer."
    )
    start = time.time()

    r = await client.post(f"{CHAT}/conversation", json={})
    r.raise_for_status()
    thread_id = r.json()["conversationId"]

    events = []
    final_texts = []
    tool_calls = []
    async with client.stream(
        "POST",
        CHAT,
        json={
            "threadId": thread_id,
            "runId": f"run-{qid}",
            "messages": [{"role": "user", "content": user_msg}],
            "tools": [],
            "context": [],
            "state": {},
        },
        timeout=600,
    ) as resp:
        resp.raise_for_status()
        async for line in resp.aiter_lines():
            if line.startswith("data:"):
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
                    final_texts.append(ev.get("delta", ""))
                elif t == "TOOL_CALL_START":
                    tool_calls.append(ev.get("toolCallName", "?"))
                elif t == "RUN_FINISHED":
                    break

    verification = await mcp_dashboard_snapshot()
    return {
        "question_id": qid,
        "status": "success",
        "duration_seconds": round(time.time() - start, 1),
        "thread_id": thread_id,
        "tool_calls": tool_calls,
        "n_events": len(events),
        "final_answer": "".join(final_texts)[:4000],
        "dashboard_snapshot": verification[:5000],
        "events": events,
    }


async def amain() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    questions = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))
    if args:
        wanted = {int(a) for a in args}
        questions = [q for q in questions if q["ID"] in wanted]

    RESULTS_DIR.mkdir(exist_ok=True)
    async with httpx.AsyncClient() as client:
        for q in questions:
            print(f"=== Question {q['ID']} ({q.get('complexity')}/{q.get('domain')}): {q['Question'][:80]}...", flush=True)
            try:
                result = await run_question(client, q)
            except Exception as e:  # noqa: BLE001
                result = {"question_id": q["ID"], "status": f"error: {type(e).__name__}: {e}"}
            out_dir = RESULTS_DIR / str(q["ID"])
            out_dir.mkdir(exist_ok=True)
            (out_dir / "execution.json").write_text(
                json.dumps(result, indent=2, ensure_ascii=False, default=str), encoding="utf-8"
            )
            print(
                f"    -> {result['status']} in {result.get('duration_seconds', '?')}s, "
                f"tools={len(result.get('tool_calls', []))}",
                flush=True,
            )


def main() -> None:
    asyncio.run(amain())


if __name__ == "__main__":
    main()
