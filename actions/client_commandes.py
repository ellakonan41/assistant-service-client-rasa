"""
Client de l'API de commandes : regroupe TOUS les appels HTTP faits par le bot.

Pourquoi une classe à part ?
- les custom actions ne savent rien de HTTP : elles appellent des méthodes
  comme `lire_commande("4521")` et reçoivent un dictionnaire ou une exception ;
- l'URL et le timeout sont configurés à un seul endroit ;
- dans les tests, on remplace ce client par un faux (mock) : pas besoin de l'API.

Configuration par variables d'environnement :
    API_COMMANDES_URL      (défaut : http://127.0.0.1:8000)
    API_COMMANDES_TIMEOUT  (défaut : 3 secondes)
"""

import os
from typing import Optional

import httpx


# ---------------------------------------------------------------------------
# Exceptions : chaque problème possible a son propre type.
# Les actions les interceptent pour choisir le bon message à l'utilisateur.
# ---------------------------------------------------------------------------
class ErreurApiCommandes(Exception):
    """Classe mère de toutes les erreurs du client (permet de toutes les attraper d'un coup)."""


class ApiIndisponible(ErreurApiCommandes):
    """L'API ne répond pas : serveur arrêté, délai dépassé (timeout) ou erreur 5xx."""


class CommandeIntrouvable(ErreurApiCommandes):
    """L'API a répondu 404 : la commande n'existe pas."""


class NumeroInvalide(ErreurApiCommandes):
    """L'API a répondu 422 : le numéro ou les données envoyées sont invalides."""


# ---------------------------------------------------------------------------
# Le client
# ---------------------------------------------------------------------------
class ClientCommandes:
    """Appelle l'API de commandes de façon asynchrone avec httpx.AsyncClient."""

    def __init__(self, url_base: Optional[str] = None, timeout: Optional[float] = None) -> None:
        # Les paramètres passés explicitement (tests) sont prioritaires sur les variables d'environnement.
        self.url_base = (url_base or os.getenv("API_COMMANDES_URL", "http://127.0.0.1:8000")).rstrip("/")
        self.timeout = timeout if timeout is not None else float(os.getenv("API_COMMANDES_TIMEOUT", "3"))

    async def _requete(self, methode: str, chemin: str, json: Optional[dict] = None) -> httpx.Response:
        """Envoie une requête et transforme les pannes réseau en ApiIndisponible.

        `async with` ouvre une connexion et la referme proprement à la fin.
        `await` : pendant l'attente de la réponse, le serveur d'actions peut
        traiter les messages d'autres utilisateurs (pas de blocage).
        """
        try:
            async with httpx.AsyncClient(base_url=self.url_base, timeout=self.timeout) as client:
                reponse = await client.request(methode, chemin, json=json)
        except httpx.TimeoutException as erreur:
            raise ApiIndisponible(f"Délai de {self.timeout} s dépassé pour {methode} {chemin}") from erreur
        except httpx.RequestError as erreur:
            # Connexion refusée, nom de serveur inconnu, etc.
            raise ApiIndisponible(f"API injoignable ({erreur.__class__.__name__})") from erreur

        if reponse.status_code >= 500:
            raise ApiIndisponible(f"Erreur serveur {reponse.status_code} pour {methode} {chemin}")
        return reponse

    async def lire_commande(self, numero: str) -> dict:
        """Renvoie la commande : {"numero", "statut", "adresse_livraison", "expediee"}."""
        reponse = await self._requete("GET", f"/commandes/{numero}")
        if reponse.status_code == 404:
            raise CommandeIntrouvable(numero)
        if reponse.status_code == 422:
            raise NumeroInvalide(numero)
        if reponse.status_code != 200:
            raise ErreurApiCommandes(f"Réponse inattendue : {reponse.status_code}")
        return reponse.json()
