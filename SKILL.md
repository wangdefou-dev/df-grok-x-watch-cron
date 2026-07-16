---
name: grok-x-watch-cron
description: Use when setting up or sharing a Hermes cron monitor that uses local Grok CLI to scan X/Twitter accounts, deduplicate high-view posts, save local reports, and send Telegram alerts only when validated new hits appear.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [grok, x, twitter, cron, monitoring, telegram]
    related_skills: [local-hermes-maintenance, xitter]
---

# Grok X Watch Cron

## Overview

This skill packages a reusable version of the user's Grok-based X/Twitter monitoring cron job.

It creates a deterministic `no_agent=true` Hermes cron job that:

- reads a Markdown/CSV-like list of X handles;
- asks local `grok` CLI to inspect recent posts;
- accepts only concrete status URLs with confirmed view counts above a threshold;
- deduplicates already-alerted URLs in `~/.hermes/state/`;
- saves every run to a local report directory;
- prints a Telegram-ready alert only when there are new validated hits.

Empty stdout means silent no-op. This is intentional for Hermes script-only cron jobs.

## When to Use

Use this skill when a user wants:

- a recurring X/Twitter watchlist monitor powered by Grok CLI;
- Telegram alerts for high-view or high-signal posts;
- a shareable setup their friends can install;
- a script-only Hermes cron job that does not spend normal agent tokens every tick.

Do not use this for:

- posting to X;
- reading private/locked accounts;
- compliance-grade analytics;
- guaranteed complete X firehose coverage. Grok/search can miss posts and view counts.

## Prerequisites

1. Hermes Agent is installed and gateway/cron scheduler is running:

```bash
hermes gateway status
hermes cron status
```

2. Local Grok CLI works:

```bash
grok --help
```

If the command name differs, set `GROK_CLI` in the wrapper script.

3. The user has a watchlist file. Supported lines include Markdown table rows such as:

```markdown
| 1 | 宝玉 | @dotey | https://x.com/dotey |
| 2 | someone | @someone | https://x.com/someone |
```

The parser extracts `@handle` from each row.

## Full Chinese Setup Tutorial

For a shareable step-by-step setup guide covering prerequisites, Grok registration, X Premium+ / SuperGrok membership, Grok CLI terminal login, watchlist setup, Hermes cron creation, and troubleshooting, read:

`references/grok-x-watch-setup-zh.md`

## Install for a User

1. Copy the reusable script from this skill to Hermes scripts:

```bash
mkdir -p ~/.hermes/scripts
cp ~/.hermes/skills/social-media/grok-x-watch-cron/scripts/grok_x_watch.py ~/.hermes/scripts/grok_x_watch.py
chmod +x ~/.hermes/scripts/grok_x_watch.py
```

2. Create a small wrapper script per monitor. This avoids hardcoding personal paths into the shared script:

```bash
cat > ~/.hermes/scripts/my_x_watch.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
export GROK_X_WATCH_SOURCE_FILE="$HOME/Desktop/x_watchlist.md"
export GROK_X_WATCH_RESULTS_DIR="$HOME/Desktop/X监测结果"
export GROK_X_WATCH_STATE_FILE="$HOME/.hermes/state/x_watch_seen.json"
export GROK_X_WATCH_LOG_FILE="$HOME/.hermes/logs/x_watch.log"
export GROK_X_WATCH_TITLE="X 热帖提醒"
export VIEW_THRESHOLD="2000"
export RECENT_WINDOW="最近 2 小时"
export GROK_WATCH_TIMEOUT="170"
exec python3 "$HOME/.hermes/scripts/grok_x_watch.py"
EOF
chmod +x ~/.hermes/scripts/my_x_watch.sh
```

3. Smoke-test with a small slice:

```bash
WATCH_LIMIT=5 ~/.hermes/scripts/my_x_watch.sh
```

Expected result:

- no output if there are no new validated hits;
- or a short Chinese alert with concrete X status URLs;
- a report file written under `GROK_X_WATCH_RESULTS_DIR`;
- logs written under `GROK_X_WATCH_LOG_FILE`.

4. Create the Hermes cron job:

```bash
hermes cron create 'every 60m' \
  --name 'X 热帖监测（Grok CLI）' \
  --script my_x_watch.sh \
  --no-agent \
  --deliver telegram
```

If the CLI flags differ in the installed Hermes version, use the `cronjob` tool equivalent:

```python
cronjob(
  action='create',
  name='X 热帖监测（Grok CLI）',
  schedule='every 60m',
  prompt='Run local Grok X watch script. Empty stdout means no alert.',
  script='my_x_watch.sh',
  no_agent=True,
  deliver='telegram',
  enabled_toolsets=['terminal', 'file'],
)
```

5. Verify:

```bash
hermes cron list --all
hermes cron status
```

Then manually trigger once if needed:

```bash
hermes cron run <job_id>
```

## Configuration Variables

The reusable script reads these environment variables:

| Variable | Default | Meaning |
|---|---:|---|
| `GROK_X_WATCH_SOURCE_FILE` | required | Markdown watchlist file containing `@handles` |
| `GROK_X_WATCH_STATE_FILE` | `~/.hermes/state/grok_x_watch_seen.json` | Deduplication state |
| `GROK_X_WATCH_LOG_FILE` | `~/.hermes/logs/grok_x_watch.log` | Runtime log |
| `GROK_X_WATCH_RESULTS_DIR` | `~/Desktop/X监测结果` | Markdown reports for every run |
| `GROK_X_WATCH_TITLE` | `X 热帖提醒` | Alert title |
| `GROK_CLI` | `grok` | Grok executable |
| `VIEW_THRESHOLD` | `2000` | Minimum view count |
| `RECENT_WINDOW` | `最近 2 小时` | Time window in the Grok prompt |
| `GROK_WATCH_TIMEOUT` | `170` | Per-run timeout, kept below cron hard ceiling |
| `WATCH_LIMIT` | `0` | Smoke-test only: limit number of handles |

## Alert Quality Gate

The script must reject:

- placeholder URLs like `/status/xxx`;
- personal homepage URLs rather than concrete status URLs;
- items without confirmed integer view counts;
- items below `VIEW_THRESHOLD`;
- URLs already present in the state file.

Only after all validation passes should the script print an alert.

## Common Pitfalls

1. **Using a normal agent cron for hourly monitoring.** Use `no_agent=true`; otherwise every tick spends an LLM turn.

2. **Printing status on no-op runs.** Do not print “no updates.” Empty stdout keeps Telegram quiet.

3. **Hardcoding another user's Desktop path.** Put personal paths in the wrapper script, not in `grok_x_watch.py`.

4. **Trusting structured JSON blindly.** Validate URL shape, view count, threshold, and deduplication before notifying.

5. **Letting Grok exceed cron's hard ceiling.** Keep `GROK_WATCH_TIMEOUT` below 180 seconds. If the watchlist is large, reduce it or create separate monitors.

6. **Assuming complete coverage.** This is a useful editorial monitor, not a guaranteed X analytics backend.

## Verification Checklist

- [ ] `grok --help` works or `GROK_CLI` points to the correct command.
- [ ] Watchlist file exists and contains extractable `@handles`.
- [ ] Wrapper script exports user-specific paths.
- [ ] `WATCH_LIMIT=5 ~/.hermes/scripts/my_x_watch.sh` completes.
- [ ] A report file is saved under the configured results directory.
- [ ] Cron job has `no_agent=true` and `deliver='telegram'`.
- [ ] `hermes cron status` says the gateway scheduler is running.
- [ ] Latest cron output has either a valid alert or no response body on no-op.
