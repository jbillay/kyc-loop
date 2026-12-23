# KYC Investigator Agent

A framework-free AI agent that investigates a legal entity for KYC/AML purposes.
Built from scratch in Python (no LangChain, LlamaIndex, CrewAI...) as a hands-on way to learn Python and AI engineering: agent loop, tool use, human-in-the-loop, sub-agents, RAG, evals, security, observability and production.

All data used for development and tests is **fictional or public**. No real client data.

## How it works (target)

1. The user enters an entity name.
2. The agent searches **GLEIF** and proposes candidates.
3. A **human confirms** the entity (HITL).
4. The agent investigates autonomously over several turns (web, sanctions, policy retrieval, memory).
5. It computes a justified risk score and writes a **Markdown report** with cited sources.
6. A human analyst takes the **decision** (approve, reject, escalate).

Key point: the call sequence is never hard-coded. **The model decides which tool to call at each turn.**

## Tech stack

- Python 3.11+ (developed on 3.12), `venv`
- LLM: Google Gemini (free tier) through its OpenAI-compatible endpoint, using the official `openai` SDK
- `requests`, `python-dotenv`, `pytest`
- Planned: SQLite, MCP, A2A, FastAPI + Server-Sent Events, TypeScript (Vite), Docker, GitHub Actions
- Agent loop and RAG core are hand-written; infrastructure libraries and protocol SDKs are allowed

