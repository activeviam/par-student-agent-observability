"""Atoti session whose only cube holds the data table of one Text2Vis row."""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager

import atoti as tt
import pandas as pd
from atoti_observability import ObservabilityConfig
from atoti_sample.ai import create_ai_config

CUBE_NAME = "Text2Vis"


def parse_table(text: str, /) -> pd.DataFrame:
    """Parse a ``Table Data`` value, which is either a JSON object of columns or comma-separated lines.

    The first column holds the labels, kept as text, and the others are numbers.
    When all the values of a column are percentages, the unit moves to the column name: ``1.58%`` becomes ``1.58``.
    """
    text = text.strip()
    if text.startswith("{"):
        columns = {name: [str(v) for v in values] for name, values in json.loads(text).items()}
    else:
        header, *lines = [line.strip() for line in text.splitlines() if line.strip()]
        names = [name.strip() for name in header.split(",")]
        # Split from the right: the labels can contain commas, such as "Booz Allen Hamilton (McLean, Va.)".
        rows = [[cell.strip() for cell in line.rsplit(",", len(names) - 1)] for line in lines]
        if any(len(row) != len(names) for row in rows):
            raise ValueError(f"Lines without exactly {len(names)} columns: {text!r}")
        columns = {name: [row[i] for row in rows] for i, name in enumerate(names)}

    label, *measures = columns
    data: dict[str, list[str] | list[float]] = {label: columns[label]}
    for name in measures:
        values = columns[name]
        if all(value.endswith("%") for value in values):
            name = f"{name} (%)"
        data[name] = [float(value.removesuffix("%")) for value in values]
    dataframe = pd.DataFrame(data)
    if dataframe[label].duplicated().any():
        raise ValueError(f"Duplicated labels in column {label!r}.")
    return dataframe


def create_cube(session: tt.Session, dataframe: pd.DataFrame, /) -> tt.Cube:
    label, *measures = dataframe.columns
    table = session.read_pandas(
        dataframe, keys={label}, data_types={label: "String"}, table_name=CUBE_NAME
    )
    # One measure per column, with the name of the column, instead of the automatic `.SUM` and `.MEAN`.
    cube = session.create_cube(table, CUBE_NAME, mode="no_measures")
    for name in measures:
        cube.measures[name] = tt.agg.sum(table[name])
    return cube


@contextmanager
def session_with_only_cube(dataframe: pd.DataFrame, /) -> Iterator[tt.Session]:
    """Start a session on a free port. It is separate from the one of `atoti-sample`, which is left untouched."""
    ai = create_ai_config()
    if ai is None:
        raise RuntimeError("The AWS credentials are not set: pass the .env file to uv.")
    config = tt.SessionConfig(
        ai=ai,
        java_options=["-Xmx1g"],
        observability=ObservabilityConfig(server_service_name="atoti-evaluation-server"),
    )
    with tt.Session.start(config) as session:
        create_cube(session, dataframe)
        if set(session.cubes) != {CUBE_NAME}:
            raise RuntimeError(f"Unexpected cubes: {sorted(session.cubes)}")
        yield session
