# Technical debt

Items to revisit before the project is considered finished. Add a line when you defer something, strike it (or delete it) when done.

Priority: **H** = security / correctness risk, **M** = quality, **L** = cosmetic.

## Tests (lightweight TDD since 2026-11-16)

| Prio | Item |
|------|------|
| M | Agent: `ask_user_confirmation` before any search ("Search for candidates first.") |
| M | Agent: confirmation refused (`ask` returns `None` / LEI not in candidates) then `confirmed_lei is None` |
| M | Agent: several `tool_calls` in one message, one `tool` message per call with the right id |
| M | Agent: tool returning `None` ("No result returned."), unknown tool name, malformed JSON arguments |
| M | Agent: `max_turns` reached emits `Error` |
| M | `test_search_allowed_before_confirmation`: no assert yet on the `tool` message sent to the model |
| L | `test_details_error_network_down`: `match="unreachable"`, remove the useless `setup.responses` |
| L | `test_details_error_status`: `match=f"HTTP {status}"` |
| L | `failed_lookups` asserts: keep only the relevant side (direct vs ultimate) per test |

## Code

| Prio | Item |
|------|------|
| M | `failed_lookups`: `bool` in `ParentLink` vs `int` in `SearchResult`; consider renaming to `lookup_failed` for the bool |
| M | `gleif_search`: 200 response with a non-JSON body is not handled |
| M | Agent: `json.loads` failure on malformed arguments leaves `tool_call=None` in the `ToolResult` |
| L | `gleif_search`: f-string without placeholder, error message grammar |
| L | `agent.py`: `error_missing_lei` can return `(text, True)` directly, spacing around `=` |
| L | `agent.py`: lighter naming (`get_tool_result` -> `_run_tool`) and `_` prefix on internal helpers |

## Entity hierarchy (simplified on 2026-11-25: node limit only)

| Prio | Item |
|------|------|
| M | `TREE_MAX_DEPTH` limit and `truncated` when unexplored children remain |
| M | `GleifError` during traversal (network down, 429 retries or call budget exhausted) raises and loses the record, parents and children already collected: return a partial, flagged result |
| L | `EntityDetails.children` also holds indirect subsidiaries (naming) |
| L | `config.py` reads the `base_url` environment variable, the briefing says `LLM_BASE_URL` |
| M | Prompt rules on hierarchy flags are only checked by hand: add eval cases (milestone 10) |
| M | Pagination through `links.next` (needed once the node limit exceeds the page size) |
| M | Guard against cycles and duplicate nodes |
| L | Test fixture `setup` does not record request params (`page[size]` is not asserted) |

## Business framing (2026-12-04)

| Prio | Item |
|------|------|
| H | Before screening (milestone 8): raise `TREE_MAX_NODES` (5) and `GLEIF_MAX_CALLS` (30), a typical group has about 10 subsidiaries |

## Prompt and LLM

| Prio | Item |
|------|------|
| M | Model sometimes misreads the confirmation result (Gemini flash-lite): richer tool result, explicit prompt rule, maybe `gemini-flash-latest` |
| M | Stay on the Gemini free tier for now; re-evaluate provider and budget at milestones 9 and 10 (quotas) |
| M | `max_turns`: per sub-agent plus a global call budget (milestone 8) |

## Observability and LLM reliability (2026-12-07)

| Prio | Item |
|------|------|
| M | `trace` can raise (disk full, value not JSON serializable) and then breaks the investigation: a trace must never stop the agent (catch and ignore) |
| M | Only `429` is retried: other transient errors (5xx, timeouts) fail at once; the pause is fixed (10 s), no `Retry-After` or exponential backoff |
| M | Traces: no PII masking (milestone 11), one file for all runs, no rotation |
| M | Tests: tool event lines (`ToolCall`, `ToolResult`) in the trace for a run with tools, and the `Error` line after four failed attempts |
| M | Prompt tokens grow at each turn (the whole history is resent): reduce the context (milestone 14) |
| L | The user's request is not a trace line (only visible through tool arguments) |
| L | `ts` of an `llm_call` line is the end of the call (the start is `ts` minus `latency_ms`) |
| L | `ToolResult` line nests the whole `ToolCall` (redundant) |
| L | `test_llm_call_is_traced` and `test_events_are_traced` overlap |
| L | `call_llm` takes `session` and `turn` only to trace: decouple later (pass a logging callable) |

## Sanctions screening (2026-12-10)

| Prio | Item |
|------|------|
| H | Screening is only required by the system prompt: enforce it in code (e.g. no report without a `screen_group` result) |
| H | Non-Latin names (e.g. Armenian script) cannot match a Latin list and come back `clear`: transliterate or flag them as not comparable |
| H | An entity on the list but without a GLEIF record (e.g. `Yatai New City`) is never screened: the guard-rail blocks any check without a confirmed LEI |
| H | Check the licence of the sanctions data export before any non-personal use |
| M | Threshold `0.75` not validated: measure false positives / negatives with eval cases (milestone 10) |
| M | Index reloaded from disk for every name (about 2 s each): load once and reuse |
| M | GLEIF structure fetched twice (`get_entity_details`, then inside `screen_group`): reuse it |
| M | Only Organization / Company / LegalEntity entries; persons (directors, UBOs) not screened |
| M | `SanctionsResult` does not carry the LEI of the screened entity (only the name) |
| L | 4 list entries without any name are skipped |
| L | Tool description: `failed` can also come from GLEIF, wording of `partial` |
| L | Generalise the "no `lei` in schema" test to every tool of `TOOL_WITH_CONFIRMED_LEI` |

