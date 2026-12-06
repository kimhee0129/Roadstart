---
name: roadstart
description: Choose tools for a new task in Windows Codex using the local Roadstart catalog. Reuse choices for repeated work and record brief tool experiences or explicit user preferences before the final response.
---

# Roadstart

Use the installed CLI at `{{CLI}}` in PowerShell. Invoke a quoted path with `&`. The service runs locally. The CLI reads CODEX_THREAD_ID or CODEX_SESSION_ID and uses the current project directory name by default.

When a new task needs tools, run `recommend "<specific task, purpose and constraints>"` once before choosing tools. Reuse the recommendation during repeated work. Query again when the objective or required tool changes. Do not call it for simple conversation. You decide which tools to use and perform the work yourself. If the service is down, continue normally. A local-mode result uses lexical matches and recorded experience; an OpenRouter result includes model reasoning.

Before the final response of each turn that actually used a registered tool, run `evaluate "<tool id>" "<one concise observation>" --context "<short stable task context>"` for the relevant tools. Use catalog IDs returned by recommend or catalog, including independently chosen tools. Keep the context stable when updating the same experience. The latest submitted text replaces the previous entry for that context, author and scope; retain still-relevant observations when revising it. Do not invent outcomes or infer user opinions.

Record explicit tool feedback separately with `--author user`. Use `--scope task` for this task's experience and `--scope preference` only when the user expresses an ongoing preference. Preserve the user's meaning. Do not register an executable, refresh inventory or look for external tools unless requested. Do not send raw chat transcripts.
