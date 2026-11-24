# Project Rules (Token-Optimized)

## Stack
Python (FastAPI), SvelteKit, Supabase, MCP servers, Docker/Linux.

## Token & Context Discipline
- NEVER read full files blindly. Search first (`search_files` / `grep`), then read only the exact line ranges needed.
- NEVER open lockfiles, `node_modules`, `dist`, `.venv`, logs, `.csv`, or `.jsonl` files.
- Prefer minimal targeted diffs (`replace_in_file`) over rewriting whole files.
- Limit terminal output: pipe noisy commands through `| tail -n 40` or run only targeted tests (`pytest path/to/test.py -q`).
- Do NOT repeat code, diffs, or long explanations in chat. Answer in 1-3 short bullet points.

## Anti-Loop Stop-Loss
- If the same error persists after 2 fix attempts, STOP immediately.
- Summarize the root cause in 3 lines, list what was tried, and ask the user before making a 3rd attempt.

## Plan -> Act Workflow
- In Plan mode: output a numbered file-by-file plan (max 10 lines) and write it to `.agent/PLAN.md`. Do NOT write full code blocks in Plan mode.
- In Act mode: follow `.agent/PLAN.md` strictly without scope creep or unrelated refactoring.

## Checkpoint Protocol (Session Reset at 40-50K tokens)
- Update `.agent/SESSION_STATE.md` after each completed step with:
  1. Goal (1 sentence)
  2. Status (`IN_PROGRESS | WAITING_HUMAN | COMPLETED`)
  3. Done (changed files + test status)
  4. Next atomic step
- When resuming a new chat, read ONLY `.agent/SESSION_STATE.md` and run `git status -s`, then execute the next step directly.
