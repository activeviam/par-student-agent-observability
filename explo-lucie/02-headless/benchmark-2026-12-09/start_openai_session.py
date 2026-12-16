"""Start the benchmark Atoti session with an OpenAI LLM for the chat agent.

The OpenAI key is read at runtime from the key file (path in
KEY_FILE); its contents are never printed or logged.

Run: cd benchmark/openai-session && uv run python ../start_openai_session.py
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

import pandas as pd

logging.basicConfig(level=logging.INFO)
_LOGGER = logging.getLogger("benchmark-openai-session")

ROOT = Path(__file__).parent.parent  # Projet/
DATA_DIR = ROOT / "data" / "text2vis" / "parsed"
KEY_FILE = ROOT.parent / "bedrock.txt"  # Cours/Centrale/3A/bedrock.txt


def _load_openai_key() -> str:
    """Extract the OpenAI key from the key file without exposing it."""
    fallback = None
    for line in KEY_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            k, v = line.split("=", 1)
        elif ":" in line:
            k, v = line.split(":", 1)
        else:
            continue
        k, v = k.strip().lower(), v.strip()
        if v.startswith("sk-") or k in ("openai", "openai_key", "openai-api-key"):
            return v
        if k in ("key", "api_key", "apikey") and fallback is None:
            fallback = v
    if fallback:
        return fallback
    raise RuntimeError("no API key found in key file")


def main() -> None:
    os.environ.setdefault("ATOTI_LICENSE", str(ROOT / "license.lic"))
    os.environ.setdefault("ATOTI_HIDE_EULA_MESSAGE", "True")

    import atoti as tt
    from atoti_ai import AiConfig
    from atoti_ai_openai import ChatConfig, ConnectionConfig

    ai = AiConfig(
        connection=ConnectionConfig(api_key=_load_openai_key()),
        chat=ChatConfig(model=os.environ.get("OPENAI_MODEL", "gpt-4.1-mini")),
    )

    session = tt.Session.start(
        tt.SessionConfig(
            port=int(os.environ.get("ATOTI_PORT", "9090")),
            ai=ai,
            security=tt.SecurityConfig(),
        )
    )
    for user in ("anonymousUser", "anonymous", "bench"):
        session.security.individual_roles[user] = {
            "ROLE_USER", "ROLE_ADMIN",
            "dashboard:create", "dashboard:update", "dashboard:delete", "dashboard:move",
        }
    session.security.basic_authentication.credentials["bench"] = "bench-password"

    for csv_file in sorted(DATA_DIR.glob("*.csv")):
        qid = csv_file.stem
        df = pd.read_csv(csv_file)
        df.insert(0, "_row_id", range(len(df)))
        table = session.read_pandas(df, keys={"_row_id"}, table_name=f"Text2Vis_{qid}")
        session.create_cube(table, name=f"Text2Vis_{qid}")
        _LOGGER.info("Loaded cube Text2Vis_%s (%d rows)", qid, len(df))

    print(f"MCP_ENDPOINT={session.url}/mcp", flush=True)
    _LOGGER.info("Session ready at %s (OpenAI model: %s)", session.url, os.environ.get("OPENAI_MODEL", "gpt-4.1-mini"))
    session.wait()


if __name__ == "__main__":
    main()
