"""CLI for Anthropic Organization Analytics."""

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone

from .client import AnthropicAdminClient
from .reports import OrgReporter


def get_client() -> AnthropicAdminClient:
    key = os.environ.get("ANTHROPIC_ADMIN_KEY")
    if not key:
        print("Error: ANTHROPIC_ADMIN_KEY environment variable not set.")
        print("Get your Admin API key from: Console > Settings > Admin Keys")
        print("Then run: export ANTHROPIC_ADMIN_KEY='sk-ant-admin...'")
        sys.exit(1)
    return AnthropicAdminClient(key)


def default_start() -> str:
    """Default to 7 days ago."""
    dt = datetime.now(timezone.utc) - timedelta(days=7)
    return dt.strftime("%Y-%m-%dT00:00:00Z")


def default_today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _print_json(data):
    print(json.dumps(data, indent=2, default=str))


def _print_table(rows: list[dict], columns: list[str] | None = None):
    if not rows:
        print("No data found.")
        return
    cols = columns or list(rows[0].keys())
    widths = {c: max(len(c), max(len(str(r.get(c, ""))) for r in rows)) for c in cols}

    header = " | ".join(c.ljust(widths[c]) for c in cols)
    sep = "-+-".join("-" * widths[c] for c in cols)
    print(header)
    print(sep)
    for r in rows:
        line = " | ".join(str(r.get(c, "")).ljust(widths[c]) for c in cols)
        print(line)


# --- Commands ---

def cmd_org(args):
    """Show organization overview."""
    with get_client() as client:
        reporter = OrgReporter(client)
        overview = reporter.org_overview()

    if args.json:
        _print_json(overview)
        return

    org = overview["organization"]
    print(f"\n  Organization: {org.get('name', 'N/A')}")
    print(f"  ID:           {org.get('id', 'N/A')}")
    print(f"  Members:      {overview['total_members']}")
    print(f"  Workspaces:   {overview['total_workspaces']}")
    print(f"  API Keys:     {overview['total_api_keys']} ({overview['api_keys_active']} active)")
    print()


def cmd_members(args):
    """List all organization members."""
    with get_client() as client:
        reporter = OrgReporter(client)
        members = reporter._get_members()

    if args.json:
        _print_json(members)
        return

    print(f"\n  Organization Members ({len(members)} total)\n")
    rows = []
    for m in members:
        rows.append({
            "ID": m.get("id", ""),
            "Name": m.get("name", "N/A"),
            "Email": m.get("email", "N/A"),
            "Role": m.get("role", "N/A"),
            "Added": m.get("created_at", "")[:10],
        })
    _print_table(rows)
    print()


def cmd_usage(args):
    """Show token usage report."""
    with get_client() as client:
        reporter = OrgReporter(client)

        if args.by == "api_key":
            data = reporter.usage_by_api_key(args.start, args.end, args.bucket)
            if args.json:
                _print_json(data)
                return
            if args.csv:
                f = reporter.export_csv(data, args.csv)
                print(f"Exported to {f}")
                return
            print(f"\n  Usage by API Key ({args.start} to {args.end or 'now'})\n")
            rows = []
            for d in data:
                rows.append({
                    "API Key": d["api_key_name"][:30],
                    "Input Tokens": str(d["input_tokens"]),
                    "Cache Read": str(d["cache_read_tokens"]),
                    "Output Tokens": str(d["output_tokens"]),
                    "Total": str(d["total_tokens"]),
                })
            _print_table(rows)

        elif args.by == "model":
            data = reporter.usage_by_model(args.start, args.end, args.bucket)
            if args.json:
                _print_json(data)
                return
            if args.csv:
                f = reporter.export_csv(data, args.csv)
                print(f"Exported to {f}")
                return
            print(f"\n  Usage by Model ({args.start} to {args.end or 'now'})\n")
            rows = []
            for d in data:
                rows.append({
                    "Model": d["model"],
                    "Input Tokens": str(d["input_tokens"]),
                    "Cache Read": str(d["cache_read_tokens"]),
                    "Output Tokens": str(d["output_tokens"]),
                    "Total": str(d["total_tokens"]),
                })
            _print_table(rows)

        elif args.by == "workspace":
            data = reporter.usage_by_workspace(args.start, args.end, args.bucket)
            if args.json:
                _print_json(data)
                return
            if args.csv:
                f = reporter.export_csv(data, args.csv)
                print(f"Exported to {f}")
                return
            print(f"\n  Usage by Workspace ({args.start} to {args.end or 'now'})\n")
            rows = []
            for d in data:
                rows.append({
                    "Workspace": d["workspace_name"][:30],
                    "Input Tokens": str(d["input_tokens"]),
                    "Cache Read": str(d["cache_read_tokens"]),
                    "Output Tokens": str(d["output_tokens"]),
                    "Total": str(d["total_tokens"]),
                })
            _print_table(rows)

    print()


