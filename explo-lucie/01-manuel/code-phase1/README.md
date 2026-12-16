# Code phase 1 — changement de jeu de données (Text2Vis)

Code de `ltraversac/poc` au commit `1beb0ad` (« Tests V0 »), avant la bascule sur le cube
tutoriel. Le data model modifié permet de choisir le jeu de données facilement :

- `src/atoti_sample/data_model.py` — `create_data_model(session, question_id=903)` charge
  `data/text2vis/parsed/<question_id>.csv` et construit un cube `Text2Vis_<id>`
- `src/atoti_sample/data/text2vis/parsed/*.csv` — les 10 jeux Text2Vis (1138, 1174, 1671,
  194, 46, 681, 768, 856, 89, 903)
- `queries.py` / `__init__.py` — démarrage de la session avec ce cube

Pour changer de jeu : passer l'id de la question à `create_data_model`.
