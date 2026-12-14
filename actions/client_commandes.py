"""Client HTTP asynchrone de l'API de commandes.

Centralise tous les appels du bot vers l'API : URL de base, timeout et
traduction des erreurs HTTP en exceptions métier. Les custom actions ne
manipulent jamais HTTP directement, ce qui permet de remplacer ce client
par un mock dans les tests.

Configuration (variables d'environnement) :
    API_COMMANDES_URL      URL de base de l'API (défaut : http://127.0.0.1:8000)
    API_COMMANDES_TIMEOUT  délai maximal d'un appel, en secondes (défaut : 3)
"""

import os
from typing import Optional

import httpx


class ErreurApiCommandes(Exception):
    """Erreur de base du client de l'API de commandes."""


class ApiIndisponible(ErreurApiCommandes):
    """API injoignable, délai dépassé ou erreur serveur (5xx)."""


class CommandeIntrouvable(ErreurApiCommandes):
    """Commande inexistante (404)."""


class CommandeDejaExpediee(ErreurApiCommandes):
    """Modification refusée car la commande est déjà expédiée (409)."""


class DonneesInvalides(ErreurApiCommandes):
    """Données refusées par l'API (422) : numéro ou adresse invalide."""


class ClientCommandes:
    """Client asynchrone de l'API de commandes, basé sur httpx.AsyncClient."""

    def __init__(self, url_base: Optional[str] = None, timeout: Optional[float] = None) -> None:
        # Les paramètres explicites sont prioritaires sur les variables d'environnement.
        self.url_base = (url_base or os.getenv("API_COMMANDES_URL", "http://127.0.0.1:8000")).rstrip("/")
        self.timeout = timeout if timeout is not None else float(os.getenv("API_COMMANDES_TIMEOUT", "3"))

    async def _requete(self, methode: str, chemin: str, json: Optional[dict] = None) -> httpx.Response:
        """Exécute une requête HTTP et convertit les défaillances réseau en ApiIndisponible.

        L'appel est non bloquant : le serveur d'actions continue de traiter
        les autres conversations pendant l'attente de la réponse.
        """
        try:
            async with httpx.AsyncClient(base_url=self.url_base, timeout=self.timeout) as client:
                reponse = await client.request(methode, chemin, json=json)
        except httpx.TimeoutException as erreur:
            raise ApiIndisponible(f"Délai de {self.timeout} s dépassé pour {methode} {chemin}") from erreur
        except httpx.RequestError as erreur:
            raise ApiIndisponible(f"API injoignable ({erreur.__class__.__name__})") from erreur

        if reponse.status_code >= 500:
            raise ApiIndisponible(f"Erreur serveur {reponse.status_code} pour {methode} {chemin}")
        return reponse

    async def lire_commande(self, numero: str) -> dict:
        """Retourne la commande (numero, statut, adresse_livraison, expediee).

        Raises:
            CommandeIntrouvable: la commande n'existe pas.
            DonneesInvalides: le numéro est refusé par l'API.
            ApiIndisponible: l'API ne répond pas ou est en erreur.
        """
        reponse = await self._requete("GET", f"/commandes/{numero}")
        if reponse.status_code == 404:
            raise CommandeIntrouvable(numero)
        if reponse.status_code == 422:
            raise DonneesInvalides(numero)
        if reponse.status_code != 200:
            raise ErreurApiCommandes(f"Réponse inattendue : {reponse.status_code}")
        return reponse.json()

    async def modifier_adresse(self, numero: str, adresse: str) -> dict:
        """Modifie l'adresse de livraison et retourne la commande mise à jour.

        Raises:
            CommandeIntrouvable: la commande n'existe pas.
            CommandeDejaExpediee: la commande est déjà expédiée.
            DonneesInvalides: le numéro ou l'adresse est refusé par l'API.
            ApiIndisponible: l'API ne répond pas ou est en erreur.
        """
        reponse = await self._requete("PUT", f"/commandes/{numero}/adresse", json={"adresse_livraison": adresse})
        if reponse.status_code == 404:
            raise CommandeIntrouvable(numero)
        if reponse.status_code == 409:
            raise CommandeDejaExpediee(numero)
        if reponse.status_code == 422:
            raise DonneesInvalides(numero)
        if reponse.status_code != 200:
            raise ErreurApiCommandes(f"Réponse inattendue : {reponse.status_code}")
        return reponse.json()
