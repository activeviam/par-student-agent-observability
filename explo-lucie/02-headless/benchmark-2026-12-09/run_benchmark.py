"""Text2Vis benchmark driving the Atoti MCP server with an external LLM agent.

For each sampled Text2Vis question, runs an agent loop (Amazon Bedrock + the
tools exposed at {session.url}/mcp) and records the full transcript plus an
execution summary under results_mcp/<question_id>/.

Usage:
    uv run python run_benchmark.py [question_id ...] [--mcp-url http://localhost:9090/mcp]
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from pathlib import Path

import boto3
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.types import PaginatedRequestParams

ROOT = Path(__file__).parent.parent
QUESTIONS_FILE = ROOT / "data" / "text2vis_test2_sample.json"
ENV_FILE = ROOT / "par-student-agent-observability" / "atoti-sample" / ".env"
RESULTS_DIR = Path(__file__).parent / "results_mcp"

MAX_ITERATIONS = 25


def load_env() -> dict:
    env = {}
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def load_questions() -> list[dict]:
    return json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))


def to_bedrock_tools(mcp_tools) -> list[dict]:
    return [
        {
            "toolSpec": {
                "name": t.name,
                "description": (t.description or "")[:1024],
                "inputSchema": {"json": t.input_schema},
            }
        }
        for t in mcp_tools
    ]


async def call_mcp(session: ClientSession, name: str, args: dict) -> str:
    try:
        result = await session.call_tool(name, args)
        parts = []
        for c in result.content:
            parts.append(getattr(c, "text", str(c)))
        text = "\n".join(parts)
        if getattr(result, "isError", None) or getattr(result, "is_error", False):
            text = f"[tool error] {text}"
        return text[:20000]
    except Exception as e:  # noqa: BLE001
        return f"[mcp call failed: {type(e).__name__}: {e}]"


SYSTEM_PROMPT = """You are an analytics agent connected to an Atoti server through its MCP tools.
You answer questions about the data using ONLY the tools you are given.

For each user question:
1. Explore the relevant cube with discoverCube (start with part=CUBES, then DIMENSIONS/LEVELS/MEASURES).
2. Answer the question precisely with runMdxQuery.
3. If the question asks for a visualization/chart/dashboard, create the best possible \
visualization with the tools you have. If no tool lets you create a dashboard or widget, \
say so explicitly and describe exactly what is missing.
4. Finish with a short final answer to the user, and a line starting with "VERIFICATION:" \
stating what you created/verified (e.g. dashboard id, widget, or "no visualization tool available").
"""


async def run_question(bedrock, model: str, mcp_url: str, q: dict) -> dict:
    question_id = q["ID"]
    cube = f"Text2Vis_{question_id}"
    user_msg = (
        f"The relevant cube is `{cube}`.\n\n"
        f"Question: {q['Question']}\n\n"
        f"Expected chart type (reference): {q.get('Chart Type', '')}."
    )

    transcript = {"question_id": question_id, "question": q["Question"], "cube": cube, "turns": []}
    start = time.time()

    async with streamable_http_client(mcp_url) as (read, write):
        async with ClientSession(read, write) as mcp:
            await mcp.initialize()
            tools, cursor = [], None
            while True:
                page = await mcp.list_tools(params=PaginatedRequestParams(cursor=cursor) if cursor else None)
                tools.extend(page.tools)
                cursor = page.next_cursor
                if not cursor:
                    break

            messages = [{"role": "user", "content": [{"text": user_msg}]}]
            tool_config = {"tools": to_bedrock_tools(tools)}
            n_tool_calls = 0
            final_text = ""

            for iteration in range(MAX_ITERATIONS):
                response = bedrock.converse(
                    modelId=model,
                    system=[{"text": SYSTEM_PROMPT}],
                    messages=messages,
                    toolConfig=tool_config,
                )
                out_msg = response["output"]["message"]
                messages.append(out_msg)
                turn = {"iteration": iteration, "assistant": [], "tool_results": []}

                tool_uses = [b["toolUse"] for b in out_msg["content"] if "toolUse" in b]
                texts = [b["text"] for b in out_msg["content"] if "text" in b]
                turn["assistant"] = texts
                final_text = " ".join(texts)

                if not tool_uses:
                    break
                n_tool_calls += len(tool_uses)
                tool_results = []
                for tu in tool_uses:
                    turn["assistant"].append(f"TOOL_CALL {tu['name']} {json.dumps(tu['input'])[:500]}")
                    res = await call_mcp(mcp, tu["name"], tu["input"])
                    tool_results.append(
                        {"toolResult": {"toolUseId": tu["toolUseId"], "content": [{"text": res}]}}
                    )
                    turn["tool_results"].append(f"{tu['name']} -> {res[:800]}")
                messages.append({"role": "user", "content": tool_results})
                transcript["turns"].append(turn)

    # Post-run verification via MCP: did the agent leave any dashboard behind?
    verification = {}
    try:
        async with streamable_http_client(mcp_url) as (read, write):
            async with ClientSession(read, write) as mcp:
                await mcp.initialize()
                dash = await call_mcp(mcp, "listDashboards", {"pathToFolder": [], "maxDepth": 3})
                verification["listDashboards"] = dash[:3000]
    except Exception as e:  # noqa: BLE001
        verification["error"] = str(e)

    return {
        "question_id": question_id,
        "status": "success",
        "duration_seconds": round(time.time() - start, 1),
        "iterations": len(transcript["turns"]) + 1,
        "tool_calls": n_tool_calls,
        "final_answer": final_text[:2000],
        "verification": verification,
        "transcript": transcript,
    }


async def amain() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    mcp_url = "http://localhost:9090/mcp"
    if "--mcp-url" in sys.argv:
        mcp_url = sys.argv[sys.argv.index("--mcp-url") + 1]

    env = load_env()
    model = env.get("BEDROCK_MODEL", "eu.anthropic.claude-sonnet-4-6")
    bedrock = boto3.client(
        "bedrock-runtime",
        region_name=env.get("AWS_REGION", "eu-west-3"),
        aws_access_key_id=env["AWS_ACCESS_KEY_ID"],
        aws_secret_access_key=env["AWS_SECRET_ACCESS_KEY"],
        aws_session_token=env.get("AWS_SESSION_TOKEN") or None,
    )

    questions = load_questions()
    if args:
        wanted = {int(a) for a in args}
        questions = [q for q in questions if q["ID"] in wanted]

    RESULTS_DIR.mkdir(exist_ok=True)
    for q in questions:
        print(f"=== Question {q['ID']} ({q.get('complexity')}/{q.get('domain')}): {q['Question'][:80]}...", flush=True)
        try:
            result = await run_question(bedrock, model, mcp_url, q)
        except Exception as e:  # noqa: BLE001
            result = {"question_id": q["ID"], "status": f"error: {type(e).__name__}: {e}"}
        out_dir = RESULTS_DIR / str(q["ID"])
        out_dir.mkdir(exist_ok=True)
        (out_dir / "execution.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
        print(f"    -> {result['status']} in {result.get('duration_seconds', '?')}s, {result.get('tool_calls', 0)} tool calls", flush=True)


def main() -> None:
    asyncio.run(amain())


if __name__ == "__main__":
    main()
