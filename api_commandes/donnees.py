"""
Données en mémoire : le « stockage » de l'API.

Dans une vraie boutique, ce serait une base de données. Ici, un simple
dictionnaire suffit : les données repartent de zéro à chaque redémarrage.
"""

import copy

# Jeu de données de départ. Le statut est un code technique : c'est le bot
# qui le transformera en phrase lisible (« en cours de livraison »).
COMMANDES_INITIALES = {
    "4521": {"statut": "en_livraison", "adresse_livraison": "12 rue des Lilas, 75011 Paris", "expediee": True},
    "1234": {"statut": "en_preparation", "adresse_livraison": "5 avenue Foch, 69006 Lyon", "expediee": False},
    "7788": {"statut": "livree", "adresse_livraison": "3 place du Marché, 33000 Bordeaux", "expediee": True},
    "3300": {"statut": "expediee", "adresse_livraison": "8 rue Nationale, 59000 Lille", "expediee": True},
}

# Copie de travail, modifiée par les appels PUT (copie profonde pour ne jamais
# toucher aux données initiales).
commandes = copy.deepcopy(COMMANDES_INITIALES)

# Demandes de rappel par un conseiller (liste vide au démarrage).
demandes_conseiller: list = []


def reinitialiser_donnees() -> None:
    """Remet les données dans leur état de départ (utile pour les tests).

    On vide et on remplit les objets existants (clear/update) au lieu d'en
    créer de nouveaux : les autres fichiers qui les ont importés voient
    ainsi les mêmes données.
    """
    commandes.clear()
    commandes.update(copy.deepcopy(COMMANDES_INITIALES))
    demandes_conseiller.clear()
