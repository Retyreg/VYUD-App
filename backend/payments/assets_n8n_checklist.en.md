# ✅ Checklist: 5 guardrails for an AI agent before production

A short version of a lesson from the course «Hybrid AI stack and agents in n8n». Go through every point before giving the agent access to real data or accounts.

## Guardrail 1. Separate «thinking» from «doing»
At the first stage the agent only prepares a draft / a proposal — a human publishes, sends and deletes. Turn on full automation only when the error stats have been zero for several weeks.

## Guardrail 2. Limit the action surface
Not «access to the whole Gmail», but «read the inbox for the last 3 days». Not «files on disk», but one specific folder. The list of allowed tools must be explicit, not «everything by default».

## Guardrail 3. Set a cost limit
`max_tokens` per call + a daily token budget + the rule «at the limit — stop and alert», not «quietly work cheaper». In n8n that is a counter in a separate Set node + a check before every model call.

## Guardrail 4. Validate the output, not only the input
Check: response length, topic relevance, no invented links/numbers, a refusal code word («NEED_MORE_INFO»). An invalid response → fallback, not publication.

## Guardrail 5. Fallback and alert instead of silence
Primary provider down → backup model → and in any case a notification to you. An error nobody learns about is not an error, it is a future incident.

---

## How to use the template
1. Download `n8n_starter_workflow.json`
2. In n8n: Workflow → Import from File
3. Paste your OpenRouter key into the credential of the «Model call» node
4. Replace `ВСТАВЬТЕ_CHAT_ID` with the chat_id of your alerts chat
5. Enable the workflow — the first draft arrives within 6 hours

## Next steps
In the free VYUD trial these agents and the publishing calendar are already set up: 1 channel, a weekly content plan and 7 posts — no card required.
👉 https://vyud.app

More lessons — in the course «Hybrid AI stack and agents in n8n» → aistackca.com