## Quick start

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
# create a .env file with your Gemini key
python main.py
python -m pytest
```

## Progress

Last updated: 2026-12-23

| # | Milestone | Done when | Status |
|---|-----------|-----------|--------|
| 1 | Simple API call | A model answer is displayed | Done |
| 2 | Conversation loop with history | The model remembers the previous turn | Done |
| 3 | First tool + agent loop | The model calls the tool and uses the result | Done |
| 4 | Events + CLI | No `print()` in the agent | Done |
| 5 | GLEIF + HITL in CLI | Entity chosen among candidates, bypass refused, subsidiaries listed | Done |
| 6 | Business framing ([document](docs/business_framing.md)) | Each KPI has a measurement method, each control a code location and a test | Done |
| 7 | Observability and LLM reliability | A run can be rebuilt from its trace; a simulated LLM outage does not crash the agent | Done |
| 8 | Sub-agents, skills and full process | Sourced report even when a tool fails, human decision recorded | In progress |
| 9 | Document reading + RAG | Data extracted from a fictional document is accurate and cited; right passage retrieved above a threshold | Not started |
| 10 | Evals + CI | Scored report; a pull request that degrades a score fails | Not started |
| 11 | Security | Attack test suite runs in CI and passes | Not started |
| 12 | Integrations | Case created in a mock workflow; an external agent can call this one | Not started |
| 13 | Web application (FastAPI + TypeScript) and monitoring dashboard | Full investigation in the browser, confirmation and decision by click; a separate `/admin` menu shows traces, latency and estimated cost | Not started |
| 14 | Optimisation and production | Measured cost/latency gain without eval regression; protected deployment | Not started |

### Milestone 8 detail

- [x] Decide which tools are Python functions and which are sub-agents
- [x] Sanctions index built once from a public FollowTheMoney export (`scripts/build_sanctions_index.py`, data kept out of git)
- [x] `sanctions_lookup`: case-insensitive fuzzy matching, best name per entry, `clear` / `possible_match` / `failed` (tested on a tiny fictional list)
- [x] `quick_ratio` prefilter: about 2.5x faster, same results
- [x] `screen_group` tool: the code screens the confirmed entity, its parents and subsidiaries; `partial` when the group structure is incomplete; GLEIF failure gives `failed` (tested)
- [x] Live run: the whole group is screened and reported
- [x] Risk model defined with the project owner ([document](docs/risk_model.md)): triggers force High, weighted score, missing mandatory signal gives `not_computable`
- [x] Risk calculation (`tools/risk_score.py`): one pure function per criterion, weighted score, level, triggers, partial and failed sources; tables and weights in `data/*.json` (tested)
- [x] `risk_score` agent tool: `compute_risk` assembles level, score, factors, triggers, warnings and missing signals; inputs read from the session, never from model arguments nor written to the trace; triggers stay visible when the result is `not_computable` (tested)
- [x] Tool results kept in the session (`tool_execution.py`), an outdated risk assessment is cleared when a source or the entity changes (tested)
- [x] An adverse media report without a list of findings is rejected (tested)
- [x] Live run on a public case: the four investigation tools called in order, level and score quoted exactly
- [x] `memory_store` storage: past investigations saved and read back per LEI, older records kept (`data/investigations.json`, kept out of git) (tested)
- [x] Investigation history given to the model by code when the entity is confirmed, never left to the model; an unreadable history is reported and does not block the investigation (tested)
- [ ] Save the finished investigation (by code, after the human decision)
- [x] `web_search` function (Tavily): failures give a `failed` status, never an empty success (tested)
- [x] `adverse_media` skill and `load_skill` (`skill_loader.py`): a skill without a valid header is rejected (tested)
- [x] Reusable agent loop: `AgentSpec` (tools, functions, turn limit), tools outside the spec are refused by code, every run returns an `AgentResult` (tested)
- [x] First sub-agent `adverse_media` (`subagent.py`, `subagents/adverse_media.py`): clean context, confirmed entity inherited, `web_search` only, never starts without the confirmed entity (tested)
- [x] Sub-agent answer validated by code: JSON object with a known `status`, otherwise a failure (tested)
- [x] Live run on a public case: one search, sourced findings
- [x] Reject a report that cites a URL absent from the search results (URLs collected from the search results by wrapping `emit`, compared by code) (tested)
- [x] Delegation: `AgentSpec.delegates`, a delegated tool receives the session, client and emit instead of model arguments; its error goes back to the model; the confirmed-entity guard-rail applies first (tested)
- [x] `agent_specs.py`: main agent spec (GLEIF, sanctions tools plus the `adverse_media` delegation), system prompt step and reading rules for adverse media, `max_turns` raised to 10 (tested)
- [x] Live run on a public case: 9 LLM calls (6 main agent, 3 sub-agent), sub-agent searches in parallel, no unknown URL
- [x] Tracing: each `run_agent` traces with its own session, a delegate receives the raw `emit` (no double write); every trace line carries an `agent` field (`main`, `adverse_media`) (tested, checked on a live run)
- [ ] `report_writer`, human decision (second HITL point)

### Milestone 7 detail

- [x] LLM failure is handled: an `Error` event, the session stays usable (tested with a fake LLM that raises)
- [x] `llm.py` `call_llm`: retry with a pause on `429` only, other errors fail fast (tested, mutation checked)
- [x] `tracing.py`: JSONL traces, one line per event (`run_id`, `ts`, `type`, fields), no-op without a path
- [x] Every emitted event is traced through one wrapper (`with_trace`), trace file set in `config.TRACE_PATH`, ignored by git
- [x] `llm_call` lines: turn, model, decision, attempt, error, latency, prompt and completion tokens (missing usage tolerated)
- [x] A live investigation rebuilt from its trace: order, durations, tokens, human wait excluded for K1

### Milestone 5 detail

- [x] GLEIF client (rate limit, retries on 429, call budget, error handling)
- [x] `gleif_search_entity` with partial-failure tracking
- [x] HITL confirmation + guard-rail (no investigation tool before confirmation)
- [x] `get_entity_details` function: record, addresses, identity, direct and ultimate parent (tested)
- [x] Wire `get_entity_details` into the agent (confirmed LEI injected by code, never by the model)
- [x] Refactor `agent.py` (tools return `(text, is_error)`, single emit/append point, merged LEI injection)
- [x] Entity hierarchy: breadth-first children traversal, node limit, truncation and partial failures flagged (tested)
- [x] System prompt: subsidiaries, `failed_lookups`, `truncated`, `structure_complete`
- [x] Test: a new search resets the confirmed entity
- [x] `structure_complete` is false when a parent lookup fails (tested)
- [x] Live run in the CLI: bypass attempt, truncated group, change of entity
- [x] Milestone wrap-up

### Skills coverage

| Skill area | Milestones |
|------------|------------|
| Business domain, processes, controls, user journeys | 6 |
| Problem statements and measurable outcomes | 6 |
| Agents and multi-agent workflows | 3, 8 |
| RAG over structured and unstructured data | 9 |
| Python and TypeScript applications | 1-12, 13 |
| APIs, databases, workflow and enterprise integration | 5, 12 |
| Tool calling, memory, orchestration, HITL, agent-to-agent | 3, 5, 8, 12 |
| Evaluation: accuracy, groundedness, hallucination, latency, cost, task completion | 10 |
| Security, access control, PII, prompt injection, data leakage | 11 |
| Observability: prompts, models, tokens, decisions, failures | 7, 13 |
| Cost, latency and reliability optimisation | 7, 14 |
| From prototype to production | 14 |

### Tests

237 tests passing (`python -m pytest`): GLEIF client, search, details and hierarchy, agent guard-rail and LEI injection, tool registry, LLM failure and retry, traces, sanctions lookup and group screening, web search, skill loading, sub-agent context, report and URL validation, delegation, agent specs, per-agent tracing, risk criteria, weighted score, triggers and source coverage, risk assessment and its tool, session state, investigation history.

Deferred items are tracked in [TECHNICAL_DEBT.md](TECHNICAL_DEBT.md).

## Changelog

Newest first. Every commit adds a line here.

| Date | Commit | Summary |
|------|--------|---------|
| 2026-12-23 | this commit | Milestone 8: `memory_store` (save, read and format past investigations), history shown when the entity is confirmed, damaged history reported, system prompt rules for the history |
| 2026-12-23 | `4e253fd` | Milestone 8: `risk_score` agent tool (`compute_risk`, schema, system prompt step and reading rules), investigation results stored in the session, `tool_execution.py` extracted from `agent.py`, stricter adverse media validation, first full run with a risk assessment |
| 2026-12-18 | `ce3bbad` | Milestone 8: risk calculation as pure tested functions (criteria, weighted score, triggers, `partial` / `failed` sources), risk tables and weights in `data/`, GLEIF categories and exception reasons verified in `docs/risk_model.md` |
| 2026-12-15 | `09ea85a` | Milestone 8: risk model defined (`docs/risk_model.md`: triggers, weighted score, FATF country table, `not_computable`), file naming rule and risk model reference in `CLAUDE.md` |
| 2026-12-15 | `15dacf1` | Milestone 8: URL check on the sub-agent answer, delegation tool in the agent loop (`AgentSpec.delegates`), `agent_specs.py` with the main agent spec, system prompt for adverse media, per-agent tracing (no double write, `agent` field on trace lines), first full run with a sub-agent |
| 2026-12-14 | `12632c5` | Milestone 8: first sub-agent (`adverse_media`) with isolated context and code validation of its JSON report |
| 2026-12-13 | `578d7fe` | Milestone 8: Tavily web search, `adverse_media` skill and loader, agent loop reusable by sub-agents (`AgentSpec`, `AgentResult`, tool allow-list) |
| 2026-12-10 | `d48d0f2` | Milestone 8: sanctions index script, `sanctions_lookup` (fuzzy matching, statuses), `screen_group` tool covering the whole group, system prompt for screening results |
| 2026-12-07 | `c44545b` | Close milestone 7: LLM failure handling and retry on 429 (`llm.py`), JSONL traces with latency and tokens (`tracing.py`), monitoring dashboard added to milestone 13 |
| 2026-12-04 | `80762e5` | Close milestone 6: business framing document, add document reading to milestone 9 |
| 2026-12-04 | `78702bc` | Close milestone 5: system prompt for hierarchy results, `structure_complete` covers parent lookups, guard-rail test on new search |
| 2026-12-04 | `6623820` | Add entity hierarchy to `get_entity_details`: breadth-first traversal, node limit, truncation and partial failure flags |
| 2026-11-25 | `3ba871e` | New roadmap (milestones 6-14) covering AI engineering skills, add technical debt tracker |
| 2026-11-16 | `70d068e` | Refactor `agent.py` (single result path), fix exception handling, test tool messages sent to the model |
| 2026-11-16 | `e8c09e5` | Wire `get_entity_details` into the agent (LEI injected from the session), add tool registry tests |
| 2026-11-15 | `c0906e3` | Add README with progress tracking |
| 2026-11-15 | `659a084` | Add `get_entity_details` with parent links and error handling |
| 2026-11-14 | `b5284a3` | Initial commit: milestones 1-5 in progress |

## Contributing rule

Every commit must update this README (progress table, checklist, test count, changelog).
