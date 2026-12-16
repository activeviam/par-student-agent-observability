
# Diagnostic – Problèmes de génération de visualisations Atoti

## 1. Objectif

Ce document recense les difficultés rencontrées par l'agent Atoti lors de la génération de visualisations à partir des questions du benchmark Text2Vis.

L'objectif est de distinguer :
- Les limites de raisonnement de l'agent.
- Les limites des outils mis à sa disposition.
- Les contraintes liées au modèle de données et aux widgets Atoti.

Les constats ci-dessous concernent les outils accessibles à l'agent pendant les tests. Ils ne démontrent pas nécessairement une limitation de l'API ou du produit Atoti dans son ensemble.

---

## 2. Synthèse des problèmes observés

| Question | Visualisation attendue | Résultat | Problème principal |
|---|---|---|---|
| 681 | Graphique en barres / strip plot des valeurs des joueurs | Widget créé mais vide | Impossible d'affecter les champs |
| 768 | Courbes d'évolution des réponses sur plusieurs périodes | Non générée | Impossible de représenter des séries calculées absentes du cube |
| 856 | Scatter plot avec observations, droite de régression et prédiction | Widget vide après tentative d'histogramme | Impossible d'affecter les champs |

### Question 681 – Valeurs des joueurs de football

**Objectif :** représenter les valeurs des joueurs après exclusion de Keylor Navas, identifié comme outlier.

L'agent a :
- Identifié les données du cube.
- Calculé la moyenne et l'écart-type.
- Identifié correctement les sept joueurs situés à moins d'un écart-type de la moyenne.
- Transformé le widget existant en graphique en barres groupées.

Cependant :
- L'outil `setWidgetFields` était indisponible.
- Aucun champ n'a pu être affecté au widget.
- Le widget est resté vide.

**Diagnostic :** l'agent sait identifier les données et modifier le type de widget, mais ne parvient pas à configurer les axes et les mesures.

### Question 768 – Projection de l'évolution des réponses

**Objectif :** tracer l'évolution des réponses Yes, DK et No sur plusieurs périodes, selon des taux de croissance et de décroissance donnés.

L'agent a :
- Calculé correctement les valeurs projetées.
- Identifié la période 5 comme première période où Yes dépasse No.
- Reconnu que le cube ne contient aucune dimension temporelle correspondant aux périodes projetées.

Il a ensuite expliqué que :
- Les widgets disponibles exploitent les données du cube.
- Il ne disposait pas d'un outil permettant de transmettre directement des séries de valeurs calculées au graphique.
- Il ne pouvait pas ajouter les périodes comme membres d'une dimension existante.

**Diagnostic :** difficulté à visualiser des données dérivées qui ne sont pas présentes dans le cube initial.

Deux capacités semblent manquer dans l'environnement d'outils testé :
1. Ajouter une nouvelle table ou une nouvelle dimension au modèle de données.
2. Alimenter un widget avec des séries de données calculées arbitrairement.

Ces capacités restent à vérifier au niveau de l'API Atoti complète.

### Question 856 – Régression linéaire

**Objectif :** représenter les trois observations, la droite de régression linéaire et le point prédit pour l'encodage 4.

L'agent a :
- Récupéré les trois observations du cube.
- Calculé correctement la régression linéaire.
- Prédit une valeur de 87,33 pour l'encodage 4.
- Identifié le niveau `Entity` et la mesure `Value.SUM`.
- Transformé le widget existant en histogramme groupé.

Cependant :
- `setWidgetFields` était indisponible.
- Aucun axe ni aucune mesure n'ont pu être affectés.
- `getWidgetData` n'a renvoyé aucune donnée.
- Le widget est resté vide.

**Diagnostic :** même difficulté de configuration des widgets que pour la question 681. De plus, la visualisation attendue nécessite des éléments calculés (droite de régression et point prédit) qui ne sont pas directement stockés dans le cube.

---

## 3. Problèmes techniques transversaux

### 3.1. Indisponibilité de `setWidgetFields`

C'est le problème le plus récurrent dans les tentatives de génération.

Comportement observé :
1. L'agent recherche les outils disponibles.
2. La recherche identifie `setWidgetFields`.
3. L'agent tente de l'utiliser.
4. L'outil est déclaré indisponible.
5. Une nouvelle recherche ne permet pas de trouver d'alternative.

