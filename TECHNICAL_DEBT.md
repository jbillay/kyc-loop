# Technical debt

Items to revisit before the project is considered finished. Add a line when you defer something, strike it (or delete it) when done.

Priority: **H** = security / correctness risk, **M** = quality, **L** = cosmetic.

## Tests (lightweight TDD since 2026-11-16)

| Prio | Item |
|------|------|
| H | Agent: a new search after a confirmation must reset `confirmed_lei` to `None` (guard-rail must refuse the next investigation tool) |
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
| L | `EntityDetails.ancestors` and `api_calls` are never filled; `children` also holds indirect subsidiaries (naming) |
| M | Pagination through `links.next` (needed once the node limit exceeds the page size) |
| M | Guard against cycles and duplicate nodes |
| L | Test fixture `setup` does not record request params (`page[size]` is not asserted) |

## Prompt and LLM

| Prio | Item |
|------|------|
| H | System prompt must explain `failed_lookups`, `truncated` and `structure_complete` (a failed lookup is not "no parent" or "no subsidiary") |
| M | Model sometimes misreads the confirmation result (Gemini flash-lite): richer tool result, explicit prompt rule, maybe `gemini-flash-latest` |
| M | Stay on the Gemini free tier for now; re-evaluate provider and budget at milestones 9 and 10 (quotas) |
| M | `max_turns`: per sub-agent plus a global call budget (milestone 8) |

## Repo

| Prio | Item |
|------|------|
| L | Basic pytest workflow on GitHub Actions before milestone 10 |
