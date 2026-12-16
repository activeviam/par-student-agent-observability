
"""Data model for the Text2Vis evaluation benchmark."""

from __future__ import annotations

from pathlib import Path

import atoti as tt
import pandas as pd
from opentelemetry import trace


DATA_DIRECTORY = Path(__file__).parent / "data" / "text2vis" / "parsed"

_TRACER = trace.get_tracer(__name__)


def create_data_model(
    session: tt.Session,
    question_id: int = 903,
) -> tt.Cube:
    """Load one Text2Vis dataset and create its Atoti cube."""

    data_file = DATA_DIRECTORY / f"{question_id}.csv"

    with _TRACER.start_as_current_span("load Text2Vis dataset"):
        df = pd.read_csv(data_file)

        # Add a unique identifier to preserve every row.
        df.insert(0, "_row_id", range(len(df)))

        table = session.read_pandas(
            df,
            keys={"_row_id"},
            table_name=f"Text2Vis_{question_id}",
        )

    with _TRACER.start_as_current_span("create cube"):
        cube = session.create_cube(table)

    return cube
