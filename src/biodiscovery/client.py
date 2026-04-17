"""BioDiscoveryClient — main entry point for the SDK."""

from __future__ import annotations

import json
from typing import Any, Optional

import httpx

from biodiscovery.auth import sign_request
from biodiscovery.models import Experiment, Module, ModuleIO, Project, Recipe, RecipeStep, WetLabOrder

_API_HOST = "researchstudio.us-east-1.api.aws"
_BASE_URL = f"https://{_API_HOST}"


class BioDiscoveryClient:
    """Unofficial Python client for the Amazon Bio Discovery API.

    Args:
        application_id: Your Bio Discovery application ID.
        access_key_id: AWS access key from ``/getcredentials``.
        secret_access_key: AWS secret key from ``/getcredentials``.
        session_token: AWS session token from ``/getcredentials``.
        region: AWS region (default ``us-east-1``).
    """

    def __init__(
        self,
        application_id: str,
        access_key_id: str,
        secret_access_key: str,
        session_token: Optional[str] = None,
        region: str = "us-east-1",
    ) -> None:
        self.application_id = application_id
        self._access_key = access_key_id
        self._secret_key = secret_access_key
        self._session_token = session_token
        self._region = region
        self._http = httpx.Client(timeout=120)

    # ── low-level ────────────────────────────────────────────────

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        payload.setdefault("applicationId", self.application_id)
        body = json.dumps(payload)
        url = f"{_BASE_URL}{path}"
        headers = sign_request(
            method="POST",
            url=url,
            headers={"content-type": "application/json"},
            body=body,
            access_key=self._access_key,
            secret_key=self._secret_key,
            session_token=self._session_token,
            region=self._region,
        )
        resp = self._http.post(url, content=body, headers=headers)
        resp.raise_for_status()
        return resp.json()

    # ── projects ─────────────────────────────────────────────────

    def get_project(self, project_id: str) -> Project:
        data = self._post("/getproject", {"projectId": project_id})
        return Project.model_validate(data)

    # ── experiments ──────────────────────────────────────────────

    def get_experiment(self, project_id: str, experiment_id: str) -> Experiment:
        data = self._post("/getexperiment", {
            "projectId": project_id,
            "experimentId": experiment_id,
        })
        return Experiment.model_validate(data)

    # ── modules ──────────────────────────────────────────────────

    def get_module(self, module_id: str, module_version: Optional[str] = None) -> Module:
        payload: dict[str, Any] = {"moduleId": module_id}
        if module_version:
            payload["moduleVersion"] = module_version
        data = self._post("/gethostedmodule", payload)
        # Parse nested ioSpecification JSON string
        mod = Module.model_validate(data)
        io_raw = data.get("ioSpecification")
        if isinstance(io_raw, str):
            mod.io_spec = ModuleIO.model_validate(json.loads(io_raw))
        return mod

    # ── recipes ──────────────────────────────────────────────────

    def get_recipe(self, recipe_id: str, recipe_version: str = "1.0") -> Recipe:
        data = self._post("/gethostedrecipe", {
            "recipeId": recipe_id,
            "recipeVersion": recipe_version,
        })
        recipe = Recipe.model_validate(data)
        # Parse the DAG definition
        defn_raw = data.get("recipeDefinition")
        if isinstance(defn_raw, str):
            defn = json.loads(defn_raw)
            recipe.steps = [RecipeStep.model_validate(s) for s in defn.get("modulesGraph", [])]
        return recipe

    # ── wet lab orders ───────────────────────────────────────────

    def list_wetlab_orders(
        self, project_id: str, experiment_id: str
    ) -> list[WetLabOrder]:
        data = self._post("/listwetlaborders", {
            "projectId": project_id,
            "experimentId": experiment_id,
        })
        return [WetLabOrder.model_validate(o) for o in data.get("wetlabOrders", [])]

    # ── user ─────────────────────────────────────────────────────

    def get_user_details(self) -> dict[str, Any]:
        return self._post("/getuserdetails", {})

    def list_feature_flags(self) -> list[str]:
        data = self._post("/listfrontendfeatures", {})
        return data.get("featureFlags", [])

    # ── context manager ──────────────────────────────────────────

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> BioDiscoveryClient:
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()
