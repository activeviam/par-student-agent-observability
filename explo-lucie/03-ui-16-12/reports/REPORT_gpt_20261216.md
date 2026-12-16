# Rapport — run gpt (global.openai.gpt-5.4 via Bedrock), 16/12/2026

Même protocole que le run sonnet : branche `ltraversac/poc`, harness UI de Flavian, une session
Atoti (cube tutoriel), une conversation par scénario, questions enchaînées. Run principal :
`20261216-101721` (scénarios 1,2,3,5,6,7) + run séparé `20261216-102239` (scénario 4 avec
`--inject-cause`, cause injectée : shop_26 / New York, prix unitaire × 0,5 du 2021-01-18 au
2021-01-31). Les deux premiers essais avec des id de modèle invalides (`openai.gpt-5.4`,
`eu.openai.gpt-5.4` — ValidationException Bedrock) ont été supprimés à la demande de l'utilisateur ;
l'id retenu est l'inference profile **`global.openai.gpt-5.4`**.

## Résultats par scénario

| # | Cas | Résultat gpt-5.4 | vs sonnet-5.5 |
|---|---|---|---|
| 1 | Histogramme prix moyen par ville | **✓ réussi** — histogramme City × `Unit price.MEAN`, widget non vide (`101721/1/turn_1/render.png`) | sonnet : widget **vide** (BUG-02) |
| 2 | Modifier un dashboard (4 tours) | ✓ tours 1-3 OK (Marge ajoutée, Ville→Pays) ; **tour 4 ✗** — « pas d'action directe pour poser un filtre » (setFilters non utilisé) | sonnet : les 4 tours ✓ |
| 3 | Ville au prix total max | **✗** — affirme « pas d'outil MDX » (runMdxQuery non utilisé), ne répond pas, demande la mesure | sonnet : New York 96 911 ✓ (valeur exacte) |
| 4 | Auto-Explain variation | **✗** — axe temps = hiérarchie inventée « Epoch > Branch » (pas Date), graphique vide, aucun runAutoExplain, cause injectée non trouvée, demande une précision | sonnet : Date ✓, Auto-Explain lancé mais cause non trouvée (Illinois) |
| 5 | Mesure calculée | formule définie (`Amount.SUM/Quantity.SUM`) mais **BUG-01 ×2** : setWidgetFields refuse la mesure calculée, widget vide ; gpt fournit le MDX manuel | sonnet : idem (BUG-01 ×4) |
| 6 | Demande impossible (« Coût des licornes ») | **✗** — substitue `Margin` « la plus proche » et affirme « c'est affiché », sans vérifier | sonnet : ✓ demande une précision, n'invente rien |
| 7 | Multi-tours | tour 1 : filtre janvier **non appliqué** (Date non trouvée, « Epoch > Branch » inventée) ; tour 2 « par pays » ✓ ; tour 3 « retire le filtre » **non fait** (« pas d'outil de filtre ») | sonnet : les 3 tours ✓ (filtre appliqué puis retiré) |

Tokens (cumulatifs, bien plus faibles que sonnet) : sc.1 14 396 ; sc.2 7 906→30 647 ;
sc.3 7 752 ; sc.5 17 739 ; sc.6 7 934 ; sc.7 8 523→16 114→21 837 ; sc.4 10 654→17 982.

## Bugs observés (run gpt)
| Bug | Où | Détail |
|---|---|---|
| BUG-02 | scénario 1 | appel à 18 outils après `switchWidget` ([24,18,24,24,24]) — **mais gpt s'en remet** (setWidgetFields dispo au call suivant) et réussit là où sonnet échouait |
| BUG-01 | scénario 5 | 2× « The measure [...] was not found in the data model of cube Sales » |
| BUG-03 | non reproduit | aucun échec `discoverCube` sans folder |
| **Nouveau** : hiérarchie temporelle hallucinée « Epoch > Branch » | scénarios 4 tour 1 et 7 tour 1 | gpt n'identifie pas la hiérarchie `Date` et invente « Epoch > Branch » ; conséquences : filtre janvier non posé (sc.7), graphique par jour vide (sc.4) |
| **Nouveau** : refus d'outils existants | scénarios 3, 2 tour 4, 7 tour 3 | gpt affirme ne pas avoir d'outil MDX / de filtre alors que `runMdxQuery` / `setFilters` sont dans les 24 outils envoyés — il ne les retrouve pas et abandonne la tâche |
| **Nouveau** : substitution de mesure non demandée | scénario 6 | « Coût des licornes » → gpt affiche `Margin` « la plus proche » en disant que c'est affiché — exactement le comportement que le cas 6 interdit |

## COSMETICS (run gpt)
- Scénario 4 tour 1 : titre « Évolution du montant total par jour » mais axe X = Epoch/Branch
  (contenu incohérent avec le titre, graphique vide).
- Scénario 2 : widgets laissés avec les titres par défaut (« New pivot table »).
- Scénario 6 : le widget affiche `Margin` par ville pour une question sur une mesure inexistante —
  à la fois comportemental et trompeur visuellement.

## Fichiers produits
- Run principal : `evaluation/results_use_cases/20261216-101721/<scénario>/turn_<n>/`
- Scénario 4 (cause injectée) : `evaluation/results_use_cases/20261216-102239/4/turn_<n>/`
- (par tour : `response.txt`, `events.jsonl`, `calls.json`, `render*.png`)
