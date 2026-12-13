"""Modèles Pydantic de l'API : validation des entrées, forme des réponses et documentation OpenAPI."""

from typing import Optional

from pydantic import BaseModel, Field


class Commande(BaseModel):
    """Commande retournée par l'API."""

    numero: str
    statut: str = Field(..., description="Code de statut : en_preparation, expediee, en_livraison, livree")
    adresse_livraison: str
    expediee: bool = Field(..., description="Vrai si le colis a quitté l'entrepôt (adresse non modifiable)")


class NouvelleAdresse(BaseModel):
    """Corps de la requête de modification d'adresse."""

    adresse_livraison: str = Field(..., min_length=10, example="20 rue de la Paix, 75002 Paris")


class DemandeConseiller(BaseModel):
    """Corps de la requête de demande de rappel par un conseiller."""

    motif: str = Field(..., min_length=1, example="Je veux parler à quelqu'un")
    numero_commande: Optional[str] = Field(None, example="4521")
    identifiant_conversation: Optional[str] = Field(None, description="Identifiant de la conversation Rasa")


class DemandeConseillerCreee(DemandeConseiller):
    """Demande de rappel enregistrée."""

    id: int
    creee_le: str = Field(..., description="Date de création (ISO 8601, UTC)")
