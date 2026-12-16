"""Frontend tool definitions + headless executor for the Atoti chat agent.

Mirrors the AG-UI frontend tools that atoti-ui registers when a user opens the
app (see tool-list.md): content tools (createDashboard, updateDashboard, ...)
executed against the content REST API, and dashboard/widget tools
(addWidget, setWidgetFields, ...) executed against a local "active dashboard"
JSON, exactly like the UI's in-memory dashboard state.
"""

from __future__ import annotations

import base64
import json
import re
from typing import Any

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

BASE = "http://localhost:9090"
CONTENT = f"{BASE}/activeviam/content/rest/v8/files"
AUTH = {"Authorization": "Basic " + base64.b64encode(b"bench:bench-password").decode()}

# ---------------------------------------------------------------- tool schemas

WIDGET_REF = {
    "type": "object",
    "properties": {"pageKey": {"type": "string"}, "leafKey": {"type": "string"}},
    "required": ["pageKey", "leafKey"],
}

TOOLS: list[dict] = [
    {"name": "createDashboard", "description": "Save a new dashboard. Returns {dashboardId}.",
     "parameters": {"type": "object", "properties": {
         "dashboard": {"type": "object", "description": "Dashboard JSON matching getDashboardSchema."},
         "pathToParentFolder": {"type": "array", "items": {"type": "string"}}},
         "required": ["dashboard", "pathToParentFolder"]}},
    {"name": "updateDashboard", "description": "Apply a JSON Patch (RFC 6902) to a saved dashboard.",
     "parameters": {"type": "object", "properties": {
         "dashboardId": {"type": "string"}, "patch": {"type": "array"}},
         "required": ["dashboardId", "patch"]}},
    {"name": "deleteDashboard", "description": "Delete a dashboard.",
     "parameters": {"type": "object", "properties": {"dashboardId": {"type": "string"}}, "required": ["dashboardId"]}},
    {"name": "listDashboards", "description": "Tree of folders and dashboards under a folder.",
     "parameters": {"type": "object", "properties": {
         "pathToFolder": {"type": "array", "items": {"type": "string"}}, "maxDepth": {"type": "integer"}},
         "required": ["pathToFolder", "maxDepth"]}},
    {"name": "queryDashboards", "description": "Read the entries/nodes of dashboards under a folder.",
     "parameters": {"type": "object", "properties": {
         "pathToFolder": {"type": "array", "items": {"type": "string"}},
         "entryFilter": {"type": "string"}, "selector": {"type": "string"}},
         "required": ["pathToFolder"]}},
    {"name": "getDashboardSchema", "description": "JSON Schema of a dashboard.",
     "parameters": {"type": "object", "properties": {}}},
    {"name": "getDashboardUrl", "description": "URL of a dashboard.",
     "parameters": {"type": "object", "properties": {
         "dashboardId": {"type": "string"}, "pageKey": {"type": "string"}}, "required": ["dashboardId"]}},
    {"name": "queryActiveDashboard", "description": "Read the active (possibly unsaved) dashboard, selected nodes included.",
     "parameters": {"type": "object", "properties": {"selector": {"type": "string"}}}},
    {"name": "updateActiveDashboard", "description": "Apply a JSON Patch to the active dashboard (not saved).",
     "parameters": {"type": "object", "properties": {"patch": {"type": "array"}}, "required": ["patch"]}},
    {"name": "addWidget", "description": "Add a widget to a page of the active dashboard, next to an existing widget.",
     "parameters": {"type": "object", "properties": {
         "pageKey": {"type": "string"}, "widget": {"type": "object"},
         "widgets": {"type": "array", "items": WIDGET_REF},
         "referenceWidget": {"type": "object"}, "side": {"type": "string", "enum": ["left", "right", "top", "bottom"]}},
         "required": ["widget"]}},
    {"name": "addPage", "description": "Add a page to the active dashboard.",
     "parameters": {"type": "object", "properties": {"name": {"type": "string"}}}},
    {"name": "setActivePage", "description": "Change the active page.",
     "parameters": {"type": "object", "properties": {"pageKey": {"type": "string"}}, "required": ["pageKey"]}},
    {"name": "renameWidget", "description": "Rename a widget.",
     "parameters": {"type": "object", "properties": {
         "widgets": {"type": "array", "items": WIDGET_REF}, "name": {"type": "string"}},
         "required": ["widgets", "name"]}},
    {"name": "getWidgetFields", "description": "Read the field mapping of dataviz widgets.",
     "parameters": {"type": "object", "properties": {"widgets": {"type": "array", "items": WIDGET_REF}}, "required": ["widgets"]}},
    {"name": "setWidgetFields", "description": "Set the field mapping (axes/measures) of dataviz widgets.",
     "parameters": {"type": "object", "properties": {
         "widgets": {"type": "array", "items": WIDGET_REF}, "mapping": {"type": "object"}},
         "required": ["widgets", "mapping"]}},
    {"name": "switchWidget", "description": "Change the type (plugin) of widgets.",
     "parameters": {"type": "object", "properties": {
         "widgets": {"type": "array", "items": WIDGET_REF}, "widgetType": {"type": "string"}},
         "required": ["widgets", "widgetType"]}},
    {"name": "getWidgetData", "description": "Data of the widgets (CSV), from their query and mapping.",
     "parameters": {"type": "object", "properties": {"widgets": {"type": "array", "items": WIDGET_REF}}, "required": ["widgets"]}},
    {"name": "getWidgetStatus", "description": "Whether widgets are ok, loading or in error.",
     "parameters": {"type": "object", "properties": {"widgets": {"type": "array", "items": WIDGET_REF}}, "required": ["widgets"]}},
    {"name": "getCube", "description": "Cube queried by widgets.",
     "parameters": {"type": "object", "properties": {"widgets": {"type": "array", "items": WIDGET_REF}}, "required": ["widgets"]}},
    {"name": "setCube", "description": "Change the cube queried by widgets.",
     "parameters": {"type": "object", "properties": {
         "widgets": {"type": "array", "items": WIDGET_REF}, "cube": {"type": "string"}},
         "required": ["widgets", "cube"]}},
    {"name": "setFilters", "description": "Set filters on the active dashboard / widgets.",
     "parameters": {"type": "object", "properties": {
         "filters": {"type": "object"}, "scope": {"type": "string"},
         "widgets": {"type": "array", "items": WIDGET_REF}}}},
    {"name": "getFilters", "description": "Read filters by scope.",
     "parameters": {"type": "object", "properties": {"scope": {"type": "string"}, "widgets": {"type": "array", "items": WIDGET_REF}}}},
    {"name": "defineCalculatedMember", "description": "Define a calculated member limited to the widgets' queries.",
     "parameters": {"type": "object", "properties": {
         "widgets": {"type": "array", "items": WIDGET_REF}, "name": {"type": "string"}, "mdx": {"type": "string"}},
         "required": ["widgets", "name", "mdx"]}},
    {"name": "findFieldInDashboard", "description": "Find widgets using a measure/hierarchy/level.",
     "parameters": {"type": "object", "properties": {"field": {"type": "string"}}, "required": ["field"]}},
]

