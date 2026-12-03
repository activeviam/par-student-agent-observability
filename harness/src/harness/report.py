"""Évaluer les observations d'un run et écrire results.json (pour les machines) et report.md (pour les humains)."""

import json
import math
import statistics
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path

from .evaluators import evaluate, outcome
from .observation import Observation
from .scenario import Scenario


def wilson_interval(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Intervalle de confiance à 95 % d'un taux de réussite, fiable même avec peu d'essais."""
    if n == 0:
        return (0.0, 1.0)
    p = successes / n
    center = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, center - half), min(1.0, center + half))


def evaluate_run(run_dir: Path, scenarios: list[Scenario]) -> list[dict]:
    """Relit chaque observation.json du run et lui applique les évaluateurs."""
    by_id = {s.id: s for s in scenarios}
    results = []
    for obs_path in sorted(Path(run_dir).glob("*/rep-*/observation.json")):
        obs = Observation.load(obs_path)
        scenario = by_id.get(obs.scenario_id)
        if scenario is None:
            print(f"  (ignoré : scénario {obs.scenario_id} introuvable dans scenarios/)")
            continue
        checks = evaluate(scenario, obs)
        after = obs.widget_after
        results.append({
            "scenario_id": obs.scenario_id,
            "repetition": obs.repetition,
            "tags": scenario.tags,
            "outcome": outcome(obs, checks),
            "checks": [asdict(c) for c in checks],
            "answer_text": obs.answer_text,
            "widget_type": after.widget_type if after else None,
            "measures": after.measures if after else [],
            "levels": after.levels if after else [],
            "duration_s": obs.duration_s,
            "reported_duration_s": obs.reported_duration_s,
            "tools_ms": obs.tools_ms,
            "harness_error": obs.harness_error,
            "folder": obs_path.parent.relative_to(run_dir).as_posix(),
        })
    return results


def write_results(run_dir: Path, results: list[dict]) -> Path:
    path = Path(run_dir) / "results.json"
    path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def write_report(run_dir: Path, results: list[dict], meta: dict) -> Path:
    lines = [f"# Rapport du run {Path(run_dir).name}", ""]
    lines += [f"- {key} : `{value}`" for key, value in meta.items()]
    lines += ["", "## Résumé", "", "| Issue | Runs |", "| --- | --- |"]
    counts = defaultdict(int)
    for r in results:
        counts[r["outcome"]] += 1
    for name in ("pass", "fail", "app_error", "harness_error"):
        lines.append(f"| {name} | {counts[name]} |")

    lines += [
        "",
        "## Par scénario",
        "",
        "Le taux de réussite ne compte que les runs où l'agent a vraiment répondu (pass + fail) ;",
        "les erreurs de l'application et du harnais sont comptées à part.",
        "",
        "| Scénario | Catégorie | Réussite | IC 95 % | Tous réussis | Erreurs app | Erreurs harnais | Durée médiane (s) |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    by_scenario = defaultdict(list)
    for r in results:
        by_scenario[r["scenario_id"]].append(r)
    for scenario_id, runs in sorted(by_scenario.items()):
        passed = sum(r["outcome"] == "pass" for r in runs)
        valid = sum(r["outcome"] in ("pass", "fail") for r in runs)
        low, high = wilson_interval(passed, valid)
        durations = [r["duration_s"] for r in runs if r["duration_s"] is not None]
        median = f"{statistics.median(durations):.1f}" if durations else "-"
        lines.append(
            f"| {scenario_id} | {runs[0]['tags'].get('category', '-')} | {passed}/{valid} "
            f"| {low:.0%} – {high:.0%} | {'oui' if passed == len(runs) else 'non'} "
            f"| {sum(r['outcome'] == 'app_error' for r in runs)} "
            f"| {sum(r['outcome'] == 'harness_error' for r in runs)} | {median} |"
        )

    failures = [r for r in results if r["outcome"] != "pass"]
    lines += ["", "## Détail des runs non réussis", ""]
    if not failures:
        lines.append("Aucun : tous les runs sont réussis.")
    for r in failures:
        lines += ["", f"### {r['scenario_id']} · essai {r['repetition']} · {r['outcome']}", ""]
        if r["harness_error"]:
            lines.append(f"- Erreur du harnais : `{r['harness_error']}`")
        for c in r["checks"]:
            if c["status"] == "fail":
                lines.append(f"- **{c['name']}** en échec : {c['detail']}")
        answer = " ".join(r["answer_text"].split())
        if answer:
            lines.append(f"- Réponse de l'agent : « {answer[:300]}{'…' if len(answer) > 300 else ''} »")
        lines.append(f"- Capture d'écran : [{r['folder']}/screenshot.png]({r['folder']}/screenshot.png)")

    path = Path(run_dir) / "report.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
