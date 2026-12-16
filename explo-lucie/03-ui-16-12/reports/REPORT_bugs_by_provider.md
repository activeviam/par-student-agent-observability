# Bugs par provider — sonnet-5.5 vs gpt-5.4 (16/12/2026)

Même protocole pour les deux providers (branche `ltraversac/poc`, harness UI Flavian, une
session Atoti cube tutoriel, 7 cas d'usage ActiveViam, questions enchaînées par conversation).

- **sonnet** = `eu.anthropic.claude-sonnet-5-5` — runs `094614` (smoke sc.1), `094903` (sc. 1,2,3,5,6,7), `095807` (sc. 4 + cause injectée)
- **gpt** = `global.openai.gpt-5.4` (Bedrock inference profile) — runs `101721` (sc. 1,2,3,5,6,7), `102239` (sc. 4 + cause injectée)

## Bugs connus (BUGS.md) — fréquence constatée

| Bug | sonnet-5.5 | gpt-5.4 | Commentaire |
|---|---|---|---|
| BUG-01 — mesure calculée refusée par `setWidgetFields` (« not found in the data model ») | **4 occurrences** (sc. 5) | **2 occurrences** (sc. 5) | Les deux providers le frappent ; la mesure est définie mais jamais affichée. La valeur calculée par l'agent est correcte (119,04 global, vérifié en pandas) des deux côtés. |
| BUG-02 — 6 outils disparaissent après `switchWidget` (24 → 18) | **3 tours sur 14** : sc. 1 smoke `[24,24,18,18]`, sc. 1 `[24,24,24,18,24,24]`, sc. 4 t1 `[24,18,24,24,24,24]` | **1 tour sur 13** : sc. 1 `[24,18,24,24,24]` | Même signature exacte (les 6 manquants sont toujours `setWidgetFields`, `switchWidget`, `getWidgetFields`, `setCube`, `getCube`, `defineCalculatedMember`). **Impact différent** : sonnet abandonne et laisse le widget vide (sc. 1) ; gpt attend le call suivant (24 outils de retour) et réussit. |
| BUG-03 — `discoverCube` échoue sans `folder` (part=MEASURES) | **1 occurrence** (sc. 4 t1) | **0** | sonnet a réessayé avec `rootFolder` et a réussi. gpt n'a pas buté dessus ce run. |

## Nouveaux problèmes observés, par provider

| Problème | sonnet-5.5 | gpt-5.4 |
|---|---|---|
| Auto-Explain n'identifie pas la cause injectée (New York, prix ×0,5, 18→31/01) | ✓ sc. 4 t2 — attribue à « Cloth > USA > Illinois » avec contributions >100 % (559 %) | ✓ sc. 4 t2 — ne lance même pas `runAutoExplain`, demande une précision |
| Hiérarchie temporelle hallucinée « Epoch > Branch » au lieu de `Date` | ✗ | ✓ sc. 4 t1 **et** sc. 7 t1 — filtre janvier jamais posé, graphique par jour vide |
| « Je n'ai pas l'outil X » alors que l'outil est dans les 24 envoyés (`runMdxQuery`, `setFilters`) | ✗ | ✓ sc. 3 (pas de réponse chiffrée), sc. 2 t4 (filtre non posé), sc. 7 t3 (filtre non retiré) |
| Substitution de mesure non demandée (cas 6 : « Coût des licornes » → affiche `Margin`) | ✗ (demande une précision, conforme) | ✓ sc. 6 — affirme « c'est affiché » |
| Erreurs de paramètres `setWidgetFields` récupérées : « Unknown widget attributes: xAxis » (sc. 1), « Cannot add the \"allMeasures\" field » (sc. 2 t1-2) | ✓ | ✗ |
| Doublons d'appels d'outils (`toolSearchTool` ×3-4/tour, `setWidgetFields` ×2-3) — conso tokens : sc. 1 = 145k-150k | ✓ | ✗ (sc. 1 = 14k, 1 seul toolSearchTool) |
| Prémisse fausse corrigée honnêtement (sc. 4 : le montant a augmenté, pas baissé) | ✓ | ✗ (ne répond pas) |

## Synthèse

- **BUG-01 et BUG-02 sont communs aux deux providers** (bugs côté UI/Atoti, indépendants du LLM) ;
  BUG-02 est plus fréquent chez sonnet (3/14 tours) que gpt (1/13), mais surtout **sonnet s'y bloque**
  (widget vide) tandis que gpt s'en remet.
- **BUG-03** n'apparaît que chez sonnet ce run.
- Les **nouveaux problèmes sont mostly côté gpt** : hallucination de hiérarchie temporelle,
  déni d'outils existants, substitution de mesure — mais gpt est nettement plus **économe en
  tokens** et meilleur pour créer une visualisation de zéro (sc. 1).
- sonnet est meilleur sur les **questions chiffrées (sc. 3, valeur exacte vérifiée)** et la
  **conversation multi-tours (sc. 7)** ; les deux échouent sur l'affichage de la mesure calculée
  (BUG-01) et sur la **retrouvaille de la cause injectée** (sc. 4).