def cmd_costs(args):
    """Show cost report."""
    with get_client() as client:
        reporter = OrgReporter(client)
        group_by = []
        if args.by_workspace:
            group_by.append("workspace_id")
        data = reporter.cost_report(args.start, args.end, group_by or None)

    if args.json:
        _print_json(data)
        return
    if args.csv:
        reporter = OrgReporter(get_client())
        f = reporter.export_csv(data, args.csv)
        print(f"Exported to {f}")
        return

    print(f"\n  Cost Report ({args.start} to {args.end or 'now'})\n")
    total_cents = sum(float(d.get("amount_cents") or 0) for d in data)
    print(f"  Total Cost: ${total_cents / 100:.2f} USD\n")

    rows = []
    for d in data:
        rows.append({
            "Date": (d.get("bucket_start") or "")[:10],
            "Cost": d["amount_usd"],
            "Type": d.get("cost_type", ""),
            "Model": d.get("model", "N/A"),
        })
    _print_table(rows)
    print()


def cmd_claude_code(args):
    """Show Claude Code per-user analytics."""
    with get_client() as client:
        reporter = OrgReporter(client)
        data = reporter.claude_code_per_user(args.date)

    if args.json:
        _print_json(data)
        return
    if args.csv:
        f = reporter.export_csv(data, args.csv)
        print(f"Exported to {f}")
        return

    print(f"\n  Claude Code Usage ({args.date})\n")
    rows = []
    for d in data:
        rows.append({
            "User": d["user_email"][:35],
            "Sessions": str(d["sessions"]),
            "Lines +": str(d["lines_added"]),
            "Lines -": str(d["lines_removed"]),
            "Commits": str(d["commits"]),
            "PRs": str(d["pull_requests"]),
            "Cost": d["estimated_cost_usd"],
            "Terminal": d.get("terminal") or "N/A",
        })
    _print_table(rows)
    print()


def cmd_summary(args):
    """Full organization analytics summary."""
    with get_client() as client:
        reporter = OrgReporter(client)
        summary = reporter.full_summary(args.start, args.end)

    if args.json:
        _print_json(summary)
        return
    if args.output:
        reporter2 = OrgReporter(get_client())
        f = reporter2.export_json(summary, args.output)
        print(f"Full report exported to {f}")
        return

    org = summary["organization"]
    print(f"\n{'='*60}")
    print(f"  ANTHROPIC ORGANIZATION ANALYTICS REPORT")
    print(f"  Organization: {org.get('name', 'N/A')}")
    print(f"  Period: {summary['period']['from']} to {summary['period']['to']}")
    print(f"{'='*60}")
    print(f"\n  Members:    {summary['total_members']}")
    print(f"  Workspaces: {summary['total_workspaces']}")
    print(f"  API Keys:   {summary['total_api_keys']} ({summary['active_api_keys']} active)")
    print(f"  Total Tokens: {summary['total_tokens_formatted']}")
    print(f"  Total Cost:   {summary['total_cost_usd']}")
    print(f"\n{'='*60}")
    print()


def main():
    parser = argparse.ArgumentParser(
        prog="anthropic-analytics",
        description="Anthropic Organization Analytics - DinoCloud",
    )
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # org
    sub_org = subparsers.add_parser("org", help="Organization overview")
    sub_org.set_defaults(func=cmd_org)

    # members
    sub_members = subparsers.add_parser("members", help="List organization members")
    sub_members.set_defaults(func=cmd_members)

    # usage
    sub_usage = subparsers.add_parser("usage", help="Token usage report")
    sub_usage.add_argument("--by", choices=["api_key", "model", "workspace"], default="api_key")
    sub_usage.add_argument("--start", default=default_start(), help="Start date (RFC3339)")
    sub_usage.add_argument("--end", default=None, help="End date (RFC3339)")
    sub_usage.add_argument("--bucket", default="1d", choices=["1m", "1h", "1d"])
    sub_usage.add_argument("--csv", default=None, help="Export to CSV file")
    sub_usage.set_defaults(func=cmd_usage)

    # costs
    sub_costs = subparsers.add_parser("costs", help="Cost report")
    sub_costs.add_argument("--start", default=default_start(), help="Start date (RFC3339)")
    sub_costs.add_argument("--end", default=None, help="End date (RFC3339)")
    sub_costs.add_argument("--by-workspace", action="store_true")
    sub_costs.add_argument("--csv", default=None, help="Export to CSV file")
    sub_costs.set_defaults(func=cmd_costs)

    # claude-code
    sub_cc = subparsers.add_parser("claude-code", help="Claude Code per-user analytics")
    sub_cc.add_argument("--date", default=default_today(), help="Date (YYYY-MM-DD)")
    sub_cc.add_argument("--csv", default=None, help="Export to CSV file")
    sub_cc.set_defaults(func=cmd_claude_code)

    # summary
    sub_summary = subparsers.add_parser("summary", help="Full analytics summary")
    sub_summary.add_argument("--start", default=default_start(), help="Start date (RFC3339)")
    sub_summary.add_argument("--end", default=None, help="End date (RFC3339)")
    sub_summary.add_argument("--output", default=None, help="Export full report to JSON file")
    sub_summary.set_defaults(func=cmd_summary)

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    args.func(args)


if __name__ == "__main__":
    main()
