import asyncio, json, httpx
from frontend_tools import AUTH, TOOLS, FrontendToolExecutor

async def go():
    async with httpx.AsyncClient(headers=AUTH, timeout=300) as client:
        r = await client.post("http://localhost:9090/activeviam/ai/chat/rest/v1/conversation", json={})
        tid = r.json()["conversationId"]
        ex = FrontendToolExecutor()
        messages = [{"role": "user", "content": "Create a dashboard named 'viz-probe' with one page, using the cube Text2Vis_194. Use the createDashboard tool, then confirm with listDashboards. Then say done."}]
        for rnd in range(6):
            pending = []
            async with client.stream("POST", "http://localhost:9090/activeviam/ai/chat/rest/v1",
                json={"threadId": tid, "runId": f"probe-{rnd}", "messages": messages, "tools": TOOLS, "context": [], "state": {}}) as resp:
                async for line in resp.aiter_lines():
                    if not line.startswith("data:"): continue
                    ev = json.loads(line[5:].strip() or "{}")
                    t = ev.get("type", "")
                    if t == "TOOL_CALL_START": pending.append({"id": ev.get("toolCallId"), "name": ev.get("toolCallName"), "args": ""})
                    elif t == "TOOL_CALL_ARGS":
                        for p in pending:
                            if p["id"] == ev.get("toolCallId"): p["args"] += ev.get("delta", "")
                    elif t == "TEXT_MESSAGE_CONTENT": print(ev.get("delta", ""), end="", flush=True)
                    elif t == "RUN_FINISHED": break
            fc = [p for p in pending if p["name"] in {t["name"] for t in TOOLS}]
            print(f"\n[round {rnd}: frontend calls: {[p['name'] for p in fc]}]", flush=True)
            if not fc: break
            msgs = []
            for p in fc:
                args = json.loads(p["args"]) if p["args"] else {}
                res = await ex.execute(p["name"], args)
                print(f"  -> {p['name']} = {res[:150]}", flush=True)
                msgs.append({"role": "tool", "toolCallId": p["id"], "content": res[:20000]})
            messages = messages + msgs

asyncio.run(go())
