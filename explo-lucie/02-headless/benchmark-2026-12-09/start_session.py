"""Start an Atoti session exposing the Atoti MCP server ({session.url}/mcp).

Loads every Text2Vis sample dataset as its own cube (Text2Vis_<id>) so the
benchmark can point the agent at the right cube for each question.

Run with the atoti-sample venv:
    cd ../par-student-agent-observability/atoti-sample
    uv run --env-file .env python ../../benchmark/start_session.py
"""

from __future__ import annotations

import logging
import os
from pathlib import Path

import pandas as pd

logging.basicConfig(level=logging.INFO)
_LOGGER = logging.getLogger("benchmark-session")

DATA_DIR = Path(__file__).parent.parent / "data" / "text2vis" / "parsed"


def _ai_config():
    """Bedrock AI config from the environment (enables both chat and the MCP server)."""
    from atoti_ai import AiConfig

    if {"AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"} <= os.environ.keys():
        from atoti_ai_amazon_bedrock import ChatConfig, ConnectionConfig

        return AiConfig(
            connection=ConnectionConfig(
                aws_access_key=os.environ["AWS_ACCESS_KEY_ID"],
                aws_secret_key=os.environ["AWS_SECRET_ACCESS_KEY"],
                aws_session_token=os.environ.get("AWS_SESSION_TOKEN") or None,
                aws_region=os.environ.get("AWS_REGION", "eu-west-3"),
            ),
            chat=ChatConfig(model=os.environ.get("BEDROCK_MODEL", "eu.anthropic.claude-sonnet-4-6")),
        )
    # An empty AiConfig is enough to expose the MCP server; no LLM needed server-side.
    return AiConfig()


def main() -> None:
    import atoti as tt

    session = tt.Session.start(
        tt.SessionConfig(
            port=int(os.environ.get("ATOTI_PORT", "9090")),
            ai=_ai_config(),
            # Enable the security system at startup so basic-auth credentials
            # and role grants can be registered right after.
            security=tt.SecurityConfig(),
        )
    )

    # Grant the anonymous dev user and a basic-auth bench user the roles the
    # MCP content write tools check (dashboard:create/update/delete/move),
    # so a headless client gets the full tool surface.
    for user in ("anonymousUser", "anonymous", "bench"):
        session.security.individual_roles[user] = {
            "ROLE_USER",
            "ROLE_ADMIN",
            "dashboard:create",
            "dashboard:update",
            "dashboard:delete",
            "dashboard:move",
        }
    session.security.basic_authentication.credentials["bench"] = "bench-password"

    for csv_file in sorted(DATA_DIR.glob("*.csv")):
        question_id = csv_file.stem
        df = pd.read_csv(csv_file)
        df.insert(0, "_row_id", range(len(df)))
        table = session.read_pandas(
            df, keys={"_row_id"}, table_name=f"Text2Vis_{question_id}"
        )
        session.create_cube(table, name=f"Text2Vis_{question_id}")
        _LOGGER.info("Loaded cube Text2Vis_%s (%d rows)", question_id, len(df))

    _LOGGER.info("Session ready at %s -- MCP endpoint: %s/mcp", session.url, session.url)
    print(f"MCP_ENDPOINT={session.url}/mcp", flush=True)
    session.wait()


if __name__ == "__main__":
    main()