TOOL_NAMES = {t["name"] for t in TOOLS}

# ---------------------------------------------------------------- json patch

def _unescape(p: str) -> str:
    return p.replace("~1", "/").replace("~0", "~")


def apply_patch(doc: Any, patch: list[dict]) -> Any:
    import copy
    doc = copy.deepcopy(doc)
    for op in patch:
        parts = [_unescape(p) for p in op["path"].split("/")[1:]]
        target = doc
        for p in parts[:-1]:
            target = target[p] if isinstance(target, dict) else target[int(p)]
        last = parts[-1] if parts else ""
        o = op["op"]
        if o == "add":
            if isinstance(target, dict):
                target[last] = op["value"]
            else:
                target.insert(int(last), op["value"])
        elif o == "replace":
            if isinstance(target, dict):
                target[last] = op["value"]
            else:
                target[int(last)] = op["value"]
        elif o == "remove":
            if isinstance(target, dict):
                target.pop(last, None)
            else:
                del target[int(last)]
        elif o == "move":
            src = [_unescape(p) for p in op["from"].split("/")[1:]]
            t = doc
            for p in src[:-1]:
                t = t[p] if isinstance(t, dict) else t[int(p)]
            val = t.pop(src[-1]) if isinstance(t, dict) else t.pop(int(src[-1]))
            if o == "move":
                if isinstance(target, dict):
                    target[last] = val
                else:
                    target.insert(int(last), val)
        elif o == "copy":
            src = [_unescape(p) for p in op["from"].split("/")[1:]]
            t = doc
            for p in src[:-1]:
                t = t[p] if isinstance(t, dict) else t[int(p)]
            val = t[src[-1]] if isinstance(t, dict) else t[int(src[-1])]
            if isinstance(target, dict):
                target[last] = val
            else:
                target.insert(int(last), val)
    return doc

# ---------------------------------------------------------------- executor

