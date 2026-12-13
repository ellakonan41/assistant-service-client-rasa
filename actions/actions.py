"""Custom actions de l'assistant (exécutées par le serveur d'actions rasa-sdk).

Lancement : rasa run actions   (port 5055)

Contenu :
    - utilitaires : extraction du numéro de commande, libellé des statuts ;
    - ValidateFormulaireSuiviCommande : validation du form de suivi ;
    - ActionSuivreCommande : consultation de l'API et réponse à l'utilisateur.
"""

import logging
import re
from typing import Any, Dict, List, Optional, Text

from rasa_sdk import Action, FormValidationAction, Tracker
from rasa_sdk.events import EventType, SlotSet
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.types import DomainDict

from actions.client_commandes import ApiIndisponible, ClientCommandes, CommandeIntrouvable, ErreurApiCommandes

logger = logging.getLogger(__name__)

# Référence de commande candidate : un mot contenant au moins un chiffre (ex. 4521, AB12, CMD-45).
MOTIF_REFERENCE = re.compile(r"[\w-]*\d[\w-]*")

# Correspondance entre les codes de statut de l'API et les libellés affichés au client.
STATUTS_LISIBLES = {
    "en_preparation": "en cours de préparation",
    "expediee": "expédiée",
    "en_livraison": "en cours de livraison",
    "livree": "livrée",
}


def extraire_numero(texte: Any) -> Optional[str]:
    """Extrait un numéro de commande valide d'un texte libre.

    Retourne le numéro si le texte contient exactement une référence composée
    uniquement de chiffres, sinon None.

    >>> extraire_numero("c'est la commande 4521")
    '4521'
    >>> extraire_numero("AB12") is None        # lettres et chiffres mélangés
    True
    >>> extraire_numero("4521 ou 1234") is None  # référence ambiguë
    True
    """
    if texte is None:
        return None
    references = MOTIF_REFERENCE.findall(str(texte))
    if len(references) != 1:
        return None
    reference = references[0]
    return reference if reference.isdigit() else None


def libelle_statut(code: str) -> str:
    """Traduit un code de statut de l'API en libellé lisible.

    Un code inconnu est affiché tel quel (sans « _ ») plutôt que de provoquer une erreur.
    """
    return STATUTS_LISIBLES.get(code, code.replace("_", " "))


class ValidateFormulaireSuiviCommande(FormValidationAction):
    """Validation des slots du form `formulaire_suivi_commande`."""

    def name(self) -> Text:
        return "validate_formulaire_suivi_commande"

    def validate_numero_commande(
        self,
        slot_value: Any,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: DomainDict,
    ) -> Dict[Text, Any]:
        """Accepte un numéro uniquement composé de chiffres ; sinon le form repose la question."""
        numero = extraire_numero(slot_value)
        if numero is None:
            dispatcher.utter_message(response="utter_numero_invalide")
            return {"numero_commande": None}
        return {"numero_commande": numero}


class ActionSuivreCommande(Action):
    """Consulte le statut d'une commande et le communique à l'utilisateur."""

    def __init__(self, client: Optional[ClientCommandes] = None) -> None:
        # Injection du client : permet d'utiliser un mock dans les tests.
        self.client = client or ClientCommandes()

    def name(self) -> Text:
        return "action_suivre_commande"

    async def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: DomainDict,
    ) -> List[EventType]:
        numero = tracker.get_slot("numero_commande")

        try:
            commande = await self.client.lire_commande(numero)
        except CommandeIntrouvable:
            dispatcher.utter_message(response="utter_commande_introuvable", numero=numero)
        except ApiIndisponible as erreur:
            logger.warning("API commandes indisponible : %s", erreur)
            dispatcher.utter_message(response="utter_api_indisponible")
        except ErreurApiCommandes as erreur:
            logger.error("Erreur inattendue de l'API commandes : %s", erreur)
            dispatcher.utter_message(response="utter_api_indisponible")
        else:
            dispatcher.utter_message(
                response="utter_statut_commande",
                numero=numero,
                statut=libelle_statut(commande["statut"]),
            )

        # Réinitialisation du slot : une nouvelle demande de suivi redemandera le numéro.
        return [SlotSet("numero_commande", None)]
