# Livrable explo-lucie — évaluation de l'assistant IA Atoti

Trois dossiers, un par version de la méthode de test, dans l'ordre chronologique :

- **`01-manuel/`** — exploration manuelle dans l'UI Atoti : premiers constats de bugs
  (`BUGS-premiers-constats.md`, version initiale du 02/12) et **code de la phase 1**
  (`code-phase1/`) : data model modifié pour changer facilement de jeu de données
  Text2Vis via `question_id` + les 10 CSV.
- **`02-headless/`** — tentative headless (09/12) : harnais `benchmark-2026-12-09/`
  (session + MCP + chat AG-UI), rapport `REPORT_FINDINGS.md`, résultats agrégés
  (`results-headless/report.md`), préparation des données Text2Vis (`prepare_data.ipynb`).
  Constat : les réponses chiffrées marchent en headless, mais la visualisation échoue
  systématiquement hors UI.
- **`03-ui-16-12/`** — méthode retenue (16/12) : pilotage de la vraie UI par Playwright
  (harnais de la branche Flavian, non modifié) + notre runner des 7 cas d'usage ActiveViam
  (`harness/run_use_cases.py`, `harness/data/use_cases.json`), protocole (`setup.md`),
  rapports de bugs (`bugs/`, version courte + `BUGS_details.md` détaillée), rapports de
  runs 6.2.3 et 6.2.4 × sonnet-5.5 / gpt-5.4 (`reports/`).

## Résumé des constats

- BUG-01 (mesure calculée non affichable) et BUG-02 (outils qui disparaissent après
  `switchWidget`) présents sur les deux versions Atoti et les deux modèles ; BUG-02 moins
  gênant en 6.2.4 (cas 1 réparé)
- Bugs dépendant du modèle : déni d'outils existants, hallucination de mesures —
  surtout avec gpt-5.4
- Aucun bug complètement disparu en 6.2.4 ; voir `03-ui-16-12/reports/REPORT_bugs_by_provider.md`

## Résultats bruts

Traces du 16/12 (par tour : réponse, appels d'outils, SSE, captures `render.png`, tokens) :
`evaluation/results_use_cases/` sur la branche `ltraversac/poc` (non commitées, ignorées
par git). Résultats bruts du 09/12 (`benchmark/results_*`, `results/<id>/`) restés hors
dépôt, volumineux.
