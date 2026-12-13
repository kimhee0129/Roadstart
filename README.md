# Roadstart

[한국어](README.ko.md) · [MIT license](LICENSE)

*Be your Lodestar from the start of the road.*

Roadstart helps Codex choose among the CLIs, MCP servers, skills and plugins on your Windows PC.

“Which workflow sets `NODE_VERSION`?”

Last time, Codex had to search twice because the first pass skipped the hidden `.github` directory. If Codex saved a note about what worked, Roadstart can suggest `rg --hidden` on the next similar task and explain why the flag matters.

Codex decides what to run. You can open the dashboard to see what came up in search, why a tool moved up the list and what Codex actually used.

![Roadstart workspace with sample activity, recent sessions and the tool catalog](docs/dashboard.png)

## Get your first recommendation

You'll need Windows, PowerShell, Python 3.11+, Codex and an OpenRouter API key. Run these commands from the repository root.

```powershell
.\Scripts\install.ps1
.\Scripts\start.ps1 -Open
```

The installer creates an isolated Python environment, adds the CLI to your user PATH and installs the [Roadstart skill](roadstart/integration/SKILL.md) with a managed section in your Codex `AGENTS.md`. Use `-NoPath` on the install script to skip the PATH change.

1. Open [Settings](http://127.0.0.1:47327/#settings) and save your OpenRouter key. The dashboard supports English and Korean. You can also run `roadstart settings --set-key` in a new PowerShell window.
2. Open a **new PowerShell window** in the project you want to work on. Run `roadstart sync` to load its Codex tools. Project skills are available only in their own workspace.
3. If you have ripgrep installed, run `roadstart add cli rg`. Register each trusted CLI by name. Registration runs its help commands and may send excerpts to OpenRouter.
4. Start a **new Codex chat** in the project and ask a question about your code. Open [Sessions](http://127.0.0.1:47327/#sessions) to see the recommendation, or try a task directly in the [dashboard](http://127.0.0.1:47327/).

**API costs.** Recommendations require Gemini Hydrogen and embeddings through OpenRouter. The first request can make many billable calls to index your catalog. Roadstart reuses unchanged vectors. Changing the embedding model rebuilds the index on the next request.

## Explore the dashboard

| Dashboard | What you can learn |
| --- | --- |
| [Overview](http://127.0.0.1:47327/) | Describe a task, open a recommended tool or revisit a recent session. The numbers are lifetime totals. The small charts cover the past 14 days in UTC. |
| [Catalog](http://127.0.0.1:47327/#catalog) | Find a tool by capability, inspect its commands or functions and spot tools you haven't tried. |
| [Sessions](http://127.0.0.1:47327/#sessions) | Compare keyword, vector and combined search ranks with Hydrogen's final picks. See which preferences influenced the result. Older sessions may lack these details. |
| [Evaluations](http://127.0.0.1:47327/#evaluations) | Search notes by tool or task. Filter by author to separate your feedback from Codex's observations, or read Hydrogen's summaries. |
| [Analytics](http://127.0.0.1:47327/#analytics) | See how often each tool gets used, how those tasks turn out and how often Codex follows a recommendation. |

Run `roadstart categorize` to have Hydrogen group new and changed tools by task. Use `--limit 24` for one batch or `--force` to revisit existing labels. A tool may appear in several categories, so their totals can overlap.

**Adoption** is the share of tasks where Codex used at least one recommended tool. It only includes tasks with both a recommendation and recorded use.

**Confidence** estimates how likely a tool is to solve this task. It appears after agent evaluations on **three distinct tasks**, even within one chat. Older entries without task IDs count at most once per tool per chat. Actual outcomes are tracked separately.

## Follow a task in PowerShell

The Codex skill handles these steps during a chat. To try the CLI yourself, pick a session ID and a task ID. Keep both for retries and follow-up notes. Inside Codex, the CLI reads the session ID automatically. If you omit `--task` from `recommend`, reuse the `task_id` in its response.

```powershell
roadstart recommend "Which workflow sets NODE_VERSION?" --session demo --task ci-1
```

The command returns candidates and reasons. If you actually ran `rg` and found the setting under `.github` after adding `--hidden`, you could record the result and the lesson separately.

```powershell
roadstart use cli:rg --session demo --task ci-1 --outcome success
roadstart evaluate cli:rg "The default search missed .github." `
  --session demo --task ci-1 --context "Find a workflow setting" `
  --guidance "Use rg --hidden to include .github when searching from the project root."
```

- `use` records one use per tool and task, even if the tool was missing from the ranking. Choose `success`, `partial`, `failure` or `unknown`. Roadstart counts only reported uses.
- `evaluate` saves a reusable observation. A second agent evaluation for the same tool and task updates the first. Add `--bug-note` for a suspected bug. Run `roadstart consolidate cli:rg` for a Hydrogen summary that keeps the original notes intact. Omit the tool ID to review all pending tools.
- `--author user` records explicit feedback. Add `--scope preference` for a lasting preference. The skill asks Codex to write in English, but you can use any language. When translating feedback, preserve the user's wording with `--original`.

<details>
<summary>Find new tools and plan updates</summary>

Roadstart suggests looking elsewhere if no tool fits, a key capability is missing or the highest available confidence score is below 60%. An unknown score alone doesn't trigger discovery.

```powershell
roadstart discover "diagram export" --kind cli
roadstart upgrade --all
roadstart upgrade --kind plugin
roadstart upgrade cli:rg
roadstart upgrades cli:rg
```

`discover` gives Codex search directions for GitHub, the MCP Registry, skills.sh or the Codex Plugin Marketplace. Codex searches with public keywords, checks the source and asks before installing or trying a tool. After a trial it reports the result and asks whether to use the tool again, retry or remove it. Removal needs separate approval. Add `--trial` to `roadstart use` when recording an approved trial.

`upgrade` returns an inventory for Codex to check. It accepts `--all`, a tool ID or `--kind` with `cli`, `mcp`, `skill` or `plugin`. Codex checks versions and local changes, groups bundled skills under their plugin and presents a plan. **Only changes you approve are applied.** After verification, run `roadstart sync` or re-register the updated CLI.

Record each result with `roadstart report-upgrade TOOL --status STATUS`. Use `checked` with `--from-version` or `--latest-version`, `verified` with `--to-version` and verification `--notes`, or `failed` / `skipped` with an explanation. Use `--source` for the installation source. View the full history with `roadstart upgrades`.

</details>

<details>
<summary>Local storage, model requests and billing</summary>

The dashboard and API listen on loopback. The runtime and SQLite database live under `%LOCALAPPDATA%\Roadstart` by default. The saved OpenRouter key lives in Windows Credential Manager. A server-side `OPENROUTER_API_KEY` takes precedence.

Roadstart doesn't collect chat transcripts. Keep secrets and private URLs out of task descriptions, help output and notes. The separate `--original` field stays local.

| Operation | Sent to OpenRouter |
| --- | --- |
| Embeddings | Query, tool specifications, reusable guidance, summaries and persistent preferences |
| Ranking | Task and candidate details, evaluation counts, usage indicators, relevant guidance, bug notes, summaries and feedback |
| Classification and CLI registration | Tool names, capabilities and existing categories, or command names and help excerpts |
| Consolidation | Tool ID, timestamps, agent observations, task context, guidance, bug notes and intermediate summaries. User feedback, usage logs and project or session IDs are excluded. |

The ranking model is `~google/gemini-hydrogen-latest`. The default embedding model is `google/gemini-embedding-2`, including for upgrades from 0.1 with an empty setting. If a required model fails, Roadstart reports the error and keeps the last successful result.

[Settings](http://127.0.0.1:47327/#settings) shows costs in USD, combining OpenRouter credits and upstream charges for calls using your own provider key. Incomplete receipts remain unknown. Key totals can include other apps sharing the same key.

</details>

<details>
<summary>Maintenance and development</summary>

- **Update Roadstart** by running `.\Scripts\stop.ps1`, backing up the data directory and repeating the install and start commands from the updated checkout. The service migrates SQLite on startup.
- **Remove Roadstart** with `.\Scripts\uninstall.ps1`. It removes the managed runtime, launcher and Codex integration. Your database and saved key remain. To delete the key, clear it in Settings before uninstalling.
- **Explore the CLI** with `roadstart --help`. Try `roadstart catalog`, `roadstart show cli:rg`, `roadstart sessions` or `roadstart stats`. To sync a different project, use `roadstart sync --cwd "C:\Projects\Example"`.

To run tests and start a development server, open PowerShell at the repository root. Use separate `ROADSTART_HOME`, `ROADSTART_PORT` and `CODEX_HOME` values to isolate development from an existing installation.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[test]"
$env:PLAYWRIGHT_BROWSERS_PATH = "$PWD\.venv\playwright-browsers"
.\.venv\Scripts\python -m playwright install chromium --only-shell
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m roadstart serve
```

**Optional offline translation.** Export a private JSON file, keep its keys intact and fill in the translated values. Run the second command only after reviewing them. The migration checks a SQLite backup under `backups` before applying changes and rolls back on missing translations or key conflicts. No external translation API is called.

```powershell
.\.venv\Scripts\python -m roadstart.migrate_english --export "$env:LOCALAPPDATA\Roadstart\translations.json"
.\.venv\Scripts\python -m roadstart.migrate_english --apply "$env:LOCALAPPDATA\Roadstart\translations.json"
```

</details>

[Dashboard icons by Lucide](roadstart/web/lucide-license.txt)
