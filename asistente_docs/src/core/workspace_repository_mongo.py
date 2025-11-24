# src/core/workspace_repository_mongo.py
from typing import Any, Dict, List, Optional
from datetime import datetime
from pymongo import MongoClient
from ..core.config import settings


class WorkspaceRepositoryMongo:
    """
    Guarda workspaces en MongoDB (no relacional).
    Colección: workspaces
    """

    def __init__(self):
        # agrega en tu config si quieres parametrizar:
        # MONGO_URL="mongodb://localhost:27017"
        mongo_url = getattr(settings, "MONGO_URL", "mongodb://localhost:27017")
        mongo_db = getattr(settings, "MONGO_DB", "asistente_docs")

        self.client = MongoClient(mongo_url)
        self.db = self.client[mongo_db]
        self.col = self.db["workspaces"]

    def create(self, workspace: Dict[str, Any]) -> str:
        workspace["created_at"] = workspace.get("created_at") or datetime.now().isoformat()
        workspace["updated_at"] = datetime.now().isoformat()
        res = self.col.insert_one(workspace)
        return str(res.inserted_id)

    def list(self) -> List[Dict[str, Any]]:
        items = list(self.col.find().sort("updated_at", -1))
        for w in items:
            w["id"] = str(w["_id"])
            w.pop("_id", None)
        return items

    def get(self, workspace_id: str) -> Optional[Dict[str, Any]]:
        w = self.col.find_one({"_id": self._oid(workspace_id)})
        if not w:
            return None
        w["id"] = str(w["_id"])
        w.pop("_id", None)
        return w

    def update(self, workspace_id: str, patch: Dict[str, Any]) -> bool:
        patch["updated_at"] = datetime.now().isoformat()
        res = self.col.update_one({"_id": self._oid(workspace_id)}, {"$set": patch})
        return res.modified_count > 0

    def delete(self, workspace_id: str) -> bool:
        res = self.col.delete_one({"_id": self._oid(workspace_id)})
        return res.deleted_count > 0

    def _oid(self, s: str):
        from bson import ObjectId
        return ObjectId(s)