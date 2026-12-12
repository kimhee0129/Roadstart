---
name: roadstart
description: Choose tools for a new task in Windows Codex using the local Roadstart catalog. Record a lesson when an observed result informs future tool choices, and preserve explicit user feedback.
---

# Roadstart

Use the installed CLI at `{{CLI}}` in PowerShell. Invoke a quoted path with `&`. The service runs locally. The CLI reads CODEX_THREAD_ID or CODEX_SESSION_ID and uses the current project directory name by default.

Write all Roadstart queries, contexts, observations, guidance and feedback in English, even when the conversation is in another language. Translate the task before calling the CLI. Use official English tool names, such as Notion, OpenPencil and Playwright. Keep tool IDs and flags exact. Continue speaking to the user in their language.

Run `sync` (alias `catalog sync`) in the project directory when the user asks for a refresh, after a known tool installation or update, or when a relevant installed tool is missing or has a stale path. Use `sync --cwd "<project directory>"` for another workspace. Check warnings and verify the relevant ID with `show "<tool id>"`. Do not sync for every request. If a catalog omission affected the result, rerun the same English query once after refreshing it.

When a new task needs tools, run `recommend "<specific task, purpose and constraints>"` once before choosing tools. Reuse the recommendation during repeated work. Query again when the objective or required tool changes. Do not call it for simple conversation. If the command fails, promptly tell the user in chat that Roadstart could not recommend tools and give the reported cause or retry time. Continue the task using your own judgment. Roadstart retries transient errors internally.

Record an agent evaluation only when an observed result changes a future tool choice or how to use it. Ask what another agent would choose or do differently after reading it. A completed task, output count, routine success, or a list of checks alone is not a reason to write. Skip the call when there is no new lesson, including when an existing note already covers it.

Use `evaluate "<tool id>" "<what you observed>" --context "<short stable task context>" --guidance "<when to choose, avoid, or adapt this tool, and why>"`. Describe the condition and the consequence. Record comparisons, timings, failures and workarounds only when observed. For example, if an audio inspector measured peaks but transcription failed because faster-whisper was missing, mention that prerequisite for transcription. Do not conclude that the tool is poor at audio inspection. Use catalog IDs, including independently chosen tools. Keep the context stable when revising the same experience and retain still-relevant evidence.

Roadstart itself is ineligible for evaluations, including user feedback. Evaluate the other tools used for the task.

Record explicit user feedback with `evaluate "<tool id>" "<faithful English translation>" --context "<English context>" --author user --original "<verbatim non-English tool feedback>"`. For English feedback use the user's exact words and omit `--original`. Never add `--guidance` for users. Use `--scope task` for this task and `--scope preference` only when the user expresses an ongoing preference. Do not infer user opinions. Do not register an executable or look for external tools unless requested. Do not send raw chat transcripts.
