# src/core/workspace_repository_mongo.py
from typing import Any, Dict, List, Optional
from datetime import datetime

from pymongo import MongoClient

from ..core.config import settings


class WorkspaceRepositoryMongo:
    """
    Repositorio MongoDB para workspaces.

    Estructura base del documento en la colección ``workspaces``:

    {
        _id: ObjectId,
        name: str | None,        # nombre visible dado por el usuario
        title: str | None,       # alias legacy para compatibilidad con frontend antiguo
        tabs: list[dict],        # pestañas abiertas en el workspace
        active_tab: str | None,  # id de la pestaña activa
        created_at: str,         # ISO datetime
        updated_at: str,         # ISO datetime
    }
    """

    def __init__(self) -> None:
        # Si en config no existieran estas constantes, ponemos valores por defecto
        mongo_url: str = getattr(settings, "MONGO_URL", "mongodb://localhost:27017")
        db_name: str = getattr(settings, "MONGO_DB_NAME", "assistant_docs")

        self.client = MongoClient(mongo_url)
        self.db = self.client[db_name]
        self.col = self.db["workspaces"]

    # CRUD básico ----------------------------------------------------------

    def create(self, workspace: Dict[str, Any]) -> str:
        """
        Inserta un workspace y devuelve el ID como string.
        Se asegura de setear created_at / updated_at.
        """
        now = datetime.now().isoformat()

        workspace = dict(workspace)  # no mutar el dict externo
        workspace.setdefault("created_at", now)
        workspace.setdefault("updated_at", now)

        res = self.col.insert_one(workspace)
        return str(res.inserted_id)

    def list(self) -> List[Dict[str, Any]]:
        """
        Devuelve todos los workspaces ordenados por updated_at descendente.
        Normaliza el campo ``id`` y elimina ``_id``.
        """
        results: List[Dict[str, Any]] = []
        cursor = self.col.find({}).sort("updated_at", -1)

        for w in cursor:
            w = dict(w)
            w["id"] = str(w.pop("_id"))
            results.append(w)

        return results

    def get(self, workspace_id: str) -> Optional[Dict[str, Any]]:
        doc = self.col.find_one({"_id": self._oid(workspace_id)})
        if not doc:
            return None

        w = dict(doc)
        w["id"] = str(w.pop("_id"))
        return w

    def update(self, workspace_id: str, patch: Dict[str, Any]) -> bool:
        patch = dict(patch)
        patch["updated_at"] = datetime.now().isoformat()
        res = self.col.update_one({"_id": self._oid(workspace_id)}, {"$set": patch})
        return res.modified_count > 0

    def delete(self, workspace_id: str) -> bool:
        res = self.col.delete_one({"_id": self._oid(workspace_id)})
        return res.deleted_count > 0

    # Utilidades internas --------------------------------------------------

    def _oid(self, s: str):
        from bson import ObjectId

        return ObjectId(s)