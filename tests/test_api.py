"""
Tests de l'API de commandes simulée.

Le TestClient de FastAPI appelle l'API directement en mémoire :
pas besoin de lancer le serveur uvicorn.

Lancer les tests :
    pytest tests/test_api.py -v
"""

import pytest
from fastapi.testclient import TestClient

from api_commandes.donnees import demandes_conseiller, reinitialiser_donnees
from api_commandes.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def donnees_propres():
    """Avant chaque test, on remet les données à zéro.

    Sans ça, un test qui modifie une adresse influencerait les tests suivants.
    autouse=True : la fixture s'applique automatiquement à tous les tests du fichier.
    """
    reinitialiser_donnees()


# --- GET /health -----------------------------------------------------------
def test_health_repond_ok():
    reponse = client.get("/health")
    assert reponse.status_code == 200
    assert reponse.json() == {"status": "ok"}


# --- GET /commandes/{numero} -----------------------------------------------
def test_lire_commande_existante():
    reponse = client.get("/commandes/4521")
    assert reponse.status_code == 200
    donnees = reponse.json()
    assert donnees["numero"] == "4521"
    assert donnees["statut"] == "en_livraison"
    assert donnees["expediee"] is True


def test_lire_commande_introuvable_renvoie_404():
    reponse = client.get("/commandes/9999")
    assert reponse.status_code == 404


def test_lire_commande_numero_invalide_renvoie_422():
    reponse = client.get("/commandes/12ab")
    assert reponse.status_code == 422


# --- PUT /commandes/{numero}/adresse ---------------------------------------
def test_modifier_adresse_commande_non_expediee():
    nouvelle = "20 rue de la Paix, 75002 Paris"
    reponse = client.put("/commandes/1234/adresse", json={"adresse_livraison": nouvelle})
    assert reponse.status_code == 200
    assert reponse.json()["adresse_livraison"] == nouvelle
    # La modification est bien enregistrée : une nouvelle lecture la renvoie.
    assert client.get("/commandes/1234").json()["adresse_livraison"] == nouvelle


def test_modifier_adresse_commande_expediee_renvoie_409():
    reponse = client.put("/commandes/4521/adresse", json={"adresse_livraison": "20 rue de la Paix, 75002 Paris"})
    assert reponse.status_code == 409
    # L'adresse n'a pas changé.
    assert client.get("/commandes/4521").json()["adresse_livraison"] == "12 rue des Lilas, 75011 Paris"


def test_modifier_adresse_commande_introuvable_renvoie_404():
    reponse = client.put("/commandes/9999/adresse", json={"adresse_livraison": "20 rue de la Paix, 75002 Paris"})
    assert reponse.status_code == 404


def test_modifier_adresse_trop_courte_renvoie_422():
    reponse = client.put("/commandes/1234/adresse", json={"adresse_livraison": "Paris"})
    assert reponse.status_code == 422


# --- POST /demandes-conseiller ---------------------------------------------
def test_creer_demande_conseiller():
    reponse = client.post(
        "/demandes-conseiller",
        json={"motif": "Je veux parler à quelqu'un", "numero_commande": "4521"},
    )
    assert reponse.status_code == 201
    donnees = reponse.json()
    assert donnees["id"] == 1
    assert donnees["numero_commande"] == "4521"
    assert len(demandes_conseiller) == 1


def test_creer_demande_conseiller_sans_motif_renvoie_422():
    reponse = client.post("/demandes-conseiller", json={})
    assert reponse.status_code == 422
