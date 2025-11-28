# src/core/workspace_manager.py
from typing import Any, Dict, List, Optional
from datetime import datetime

from .workspace_repository_mongo import WorkspaceRepositoryMongo


class WorkspaceManager:
    """
    Capa de dominio para gestionar workspaces.

    Se apoya en WorkspaceRepositoryMongo pero aquí podemos centralizar
    cualquier lógica adicional (valores por defecto, normalización, etc.).
    """

    def __init__(self) -> None:
        self.repo = WorkspaceRepositoryMongo()

    # ------------------------------------------------------------------
    # CRUD
    # ------------------------------------------------------------------

    def create_workspace(self) -> Dict[str, Any]:
        """
        Crea un workspace vacío con timestamps normalizados.
        El nombre visible lo establecerá luego el frontend mediante PATCH.
        """
        now = datetime.now().isoformat()

        workspace: Dict[str, Any] = {
            "name": None,        # nombre amigable dado por el usuario
            "title": None,       # alias legacy para compatibilidad con frontend antiguo
            "tabs": [],
            "active_tab": None,
            "created_at": now,
            "updated_at": now,
        }

        mongo_id = self.repo.create(workspace)
        workspace["id"] = mongo_id
        return workspace

    def list_workspaces(self) -> List[Dict[str, Any]]:
        """
        Devuelve la lista ya normalizada desde el repositorio.
        """
        return self.repo.list()

    def get_workspace(self, workspace_id: str) -> Optional[Dict[str, Any]]:
        return self.repo.get(workspace_id)

    def update_workspace(self, workspace_id: str, patch: Dict[str, Any]) -> bool:
        """
        Actualiza un workspace.

        Si llega un campo ``name`` desde el frontend, reflejamos también ese valor
        en ``title`` para mantener compatibilidad con cualquier código antiguo
        que siga leyendo ``title``.
        """
        patch = dict(patch)
        if "name" in patch and "title" not in patch:
            patch["title"] = patch["name"]

        return self.repo.update(workspace_id, patch)

    def delete_workspace(self, workspace_id: str) -> bool:
        return self.repo.delete(workspace_id)