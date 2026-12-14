# Assistant conversationnel de service client — Rasa

Assistant de service client pour une boutique en ligne fictive, construit avec **Rasa Open Source 3.6**. Il répond aux demandes des clients en interrogeant une **API de commandes** développée avec **FastAPI**.

---

## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Architecture](#architecture)
- [Stack technique](#stack-technique)
- [Structure du dépôt](#structure-du-dépôt)
- [Installation](#installation)
- [Lancement](#lancement)
- [Exemples de conversations](#exemples-de-conversations)
- [API de commandes](#api-de-commandes)
- [Tests](#tests)
- [Choix techniques](#choix-techniques)

---

## Fonctionnalités

**Suivi de commande**
- Compréhension de la demande en français, avec ou sans numéro de commande dans la phrase.
- Collecte du numéro via un **form** lorsqu'il est manquant.
- **Validation** de la saisie : le numéro doit être composé uniquement de chiffres.
- Consultation de l'API et traduction du statut technique en message clair (`en_livraison` → « en cours de livraison »).

**Modification de l'adresse de livraison**
- **Form à deux champs** : numéro de commande, puis nouvelle adresse.
- **Vérification anticipée** : l'état de la commande est contrôlé auprès de l'API dès la saisie du numéro ; si elle est déjà expédiée, le form s'arrête avec un refus explicite, sans demander l'adresse.
- **Validation de l'adresse** : longueur minimale, présence d'un numéro et d'un nom de voie ; espaces superflus supprimés.
- Enregistrement via `PUT /commandes/{numero}/adresse`, avec gestion du refus (409) si le colis part entre-temps.

**Gestion des cas limites**
- Numéro invalide (`AB12`) ou adresse incomplète : refus explicite et nouvelle demande.
- Commande introuvable (404) : message dédié et nouvelle demande du numéro.
- Commande déjà expédiée (409) : refus poli de la modification.
- API indisponible ou trop lente (timeout de 3 s) : message de repli et arrêt propre du parcours, sans blocage de la conversation.

---

## Architecture

```text
                ┌──────────────────────┐
  Utilisateur ─►│  Serveur Rasa :5005  │  NLU (intent + entités) et gestion du dialogue
                └──────────┬───────────┘  (rules, stories, forms)
                           │ custom actions
                           ▼
                ┌──────────────────────┐
                │ Serveur d'actions    │  Validation des forms, logique métier,
                │ rasa-sdk :5055       │  client HTTP asynchrone (ClientCommandes)
                └──────────┬───────────┘
                           │ HTTP (httpx, timeout 3 s)
                           ▼
                ┌──────────────────────┐
                │ API Commandes :8000  │  FastAPI, données simulées en mémoire
                └──────────────────────┘
```

Déroulé d'une demande de suivi :

1. « Où en est ma commande 4521 ? » → le NLU détecte l'intent `suivre_commande` et l'entité `numero_commande = 4521`.
2. Une rule active le form `formulaire_suivi_commande` ; le numéro est déjà présent, il est validé.
3. Le form terminé, l'action `action_suivre_commande` appelle `GET /commandes/4521`.
4. La réponse (`statut: en_livraison`) est traduite : « Votre commande 4521 est en cours de livraison. »

Déroulé d'une modification d'adresse :

1. « Je veux changer mon adresse de livraison » → intent `modifier_adresse` → activation du form `formulaire_modification_adresse`.
2. Numéro saisi → validation du format puis `GET /commandes/{numero}` : commande introuvable → nouvelle demande ; commande expédiée ou API indisponible → arrêt anticipé du form.
3. Adresse saisie → validation et normalisation.
4. Form terminé → l'action `action_modifier_adresse` appelle `PUT /commandes/{numero}/adresse` ou explique le refus.

---

## Stack technique

| Domaine | Outils |
|---|---|
| Assistant conversationnel | Rasa Open Source 3.6 (NLU DIET, RulePolicy, TEDPolicy, forms), rasa-sdk |
| Custom actions | Python 3.10, programmation orientée objet, `httpx.AsyncClient` |
| API simulée | FastAPI, Pydantic, Uvicorn |
| Tests | pytest, TestClient FastAPI, `rasa data validate`, `rasa test` |
| Interface de démonstration | Gradio (canal REST de Rasa) |
| Conteneurisation et déploiement | Docker, Hugging Face Spaces |
| CI/CD | GitHub Actions |

---

## Structure du dépôt

```text
assistant-service-client-rasa/
├── actions/                   # Custom actions (serveur d'actions)
│   ├── actions.py             #   validation des forms, actions de suivi et de modification
│   └── client_commandes.py    #   client HTTP de l'API et exceptions métier
├── api_commandes/             # API de commandes simulée (FastAPI)
│   ├── main.py                #   création de l'application
│   ├── routes.py              #   endpoints
│   ├── schemas.py             #   modèles Pydantic
│   └── donnees.py             #   stockage en mémoire
├── data/
│   ├── nlu.yml                # exemples d'entraînement par intent
│   ├── rules.yml              # comportements déterministes et forms
│   └── stories.yml            # exemples de conversations
├── tests/
│   ├── test_api.py            # tests de l'API
│   └── test_stories.yml       # conversations de test (rasa test)
├── config.yml                 # pipeline NLU et policies
├── domain.yml                 # intents, entités, slots, forms, réponses
├── endpoints.yml              # adresse du serveur d'actions
├── credentials.yml            # canaux (REST)
├── requirements.txt
└── pytest.ini
```

---

## Installation

**Prérequis :** Python **3.10** (Rasa 3.6 ne supporte pas les versions plus récentes).

```bash
git clone <url-du-depot>
cd assistant-service-client-rasa

python3.10 -m venv .venv          # Windows : py -3.10 -m venv .venv
source .venv/bin/activate         # Windows : .\.venv\Scripts\activate

pip install -r requirements.txt
rasa train
```

> Sous Windows, placer le projet dans un chemin court (ex. `C:\Projets\`) : certaines dépendances de Rasa dépassent sinon la limite de longueur des chemins.

---

## Lancement

Trois processus, chacun dans un terminal avec l'environnement virtuel activé :

```bash
# 1. API de commandes
uvicorn api_commandes.main:app --port 8000

# 2. Serveur d'actions
rasa run actions

# 3. Assistant en ligne de commande
rasa shell
```

Pour exposer l'assistant en HTTP (canal REST) à la place de `rasa shell` :

```bash
rasa run --enable-api --port 5005

curl -X POST http://127.0.0.1:5005/webhooks/rest/webhook \
     -H "Content-Type: application/json" \
     -d '{"sender": "client-1", "message": "où en est ma commande 4521 ?"}'
```

Variables d'environnement :

| Variable | Rôle | Défaut |
|---|---|---|
| `API_COMMANDES_URL` | URL de l'API utilisée par les actions | `http://127.0.0.1:8000` |
| `API_COMMANDES_TIMEOUT` | Délai maximal d'un appel à l'API (s) | `3` |
| `API_LATENCE_SECONDES` | Latence artificielle de l'API, pour tester les timeouts | `0` |

---

## Exemples de conversations

Numéro fourni dans la demande :
```text
Utilisateur : où en est ma commande 4521 ?
Assistant   : Votre commande 4521 est en cours de livraison.
```

Numéro manquant :
```text
Utilisateur : je voudrais suivre ma commande
Assistant   : Quel est votre numéro de commande ? (par exemple 4521)
Utilisateur : c'est la 1234
Assistant   : Votre commande 1234 est en cours de préparation.
```

Numéro invalide :
```text
Utilisateur : où est mon colis ?
Assistant   : Quel est votre numéro de commande ? (par exemple 4521)
Utilisateur : AB12
Assistant   : Ce numéro de commande n'est pas valide : il doit contenir uniquement des chiffres.
Assistant   : Quel est votre numéro de commande ? (par exemple 4521)
Utilisateur : 7788
Assistant   : Votre commande 7788 est livrée.
```

Commande introuvable / API indisponible :
```text
Utilisateur : suivi de ma commande 9999
Assistant   : Je ne trouve aucune commande portant le numéro 9999. Pouvez-vous vérifier le numéro ?

Utilisateur : où en est ma commande 4521 ?        (API arrêtée ou réponse > 3 s)
Assistant   : Désolé, notre service de gestion des commandes est momentanément indisponible. Merci de réessayer dans quelques minutes.
```

Modification d'adresse :
```text
Utilisateur : je veux changer mon adresse de livraison
Assistant   : Quel est votre numéro de commande ? (par exemple 4521)
Utilisateur : 1234
Assistant   : Quelle est la nouvelle adresse de livraison ? (numéro, rue, code postal et ville)
Utilisateur : Paris
Assistant   : Cette adresse semble incomplète : merci d'indiquer le numéro, la rue, le code postal et la ville.
Assistant   : Quelle est la nouvelle adresse de livraison ? (numéro, rue, code postal et ville)
Utilisateur : 20 rue de la Paix, 75002 Paris
Assistant   : C'est noté : la commande 1234 sera livrée au 20 rue de la Paix, 75002 Paris.
```

Commande déjà expédiée :
```text
Utilisateur : changer l'adresse de ma commande 4521
Assistant   : Désolé, la commande 4521 est déjà partie : son adresse de livraison ne peut plus être modifiée.
```

---

## API de commandes

Documentation interactive : `http://127.0.0.1:8000/docs`

| Méthode | Route | Description | Codes |
|---|---|---|---|
| `GET` | `/health` | Disponibilité | 200 |
| `GET` | `/commandes/{numero}` | Statut et adresse d'une commande | 200, 404, 422 |
| `PUT` | `/commandes/{numero}/adresse` | Modification de l'adresse de livraison | 200, 404, 409, 422 |
| `POST` | `/demandes-conseiller` | Demande de rappel par un conseiller | 201, 422 |

Jeu de données :

| Commande | Statut | Expédiée |
|---|---|---|
| 4521 | en cours de livraison | oui |
| 1234 | en cours de préparation | non |
| 7788 | livrée | oui |
| 3300 | expédiée | oui |

---

## Tests

```bash
pytest -v              # tests de l'API (10 tests)
rasa data validate     # cohérence des données d'entraînement
rasa test              # conversations de test de bout en bout
```

Couverture de l'API : cas nominaux, commande introuvable (404), commande déjà expédiée (409), données invalides (422).

---

## Choix techniques

- **Approche Rasa classique** (NLU + rules/stories + forms) : comportement prévisible et testable, adapté à des parcours métier bien définis.
- **Client HTTP dédié (`ClientCommandes`)** : l'URL, le timeout et la gestion des erreurs sont centralisés. Les erreurs HTTP sont converties en exceptions métier (`CommandeIntrouvable`, `ApiIndisponible`) ; les actions se limitent au choix du message. Le client est injectable, ce qui permet de le remplacer par un mock en test.
- **Appels asynchrones** (`httpx.AsyncClient`, `async def run`) : l'attente d'une réponse de l'API ne bloque pas le traitement des autres conversations, ce qui est déterminant pour une forte volumétrie.
- **Timeout court (3 s) et message de repli** : en cas de lenteur ou de panne de l'API, l'utilisateur reçoit une réponse claire au lieu d'une attente indéfinie.
- **Validation en deux niveaux** : le form refuse les saisies invalides avant tout appel, l'API applique ses propres contrôles (422).
- **Arrêt anticipé du form** : la validation du numéro interroge l'API et peut terminer le form (surcharge de `required_slots`) lorsque la commande est déjà expédiée, pour ne pas faire saisir une adresse inutilement. Le refus 409 reste géré à l'enregistrement si l'état change entre-temps.
- **Slots remplis selon le contexte** : les conditions de mapping empêchent un code postal saisi dans l'adresse d'écraser le numéro de commande.
- **Messages dans `domain.yml`** : les textes sont séparés de la logique ; les actions fournissent uniquement les variables.
- **Versions figées** : Rasa 3.6 impose pydantic 1.x et websockets 10.x ; FastAPI et Uvicorn sont fixés sur des versions compatibles pour un environnement unique et reproductible.
