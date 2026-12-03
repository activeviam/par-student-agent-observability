"""Ce que renvoie un évaluateur : une liste de vérifications."""

from dataclasses import dataclass

PASS, FAIL, SKIP = "pass", "fail", "skip"


@dataclass
class Check:
    name: str     # ex. "measures"
    status: str   # pass | fail | skip
    detail: str   # explication lisible, reprise dans le rapport


def check(name: str, ok: bool, detail: str) -> Check:
    return Check(name=name, status=PASS if ok else FAIL, detail=detail)


def skip(name: str, reason: str) -> Check:
    return Check(name=name, status=SKIP, detail=reason)
