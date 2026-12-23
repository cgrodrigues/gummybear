# Gummybear v0.1 specification

*Your AI register, in git, with every classification traceable to an article.*

Status: approved on 23 December 2026 and implemented in version 0.1.0.

## 1. Purpose

`gummybear` is a small Python CLI. It keeps a company's register of AI systems
as YAML files in a git repository. It validates them, gives each system an
indicative classification under the EU AI Act with rules that cite their
article, and generates two kinds of document: a readable register and draft
answers to AI governance questionnaires.

It is not a code scanner. AI-BOM scanners (Trusera `ai-bom`, Cisco `aibom`,
AIROM, Xelo) read source code and list components. `gummybear` records what a
scanner cannot see or decide: AI that is not in the codebase, the purpose, the
owner, the people affected, the role of the company, and the legal reading. It
imports the scanners' CycloneDX output and reports the gap between the code and
the register.

Users:

- an engineer asked to fill in an AI governance questionnaire;
- a small company with no GRC tool;
- a compliance person who reads YAML and Markdown but does not run Python.

## 2. Name check

Checked on 23 December 2026.

- PyPI: `https://pypi.org/pypi/gummybear/json` returns 404. The name is free.
- GitHub: `cgrodrigues/gummybear` does not exist. A few small unrelated
  repositories use the name (colour schemes, personal projects). None is a
  Python package or works in this field.

## 3. Register layout

```
ai-register/
  gummybear.yaml        # config: organisation name, rule packs, review period
  systems/
    <id>.yaml           # one file per system
```

`gummybear.yaml`:

```yaml
organisation: Acme Biscuits Ltd
rule_packs: [eu_ai_act]     # names of bundled packs or paths to YAML files
review_period_months: 12
```

Every command takes `--path` (default `./ai-register`).

## 4. System file

One YAML file per system. Validated with Pydantic v2. Unknown keys are an
error, so typing mistakes do not pass silently.

### Fields from the brief

| Field | Type | Notes |
|---|---|---|
| `id` | slug | Lower case, digits and hyphens. Must equal the file name. |
| `name` | text | |
| `description` | text | |
| `status` | `planned`, `pilot`, `production`, `retired` | |
| `owner` | text, optional | A person or a team. Empty is valid and is reported. |
| `business_purpose` | text | |
| `role` | `provider`, `deployer`, `importer`, `distributor` | As defined in Article 3(3), (4), (6), (7). |
| `source` | `in_house`, `vendor_product`, `saas_tool`, `open_source_model` | |
| `vendor`, `model`, `hosting_region` | text, optional | |
| `data_categories` | list of `personal`, `special_category`, `confidential`, `public` | |
| `affected_people` | list of `employees`, `customers`, `public`, `none` | |
| `use_area` | see below | |
| `interacts_with_people` | boolean | The system is intended to interact directly with natural persons. Article 50(1). |
| `generates_synthetic_content` | boolean | It generates synthetic audio, image, video or text. Article 50(2). |
| `emotion_or_biometric` | boolean | It is an emotion recognition or biometric categorisation system. Article 50(3). |
| `human_oversight` | `level` (`none`, `review`, `approval`) and `description` | |
| `components` | list of text, optional | Package or model names, matched by `drift`. |
| `last_reviewed` | date, optional | |

`use_area` values, one per point of Annex III. The value means: *the intended
purpose is one of the use cases listed under that point*, not "the system is
used in that sector".

| Value | Annex III |
|---|---|
| `biometrics` | point 1 |
| `critical_infrastructure` | point 2 |
| `education` | point 3 |
| `employment` | point 4 |
| `essential_services` | point 5 |
| `law_enforcement` | point 6 |
| `migration_border` | point 7 |
| `justice_democracy` | point 8 |
| `none` | no listed use case |

### Fields added because the legal text needs them

The brief's fields are not enough to apply Articles 5, 6 and 50 correctly. Six
fields are added. All have a default, so a minimal file stays short.

