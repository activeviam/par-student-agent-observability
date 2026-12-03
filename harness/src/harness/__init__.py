"""Banc d'essai de l'assistant IA d'Atoti UI.

Trois couches séparées :
- runner/     exécute un scénario dans le navigateur (coûteux : appelle l'agent) ;
- capture/    lit la page (widget, graphique) sans rien juger ;
- evaluators/ juge une observation enregistrée (fonctions pures, gratuites à relancer).
"""