## Web search and sub-agents (2026-12-13)

| Prio | Item |
|------|------|
| H | Web page titles and content are untrusted: only the skill text protects against prompt injection (milestone 11) |
| M | Source quality: many Tavily results are low reliability and the score measures relevance, not reliability |
| M | No retry on Tavily `429`, no cumulated search budget |
| L | `web_search`: an unexpected error body or an article without `title`/`url` raises instead of returning `failed` |
| L | `web_search` docstring out of date; fake dates in tests are ISO, real ones are RFC 1123 |
| L | System prompt typo ("notverify") and wording of `partial` |

## Adverse media sub-agent (2026-12-14)

| Prio | Item |
|------|------|
| M | Live run: one English search only for a German entity, status still `completed`: measure with evals (milestone 10) |
| M | Live run: unknown sources rated `medium` instead of `low`: measure with evals |
| M | Only `status` and the presence of a findings list are validated, not the content of the findings (severity, sources, identity) |
| M | No cumulated LLM / search budget across agents |
| L | A bare ```` ``` ```` fence without `json` is rejected; typo "Unknowed status" |
| L | `collect_urls` assumes every successful tool result is a JSON with `articles` (true while `web_search` is the only tool) |

## Delegation and agent specs (2026-12-15)

| Prio | Item |
|------|------|
| M | `max_turns` raised to 10 for every default agent, not per agent; to measure with evals |
| M | A sub-agent that fails or is refused is only covered with a fake delegate, not with the real `adverse_media` |
| M | The main agent can still conclude without calling `adverse_media`: only the prompt asks for it (enforce in code before the final report) |
| L | The `Report` event carries the final answer of any agent (misleading name); events do not carry the agent, only trace lines do |
| L | `scripts/try_adverse_media.py` kept out of git (names a real group): take the name from the command line |

## Risk model (2026-12-15)

| Prio | Item |
|------|------|
| M | Country risk uses the FATF lists only (offshore and tax centres not covered unless listed); the file carries the list date and must be refreshed |
| M | Legal form scored by entity category, not by ISO 20275 code: trusts and foundations hide inside `GENERAL` (code table is v2) |
| L | Notes of five parent exception reasons (`NO_LEI`, `CONSENT_NOT_OBTAINED`, `BINDING_LEGAL_COMMITMENTS`, `DETRIMENT_NOT_EXCLUDED`, `DISCOLSURE_DETRIMENTAL`) come from the meaning of the codes: confirm against the GLEIF reporting-exception rules (lists checked on the GLEIF API on 2026-12-17) |
| L | GLEIF spells `DISCOLSURE_DETRIMENTAL` with a typo: the data file keeps that spelling; if GLEIF fixes it, the value will fall back to "reason not in the table" (50 + warning) |
| M | Weights, thresholds and notes are first values: calibrate on real cases and evals |
| M | `media_score` does not read the report `status`: the assembly handles `failed` (`not_computable`) and `partial` (level raised by one) |
| L | `age_score` counts whole calendar months (`diff_month` ignores the day): up to one month of error, acceptable for the 1, 3 and 10 year brackets |
| H | Live run (2026-12-23): a subsidiary declaring `NON_CONSOLIDATING` has no parent in GLEIF, so only the subsidiary is screened with `coverage_complete: true` and no warning, although its name points to a group found in the same search: add a warning |
| M | Unknown country, legal form and creation date still give Low (30): decide on a minimum level when too much data is missing |
| M | If `get_entity_details` or `screen_group` raises when run again, the previous result and the previous risk stay in the session |
| M | `risk_score` is only required by the system prompt: enforce it in code before the final report |
| M | Reading rules for triggers, warnings and `not_computable` not seen on a live run (only a Low case): add eval cases (milestone 10) |
| L | Warnings are free text: use `{code, message}` if the UI or evals need to filter them |
| L | No PEP or beneficial owner criterion (GLEIF gives no natural persons) |

## Investigation memory (2026-12-23)

| Prio | Item |
|------|------|
| M | `save_investigation` rewrites the whole file: a crash during the write damages the history (write to a temporary file then rename, or SQLite at milestone 12) |
| M | Showing the history and running the full investigation again is only required by the system prompt: add eval cases (milestone 10) |
| L | Agent tests that confirm an entity read the real `config.MEMORY_PATH`: point it to a temporary file in `conftest.py` |
| L | The whole history of an entity is sent to the model: limit to the latest records |

## Repo

| Prio | Item |
|------|------|
| L | Basic pytest workflow on GitHub Actions before milestone 10 |