class FrontendToolExecutor:
    """Executes the AG-UI frontend tools like atoti-ui would."""

    def __init__(self):
        self.http = httpx.AsyncClient(timeout=60, headers=AUTH)
        # Local "active dashboard" state, like the UI's unsaved dashboard.
        self.active_dashboard: dict | None = None
        self.active_page: str | None = None
        self.saved: dict[str, dict] = {}  # dashboardId -> dashboard JSON

    async def _mcp(self, name: str, args: dict) -> str:
        async with httpx.AsyncClient(timeout=120, headers=AUTH) as hc:
            async with streamable_http_client(f"{BASE}/mcp", http_client=hc) as (r, w):
                async with ClientSession(r, w) as s:
                    await s.initialize()
                    res = await s.call_tool(name, args)
                    return "".join(c.text for c in res.content if hasattr(c, "text"))

    async def _validate_dashboard(self, dash: dict) -> str | None:
        """Return None if `dash` matches the server dashboard schema, else the error."""
        import jsonschema
        schema_txt = await self._mcp("getDashboardSchema", {})
        schema = json.loads(schema_txt)
        try:
            jsonschema.validate(dash, schema)
            return None
        except Exception as e:  # noqa: BLE001
            return str(e)

    # content REST helpers
    async def _put_file(self, path: str, content: str) -> None:
        r = await self.http.put(CONTENT, params={"path": path},
                                json={"content": content, "overwrite": True, "recursive": True})
        r.raise_for_status()

    async def _get_file(self, path: str) -> str:
        r = await self.http.post(CONTENT, json={"paths": [path], "withContent": True})
        r.raise_for_status()
        data = r.json()
        entry = data.get("entries", [{}])[0] if isinstance(data, dict) else {}
        return entry.get("content", "")

    async def _delete_file(self, path: str) -> None:
        r = await self.http.request("DELETE", CONTENT, params={"path": path})
        r.raise_for_status()

    # widget helpers on the active dashboard
    def _widget(self, page_key: str, leaf_key: str) -> dict:
        return self.active_dashboard["pages"][page_key]["content"][leaf_key]

    def _mdx_for_widget(self, w: dict) -> str:
        cube = w.get("cube", "")
        mapping = w.get("mapping", {})
        rows = mapping.get("xAxis") or mapping.get("rows") or mapping.get("sliceBy") or []
        cols = mapping.get("splitBy") or mapping.get("stackBy") or mapping.get("columns") or []
        values = mapping.get("values") or mapping.get("measures") or []
        axes = [a for a in [*rows, *cols] if a]
        mdx = f"SELECT\n  {{ {', '.join(axes)} }} ON ROWS,\n  {{ {', '.join(values)} }} ON COLUMNS\nFROM [{cube}]" if cube else ""
        return mdx

    async def execute(self, name: str, args: dict) -> str:
        try:
            return await self._dispatch(name, args)
        except Exception as e:  # noqa: BLE001
            return f"[tool error] {name}: {type(e).__name__}: {e}"

    async def _dispatch(self, name: str, args: dict) -> str:
        # --- content tools (persisted via content REST, like the UI) ---
        if name == "createDashboard":
            dash = args["dashboard"]
            # Validate against the real dashboard schema, like the content tools do.
            err = await self._validate_dashboard(dash)
            if err is not None:
                return (f"[tool error] createDashboard: dashboard does not match the schema "
                        f"returned by getDashboardSchema: {err}. Fix the JSON and retry.")
            dash_id = re.sub(r"[^a-zA-Z0-9_-]", "-", dash.get("name", "dashboard")).strip("-") or "dashboard"
            await self._put_file(f"/ui/dashboards/content/{dash_id}", json.dumps(dash))
            await self._put_file(f"/ui/dashboards/structure/{dash_id}/{dash_id}_metadata",
                                 json.dumps({"name": dash.get("name", dash_id), "isFolder": False}))
            self.saved[dash_id] = dash
            self.active_dashboard = dash
            self.active_page = dash.get("pagesOrder", [None])[0]
            return json.dumps({"dashboardId": dash_id})
        if name == "updateDashboard":
            dash_id = args["dashboardId"]
            current = self.saved.get(dash_id)
            if current is None:
                current = json.loads(await self._get_file(f"/ui/dashboards/content/{dash_id}"))
            updated = apply_patch(current, args["patch"])
            # v2: validate patched dashboard like the content server would.
            err = await self._validate_dashboard(updated)
            if err is not None:
                return (f"[tool error] updateDashboard: patched dashboard does not match the schema "
                        f"returned by getDashboardSchema: {err}. Fix the patch and retry.")
            await self._put_file(f"/ui/dashboards/content/{dash_id}", json.dumps(updated))
            self.saved[dash_id] = updated
            if self.active_dashboard is not None and self.active_dashboard.get("name") == updated.get("name"):
                self.active_dashboard = updated
            return json.dumps({"dashboardId": dash_id, "ok": True})
        if name == "deleteDashboard":
            dash_id = args["dashboardId"]
            await self._delete_file(f"/ui/dashboards/content/{dash_id}")
            await self._delete_file(f"/ui/dashboards/structure/{dash_id}")
            self.saved.pop(dash_id, None)
            return json.dumps({"deleted": dash_id})
        if name in ("listDashboards", "queryDashboards", "getDashboardSchema", "getDashboardUrl"):
            return await self._mcp(name, args)
        # --- frontend tools on the active dashboard ---
        if name == "queryActiveDashboard":
            return json.dumps(self.active_dashboard)
        if name == "updateActiveDashboard":
            self.active_dashboard = apply_patch(self.active_dashboard, args["patch"])
            return json.dumps(self.active_dashboard)
        if name == "addPage":
            key = f"p-{len(self.active_dashboard.get('pages', {}))}"
            self.active_dashboard.setdefault("pages", {})[key] = {
                "name": args.get("name", key), "content": {},
                "layout": {"children": [], "direction": "row"}}
            self.active_dashboard.setdefault("pagesOrder", []).append(key)
            self.active_page = key
            return json.dumps({"pageKey": key})
        if name == "setActivePage":
            self.active_page = args["pageKey"]
            return json.dumps({"pageKey": self.active_page})
        if name == "addWidget":
            # v2: accept the dashboard-level {widgets: [{pageKey, leafKey}]} form too.
            page_key = args.get("pageKey") or (args.get("widgets") or [{}])[0].get("pageKey")
            if not page_key:
                return "[tool error] addWidget: missing pageKey (or widgets[0].pageKey)"
            page = self.active_dashboard["pages"].setdefault(page_key, {"name": page_key, "content": {}, "layout": {"children": [], "direction": "row"}})
            w = args["widget"]
            key = w.get("widgetKey") or f"w-{len(page['content'])}"
            w.setdefault("widgetKey", key)
            page["content"][key] = w
            page["layout"]["children"].append({"key": key} if isinstance(page["layout"]["children"], list) else key)
            return json.dumps({"leafKey": key, "pageKey": page_key})
        if name in ("getWidgetFields", "getWidgetData", "getWidgetStatus", "getCube", "renameWidget", "setWidgetFields", "switchWidget", "setCube", "setFilters", "getFilters", "defineCalculatedMember"):
            out = {}
            for ref in args.get("widgets", []):
                w = self._widget(ref["pageKey"], ref["leafKey"])
                if name == "getWidgetFields":
                    out[ref["leafKey"]] = w.get("mapping", {})
                elif name == "setWidgetFields":
                    w["mapping"] = args["mapping"]
                    out[ref["leafKey"]] = w["mapping"]
                elif name == "switchWidget":
                    w["plugin"] = args["widgetType"]
                    out[ref["leafKey"]] = w["plugin"]
                elif name == "getCube":
                    out[ref["leafKey"]] = w.get("cube", "")
                elif name == "setCube":
                    w["cube"] = args["cube"]
                    out[ref["leafKey"]] = w["cube"]
                elif name == "renameWidget":
                    w["title"] = args["name"]
                    out[ref["leafKey"]] = w["title"]
                elif name == "getWidgetStatus":
                    out[ref["leafKey"]] = "ok"
                elif name == "getWidgetData":
                    mdx = self._mdx_for_widget(w)
                    out[ref["leafKey"]] = await self._mcp("runMdxQuery", {"mdx": mdx}) if mdx else "no cube"
                elif name == "setFilters":
                    w["filters"] = args.get("filters", {})
                    out[ref["leafKey"]] = w.get("filters")
                elif name == "getFilters":
                    out[ref["leafKey"]] = w.get("filters", {})
                elif name == "defineCalculatedMember":
                    w.setdefault("calculatedMembers", {})[args["name"]] = args["mdx"]
                    out[ref["leafKey"]] = args["name"]
            return json.dumps(out)
        if name == "findFieldInDashboard":
            found = []
            for pk, page in (self.active_dashboard or {}).get("pages", {}).items():
                for lk, w in page.get("content", {}).items():
                    if args["field"] in json.dumps(w.get("mapping", {})):
                        found.append({"pageKey": pk, "leafKey": lk})
            return json.dumps(found)
        return f"[tool error] unknown frontend tool {name}"
