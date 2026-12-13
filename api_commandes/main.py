"""Point d'entrée de l'API de commandes simulée.

Organisation du paquet :
    main.py     création de l'application et enregistrement des routes
    routes.py   endpoints HTTP
    schemas.py  modèles Pydantic (entrées et sorties)
    donnees.py  stockage en mémoire

Lancement : uvicorn api_commandes.main:app --port 8000
Documentation interactive : http://127.0.0.1:8000/docs
"""

from fastapi import FastAPI

from api_commandes.routes import router

app = FastAPI(
    title="API Commandes (simulée)",
    description="API de commandes simulée, consommée par l'assistant Rasa.",
    version="1.0.0",
)

app.include_router(router)