| Field | Type | Default | Why |
|---|---|---|---|
| `annex_iii_point` | text such as `4(a)`, optional | none | The exact use case. Shown in the article reference. Checked against the list of points in Annex III. |
| `annex_iii_exemption` | `none`, `narrow_procedural_task`, `improves_human_activity`, `detects_decision_patterns`, `preparatory_task` | `none` | The four conditions of Article 6(3). |
| `profiling` | boolean | `false` | Article 6(3), last subparagraph: an Annex III system that profiles natural persons is always high-risk. |
| `annex_i_safety_component` | boolean | `false` | Article 6(1): safety component of a product under Annex I that needs third-party conformity assessment. |
| `prohibited_practice` | `none` or one of the points of Article 5(1): `manipulation`, `exploiting_vulnerabilities`, `social_scoring`, `predictive_policing_profiling`, `facial_scraping`, `emotion_inference_work_education`, `biometric_categorisation_sensitive`, `realtime_remote_biometric_id`, `non_consensual_intimate_content`, `csam` | `none` | A prohibition cannot be inferred from the other fields. The user declares it. The `add` prompts and the form describe each value. |
| `publishes_deep_fake_or_public_interest_text` | boolean | `false` | Article 50(4) binds deployers only for deep fakes and for text published to inform the public. |

## 5. Rules

### Format

Rules live in `gummybear/rules/eu_ai_act.yaml`. The file starts with metadata:

```yaml
pack: eu_ai_act
title: EU AI Act
verified_on: 2026-12-23
regulations:
  - Regulation (EU) 2024/1689
  - Regulation (EU) 2026/1744
consolidated_version: 02024R1689-20260727
```

A rule:

```yaml
- id: high-annex-iii
  tier: high
  title: High-risk use case listed in Annex III
  when:
    all:
      - {field: use_area, not_equals: none}
      - any:
          - {field: annex_iii_exemption, equals: none}
          - {field: profiling, equals: true}
  article: Article 6(2) and Annex III
  source_url: https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:02024R1689-20260727#art_6
  applies_from: 2027-12-02
  obligations:
    - text: ...
      roles: [provider]
      article: Article 16
      source_url: ...
```

Conditions are data. The operators are `equals`, `not_equals`, `in`, `not_in`,
`contains` (for list fields), combined with `all`, `any` and `not`. There is no
expression evaluation and no `eval`. An obligation may carry `roles`; it is
then listed only for systems with one of those roles.

### Engine

- Pure function: system plus rule packs in, classification out. No clock, no
  network, no randomness, no LLM.
- Every rule is evaluated. Every matched rule contributes its obligations.
- The tier of the system is the highest matched tier, in the order
  `prohibited`, `high`, `transparency`, `minimal`. Tiers are not exclusive in
  the regulation (Article 50(6)), so a high-risk chatbot shows both sets of
  obligations.
- `--explain` prints each rule, each condition, the value found and whether it
  matched.
- Output always says "indicative classification". A `prohibited` or `high`
  result adds a line that asks for legal review.
- The loader accepts several packs, so ISO 42001 or NIST AI RMF packs can be
  added later as YAML files. None is shipped in v0.1.

### Rules planned for v0.1

Dates and sources are in `docs/LEGAL_SOURCES.md`.

| Rule id | Tier | Matches when | Article | Applies from |
|---|---|---|---|---|
| `prohibited-<practice>`, one rule per value | prohibited | `prohibited_practice` equals that value | Article 5(1)(a) to (h) | 2 February 2025 |
| `prohibited-non-consensual-intimate-content`, `prohibited-csam` | prohibited | `prohibited_practice` equals that value | Article 5(1)(ba), (bb) | 2 December 2026 |
| `high-annex-iii` | high | `use_area` is not `none`, and no Article 6(3) exemption is claimed or the system profiles | Article 6(2) and Annex III | 2 December 2027 |
| `high-annex-i` | high | `annex_i_safety_component` is true | Article 6(1) and Annex I | 2 August 2028 |
| `annex-iii-exempt` | minimal | `use_area` is not `none`, an exemption is claimed, no profiling. Its obligations (Article 6(4), 49(2)) are listed for providers only | Article 6(3) | 2 December 2027 |
| `transparency-interaction` | transparency | role is provider and `interacts_with_people` | Article 50(1) | 2 August 2026 |
| `transparency-synthetic-content` | transparency | role is provider and `generates_synthetic_content` | Article 50(2) | 2 August 2026 |
| `transparency-emotion-biometric` | transparency | role is deployer and `emotion_or_biometric` | Article 50(3) | 2 August 2026 |
| `transparency-deep-fake` | transparency | role is deployer and `publishes_deep_fake_or_public_interest_text` | Article 50(4) | 2 August 2026 |
| `ai-literacy` | minimal | role is provider or deployer | Article 4 | 2 February 2025 |

