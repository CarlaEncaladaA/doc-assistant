# src/core/workspace_manager.py
import uuid
from typing import Any, Dict, List, Optional
from datetime import datetime
from .workspace_repository_mongo import WorkspaceRepositoryMongo


class WorkspaceManager:
    """
    Lógica simple de workspaces:
    - tabs abiertos
    - pestaña activa
    - titulo auto
    """

    def __init__(self):
        self.repo = WorkspaceRepositoryMongo()

    def create_workspace(self, title: Optional[str] = None) -> Dict[str, Any]:
        ws_id = str(uuid.uuid4())
        workspace = {
            "workspace_id": ws_id,
            "title": title or f"Workspace {ws_id[:4]}",
            "tabs": [],
            "active_tab": None,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
        }
        mongo_id = self.repo.create(workspace)
        workspace["id"] = mongo_id
        return workspace

    def list_workspaces(self) -> List[Dict[str, Any]]:
        return self.repo.list()

    def get_workspace(self, mongo_id: str) -> Optional[Dict[str, Any]]:
        return self.repo.get(mongo_id)

    def update_workspace(self, mongo_id: str, patch: Dict[str, Any]) -> bool:
        return self.repo.update(mongo_id, patch)

    def delete_workspace(self, mongo_id: str) -> bool:
        return self.repo.delete(mongo_id)