from pathlib import Path

import pytest

from harness.scenario import FieldExpectation, load_scenario, load_scenarios


def test_all_scenarios_load():
    scenarios = load_scenarios()
    assert scenarios, "aucun scénario trouvé dans scenarios/"
    for s in scenarios:
        assert s.prompt.strip()
        assert s.repetitions >= 1


@pytest.mark.parametrize(
    ("mode", "actual", "ok"),
    [
        ("exact", ["Amount.SUM"], True),
        ("exact", ["Amount.SUM", "Margin"], False),
        ("includes", ["Amount.SUM", "Margin"], True),
        ("includes", ["Margin"], False),
        ("any_of", ["Margin", "Quantity.SUM"], True),
        ("any_of", ["Margin"], False),
    ],
)
def test_field_expectation_modes(mode, actual, ok):
    expectation = FieldExpectation(mode=mode, values=["Amount.SUM", "Quantity.SUM"] if mode == "any_of" else ["Amount.SUM"])
    assert expectation.matches(actual) is ok


def test_invalid_mode_is_rejected(tmp_path: Path):
    path = tmp_path / "bad.yaml"
    path.write_text(
        "id: bad\nprompt: x\nexpected:\n  behaviour: chart\n  measures: {equals: [A]}\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="mode"):
        load_scenario(path)
