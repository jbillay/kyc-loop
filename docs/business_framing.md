# Business framing: KYC Investigator

Version of 2026-12-04, reviewed and agreed. Generic context, with no real client or institution.

## 1. Problem

The KYC review of a company is long and manual. The main effort is collecting data from the documents provided by the client: about **4 hours** for a company with around ten subsidiaries.

**Problem statement**: automatically produce a complete, fully sourced file in **20 minutes**, document analysis included, without taking any decision away from humans.

## 2. Current journey

1. Extract data from the client documents (about 4 h).
2. Build the client hierarchy.
3. Screen every level: PEP, sanctions, adverse media.
4. Escalate to Compliance depending on the results.
5. Run the risk assessment (deterministic).
6. One or more approvals depending on the risk level.

## 3. Target journey

| Step | Agent | Human |
|---|---|---|
| Entity | Proposes candidates (GLEIF) | **Confirms** |
| Documents | Extracts the data and cites the document | Checks discrepancies |
| Hierarchy | Builds it and reports what is missing | Completes it |
| Screening | Searches every level | Qualifies the alerts |
| Escalation | Flags the cases to escalate | Compliance **decides** |
| Risk | Computes it (deterministic code) and justifies it | Reviews it |
| Approval | Prepares the file | **Approves** (see the levels below) |

Approvals by risk level (first version, to be refined later):

| Risk | Approvals |
|---|---|
| Low, Medium | Business Owner |
| High | Business Owner **and** Head of Business |

## 4. Pain points

- Manual data extraction from documents (main pain point).
- False positives.

## 5. Indicators

| # | Indicator | Target | Measurement | Baseline |
|---|---|---|---|---|
| K1 | Time to produce a complete file automatically (about 10 subsidiaries) | 20 min | Agent duration measured from traces (milestone 7), excluding the time spent waiting for human confirmations and approvals | More than 4 h (manual extraction alone) |
| K2 | Sourced statements in the report | 100% | Eval: every statement has an existing source (milestone 10) | Not measured |

## 6. Controls

| # | Control | Location in the code | Test |
|---|---|---|---|
| C1 | No investigation without a confirmed entity | `agent.py` (exists) | `test_investigate_not_allowed_before_confirmation`, `test_new_search_resets_confirmation` |
| C2 | A failure is never presented as "nothing found" | `tools/gleif_details.py` (exists) | `test_details_children_partial_failure`, `test_structure_incomplete_when_parent_lookup_fails` |
| C3 | No sanctioned entity is approved, at any level of the hierarchy | Decision step (milestone 8) | Approval refused with a fictional sanctioned subsidiary |
| C4 | No approval while the screening is incomplete | Decision step (milestone 8) | Approval refused after a failure or a truncation |
| C5 | No automatic approval | Decision step (milestone 8) | No "approved" status without a human action |
| C6 | Low and Medium: Business Owner. High: Business Owner and Head of Business | Decision step (milestone 8) | A High file stays pending after the Business Owner approval only |
| C7 | Every statement is sourced | `report_writer` (milestone 8) | Eval K2 (milestone 10) |

## 7. Scope

- Out of scope: any automatic approval (for now).
- Fictional or public data only.

## 8. Gaps with the roadmap

1. **Document data extraction** is the main pain point: added to milestone 9, with fictional client documents.
2. **The hierarchy is limited to 5 subsidiaries** (`TREE_MAX_NODES`) while a typical case has about ten. Raise the limits before building the screening.
3. **GLEIF does not provide natural persons** (directors, beneficial owners). PEP screening therefore depends on the client documents, with personal data to protect (milestone 11).

## 9. To be defined later

- **Risk assessment model**: criteria, weighting and thresholds for the Low, Medium and High levels. Needed before the `risk_score` tool (milestone 8).
