"""Stockage en mémoire de l'API simulée.

Les données sont réinitialisées à chaque démarrage. Dans un contexte réel,
ce module serait remplacé par une couche d'accès à une base de données.
"""

import copy

# Jeu de données de référence. Les statuts sont des codes techniques,
# traduits en libellés par l'assistant.
COMMANDES_INITIALES = {
    "4521": {"statut": "en_livraison", "adresse_livraison": "12 rue des Lilas, 75011 Paris", "expediee": True},
    "1234": {"statut": "en_preparation", "adresse_livraison": "5 avenue Foch, 69006 Lyon", "expediee": False},
    "7788": {"statut": "livree", "adresse_livraison": "3 place du Marché, 33000 Bordeaux", "expediee": True},
    "3300": {"statut": "expediee", "adresse_livraison": "8 rue Nationale, 59000 Lille", "expediee": True},
}

commandes = copy.deepcopy(COMMANDES_INITIALES)
demandes_conseiller: list = []


def reinitialiser_donnees() -> None:
    """Restaure l'état initial des données (utilisé par les tests).

    Les objets sont modifiés en place (clear/update) afin que les modules
    qui les ont importés conservent la même référence.
    """
    commandes.clear()
    commandes.update(copy.deepcopy(COMMANDES_INITIALES))
    demandes_conseiller.clear()
