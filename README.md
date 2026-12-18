# Roadstart

[한국어](README.ko.md) · [MIT license](LICENSE)

Roadstart helps Codex pick a tool on Windows by showing it what's installed on your PC and what worked the last time you did something similar.

> “Did you look in `.github`?”

Say you're trying to work out why your deploy runs a different version of Node than your laptop. The first search skips hidden directories. One more pass with `rg --hidden` turns up the setting in `.github/workflows/deploy.yml`.

Next week you might be chasing a cache miss in CI. Different question, same easy-to-miss folder. If Codex saved that search tip, Roadstart can bring it up in a fresh chat and explain why `--hidden` is worth trying.

Codex decides what to run. Open the request in the [dashboard](http://127.0.0.1:47327/) to see how `rg` made the shortlist, whether Hydrogen cited the tip and how the search went.

![Sample Roadstart overview with recommendations and the tools Codex actually used on each task](docs/dashboard.png)

## Get started

You'll need Windows, PowerShell, Python 3.11 or later and Codex. **You can explore the example and load your Codex tools without an API key.** You'll need an OpenRouter key for recommendations on your own tasks.

Download this repository, open PowerShell at its root and run both commands.

```powershell
.\Scripts\install.ps1
.\Scripts\start.ps1 -Open
```

The installer creates a separate Python environment, adds the [Roadstart skill](roadstart/integration/SKILL.md) to Codex and puts a managed block in your Codex `AGENTS.md`. It also adds the CLI to your user PATH. Run `.\Scripts\install.ps1 -NoPath` if you'd like to keep PATH as it is.

### Connect your first task

The dashboard supports English and Korean. If you've dismissed the walkthrough, choose **Getting started** in [Overview](http://127.0.0.1:47327/) to see the example again. Choose **Check setup** to pick up where you left off.

1. Choose **See an example**, then open the [example recommendation](http://127.0.0.1:47327/#demo). Why did `rg` come second in search but first in the recommendations? Select the tool to read the reason and try rating it. This runs locally, costs nothing and stays out of your history.
2. Choose **Connect a project**, enter the full path to the folder you work in and select **Sync this folder**. Roadstart asks Codex for its MCP servers, skills and plugins there. You can use shared tools even if the project has no skills of its own.
3. Save your OpenRouter key in [Settings](http://127.0.0.1:47327/#settings) or run `roadstart settings --set-key` in a new PowerShell window, then return to Overview. Skip this step if Roadstart already sees your key.

   **Before your first recommendation**, bear in mind that Roadstart sends task descriptions, tool details and relevant guidance to OpenRouter. It uses Gemini Hydrogen and embeddings. The first request can make many billable calls to index your catalog. Roadstart reuses embeddings for unchanged tools. Switching embedding models rebuilds the index on your next request.

4. Open a **new Codex chat in that folder**. Ask a question about your project, or select **Copy sample request** and paste this into the chat.

   > Find how to run this project locally and point me to the files that confirm it. Don't change any files.

5. Back in Overview, choose **Check for results**. Once Codex has requested a recommendation and logged tool use for the same task, choose **View task**. You'll also see tools Codex picked outside the list. Requests you enter directly in the dashboard have their own history.

Add command-line tools individually. If you have ripgrep, for instance, run `roadstart add cli rg` in a new PowerShell window. Choose commands you trust. Roadstart runs their help commands, including some subcommands, and may send excerpts to OpenRouter if a key is available.

## Why did Roadstart recommend this tool?

With a task open, select **View recommendation path**. To look up a different task, open [Analytics](http://127.0.0.1:47327/#analytics) and click **Choose request**. You can narrow the list by workflow and stage. If you asked Codex to fix a test, for example, try **Coding** and **Debug**.

Suppose you asked, “Where do we set the deployment cache key?” Follow the request through three steps.

1. **Search.** Select `rg` to highlight the lines connecting the same tool across columns. Switch search methods to compare saved ranks. Keyword search looks for words in your request. Vector search can match a tool description that uses different words for the same idea. Fusion combines both rankings with matches on tool names and earlier notes.
2. **Hydrogen picks.** If `rg` moved up the list, read **Why this tool** below the diagram. Did Hydrogen mention the tip about hidden folders?
3. **Used by Codex.** Select a tool to see **What happened** and any notes for next time. Codex might have found the setting with something outside the shortlist. If there's no use record yet, the outcome is still unknown.

The diagram starts with up to five search results and five tools used. If you can't find a tool, try **All candidates and uses**.

![A recommendation path showing search ranks, Hydrogen's picks and reasons, and the tools Codex used with their outcomes](docs/analytics.png)

Hydrogen assigns a workflow and stage in the same call that recommends tools. It uses the goal of your request to choose between **Coding**, **Planning**, **Design**, **Media**, **Data**, **Operations** and **Other**. For older tasks or missing labels, Roadstart looks for clues in the English or Korean request on your PC. If there isn't enough to go on, the task goes under **Other**.

If a task looks out of place, open it in [Sessions](http://127.0.0.1:47327/#sessions) and choose **Edit workflow**. Pick a workflow and stage, then select **Save**. You can choose **Use automatic classification** to undo your edit. Older records without a task ID can't be edited here.

## Is Codex trying anything new?

Open **Experiments** in [Analytics](http://127.0.0.1:47327/#analytics) and choose **In progress**. Select the request under a tool's name to see how it became a candidate.

- **Candidates** lists tools Hydrogen suggested where there's no record yet that Codex asked you to try them.
- **Offered & approved** shows which trials are waiting for your answer and which you've agreed to. You'll find the ones you put off or turned down in **Deferred & declined**.
- **Results** includes completed trials, even when the tool failed or the outcome was unclear. Read the **History** and any notes before deciding whether you'd use it again.

## Rate a tool you used

Say the search found the file but you had to scroll through hundreds of unrelated matches. You can keep the successful outcome and still give the tool a low rating for that task.

- **My rating** is specific to the tool and task. On the recommendation path, select a tool under **Used by Codex** and choose one to five stars. Your choice saves immediately. Select a different star to change it or **Clear** to remove it. Open the tool in the [Catalog](http://127.0.0.1:47327/#catalog) to revisit the tasks you rated.
- **AI fit** shows how likely Hydrogen thought the tool was to solve this request. An 80% estimate fills four of the five stars. You'll see it only if Codex had already evaluated the tool on at least three distinct tasks and Hydrogen recorded an estimate.

Your stars don't affect rankings. To change what happens next time, tell Codex what you'd like it to do. For example, “In future, look in `.github/workflows` first for deployment settings.” Codex can save that preference for future recommendations.

## Did the tip actually help?

Select **Applied by Codex** in [Sessions](http://127.0.0.1:47327/#sessions) to find tasks where Codex followed a tip. Open one and expand **Evidence for this task**.

| What happened? | In the ripgrep example |
| --- | --- |
| Evidence supplied | Roadstart included the hidden-directory note in the request to Hydrogen. |
| Cited by Hydrogen | The model identified that note as a reason for its pick. |
| Applied by Codex | Codex recorded that it followed the tip. Check the outcome to see whether the search succeeded. |

**Successful use** counts tasks where Codex followed a tip and recorded success with that tool. Older tasks without supporting records stay out of these counts. Codex can also follow a tip that Hydrogen didn't cite.

If a tool keeps giving you trouble, look under **Partial and failed uses** in **Overall analytics** and open **Review pending uses**. In [Evaluations](http://127.0.0.1:47327/#evaluations), you can read Codex's observations separately from your feedback. If several notes cover the same ground, choose **Summarize evaluations** and select a tool. Hydrogen writes a summary and you can still read each original note.

<details>
<summary>How to read the counts and rankings</summary>

- **Tool categories in the Catalog** are separate from workflows. Tools can belong to several categories, so counts can overlap. To label a first batch of up to 24 tools, run `roadstart categorize --limit 24`. API charges may apply. Run `roadstart categorize` for new or changed tools. Add `--force` to revisit existing labels.
- **Activity.** Overview shows all-time totals and small charts for the last 14 days in UTC. Find an individual tool in the [Catalog](http://127.0.0.1:47327/#catalog) to check its outcomes and upgrade history.
- **Rankings.** Search [Sessions](http://127.0.0.1:47327/#sessions) by request, project, tool name or task ID. Compare Hydrogen's picks against vector, keyword or combined search. Analytics only compares tasks where both top picks were recorded. A task also shows which preferences Hydrogen received and any influence it explained.
- **Adoption.** Of the tasks with a known ranking at first use, how many used at least one recommended tool? A retry can change the saved ranking. The original adoption record stays intact. Check outcomes separately.
- **Confidence.** Distinct task IDs count separately, even in one chat. Older records with no task IDs count at most once per tool per chat. A tool can still be recommended before it has a score.

</details>

## If you get stuck

| What you see | What to try |
| --- | --- |
| PowerShell can't find `roadstart` | Open a fresh terminal after installation. With `-NoPath`, use the launcher directly, for example `& "$env:LOCALAPPDATA\Roadstart\bin\roadstart.exe" status`. |
| The dashboard won't open | Run `.\Scripts\start.ps1 -Open` from the Roadstart repository. The default port is `47327`. |
| A project skill is missing | Run `roadstart sync` in your project and check the warnings. From another folder use `roadstart sync --cwd "C:\Projects\Example"`. Project skills are only available in their own workspace. |
| You saved a key but recommendations fail | Check the catalog counts with `roadstart status` and read the model error on the request. A server-side `OPENROUTER_API_KEY` overrides the saved key. |
| You see a recommendation, but no outcome | Check that you started a fresh Codex chat. The use record needs the same session and task IDs. Roadstart leaves missing results unknown. |

## More ways to use Roadstart

<details>
<summary>Connect two tasks in PowerShell</summary>

The installed skill guides Codex through this in a chat. To try the CLI yourself, register `rg` and start in your project folder. These commands make real recommendations and write to your history. Only record the tools you used and the results you observed.

Outside Codex, use `--session` to name the conversation. We'll use one session called `demo` and two tasks called `ci-1` and `ci-2`. If you've already used `demo`, pick a fresh session name for the commands below.

```powershell
roadstart recommend "Which workflow sets NODE_VERSION?" --session demo --task ci-1
```

If you found the setting with `rg --hidden`, save the outcome and the tip separately.

```powershell
roadstart use cli:rg --session demo --task ci-1 --outcome success
roadstart evaluate cli:rg "The first search missed .github/workflows." `
  --session demo --task ci-1 --context "Looking for CI settings from the project root" `
  --guidance "Use rg --hidden to include .github/workflows."
```

Now try a different question in the same project.

```powershell
roadstart recommend "Where is the deployment cache key set?" --session demo --task ci-2
```

Find the earlier note in `sources`. Look under `trace.candidates` for the `experience_ids` supplied to `cli:rg` before its first use on this task. If the list includes the note and you followed its advice, replace `17` below with the note's ID.

```powershell
roadstart use cli:rg --session demo --task ci-2 --outcome success --applied 17
```

- Keep the same session and task IDs for retries. Inside Codex, Roadstart reads the session ID automatically. If you leave `--task` off `recommend`, pass the returned `task_id` as `--task` on subsequent commands.
- `use` counts each tool once per task. Outcomes are `success`, `partial`, `failure` and `unknown`. Repeat `--applied ID` to credit multiple tips.
- After a partial result or failure, use `evaluate` to record a new lesson. On `use`, you can link an existing lesson with `--link ID` or mark a review with nothing to carry forward using `--no-lesson`. If another tool solved the problem on the same task, record its success first, then add `--resolved-by TOOL_ID` to the original tool's use.
- A second Codex evaluation for the same tool and task updates the first. Add `--bug-note` to describe the conditions of a suspected bug. Run `roadstart consolidate cli:rg` to summarize that tool's observations, or omit the tool ID to review all pending tools.
- Use `evaluate --author user` for explicit feedback. Add `--scope preference` only for a lasting preference. The skill asks Codex to write records in English. You can enter any language. Keep the user's wording in `--original` when translating.

</details>

<details>
<summary>Find new tools and plan updates</summary>

Roadstart suggests looking outside the catalog if no tool fits, a key capability is missing or the highest available confidence score is below 60%. An unknown score alone doesn't trigger discovery.

```powershell
roadstart discover "diagram export" --kind cli
roadstart upgrade --all
roadstart upgrade --kind plugin
roadstart upgrade cli:rg
roadstart upgrades cli:rg
```

`discover` gives Codex places to look and things to check. Codex searches with public keywords on GitHub, the MCP Registry, skills.sh or the Codex Plugin Marketplace. It checks the source and asks before installation or a trial.

Run `roadstart trials` to check on **experiments**. For a suggested trial, use `roadstart trial TOOL_ID --session SESSION_ID --task TASK_ID --status STATUS` to log what happened. This command only updates the record. Use the tool, session and task IDs from the recommendation.

| What happened | `STATUS` |
| --- | --- |
| Codex asked whether to try the tool. | `offered` |
| You gave permission. | `approved` |
| Codex started the approved trial. | `running` |
| You put it off or turned it down. | `deferred` or `declined` |

A deferred trial needs a fresh offer and approval. Use `--notes` to add a short note at any step.

After the trial, record the actual result with `roadstart use TOOL_ID --session SESSION_ID --task TASK_ID --trial --outcome RESULT`. Use `unknown` if the result is unclear. Codex reports what happened and asks whether to use the tool again, try once more or remove it. Removal needs separate approval.

`upgrade` prepares a list for review. You can select a single tool or use `--kind` with `cli`, `mcp`, `skill` or `plugin`. Codex checks versions and local changes, groups bundled skills under the parent plugin and presents a plan. It applies only approved updates. After verification, run `roadstart sync` or register the updated CLI again.

Record each result with `roadstart report-upgrade TOOL --status STATUS`. Use `checked` with `--from-version` or `--latest-version`, `verified` with `--to-version` and verification `--notes`, or `failed` or `skipped` with an explanation. Use `--source` for the installation source. Review the full history with `roadstart upgrades`.

</details>

<details>
<summary>What stays on your PC and what goes to OpenRouter</summary>

The dashboard and API listen on loopback. The runtime and SQLite database live under `%LOCALAPPDATA%\Roadstart` by default. Roadstart stores your OpenRouter key in Windows Credential Manager. It doesn't collect chat transcripts. Keep secrets and private URLs out of task descriptions, tool help and notes. The stars you set in **My rating** and the text in the separate `--original` field stay local.

| Operation | Sent to OpenRouter |
| --- | --- |
| Embeddings | Task, tool specifications, reusable guidance, summaries and persistent preferences |
| Ranking | Task and candidate details, evaluation counts, usage indicators, relevant guidance and note IDs, bug notes, summaries and feedback |
| Tool classification and CLI registration | Tool names, capabilities and existing categories, or command names and help excerpts |
| Consolidation | Tool ID, timestamps, Codex observations, task context, guidance, bug notes and intermediate summaries. User feedback, usage logs and project or session IDs are excluded. |

The ranking model is `~google/gemini-hydrogen-latest`. The default embedding model is `google/gemini-embedding-2`, including on upgrades from 0.1 with an empty setting. If a required model fails, Roadstart reports the error and keeps the last successful result.

[Settings](http://127.0.0.1:47327/#settings) shows costs in USD, combining OpenRouter credits with upstream charges for calls using your own provider key. Incomplete receipts remain unknown. Key totals can include other apps sharing the same key.

</details>

<details>
<summary>Update, uninstall or work on Roadstart</summary>

- **Before updating**, run `.\Scripts\stop.ps1` and back up your data directory. Repeat the install and start commands from the updated checkout. The service migrates SQLite on startup.
- **To uninstall**, run `.\Scripts\uninstall.ps1`. This removes the managed runtime, launcher and Codex integration. Your database and saved key remain. To delete the key, clear it in Settings before uninstalling.
- **For a list of commands**, run `roadstart --help`. Try `roadstart catalog`, `roadstart show cli:rg`, `roadstart sessions` or `roadstart stats`.

To run tests and start a development server, open PowerShell at the repository root. Use separate `ROADSTART_HOME`, `ROADSTART_PORT` and `CODEX_HOME` values to isolate development from an existing installation.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[test]"
$env:PLAYWRIGHT_BROWSERS_PATH = "$PWD\.venv\playwright-browsers"
.\.venv\Scripts\python -m playwright install chromium --only-shell
.\.venv\Scripts\python -m pytest tests
.\.venv\Scripts\python -m roadstart serve
```

**Optional offline translation.** Keep the exported JSON private. Preserve the keys, fill in the translated values and review them before running the second command. The migration verifies a SQLite backup under `backups` and rolls back on missing translations or key conflicts. It makes no calls to translation services.

```powershell
.\.venv\Scripts\python -m roadstart.migrate_english --export "$env:LOCALAPPDATA\Roadstart\translations.json"
.\.venv\Scripts\python -m roadstart.migrate_english --apply "$env:LOCALAPPDATA\Roadstart\translations.json"
```

</details>

*Be your Lodestar from the start of the road.* · [Dashboard icons by Lucide](roadstart/web/lucide-license.txt)
