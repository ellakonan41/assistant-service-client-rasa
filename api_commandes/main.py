"""
Point d'entrée de l'API de commandes simulée : il crée l'application et branche les routes.

Organisation du dossier api_commandes/ :
    main.py     → crée l'application FastAPI (ce fichier, l'« orchestrateur »)
    routes.py   → les routes (logique HTTP)
    schemas.py  → la forme des données (modèles Pydantic)
    donnees.py  → les données en mémoire (le « stockage »)

Lancer l'API :
    uvicorn api_commandes.main:app --port 8000 --reload
Documentation interactive :
    http://localhost:8000/docs
"""

from fastapi import FastAPI

from api_commandes.routes import router

app = FastAPI(
    title="API Commandes (simulée)",
    description="Fausse API de commandes utilisée par l'assistant Rasa.",
    version="1.0.0",
)

# Branche toutes les routes définies dans routes.py sur l'application.
app.include_router(router)
