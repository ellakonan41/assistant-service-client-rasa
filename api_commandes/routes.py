"""
Routes de l'API : la logique HTTP.

Pour chaque route : quelle méthode (GET, PUT, POST), quel chemin, quelles
entrées, quel traitement, quelle sortie et quels codes d'erreur.

Les routes sont regroupées dans un APIRouter, que main.py branche sur l'application.
"""

import asyncio
import os
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from api_commandes.donnees import commandes, demandes_conseiller
from api_commandes.schemas import Commande, DemandeConseiller, DemandeConseillerCreee, NouvelleAdresse

router = APIRouter()

# Latence artificielle (en secondes) pour simuler une API lente et tester le
# timeout du bot. Par défaut 0 : l'API répond immédiatement.
LATENCE_SECONDES = float(os.getenv("API_LATENCE_SECONDES", "0"))


# ---------------------------------------------------------------------------
# Fonctions utilitaires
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
# Routes
# ---------------------------------------------------------------------------
@router.get("/health")
def health() -> dict:
    """Vérifie que l'API répond (utilisé par Docker et par le script de démarrage)."""
    return {"status": "ok"}


@router.get("/commandes/{numero}", response_model=Commande)
async def lire_commande(numero: str) -> Commande:
    """Renvoie le statut et l'adresse d'une commande. 404 si introuvable."""
    await simuler_latence()
    verifier_numero(numero)
    commande = trouver_commande(numero)
    return Commande(numero=numero, **commande)


@router.put("/commandes/{numero}/adresse", response_model=Commande)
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


@router.post("/demandes-conseiller", response_model=DemandeConseillerCreee, status_code=201)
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
