"""Report generation from Anthropic Admin API data."""

import csv
import io
import json
from datetime import datetime, timedelta, timezone
from typing import Any

from .client import AnthropicAdminClient


def _format_tokens(n: int | None) -> str:
    if n is None:
        return "0"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}K"
    return str(n)


def _cents_to_dollars(cents_str: str | None) -> str:
    if not cents_str:
        return "$0.00"
    return f"${float(cents_str) / 100:.2f}"


class OrgReporter:
    """Generates usage reports for a DinoCloud (or any) Anthropic organization."""

    def __init__(self, client: AnthropicAdminClient):
        self.client = client
        self._api_key_cache: dict[str, dict] | None = None
        self._members_cache: list[dict] | None = None

    # --- Caches ---

    def _get_api_keys_map(self) -> dict[str, dict]:
        if self._api_key_cache is None:
            keys = self.client.list_api_keys()
            self._api_key_cache = {k["id"]: k for k in keys}
        return self._api_key_cache

    def _get_members(self) -> list[dict]:
        if self._members_cache is None:
            self._members_cache = self.client.list_members()
        return self._members_cache

    # --- Organization Overview ---

    def org_overview(self) -> dict:
        org = self.client.get_organization()
        members = self._get_members()
        workspaces = self.client.list_workspaces()
        api_keys = self.client.list_api_keys()

        return {
            "organization": org,
            "total_members": len(members),
            "members": members,
            "total_workspaces": len(workspaces),
            "workspaces": workspaces,
            "total_api_keys": len(api_keys),
            "api_keys_active": len([k for k in api_keys if k.get("status") == "active"]),
        }

    # --- Usage by API Key (proxy for per-user) ---

    def usage_by_api_key(
        self,
        starting_at: str,
        ending_at: str | None = None,
        bucket_width: str = "1d",
    ) -> list[dict]:
        """Get usage grouped by API key, enriched with key name/creator info."""
        raw = self.client.get_usage_report(
            starting_at=starting_at,
            ending_at=ending_at,
            bucket_width=bucket_width,
            group_by=["api_key_id"],
        )
        keys_map = self._get_api_keys_map()

        enriched = []
        for entry in raw:
            key_id = entry.get("api_key_id")
            key_info = keys_map.get(key_id, {}) if key_id else {}
            enriched.append({
                "api_key_id": key_id,
                "api_key_name": key_info.get("name", "Unknown / Console"),
                "created_by_id": key_info.get("created_by", {}).get("id") if key_info.get("created_by") else None,
                "created_by_name": key_info.get("created_by", {}).get("name") if key_info.get("created_by") else None,
                "input_tokens": entry.get("uncached_input_tokens", 0),
                "cache_read_tokens": entry.get("cache_read_input_tokens", 0),
                "output_tokens": entry.get("output_tokens", 0),
                "total_tokens": (
                    entry.get("uncached_input_tokens", 0)
                    + entry.get("cache_read_input_tokens", 0)
                    + entry.get("output_tokens", 0)
                ),
                "web_search_requests": (entry.get("server_tool_use", {}) or {}).get("web_search_requests", 0),
                "bucket_start": entry.get("bucket_start_time"),
            })
        return enriched

    # --- Usage by Model ---

    def usage_by_model(
        self,
        starting_at: str,
        ending_at: str | None = None,
        bucket_width: str = "1d",
    ) -> list[dict]:
        raw = self.client.get_usage_report(
            starting_at=starting_at,
            ending_at=ending_at,
            bucket_width=bucket_width,
            group_by=["model"],
        )
        results = []
        for entry in raw:
            total = (
                entry.get("uncached_input_tokens", 0)
                + entry.get("cache_read_input_tokens", 0)
                + entry.get("output_tokens", 0)
            )
            results.append({
                "model": entry.get("model", "unknown"),
                "input_tokens": entry.get("uncached_input_tokens", 0),
                "cache_read_tokens": entry.get("cache_read_input_tokens", 0),
                "output_tokens": entry.get("output_tokens", 0),
                "total_tokens": total,
                "bucket_start": entry.get("bucket_start_time"),
            })
        return results

    # --- Usage by Workspace ---

    def usage_by_workspace(
        self,
        starting_at: str,
        ending_at: str | None = None,
        bucket_width: str = "1d",
    ) -> list[dict]:
        raw = self.client.get_usage_report(
            starting_at=starting_at,
            ending_at=ending_at,
            bucket_width=bucket_width,
            group_by=["workspace_id"],
        )
        workspaces = {w["id"]: w["display_name"] for w in self.client.list_workspaces()}

        results = []
        for entry in raw:
            ws_id = entry.get("workspace_id")
            total = (
                entry.get("uncached_input_tokens", 0)
                + entry.get("cache_read_input_tokens", 0)
                + entry.get("output_tokens", 0)
            )
            results.append({
                "workspace_id": ws_id,
                "workspace_name": workspaces.get(ws_id, "Default Workspace") if ws_id else "Default Workspace",
                "input_tokens": entry.get("uncached_input_tokens", 0),
                "cache_read_tokens": entry.get("cache_read_input_tokens", 0),
                "output_tokens": entry.get("output_tokens", 0),
                "total_tokens": total,
                "bucket_start": entry.get("bucket_start_time"),
            })
        return results

    # --- Cost Report ---

    def cost_report(
        self,
        starting_at: str,
        ending_at: str | None = None,
        group_by: list[str] | None = None,
    ) -> list[dict]:
        raw = self.client.get_cost_report(
            starting_at=starting_at,
            ending_at=ending_at,
            group_by=group_by,
        )
        results = []
        for entry in raw:
            results.append({
                "amount_usd": _cents_to_dollars(entry.get("amount")),
                "amount_cents": entry.get("amount"),
                "cost_type": entry.get("cost_type"),
                "token_type": entry.get("token_type"),
                "model": entry.get("model"),
                "workspace_id": entry.get("workspace_id"),
                "bucket_start": entry.get("bucket_start_time"),
            })
        return results

    # --- Claude Code Per-User Analytics ---

    def claude_code_per_user(self, date: str) -> list[dict]:
        """Get Claude Code usage per user for a given date (YYYY-MM-DD)."""
        raw = self.client.get_claude_code_usage(starting_at=date)
        results = []
        for entry in raw:
            actor = entry.get("user_actor") or entry.get("api_actor") or {}
            email = actor.get("email_address", actor.get("api_key_name", "unknown"))

            total_input = 0
            total_output = 0
            total_cost_cents = 0.0
            models_used = []
            for m in entry.get("model_breakdown", []):
                tokens = m.get("tokens", {})
                total_input += tokens.get("input", 0) + tokens.get("cache_read", 0)
                total_output += tokens.get("output", 0)
                cost = m.get("estimated_cost", {})
                total_cost_cents += float(cost.get("amount", 0))
                models_used.append(m.get("model", "unknown"))

            loc = entry.get("lines_of_code", {})
            results.append({
                "user_email": email,
                "sessions": entry.get("num_sessions", 0),
                "lines_added": loc.get("added", 0),
                "lines_removed": loc.get("removed", 0),
                "commits": entry.get("commits_by_claude_code", 0),
                "pull_requests": entry.get("pull_requests_by_claude_code", 0),
                "total_input_tokens": total_input,
                "total_output_tokens": total_output,
                "estimated_cost_usd": f"${total_cost_cents / 100:.2f}",
                "models_used": list(set(models_used)),
                "terminal": entry.get("terminal_type"),
            })
        return results

    # --- Aggregated Summary ---

    def full_summary(
        self,
        starting_at: str,
        ending_at: str | None = None,
    ) -> dict:
        """Generate a complete organization analytics summary."""
        org = self.org_overview()
        by_key = self.usage_by_api_key(starting_at, ending_at)
        by_model = self.usage_by_model(starting_at, ending_at)
        by_workspace = self.usage_by_workspace(starting_at, ending_at)
        costs = self.cost_report(starting_at, ending_at)

        total_tokens = sum(e["total_tokens"] for e in by_key)
        total_cost = sum(float(e.get("amount_cents") or 0) for e in costs)

        return {
            "period": {"from": starting_at, "to": ending_at or "now"},
            "organization": org["organization"],
            "total_members": org["total_members"],
            "total_workspaces": org["total_workspaces"],
            "total_api_keys": org["total_api_keys"],
            "active_api_keys": org["api_keys_active"],
            "total_tokens_used": total_tokens,
            "total_tokens_formatted": _format_tokens(total_tokens),
            "total_cost_usd": f"${total_cost / 100:.2f}",
            "usage_by_api_key": by_key,
            "usage_by_model": by_model,
            "usage_by_workspace": by_workspace,
            "cost_breakdown": costs,
        }

    # --- Export ---

    def export_csv(self, data: list[dict], filename: str) -> str:
        if not data:
            return ""
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=data[0].keys())
        writer.writeheader()
        writer.writerows(data)
        content = output.getvalue()
        with open(filename, "w") as f:
            f.write(content)
        return filename

    def export_json(self, data: Any, filename: str) -> str:
        with open(filename, "w") as f:
            json.dump(data, f, indent=2, default=str)
        return filename