Conséquence : l'agent peut parfois créer ou modifier un widget, mais ne peut pas lui affecter les dimensions et mesures nécessaires.

**Hypothèses à investiguer :**
- Outil présent dans le catalogue de recherche, mais absent du registre réel du serveur MCP.
- Problème de chargement dynamique ou d'enregistrement de l'outil.
- Incompatibilité entre versions du connecteur et du serveur.
- Restriction dans les outils effectivement exposés à l'agent.

**Vérifications recommandées :**
- Comparer les résultats de `toolSearchTool` avec la liste réelle des outils MCP (`tools/list`).
- Vérifier les logs du serveur MCP au démarrage et lors de l'appel.
- Examiner le schéma et les arguments attendus par `setWidgetFields`.
- Vérifier la version du connecteur et les permissions.

### 3.2. Dépendance des widgets au modèle de données

Les tests montrent que les widgets utilisés par l'agent semblent principalement fonctionner à partir des dimensions et mesures présentes dans le cube.

Cela pose problème lorsque la question nécessite :
- Une projection temporelle.
- Des données calculées à partir d'hypothèses.
- Une droite de régression.
- Des points prédits.
- Des séries qui n'existent pas dans le modèle initial.

L'agent peut effectuer les calculs et présenter les résultats sous forme de tableau, sans disposer d'un moyen de les transmettre au moteur de visualisation.

### 3.3. Absence de mécanisme alternatif d'alimentation des widgets

Dans les tests réalisés, aucun outil alternatif n'a permis de :
- Transmettre directement un tableau de données au widget.
- Créer une nouvelle table depuis les données calculées.
- Ajouter une dimension au cube existant.
- Construire une série indépendante des données initialement chargées.

Il serait utile de vérifier si ces opérations sont possibles via l'API Python Atoti, même si elles ne sont pas exposées à l'agent.

---

## 4. Classification des limites observées

| Type de problème | Questions | Nature |
|---|---|---|
| Affectation des champs au widget | 681, 856 | Outil indisponible |
| Visualisation de données calculées | 768, 856 | Limitation de l'interface d'outils testée |
| Création de nouvelles données pour le graphique | 768 | Capacité non identifiée |
| Configuration d'un widget | 681, 856 | Partiellement fonctionnelle |
| Calcul analytique | 681, 768, 856 | Fonctionnel |

À ce stade, les trois cas ne révèlent pas un problème général de calcul analytique. Ils révèlent surtout un écart entre la capacité de l'agent à calculer des résultats et sa capacité à les transformer en visualisations.

---

## 5. Pistes d'amélioration

### Priorité 1 – Fiabiliser la configuration des widgets
- Rendre `setWidgetFields` effectivement accessible à l'agent.
- Vérifier la cohérence entre les outils annoncés par la recherche et ceux réellement appelables.
- Fournir un mécanisme de vérification de la configuration du widget après modification.

### Priorité 2 – Permettre de visualiser des données calculées
- Exposer une opération permettant de créer une table temporaire à partir de données calculées.
- Permettre à l'agent de créer un cube à partir de cette table.
- Étudier la possibilité d'alimenter directement un widget avec des séries de valeurs.

### Priorité 3 – Améliorer la vérification des visualisations
- Vérifier que les axes et mesures sont correctement configurés.
- Vérifier que le widget contient effectivement des données.
- Vérifier que le graphique est rendu et non simplement créé.
- Retourner un statut explicite en cas d'échec.

---

## 6. Conclusion

Les tests réalisés mettent en évidence deux difficultés principales :

1. **Une difficulté d'exécution des outils de visualisation**, notamment l'indisponibilité de `setWidgetFields`, qui empêche l'agent de configurer correctement certains widgets.
2. **Une difficulté à visualiser des données calculées**, lorsque les valeurs nécessaires au graphique ne sont pas directement présentes dans le cube.

Ces problèmes limitent la capacité de l'agent à produire une visualisation complète, même lorsque le raisonnement analytique et les calculs sont corrects.

La priorité est de vérifier le registre réel des outils MCP et de déterminer quelles opérations de création de données et de configuration des widgets sont accessibles via l'API Atoti, mais non exposées à l'agent.
