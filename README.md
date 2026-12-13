# Roadstart

[한국어](README.ko.md) · [MIT license](LICENSE)

> Be your Lodestar from the start of the road.

Roadstart helps Codex on Windows choose among installed CLIs, MCP servers, skills and plugins. It ranks candidates for a task, shows why their order changed and records what Codex actually used. Codex chooses and runs the tools. Roadstart never proxies execution or installs updates.

## Install or update

Use Windows PowerShell, Python 3.11 or later, Codex for Windows and an OpenRouter key. From the repository root, run the following commands. On an existing installation, run `.\Scripts\stop.ps1` first and back up the data directory before installing. The service migrates the SQLite schema on startup and keeps existing records.

```powershell
.\Scripts\install.ps1
.\Scripts\start.ps1
```

1. Open the [local dashboard](http://127.0.0.1:47327). Choose English or Korean and save the key in **Settings**. Alternatively run `roadstart settings --set-key` in a new PowerShell window.
2. In the target project, run `roadstart sync` or use **Sync Codex** in the dashboard. Use `roadstart sync --cwd "C:\Projects\Example"` for a different project. Repository skills are scoped to their workspace.
3. Register any trusted CLI individually with `roadstart add cli rg`, substituting its installed name. Registration runs the CLI's help commands. Roadstart does not scan PATH for tools.
4. Run `roadstart categorize` or choose **Categorize** in **Catalog**. Hydrogen creates task categories and may assign several to a tool. By default only tools needing labels are processed. Use `--limit 24` to try one batch or `--force` to reclassify tools.
5. Start a new Codex chat to load the installed skill and instructions.

**Model costs.** Recommendations require both Gemini Hydrogen (`~google/gemini-hydrogen-latest`) and embeddings (default `google/gemini-embedding-2`). A blank embedding setting from 0.1 uses this default. The first recommendation or an embedding model change can trigger many billable indexing requests. Roadstart reuses cached vectors for unchanged content. If a required model fails, the request reports an error and retains the last successful result.

## Follow one task

In Codex the CLI reads the chat ID. Outside Codex supply `--session` on each recommendation, use and evaluation. Give each distinct task a unique `--task` ID within the chat. Reuse that ID across retries and follow-up reports. Without `--task`, `recommend` returns a `task_id` derived from the query.

```powershell
roadstart recommend "Find an exact setting in hidden configuration files" --session demo --task config-1
```

Review the candidates and run a suitable tool. For a proposed trial of an unused tool, Codex asks for consent first, then reports the result and asks whether to reuse, retest or remove it. A trial does not authorize removal. Log only what actually happened. For example, if `rg` found the setting with `--hidden`, record the use and the lesson separately.

```powershell
roadstart use cli:rg --session demo --task config-1 --outcome success --notes "Found the setting"
roadstart evaluate cli:rg "The default search missed hidden files." --session demo --task config-1 --context "Search hidden configuration" --guidance "Use rg --hidden to include dot directories."
roadstart stats
```

- **Usage.** Codex records a tool once per task with `use`, including choices outside the ranking. Outcomes are `success`, `partial`, `failure` and `unknown`. Add `--trial` for a trial. There is no automatic execution tracking.
- **Experience.** Keep one agent evaluation per tool and task. Repeating it updates the record. Use `--bug-note` for suspected version-specific problems. Run `roadstart consolidate cli:rg` to have Hydrogen review observations and save a separate summary. Omit the tool ID to review eligible tools. Consolidation runs on request.
- **User feedback.** Use `--author user` for explicit feedback. Add `--scope preference` only for an ongoing preference, as in the example below. Write records in English when possible. All languages are accepted. Preserve the exact source text with `--original` when translating. Keep agent guidance separate.

```powershell
roadstart evaluate cli:rg "Prefer rg for exact searches." --session demo --task config-1 --context "Exact search" --author user --scope preference --original "앞으로 정확한 검색은 rg를 우선해 줘"
```

## Read the results

**Sessions** compares keyword and vector search, combined candidate order and Hydrogen's final ranking. Inspect the reasons, preference effects and recorded tool choices. Older sessions may lack this detail.

Confidence estimates how likely a tool is to solve the request. A tool stays unverified until it has agent evaluations from **three distinct tasks**, which can be in the same chat. Legacy evaluations without task IDs count at most once per tool per chat. This model estimate can differ from the observed success rate.

**Analytics** counts reported uses. A tool contributes to each assigned category, so category totals can overlap. Adoption is the share of tracked tasks with candidates where at least one recommended tool was used. Unreported tasks are excluded.

## Discover and update tools

Roadstart suggests discovery when the ranking is empty, a capability is missing, or the highest available confidence score is below 60/100. Codex performs the search using public terms on GitHub, the MCP Registry, skills.sh or the Codex Plugin Marketplace. `discover` returns search instructions and sources. It sends no search request itself.

```powershell
roadstart discover "diagram export" --kind cli
roadstart upgrade --all
roadstart upgrade --kind plugin
roadstart upgrade cli:rg
roadstart upgrades cli:rg
```

All three `upgrade` forms return an inventory for Codex. Supported kinds are `cli`, `mcp`, `skill` and `plugin`. Codex checks the package source and versions, presents the proposed changes, **waits for approval**, then performs and verifies approved updates. Check bundled skills through their parent plugin. Refresh with `sync` or re-register an updated CLI.

Record the results using `roadstart report-upgrade TOOL --status STATUS`. Use `checked` with `--from-version` or `--latest-version`, `verified` with `--to-version` and verification `--notes`, or `failed` / `skipped`. Add `--source` for the installation source. Use `roadstart upgrades` for the full history.

Use `roadstart catalog` to find tool IDs, `roadstart show TOOL` to inspect a tool, `roadstart sessions` to list conversations and `roadstart --help` for all commands.

## Data and billing

FastAPI serves the dashboard and API on loopback. Local data and the runtime default to `%LOCALAPPDATA%\Roadstart`. Windows Credential Manager holds the saved key. A server-side `OPENROUTER_API_KEY` takes precedence.

Roadstart does not collect raw chats. Keep secrets out of task descriptions, help output and notes. OpenRouter receives the following data for the relevant operations.

| Operation | Data sent |
| --- | --- |
| Embeddings | Query, tool specifications, reusable guidance, summaries and persistent preferences |
| Ranking | Task, candidate details, evaluation counts, usage indicators, applicable guidance, bug notes, summaries and feedback |
| Classification and CLI summaries | Tool metadata and existing categories for classification, or command names and help excerpts for registration |
| Consolidation | Tool ID, timestamps, agent-written contexts, observations, guidance, bug notes and intermediate summaries for registered tools. User feedback, usage logs and session or project IDs are excluded |

The separate `--original` field stays local. **Settings** shows model costs in USD using reported OpenRouter credits plus upstream costs for bring-your-own-key calls. Incomplete receipts remain unknown. Key-wide totals may include other apps using the same key.

## Maintenance and development

```powershell
.\Scripts\stop.ps1
.\Scripts\uninstall.ps1
```

Uninstall removes the managed runtime, launcher and Codex integration. The database and saved key remain. Remove the key in Settings before uninstalling if needed. Use `.\Scripts\install.ps1 -NoPath` to skip user PATH changes. Set `ROADSTART_HOME`, `ROADSTART_PORT` and `CODEX_HOME` for an isolated environment.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[test]"
$env:PLAYWRIGHT_BROWSERS_PATH = "$PWD\.venv\playwright-browsers"
.\.venv\Scripts\python -m playwright install chromium --only-shell
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m roadstart serve
```

### Optional offline translation

To translate older records, export a new local JSON map from the development environment. Keep the file private. Fill the values with reviewed translations, keeping the keys unchanged. Copy proper names into the values when appropriate. Run the second command only after review.

```powershell
.\.venv\Scripts\python -m roadstart.migrate_english --export "$env:LOCALAPPDATA\Roadstart\translations.json"
.\.venv\Scripts\python -m roadstart.migrate_english --apply "$env:LOCALAPPDATA\Roadstart\translations.json"
```

The migration makes an integrity-checked SQLite backup under `backups` before changes. Missing translations or key conflicts roll back the operation. No external translation API is called.

See [Lucide licensing](roadstart/web/lucide-license.txt) for dashboard icons.
