from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routes import router

def create_app() -> FastAPI:
    app = FastAPI(
        title="Asistente de Documentos API",
        description="API REST para cargar PDFs y consultas inteligentes con IA",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc"
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ✅ Solo un router principal para no romper front
    app.include_router(router)

    return app