High-risk obligations are listed per role: Article 16 for providers, Article 26
(and Article 27 where it applies) for deployers, Article 23 for importers,
Article 24 for distributors.

Left out and recorded in `docs/UNVERIFIED.md`: the exceptions inside Article 5
(for example medical or safety reasons in point (f)), the law-enforcement
exceptions in Article 50, Article 25 (a deployer that becomes a provider),
general-purpose AI model obligations (Chapter V), and the details of the
Article 6(1a) to (1c) safety-component test. These need facts the register does
not hold. The tool says so instead of guessing.

## 6. Commands

| Command | Behaviour |
|---|---|
| `gummybear init` | Creates `ai-register/` with `gummybear.yaml` and one commented example system. Refuses to overwrite. |
| `gummybear add` | Prompts for each field, with the vocabularies as choices. Writes `systems/<id>.yaml`. |
| `gummybear validate` | Validates every file. Prints file, field and message. Exit code 1 on any error. |
| `gummybear classify` | Table: system, tier, then article, matched rule and obligations of the rules in that tier. `--explain <id>` for the full trace and every obligation. `--format json` for scripts. |
| `gummybear report` | Writes `register.md` and `register.html` to `--out` (default `./out`). |
| `gummybear serve` | Local web interface. Needs the `serve` extra. |
| `gummybear answer <questionnaire.yaml>` | Writes `<name>.answers.md` and `<name>.answers.csv`, with a gaps section. |
| `gummybear drift <bom.cdx.json>` | Lists AI components of the BOM that no system declares. `--fail-on-drift` gives exit code 1. |

Exit codes: 0 success, 1 validation error or drift with `--fail-on-drift`,
2 usage error.

## 7. HTML report

- One file. CSS and JavaScript inline. No external request, no web font.
- Summary: systems per tier, systems with no owner, systems not reviewed in
  the last `review_period_months`.
- Table of systems: filter by tier, owner, status and source. Search by name.
- Detail per system: classification, matched rules, article links,
  obligations.
- Read-only. The date of generation and the `verified_on` date of the rules
  are printed in the footer.

The "not reviewed" count is computed in `report`, not in the rules engine, so
the engine stays free of the clock.

## 8. Local web interface

- `gummybear serve --path ai-register [--host 127.0.0.1] [--port 8000]`.
- Pages: list with the report's filters, detail with live classification and
  the explain trace, create form, edit form.
- Forms are generated from the Pydantic model: enumerations become dropdowns,
  booleans become checkboxes, lists of enumerations become checkbox groups,
  dates become date inputs. A field added to the model appears in the form.
- Validation errors are shown next to the field.
- Saving writes `systems/<id>.yaml` with `ruamel.yaml` in round-trip mode: only
  changed values are touched, so comments and key order survive.
- After a save the page shows the file path and a reminder to commit. The tool
  never runs git.
- Binds to `127.0.0.1`. Another `--host` prints a warning that there is no
  access control. Form posts from another website are refused.
- No delete. Retiring a system means `status: retired`.
- Server-rendered Jinja templates, `htmx` vendored in the package, no build
  step. The report and the interface share the base CSS and the system detail
  partial.
- If FastAPI is not installed, `serve` prints
  `pipx install "gummybear[serve]"` and exits with code 1.

## 9. Questionnaires

