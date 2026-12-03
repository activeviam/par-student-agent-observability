"""Ligne de commande : `harness list | run | evaluate | inspect`.

    uv run harness list                              # scénarios disponibles
    uv run harness run --only viz-001 --reps 1 --headed
    uv run harness run                               # toute la suite
    uv run harness evaluate                          # réévalue le dernier run, sans rappeler l'agent
    uv run harness inspect                           # ouvre Atoti UI et affiche ce que le harnais lit
"""

import argparse
import json
import subprocess
import urllib.error
import urllib.request
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from . import config
from .scenario import load_scenarios


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="harness", description="Banc d'essai de l'assistant IA d'Atoti UI")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="lister les scénarios")

    p_run = sub.add_parser("run", help="jouer les scénarios contre Atoti UI")
    p_run.add_argument("--only", help="ids séparés par des virgules, ex. viz-001,refusal-001")
    p_run.add_argument("--reps", type=int, help="nombre d'essais par scénario (remplace celui du YAML)")
    p_run.add_argument("--headed", action="store_true", help="afficher le navigateur")
    p_run.add_argument("--slow-mo", type=int, default=0, help="ralentir chaque action (ms), pour une démo")
    p_run.add_argument("--url", default=config.ATOTI_URL, help=f"URL d'Atoti UI (défaut {config.ATOTI_URL})")
    p_run.add_argument("--fake", action="store_true", help="utiliser la fausse page de test (ni Atoti ni LLM)")

    p_eval = sub.add_parser("evaluate", help="réévaluer un run enregistré (sans appeler l'agent)")
    p_eval.add_argument("run_dir", nargs="?", help="dossier du run (défaut : le plus récent)")

    p_inspect = sub.add_parser("inspect", help="ouvrir Atoti UI et afficher ce que le harnais lit")
    p_inspect.add_argument("--url", default=config.ATOTI_URL)
    p_inspect.add_argument("--fake", action="store_true", help="utiliser la fausse page de test")

    args = parser.parse_args(argv)
    if getattr(args, "fake", False):
        args.url = config.FAKE_APP_PATH.as_uri()
    {"list": cmd_list, "run": cmd_run, "evaluate": cmd_evaluate, "inspect": cmd_inspect}[args.command](args)


def cmd_list(args) -> None:
    for s in load_scenarios():
        tags = ", ".join(f"{k}={v}" for k, v in s.tags.items())
        print(f"{s.id:<14} {s.expected.behaviour:<8} x{s.repetitions}  [{tags}]  {s.prompt}")


def cmd_run(args) -> None:
    from .evaluators import evaluate, outcome
    from .report import evaluate_run, write_report, write_results
    from .runner.browser import open_browser
    from .runner.run import run_once

    only = args.only.split(",") if args.only else None
    scenarios = load_scenarios(only=only)
    _check_reachable(args.url)
    run_dir = config.RUNS_DIR / datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    run_dir.mkdir(parents=True)

    plan = [(s, rep) for s in scenarios for rep in range(1, (args.reps or s.repetitions) + 1)]
    meta = {
        "date": datetime.now().isoformat(timespec="seconds"),
        "url": args.url,
        "commit": _git_commit(),
        "scenarios": len(scenarios),
        "runs": len(plan),
    }
    (run_dir / "run.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"Run {run_dir.name} : {len(plan)} exécutions de {len(scenarios)} scénarios\n")

    with open_browser(headed=args.headed, slow_mo_ms=args.slow_mo) as browser:
        for i, (scenario, rep) in enumerate(plan, start=1):
            print(f"[{i}/{len(plan)}] {scenario.id} essai {rep} … ", end="", flush=True)
            out_dir = run_dir / scenario.id / f"rep-{rep}"
            obs = run_once(browser, scenario, rep, args.url, out_dir)
            result = outcome(obs, evaluate(scenario, obs))
            print(f"{result} ({obs.duration_s or 0:.1f} s)" + (f" — {obs.harness_error}" if obs.harness_error else ""))

    results = evaluate_run(run_dir, load_scenarios())
    write_results(run_dir, results)
    report = write_report(run_dir, results, meta)
    print(f"\nRapport : {report}")


def cmd_evaluate(args) -> None:
    from .report import evaluate_run, write_report, write_results

    run_dir = Path(args.run_dir) if args.run_dir else _latest_run()
    meta_path = run_dir / "run.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    results = evaluate_run(run_dir, load_scenarios())
    write_results(run_dir, results)
    print(f"Rapport : {write_report(run_dir, results, meta)}")


def cmd_inspect(args) -> None:
    """Ouvre le navigateur : tu discutes avec l'assistant à la main, et à chaque Entrée
    le harnais affiche ce qu'il lit. Pratique pour vérifier les sélecteurs et les noms de niveaux."""
    from .capture.chart import read_charts
    from .capture.widget import read_widget_state
    from .runner.browser import open_browser, open_dashboard

    with open_browser(headed=True) as browser:
        context, page = open_dashboard(browser, args.url)
        print("Atoti UI est ouvert. Utilise l'assistant dans la fenêtre du navigateur.")
        while input("\nEntrée pour lire l'état du widget (q pour quitter) : ").strip().lower() != "q":
            state = read_widget_state(page)
            print(json.dumps(
                {
                    "widget_type": state.widget_type,
                    "fields": state.fields,
                    "measures": state.measures,
                    "levels": state.levels,
                    "charts": [asdict(c) for c in read_charts(page)],
                },
                indent=2,
                ensure_ascii=False,
            ))
        context.close()


def _check_reachable(url: str) -> None:
    """Arrête tout de suite, avec un message clair, si Atoti UI n'est pas lancé."""
    if not url.startswith("http"):
        return
    try:
        urllib.request.urlopen(url, timeout=5)
    except urllib.error.HTTPError:
        return  # le serveur répond (même avec un code d'erreur) : il est bien lancé
    except OSError as error:
        raise SystemExit(f"Atoti UI ne répond pas sur {url} ({error}).\nLancer d'abord atoti-sample.")


def _latest_run() -> Path:
    runs = sorted(p for p in config.RUNS_DIR.glob("*") if p.is_dir())
    if not runs:
        raise SystemExit("Aucun run dans runs/ : lancer d'abord `harness run`.")
    return runs[-1]


def _git_commit() -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=config.HARNESS_DIR, capture_output=True, text=True, check=True,
        )
        return out.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


if __name__ == "__main__":
    main()
