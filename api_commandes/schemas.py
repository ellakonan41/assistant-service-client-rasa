"""
Schémas Pydantic : la FORME des données échangées par l'API.

FastAPI s'en sert pour :
- vérifier les données reçues (sinon erreur 422 automatique) ;
- construire les réponses JSON ;
- générer la documentation interactive /docs.
"""

from typing import Optional

from pydantic import BaseModel, Field


class Commande(BaseModel):
    """Réponse : une commande de la boutique."""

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
