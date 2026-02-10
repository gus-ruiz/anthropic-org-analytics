"""Anthropic Admin API client for organization management."""

import time
from typing import Any
from urllib.parse import urlencode

import httpx


API_BASE = "https://api.anthropic.com"
API_VERSION = "2023-06-01"


class AnthropicAdminClient:
    """Client for the Anthropic Admin API.

    Requires an Admin API key (sk-ant-admin...) created from
    Console > Settings > Admin Keys by an organization admin.
    """

    def __init__(self, admin_api_key: str):
        if not admin_api_key.startswith("sk-ant-admin"):
            raise ValueError(
                "Invalid key format. Admin API keys start with 'sk-ant-admin'. "
                "Create one at Console > Settings > Admin Keys."
            )
        self._headers = {
            "x-api-key": admin_api_key,
            "anthropic-version": API_VERSION,
            "content-type": "application/json",
        }
        self._client = httpx.Client(base_url=API_BASE, headers=self._headers, timeout=30)

    def _get(self, path: str, params: dict[str, Any] | None = None) -> dict:
        resp = self._client.get(path, params=params)
        resp.raise_for_status()
        return resp.json()

    def _get_paginated(self, path: str, params: dict[str, Any] | None = None) -> list[dict]:
        """Fetch all pages from a paginated endpoint."""
        params = dict(params or {})
        results: list[dict] = []
        while True:
            data = self._get(path, params)
            results.extend(data.get("data", []))
            if not data.get("has_more"):
                break
            params["page"] = data["next_page"]
            time.sleep(0.1)
        return results

    # --- Organization ---

    def get_organization(self) -> dict:
        return self._get("/v1/organizations/me")

    # --- Members ---

    def list_members(self, limit: int = 100) -> list[dict]:
        return self._get_paginated("/v1/organizations/users", {"limit": limit})

    def get_member(self, user_id: str) -> dict:
        return self._get(f"/v1/organizations/users/{user_id}")

    # --- Workspaces ---

    def list_workspaces(self, include_archived: bool = False) -> list[dict]:
        return self._get_paginated(
            "/v1/organizations/workspaces",
            {"include_archived": str(include_archived).lower()},
        )

    def get_workspace(self, workspace_id: str) -> dict:
        return self._get(f"/v1/organizations/workspaces/{workspace_id}")

    def list_workspace_members(self, workspace_id: str) -> list[dict]:
        return self._get_paginated(f"/v1/organizations/workspaces/{workspace_id}/members")

    # --- API Keys ---

    def list_api_keys(self, workspace_id: str | None = None, status: str | None = None) -> list[dict]:
        params: dict[str, str] = {}
        if workspace_id:
            params["workspace_id"] = workspace_id
        if status:
            params["status"] = status
        return self._get_paginated("/v1/organizations/api_keys", params)

    def get_api_key(self, api_key_id: str) -> dict:
        return self._get(f"/v1/organizations/api_keys/{api_key_id}")

    # --- Usage Report (Messages) ---

    def get_usage_report(
        self,
        starting_at: str,
        ending_at: str | None = None,
        bucket_width: str = "1d",
        group_by: list[str] | None = None,
        api_key_ids: list[str] | None = None,
        workspace_ids: list[str] | None = None,
        models: list[str] | None = None,
        limit: int | None = None,
    ) -> list[dict]:
        params: dict[str, Any] = {
            "starting_at": starting_at,
            "bucket_width": bucket_width,
        }
        if ending_at:
            params["ending_at"] = ending_at
        if group_by:
            for g in group_by:
                params.setdefault("group_by[]", [])
                params["group_by[]"] = group_by
        if api_key_ids:
            params["api_key_ids[]"] = api_key_ids
        if workspace_ids:
            params["workspace_ids[]"] = workspace_ids
        if models:
            params["models[]"] = models
        if limit:
            params["limit"] = limit

        # Build query string manually for array params
        qs_parts: list[str] = []
        for k, v in params.items():
            if isinstance(v, list):
                for item in v:
                    qs_parts.append(f"{k}={item}")
            else:
                qs_parts.append(f"{k}={v}")
        query_string = "&".join(qs_parts)

        results: list[dict] = []
        page = None
        while True:
            url = f"/v1/organizations/usage_report/messages?{query_string}"
            if page:
                url += f"&page={page}"
            data = self._get(url)
            results.extend(data.get("data", []))
            if not data.get("has_more"):
                break
            page = data["next_page"]
            time.sleep(0.1)
        return results

    # --- Cost Report ---

    def get_cost_report(
        self,
        starting_at: str,
        ending_at: str | None = None,
        bucket_width: str = "1d",
        group_by: list[str] | None = None,
    ) -> list[dict]:
        params: dict[str, Any] = {
            "starting_at": starting_at,
            "bucket_width": bucket_width,
        }
        if ending_at:
            params["ending_at"] = ending_at

        qs_parts: list[str] = [f"{k}={v}" for k, v in params.items()]
        if group_by:
            for g in group_by:
                qs_parts.append(f"group_by[]={g}")
        query_string = "&".join(qs_parts)

        results: list[dict] = []
        page = None
        while True:
            url = f"/v1/organizations/cost_report?{query_string}"
            if page:
                url += f"&page={page}"
            data = self._get(url)
            results.extend(data.get("data", []))
            if not data.get("has_more"):
                break
            page = data["next_page"]
            time.sleep(0.1)
        return results

    # --- Claude Code Analytics ---

    def get_claude_code_usage(
        self,
        starting_at: str,
        limit: int = 1000,
    ) -> list[dict]:
        """Get per-user Claude Code analytics for a specific day (YYYY-MM-DD)."""
        return self._get_paginated(
            "/v1/organizations/usage_report/claude_code",
            {"starting_at": starting_at, "limit": limit},
        )

    def close(self):
        self._client.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
