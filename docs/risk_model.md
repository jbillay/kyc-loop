# Risk assessment model (version 1)

Defined with the project owner on 2026-12-15. The score is computed by deterministic code (`risk_score`), never by the model. Weights, thresholds and tables live in a data file, not in the code, so they can change without touching the program. Every value below is a first version, to be calibrated on real cases.

## 1. Order of evaluation

1. **Mandatory signals**: the GLEIF record (`get_entity_details`), sanctions (`screen_group`) and adverse media. If one is absent, or if sanctions or adverse media have status `failed`, the result is `not_computable` with the list of missing signals. No level is invented and no score is given.
2. **Weighted score** (0 to 100) and the matching level.
3. **Triggers**: any trigger forces the level to High.
4. **Partial coverage**: if a source has status `partial`, the level goes up by one (capped at High) and a warning is added.

The result always carries a justification: score per criterion, triggers hit, warnings (identical messages are listed once).

Triggers are evaluated even when the result is `not_computable`, each one only if its own source is available: a possible sanctions match stays visible when the adverse media search failed (decided on 2026-12-23). An absent GLEIF record is a missing signal, not T1; a record without a status is T1.

An assessment is only valid for the results it was computed from: a new GLEIF record, a new screening, a new adverse media run or a change of entity clears it.

## 2. Triggers (force High)

| # | Trigger | Data |
|---|---|---|
| T1 | Entity not active | `status != "ACTIVE"` (a lapsed LEI is only a warning) |
| T2 | Sanctions possible match | `screen_group` global status `possible_match` |
| T3 | Serious established adverse media | a finding with severity `high`, `confirmed` true and outcome not `acquitted` (an acquitted case stays a warning) |

## 3. Weighted score

| Criterion | Weight | Note (0-100) |
|---|---|---|
| Country risk | 35 | highest of legal address country and headquarters country |
| Adverse media | 25 | highest note among the findings |
| Legal form | 15 | entity category |
| Complexity | 15 | highest of ownership opacity and group size |
| Age | 10 | creation date bracket |

Levels: score < 35 Low, 35 to 64 Medium, 65 and above High.

### Country (FATF lists, public, page dated 30 October 2026)

Source: https://www.fatf-gafi.org/en/countries/black-and-grey-lists.html

| Case | Note | Warning |
|---|---|---|
| Call for action ("black"): KP, IR, MM | 100 | yes |
| Increased monitoring ("grey"): AO, BO, BA, CM, HT, IQ, KE, KW, LA, LB, NP, PG, SS, SY, VE, VN, VG, YE | 70 | yes |
| Country absent from the FATF lists | 0 | no |
| Missing address, missing or invalid country code | 50 | yes |

### Adverse media

| Severity | Confirmed and not acquitted | Unconfirmed or acquitted |
|---|---|---|
| high | 100 | 50 |
| medium | 60 | 30 |
| low | 25 | 10 |

An empty list of findings: 0. A `completed` or `partial` report without a list of findings is rejected (it does not count as 0), so the signal is missing. Defensive reading of the sub-agent answer (written by a model): missing or unknown severity counts as `medium` with a warning, missing `confirmed` as unconfirmed, missing `outcome` as not acquitted.

### Legal form (entity category)

| Category | Note |
|---|---|
| GENERAL | 0 |
| INTERNATIONAL_ORGANIZATION, RESIDENT_GOVERNMENT_ENTITY | 20 |
| BRANCH | 40 |
| SOLE_PROPRIETOR | 50 |
| FUND | 60 |
| Missing or unknown | 50 + warning |

Categories checked on the GLEIF API on 2026-12-17: `entity.category` has exactly these six values (the API rejects any other filter value).

### Complexity (highest of the two notes)

Ownership opacity, on the direct and the ultimate parent (highest note):

| Situation | Note |
|---|---|
| Known parent, no exception | 0 |
| `NO_KNOWN_PERSON`, `NON_CONSOLIDATING` | 20 |
| `NATURAL_PERSONS` | 60 |
| `NO_LEI` (the parent exists but has no LEI) | 50 |
| Non-disclosure reason: `NON_PUBLIC`, `LEGAL_OBSTACLES`, `CONSENT_NOT_OBTAINED`, `BINDING_LEGAL_COMMITMENTS`, `DETRIMENT_NOT_EXCLUDED`, `DISCOLSURE_DETRIMENTAL` | 80 |
| Reason not in this table, failed parent lookup, or no parent and no declared exception | 50 + warning |

Reading a parent link (`ParentLink`), in this order: a failed lookup (`failed_lookups`) comes first and gives 50 + warning, whatever else the link holds; then a declared exception gives the note of its reason; then a known parent gives 0; a link with nothing at all gives 50 + warning. Not knowing anything never counts as 0 (decided on 2026-12-17).

Reasons checked on the GLEIF API on 2026-12-17 (field definitions of the direct and the ultimate parent exception reason, identical lists): exactly ten values, all in the table above. Note that GLEIF spells one of them `DISCOLSURE_DETRIMENTAL` (typo kept by the API): the data file must use that spelling. The notes of the five values that were not in the first version (`NO_LEI`, `CONSENT_NOT_OBTAINED`, `BINDING_LEGAL_COMMITMENTS`, `DETRIMENT_NOT_EXCLUDED`, `DISCOLSURE_DETRIMENTAL`) were decided on 2026-12-17 from the meaning of the codes.

Group size: `direct_children_total` up to 25 gives 0, above 25 gives 60 (threshold and notes in `data/complexity_risk.json`).

### Age (creation date, reference date passed as a parameter)

| Age | Note |
|---|---|
| under 1 year | 100 |
| 1 to under 3 years | 60 |
| 3 to under 10 years | 20 |
| 10 years and more | 0 |
| Missing, unreadable or future date | 50 + warning |

## 4. Known limits (version 1)

- Country risk uses the FATF lists only: offshore and tax centres are not covered unless listed.
- Legal form uses the entity category, not the ISO 20275 code: trusts and foundations hide inside `GENERAL`.
- Entity categories and parent exception reasons were checked on the GLEIF API on 2026-12-17; the notes of five exception reasons come from the meaning of the codes, not from a GLEIF risk definition.
- Unknown data has a moderate effect: an entity with unknown country, legal form and creation date, and nothing else, scores 30 (Low, with warnings). A minimum level is still to be decided.
- The ownership notes trust the GLEIF declaration: a subsidiary that declares `NON_CONSOLIDATING` gets 20 without a warning, even if its name points to a known group.
- GLEIF gives no natural persons: no PEP or beneficial owner criterion.
