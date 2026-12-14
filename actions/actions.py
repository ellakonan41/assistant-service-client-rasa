"""Custom actions de l'assistant (exécutées par le serveur d'actions rasa-sdk).

Lancement : rasa run actions   (port 5055)

Contenu :
    - utilitaires : extraction du numéro de commande, contrôle de l'adresse, libellé des statuts ;
    - ValidateFormulaireSuiviCommande / ActionSuivreCommande : suivi de commande ;
    - ValidateFormulaireModificationAdresse / ActionModifierAdresse : modification de l'adresse.
"""

import logging
import re
from typing import Any, Dict, List, Optional, Text

from rasa_sdk import Action, FormValidationAction, Tracker
from rasa_sdk.events import EventType, SlotSet
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.types import DomainDict

from actions.client_commandes import (
    ApiIndisponible,
    ClientCommandes,
    CommandeDejaExpediee,
    CommandeIntrouvable,
    DonneesInvalides,
    ErreurApiCommandes,
)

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


def nettoyer_adresse(texte: Any) -> Optional[str]:
    """Retourne l'adresse nettoyée si elle est plausible, sinon None.

    Une adresse plausible fait au moins 10 caractères et contient des lettres
    et des chiffres (numéro de rue, code postal). Les espaces superflus sont supprimés.

    >>> nettoyer_adresse("  20 rue de la Paix,   75002 Paris ")
    '20 rue de la Paix, 75002 Paris'
    >>> nettoyer_adresse("Paris") is None
    True
    """
    if texte is None:
        return None
    adresse = " ".join(str(texte).split())
    if len(adresse) < 10:
        return None
    if not any(c.isalpha() for c in adresse) or not any(c.isdigit() for c in adresse):
        return None
    return adresse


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


class ValidateFormulaireModificationAdresse(FormValidationAction):
    """Validation des slots du form `formulaire_modification_adresse`.

    Le numéro est vérifié auprès de l'API dès sa saisie : si la commande est déjà
    expédiée ou si l'API est indisponible, le form s'arrête sans demander l'adresse.
    """

    def __init__(self, client: Optional[ClientCommandes] = None) -> None:
        self.client = client or ClientCommandes()

    def name(self) -> Text:
        return "validate_formulaire_modification_adresse"

    async def required_slots(
        self,
        domain_slots: List[Text],
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: DomainDict,
    ) -> List[Text]:
        """Arrête le form (aucun slot restant) lorsqu'un motif d'arrêt a été positionné."""
        if tracker.get_slot("motif_arret"):
            return []
        return domain_slots

    async def validate_numero_commande(
        self,
        slot_value: Any,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: DomainDict,
    ) -> Dict[Text, Any]:
        """Contrôle le format du numéro puis l'état de la commande auprès de l'API."""
        numero = extraire_numero(slot_value)
        if numero is None:
            dispatcher.utter_message(response="utter_numero_invalide")
            return {"numero_commande": None}

        try:
            commande = await self.client.lire_commande(numero)
        except CommandeIntrouvable:
            dispatcher.utter_message(response="utter_commande_introuvable", numero=numero)
            return {"numero_commande": None}
        except ErreurApiCommandes as erreur:
            logger.warning("Vérification de la commande impossible : %s", erreur)
            return {"numero_commande": numero, "motif_arret": "api_indisponible"}

        if commande["expediee"]:
            return {"numero_commande": numero, "motif_arret": "deja_expediee"}
        return {"numero_commande": numero}

    def validate_nouvelle_adresse(
        self,
        slot_value: Any,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: DomainDict,
    ) -> Dict[Text, Any]:
        """Accepte une adresse plausible ; sinon le form repose la question."""
        adresse = nettoyer_adresse(slot_value)
        if adresse is None:
            dispatcher.utter_message(response="utter_adresse_invalide")
            return {"nouvelle_adresse": None}
        return {"nouvelle_adresse": adresse}


class ActionModifierAdresse(Action):
    """Conclut le form de modification : enregistre la nouvelle adresse ou explique le refus."""

    def __init__(self, client: Optional[ClientCommandes] = None) -> None:
        self.client = client or ClientCommandes()

    def name(self) -> Text:
        return "action_modifier_adresse"

    async def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: DomainDict,
    ) -> List[EventType]:
        numero = tracker.get_slot("numero_commande")
        adresse = tracker.get_slot("nouvelle_adresse")
        motif_arret = tracker.get_slot("motif_arret")

        if motif_arret == "deja_expediee":
            dispatcher.utter_message(response="utter_commande_deja_expediee", numero=numero)
        elif motif_arret == "api_indisponible":
            dispatcher.utter_message(response="utter_api_indisponible")
        else:
            await self._enregistrer(dispatcher, numero, adresse)

        # Réinitialisation des slots du parcours pour une éventuelle nouvelle demande.
        return [
            SlotSet("numero_commande", None),
            SlotSet("nouvelle_adresse", None),
            SlotSet("motif_arret", None),
        ]

    async def _enregistrer(self, dispatcher: CollectingDispatcher, numero: str, adresse: str) -> None:
        """Appelle l'API ; le refus 409 reste géré si le colis est parti entre-temps."""
        try:
            commande = await self.client.modifier_adresse(numero, adresse)
        except CommandeDejaExpediee:
            dispatcher.utter_message(response="utter_commande_deja_expediee", numero=numero)
        except CommandeIntrouvable:
            dispatcher.utter_message(response="utter_commande_introuvable", numero=numero)
        except DonneesInvalides:
            dispatcher.utter_message(response="utter_adresse_invalide")
        except ApiIndisponible as erreur:
            logger.warning("API commandes indisponible : %s", erreur)
            dispatcher.utter_message(response="utter_api_indisponible")
        except ErreurApiCommandes as erreur:
            logger.error("Erreur inattendue de l'API commandes : %s", erreur)
            dispatcher.utter_message(response="utter_api_indisponible")
        else:
            dispatcher.utter_message(
                response="utter_adresse_modifiee",
                numero=numero,
                adresse=commande["adresse_livraison"],
            )
