# Anthropic Organization Analytics - DinoCloud

CLI tool to extract usage statistics from your Anthropic organization via the Admin API.

## Prerequisites

1. **Organization Admin access** on Anthropic Console
2. **Admin API Key** (starts with `sk-ant-admin...`) created from:
   - Go to https://console.anthropic.com
   - Settings > Admin Keys > Create Key
3. **Python 3.10+**

## Setup

```bash
cd anthropic-org-analytics

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install
pip install -e .

# Set your Admin API key
export ANTHROPIC_ADMIN_KEY='sk-ant-admin-YOUR_KEY_HERE'
```

## Commands

### Organization Overview
```bash
anthropic-analytics org
anthropic-analytics org --json
```

### List Members
```bash
anthropic-analytics members
anthropic-analytics members --json
```

### Usage Report (Tokens)
```bash
# By API key (default, proxy for per-user usage)
anthropic-analytics usage --by api_key --start 2025-01-01T00:00:00Z

# By model
anthropic-analytics usage --by model --start 2025-01-01T00:00:00Z

# By workspace
anthropic-analytics usage --by workspace --start 2025-01-01T00:00:00Z

# With date range and export
anthropic-analytics usage --by api_key --start 2025-01-01T00:00:00Z --end 2025-01-31T00:00:00Z --csv usage.csv

# Hourly granularity
anthropic-analytics usage --by model --bucket 1h --start 2025-01-15T00:00:00Z
```

### Cost Report
```bash
anthropic-analytics costs --start 2025-01-01T00:00:00Z
anthropic-analytics costs --start 2025-01-01T00:00:00Z --by-workspace
anthropic-analytics costs --json
```

### Claude Code Per-User Analytics
```bash
# Today
anthropic-analytics claude-code

# Specific date
anthropic-analytics claude-code --date 2025-01-15

# Export
anthropic-analytics claude-code --date 2025-01-15 --csv claude_code_usage.csv
```

### Full Summary Report
```bash
anthropic-analytics summary --start 2025-01-01T00:00:00Z
anthropic-analytics summary --start 2025-01-01T00:00:00Z --json
anthropic-analytics summary --start 2025-01-01T00:00:00Z --output report.json
```

## Programmatic Usage

```python
from src.client import AnthropicAdminClient
from src.reports import OrgReporter

client = AnthropicAdminClient("sk-ant-admin-...")
reporter = OrgReporter(client)

# Organization info
org = reporter.org_overview()

# Usage by API key (last 7 days)
usage = reporter.usage_by_api_key("2025-01-01T00:00:00Z")

# Cost report
costs = reporter.cost_report("2025-01-01T00:00:00Z")

# Claude Code per-user analytics
cc = reporter.claude_code_per_user("2025-01-15")

# Full summary
summary = reporter.full_summary("2025-01-01T00:00:00Z")

client.close()
```

## Available Admin API Endpoints Used

| Endpoint | Description |
|----------|-------------|
| `GET /v1/organizations/me` | Organization info |
| `GET /v1/organizations/users` | List members |
| `GET /v1/organizations/workspaces` | List workspaces |
| `GET /v1/organizations/api_keys` | List API keys |
| `GET /v1/organizations/usage_report/messages` | Token usage data |
| `GET /v1/organizations/cost_report` | Cost data in USD |
| `GET /v1/organizations/usage_report/claude_code` | Per-user Claude Code metrics |

## Notes

- The Usage Report groups by `api_key_id` as a proxy for per-user tracking. If each user has a dedicated API key, this gives per-user granularity.
- The Claude Code Analytics endpoint provides direct per-user breakdowns with email addresses.
- Cost data is in cents USD. The tool converts to dollars for display.
- Priority Tier costs are not included in the cost endpoint; use the usage endpoint instead.
- Data freshness: usage within ~5 minutes, Claude Code within ~1 hour.
