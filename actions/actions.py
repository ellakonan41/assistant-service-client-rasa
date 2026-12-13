"""
Custom actions : le code Python appelé par le bot.

Le serveur Rasa décide QUELLE action lancer ; le serveur d'actions (rasa-sdk,
port 5055) exécute ce code. Lancer le serveur d'actions :
    rasa run actions

Contenu :
- fonctions utilitaires : extraire un numéro, traduire un statut ;
- ValidateFormulaireSuiviCommande : vérifie le numéro saisi dans le form ;
- ActionSuivreCommande : appelle l'API et répond à l'utilisateur.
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


# ---------------------------------------------------------------------------
# Fonctions utilitaires
# ---------------------------------------------------------------------------
# Une « référence » = un mot qui contient au moins un chiffre (ex. 4521, AB12, CMD-45).
MOTIF_REFERENCE = re.compile(r"[\w-]*\d[\w-]*")

# Traduction des codes techniques de l'API en texte lisible pour le client.
STATUTS_LISIBLES = {
    "en_preparation": "en cours de préparation",
    "expediee": "expédiée",
    "en_livraison": "en cours de livraison",
    "livree": "livrée",
}


def extraire_numero(texte: Any) -> Optional[str]:
    """Renvoie le numéro de commande contenu dans le texte, ou None s'il est invalide.

    Exemples :
        "4521"                    -> "4521"
        "c'est la commande 4521"  -> "4521"
        "AB12"                    -> None  (lettres mélangées aux chiffres)
        "bonjour"                 -> None  (aucun numéro)
        "4521 ou 1234"            -> None  (ambigu : plusieurs numéros)
    """
    if texte is None:
        return None
    references = MOTIF_REFERENCE.findall(str(texte))
    if len(references) != 1:
        return None
    reference = references[0]
    return reference if reference.isdigit() else None


def libelle_statut(code: str) -> str:
    """Traduit un code de statut (« en_livraison ») en texte (« en cours de livraison »)."""
    # Si l'API invente un nouveau statut, on affiche le code sans les « _ » plutôt que de planter.
    return STATUTS_LISIBLES.get(code, code.replace("_", " "))


# ---------------------------------------------------------------------------
# Validation du form de suivi de commande
# ---------------------------------------------------------------------------
class ValidateFormulaireSuiviCommande(FormValidationAction):
    """Vérifie chaque slot du form `formulaire_suivi_commande`.

    Rasa appelle automatiquement `validate_<nom_du_slot>` quand le slot est rempli.
    - on renvoie {slot: valeur} pour accepter (éventuellement nettoyée) ;
    - on renvoie {slot: None} pour refuser : le form repose alors la question.
    """

    def name(self) -> Text:
        # Convention Rasa : "validate_" + nom du form.
        return "validate_formulaire_suivi_commande"

    def validate_numero_commande(
        self,
        slot_value: Any,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: DomainDict,
    ) -> Dict[Text, Any]:
        numero = extraire_numero(slot_value)
        if numero is None:
            dispatcher.utter_message(response="utter_numero_invalide")
            return {"numero_commande": None}
        return {"numero_commande": numero}


# ---------------------------------------------------------------------------
# Action : suivi de commande
# ---------------------------------------------------------------------------
class ActionSuivreCommande(Action):
    """Interroge l'API et donne le statut de la commande à l'utilisateur."""

    def __init__(self, client: Optional[ClientCommandes] = None) -> None:
        # Le client peut être injecté (tests avec un mock) ; sinon on crée le vrai.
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
            # Pas d'erreur : on transforme la réponse technique en phrase claire.
            dispatcher.utter_message(
                response="utter_statut_commande",
                numero=numero,
                statut=libelle_statut(commande["statut"]),
            )

        # On vide le slot : la prochaine demande repartira d'un numéro neuf.
        return [SlotSet("numero_commande", None)]
