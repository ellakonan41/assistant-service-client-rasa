"""
API de commandes simulée de la boutique en ligne.

Elle joue le rôle du « système d'information » que le chatbot interroge.
Les données sont gardées en mémoire (un dictionnaire) : pas de base de données.

Lancer l'API :
    uvicorn api_commandes.main:app --port 8000 --reload
Documentation interactive :
    http://localhost:8000/docs
"""

import asyncio
import copy
import os
from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# 1. L'application
# ---------------------------------------------------------------------------
app = FastAPI(
    title="API Commandes (simulée)",
    description="Fausse API de commandes utilisée par l'assistant Rasa.",
    version="1.0.0",
)

# Latence artificielle (en secondes) pour simuler une API lente et tester le
# timeout du bot. Par défaut 0 : l'API répond immédiatement.
LATENCE_SECONDES = float(os.getenv("API_LATENCE_SECONDES", "0"))


# ---------------------------------------------------------------------------
# 2. Les modèles de données (forme des réponses)
# ---------------------------------------------------------------------------
# Pydantic décrit la forme exacte des données : FastAPI s'en sert pour
# vérifier les données, construire la réponse JSON et générer /docs.
class Commande(BaseModel):
    numero: str
    statut: str  # code technique : en_preparation, expediee, en_livraison, livree
    adresse_livraison: str
    expediee: bool  # True si le colis a quitté l'entrepôt (adresse non modifiable)


class NouvelleAdresse(BaseModel):
    """Corps de la requête PUT /commandes/{numero}/adresse."""

    # Field(..., min_length=10) : champ obligatoire d'au moins 10 caractères,
    # sinon FastAPI renvoie automatiquement une erreur 422.
    adresse_livraison: str = Field(..., min_length=10, example="20 rue de la Paix, 75002 Paris")


class DemandeConseiller(BaseModel):
    """Corps de la requête POST /demandes-conseiller."""

    motif: str = Field(..., min_length=1, example="Je veux parler à quelqu'un")
    numero_commande: Optional[str] = Field(None, example="4521")
    identifiant_conversation: Optional[str] = Field(None, description="Identifiant de la conversation Rasa")


class DemandeConseillerCreee(DemandeConseiller):
    """Réponse : la demande enregistrée, avec son numéro et sa date."""

    id: int
    creee_le: str


# ---------------------------------------------------------------------------
# 3. Les données en mémoire
# ---------------------------------------------------------------------------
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
    """Remet les données dans leur état de départ (utile pour les tests)."""
    commandes.clear()
    commandes.update(copy.deepcopy(COMMANDES_INITIALES))
    demandes_conseiller.clear()


# ---------------------------------------------------------------------------
# 4. Fonctions utilitaires
# ---------------------------------------------------------------------------
async def simuler_latence() -> None:
    """Attend LATENCE_SECONDES si une latence est configurée."""
    if LATENCE_SECONDES > 0:
        await asyncio.sleep(LATENCE_SECONDES)


def verifier_numero(numero: str) -> None:
    """Refuse un numéro qui n'est pas uniquement composé de chiffres (422)."""
    if not numero.isdigit():
        raise HTTPException(status_code=422, detail="Le numéro de commande doit contenir uniquement des chiffres.")


def trouver_commande(numero: str) -> dict:
    """Renvoie la commande ou lève une erreur 404 si elle n'existe pas."""
    if numero not in commandes:
        raise HTTPException(status_code=404, detail=f"Commande {numero} introuvable.")
    return commandes[numero]


# ---------------------------------------------------------------------------
# 5. Les routes
# ---------------------------------------------------------------------------
@app.get("/health")
def health() -> dict:
    """Vérifie que l'API répond (utilisé par Docker et par le script de démarrage)."""
    return {"status": "ok"}


@app.get("/commandes/{numero}", response_model=Commande)
async def lire_commande(numero: str) -> Commande:
    """Renvoie le statut et l'adresse d'une commande. 404 si introuvable."""
    await simuler_latence()
    verifier_numero(numero)
    commande = trouver_commande(numero)
    return Commande(numero=numero, **commande)


@app.put("/commandes/{numero}/adresse", response_model=Commande)
async def modifier_adresse(numero: str, nouvelle: NouvelleAdresse) -> Commande:
    """Modifie l'adresse de livraison. 404 si introuvable, 409 si déjà expédiée."""
    await simuler_latence()
    verifier_numero(numero)
    commande = trouver_commande(numero)

    # Règle métier : une fois le colis parti, l'adresse ne peut plus changer.
    # 409 = « Conflict » : la demande est valide mais incompatible avec l'état actuel.
    if commande["expediee"]:
        raise HTTPException(status_code=409, detail=f"La commande {numero} est déjà expédiée.")

    commande["adresse_livraison"] = nouvelle.adresse_livraison
    return Commande(numero=numero, **commande)


@app.post("/demandes-conseiller", response_model=DemandeConseillerCreee, status_code=201)
async def creer_demande_conseiller(demande: DemandeConseiller) -> DemandeConseillerCreee:
    """Enregistre une demande de rappel par un conseiller (201 = créé)."""
    await simuler_latence()
    enregistrement = DemandeConseillerCreee(
        **demande.dict(),
        id=len(demandes_conseiller) + 1,
        creee_le=datetime.now(timezone.utc).isoformat(),
    )
    demandes_conseiller.append(enregistrement)
    return enregistrement