```yaml
id: customer-ai-due-diligence
title: Customer AI due diligence
scope: system            # one answer per system, or `register` for one answer in total
questions:
  - id: q1
    text: Which AI systems process personal data?
    maps_to: data_categories
  - id: q2
    text: What is the indicative EU AI Act tier?
    maps_to: classification.tier
```

`maps_to` is a field name, a dotted path (`human_oversight.level`), a derived
value (`classification.tier`, `classification.articles`,
`classification.obligations`), or a list of those. A question whose fields are
empty for a system becomes a **gap**. Gaps are listed in their own section.
Nothing is guessed and nothing is generated.

Two questionnaires written for this project ship in `examples/questionnaires/`:
`customer-ai-due-diligence.yaml` and `internal-ai-system-intake.yaml`.

## 10. Drift

- Input: CycloneDX JSON, version 1.5 or later.
- AI components are those of type `machine-learning-model`, plus libraries
  whose name is in a short bundled list of AI SDKs (kept in a data file).
- A component is declared when its name matches, case-insensitively, an entry
  in `components` or the `model` of any system that is not retired.
- Output: undeclared components, and systems that have no component in the
  BOM (information only: those are the systems that live outside the code).

## 11. Example register

`examples/acme-ai-register/`, for the fictional **Acme Biscuits Ltd**.

| System | Role | Expected result |
|---|---|---|
| Customer support chatbot, built in-house on a vendor model | provider | transparency, Article 50(1) |
| CV screening tool bought from a vendor | deployer | high, Annex III point 4(a) |
| Staff use of a general chat assistant (not in any codebase) | deployer | minimal, Article 4 |
| Fraud scoring model | provider | minimal: Annex III 5(b) excludes fraud detection |
| Meeting transcription tool | deployer | minimal |
| Internal code assistant | deployer | minimal |
| Marketing image generator, built in-house | provider | transparency, Article 50(2) |
| Proposed tool to read staff emotions in calls, status `planned` | deployer | prohibited, Article 5(1)(f) |

`examples/acme-ai-register/bom.cdx.json` contains one component that no system
declares.

## 12. Technical choices

- Python 3.11+, `uv`, `hatchling`. Flat layout: the package is `gummybear/` at
  the repository root, as in the brief.
- Core: `typer`, `pydantic` v2, `ruamel.yaml`, `jinja2`, `rich`.
- Extra `serve`: `fastapi`, `uvicorn`, `python-multipart`.
- `ruff`, `mypy --strict`, `pytest` with coverage above 85% on
  `gummybear/rules/`. Each rule has a positive and a negative test. A test
  checks that every `source_url` points to EUR-Lex and carries an anchor.
- GitHub Actions: lint, type check, tests on 3.11, 3.12 and 3.13.
- `action.yml`: composite action that runs `validate` and, when a BOM path is
  given, `drift --fail-on-drift`.
- Licence Apache-2.0, with `LICENSE`, `NOTICE`, `AUTHORS`, `CITATION.cff`,
  `CHANGELOG.md`, `DISCLAIMER.md`, `CONTRIBUTING.md`, `QUICKSTART.md`.

## 13. Out of scope for v0.1

No database, no hosted or multi-user application, no login, no code scanning,
no LLM feature, no ISO 42001 or NIST AI RMF packs.

## 14. Build order

1. Models and validation.
2. Rules engine with tests.
3. `classify --explain`.
4. Example register.
5. `report`.
6. `serve`.
7. `answer`.
8. `drift`.
9. GitHub Action and CI.
10. README, QUICKSTART, changelog, terminal recording and screenshots.

## 15. Done means

- `uvx gummybear classify --path examples/acme-ai-register` prints tier,
  article and obligations for every example system.
- `gummybear drift` on the example BOM reports the undeclared component.
- `uvx --from "gummybear[serve]" gummybear serve --path examples/acme-ai-register`
  opens the interface, and an edit through the form gives a valid YAML file
  and a small git diff.
- The HTML report opens from the file system with no network access.
- CI is green.
- Every rule has a source URL that opens the right article.
