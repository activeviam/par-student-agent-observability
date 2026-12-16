# Benchmark findings — Atoti agent evaluation (atoti 6.2.4, Text2Vis sample of 10)

Date: 2026-12-09. Harness: `benchmark/` (session `start_session.py` with 10
`Text2Vis_<id>` cubes; MCP endpoint `http://localhost:9090/mcp`; chat agent via
AG-UI `/activeviam/ai/chat/rest/v1`).

## Setup verified

- atoti 6.2.4 (main's dependency bump) exposes the MCP server at `/mcp`
  (Streamable HTTP): 10 tools = `discoverCube`, `runMdxQuery`,
  `runAutoExplain`, `findAutoExplainResults`, `removeAutoExplainResult`,
  `retrieveOneCalculatedMember` + dashboard **read** tools (`listDashboards`,
  `queryDashboards`, `getDashboardSchema`, `getDashboardUrl`).
- New vs `tool-list.md`: `discoverCube` consolidates the old granular
  `getAvailable*`/`getCubeContext` tools; `removeAutoExplainResult`,
  `retrieveOneCalculatedMember`, and chat-side `getConnectedServers` are new.
- Dashboard **write** tools (`createDashboard`, `updateDashboard`, …) exist
  server-side but are permission-gated (`dashboard:create`) on `/mcp`; they
  are executable via the content REST API (`/activeviam/content/rest/v8/files`,
  PUT with `?path=`, POST for reads) as a user with admin roles.
- `setWidgetFields` and the other dataviz tools are **frontend-only** (atoti-ui
  AG-UI tools); they are not callable via `/mcp` or headless chat without
  passing them in the run's `tools` array.
- Headless chat via AG-UI runs the **same agent** as the app chat bar.

## Results across the three interfaces

| ID | expected | raw MCP loop | chat (no frontend tools) | chat + full frontend tools |
|---|---|---|---|---|
| 46 | 3 | unanswerable ✓ | unanswerable ✓ | unanswerable ✓ (no viz) |
| 89 | No | ✓ | ✓ | ✓ (viz failed) |
| 194 | 6562 | ✓ | ✓ | ✓; 1 empty dashboard persisted |
| 681 | 7 | ✓ | ✓ | ✓ (viz failed) |
| 768 | 5 | ✓ (by hand) | ✓ (by hand) | ✓ (viz failed) |
| 856 | 87.33 | ✓ (by hand) | ✓ (by hand) | ✓ (viz failed) |
| 903 | 473 | ✓ | ✓ | ✓ (viz failed) |
| 1138 | Univ. D, 21.625 | ✗ Univ. C | ✗ Univ. C | ✗ |
| 1174 | 0.8339 | ✓ | ✓ | ✓ (viz failed) |
| 1671 | trends | partial | partial | partial (viz failed) |

Raw data: `results_mcp/`, `results_chat/`, `results_ui_agent/`.

## Key findings

1. **MCP is a faithful headless substitute for the chat bar** for answers:
   identical correctness with and without the UI. The UI adds only the
   frontend AG-UI tools, which matter for visualization, not for answers.
2. **Visualization fails on every question in every mode** (0–1/10, and the
   one persisted dashboard was empty). With the full frontend tool surface
   available, the failure is no longer missing tools but the agent **not
   emitting schema-valid dashboard JSON** with a configured widget mapping
   (`pages` as list vs object, empty `content`; `createDashboard` rejected by
   schema validation after retries).
3. **Question types most likely to fail**:
   - any question whose expected output is a chart (fails at the viz step);
   - questions needing data not in the cube (46) or computed series
     (768, 856 — answered as text/math only, never charted);
   - distribution/mode analysis (1138 — wrong answer in all modes).
4. Practical notes: enabling `SecurityConfig` requires auth on `/mcp` and
   `/chat` (local `bench` basic-auth user used); each AG-UI frontend-tool round
   costs a ~60 s server-side wait, so full runs take 200–600 s/question.
