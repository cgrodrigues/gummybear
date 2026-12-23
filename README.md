<h1><img src="docs/assets/gummybear.svg" alt="Gummybear logo" width="64" align="middle"> Gummybear</h1>

[![Release](https://img.shields.io/github/v/release/cgrodrigues/gummybear)](https://github.com/cgrodrigues/gummybear/releases)
[![CI](https://github.com/cgrodrigues/gummybear/actions/workflows/ci.yml/badge.svg)](https://github.com/cgrodrigues/gummybear/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)
[![uv](https://img.shields.io/badge/packaging-uv-DE5FE9.svg)](https://docs.astral.sh/uv/)
[![Ruff](https://img.shields.io/badge/linting-ruff-261230.svg)](https://docs.astral.sh/ruff/)
[![mypy: strict](https://img.shields.io/badge/types-mypy%20strict-2A6DB2.svg)](https://mypy-lang.org/)
[![pytest](https://img.shields.io/badge/tests-pytest-0A9EDC.svg)](https://docs.pytest.org/)
[![gitleaks](https://img.shields.io/badge/secrets-gitleaks-blue.svg)](https://github.com/gitleaks/gitleaks)
[![pip-audit](https://img.shields.io/badge/dependencies-pip--audit-blue.svg)](https://github.com/pypa/pip-audit)
[![Bandit](https://img.shields.io/badge/security-bandit-yellow.svg)](https://github.com/PyCQA/bandit)
[![Dependabot](https://img.shields.io/badge/dependabot-enabled-025E8C.svg?logo=dependabot)](.github/dependabot.yml)
[![Pydantic v2](https://img.shields.io/badge/validation-Pydantic%20v2-E92063.svg)](https://docs.pydantic.dev/)
[![Rules: EU AI Act](https://img.shields.io/badge/rules-EU%20AI%20Act-003399.svg)](gummybear/rules/eu_ai_act.yaml)
[![Changelog](https://img.shields.io/badge/changelog-Keep%20a%20Changelog-E05735.svg)](CHANGELOG.md)
[![Cite](https://img.shields.io/badge/cite-CITATION.cff-green.svg)](CITATION.cff)
[![Status: alpha](https://img.shields.io/badge/status-alpha-orange.svg)](#limits)

**Your AI register, in git, with every classification traceable to an article.**

![Terminal recording: gummybear validates the example register, explains the classification of the CV screening system and reports two undeclared AI components](docs/assets/demo.gif)

Try it on the example register:

```bash
git clone https://github.com/cgrodrigues/gummybear.git && cd gummybear
uvx gummybear classify --path examples/acme-ai-register
uvx gummybear drift examples/acme-ai-register/bom.cdx.json --path examples/acme-ai-register
```

New here? The [Quickstart](QUICKSTART.md) goes from zero to your own register
in ten minutes.

## What it does

Gummybear is a small command line tool. It keeps a company's register of AI
systems as YAML files in a git repository. One file per system. It then:

- **validates** the files, so the register can be checked in CI;
- **classifies** each system against the EU AI Act, with rules that cite the
  article they come from;
- **reports** the register as Markdown and as one HTML file that opens offline;
- **answers** AI governance questionnaires from the register, and lists what it
  cannot answer instead of guessing;
- **compares** the register with a CycloneDX file from an AI-BOM scanner, and
  lists the AI components that nobody declared;
- **serves** a local web interface, for people who will not edit YAML.

There is no database, no account and no LLM call. Git is the source of truth.

![The HTML report of the example register: a summary of systems per tier, filters by tier, owner, status and source, and the table of systems with their article](docs/assets/report.png)

![The edit form of the local web interface for the CV screening system, with the live classification, the matched rules and the obligations next to it](docs/assets/serve-edit.png)

## Contents

- [Install](#install)
- [Commands](#commands)
- [A system file](#a-system-file)
- [How classification works](#how-classification-works)
- [How this differs from AI-BOM scanners](#how-this-differs-from-ai-bom-scanners)
- [The web interface](#the-web-interface)
- [Questionnaires](#questionnaires)
- [Use it in CI](#use-it-in-ci)
- [Limits](#limits)
- [Development](#development)

## Install

```bash
pipx install gummybear            # the command line tool
pipx install "gummybear[serve]"   # with the local web interface
```

Or run it without installing: `uvx gummybear --help`. It needs Python 3.11 or
later.

## Commands

| Command | What it does |
| --- | --- |
| `gummybear init` | Creates `ai-register/` with a config file and one commented example system. |
| `gummybear add` | Asks questions and writes a new `ai-register/systems/<id>.yaml`. |
| `gummybear validate` | Checks every file. Exit code 1 on any error. |
| `gummybear classify` | Shows tier, matched rule, article and obligations per system. `--explain <id>` shows every rule evaluated. `--format json` for scripts. |
| `gummybear report` | Writes `register.md` and a self-contained `register.html`. |
| `gummybear serve` | Starts the local web interface. Needs the `serve` extra. |
| `gummybear answer <questionnaire.yaml>` | Fills a questionnaire from the register, as Markdown and CSV. |
| `gummybear drift <bom.cdx.json>` | Lists AI components that no system declares. `--fail-on-drift` for CI. |

Every command takes `--path`. The default is `./ai-register`.

## A system file

This is `examples/acme-ai-register/systems/cv-screening.yaml`, from the
register of the fictional Acme Biscuits Ltd:

```yaml
# Bought from a vendor. Nothing of it lives in Acme's code.
id: cv-screening
name: TalentSieve CV screening
description: >-
  Ranks job applications against the vacancy and proposes a shortlist to the
  recruiter. Part of the applicant tracking system bought from TalentSieve.
status: production
owner: People team
business_purpose: Reduce the time recruiters spend on a first reading of applications.
role: deployer
source: vendor_product
vendor: TalentSieve GmbH
hosting_region: EU (Dublin)
data_categories: [personal]
affected_people: [public]
# Annex III, point 4(a): recruitment or selection of natural persons.
use_area: employment
annex_iii_point: 4(a)
profiling: true
human_oversight:
  level: approval
  description: A recruiter decides on every application. The ranking is advice only.
last_reviewed: 2026-09-02
```

The fields record what no scanner can infer: the purpose, the owner, the people
affected, the data, the human oversight and the role of the company under
Article 3. All fields are described in [docs/SPEC.md](docs/SPEC.md).

## How classification works

Rules are data, not code. They live in
[gummybear/rules/eu_ai_act.yaml](gummybear/rules/eu_ai_act.yaml). This is one
of them, as it is in the file:

```yaml
  - id: transparency-interaction
    tier: transparency
    title: AI system that interacts directly with people
    when:
      all:
        - {field: role, equals: provider}
        - {field: interacts_with_people, equals: true}
    article: Article 50(1)
    source_url: https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:02024R1689-20260727#art_50
    applies_from: 2026-08-02
    obligations:
      - text: >-
          Design the system so that people are informed that they are interacting with an AI
          system, unless this is obvious from the context.
        article: Article 50(1)
      - text: >-
          Give the information in a clear and distinguishable manner, at the latest at the first
          interaction, and in line with accessibility requirements.
        article: Article 50(5)
```

The engine evaluates every rule against every system. It is deterministic: the
same register gives the same result. The tier of a system is the most severe
tier among the rules that matched, in the order prohibited, high, transparency,
minimal. The obligations of all matched rules are listed, because the tiers are
not exclusive in the regulation: a high-risk system can also carry
transparency duties.

`--explain` shows why. This is the output for Acme's support chatbot, with most
of the rules that did not match left out for space:

```console
$ gummybear classify --path examples/acme-ai-register --explain support-chatbot
System: support-chatbot
Indicative classification. This is not legal advice.

[no match] high-annex-i  (high, Article 6(1) and Annex I)
    no   annex_i_safety_component equals true (value: false)

[MATCH   ] transparency-interaction  (transparency, Article 50(1))
    yes  all of
        yes  role equals provider (value: provider)
        yes  interacts_with_people equals true (value: true)

[MATCH   ] transparency-synthetic-content  (transparency, Article 50(2))
    yes  all of
        yes  role equals provider (value: provider)
        yes  generates_synthetic_content equals true (value: true)

[no match] transparency-emotion-biometric  (transparency, Article 50(3))
    no   all of
        no   role equals deployer (value: provider)
        no   emotion_or_biometric equals true (value: false)

[MATCH   ] ai-literacy  (minimal, Article 4)
    yes  role in [provider, deployer] (value: provider)

Result: transparency
Obligations:
  - Design the system so that people are informed that they are interacting with an AI system, unless this is obvious from the context. (Article 50(1), rule transparency-interaction)
  - Give the information in a clear and distinguishable manner, at the latest at the first interaction, and in line with accessibility requirements. (Article 50(5), rule transparency-interaction)
  - Mark the outputs in a machine-readable format so that they are detectable as artificially generated or manipulated. (Article 50(2), rule transparency-synthetic-content)
  - Take measures to support the development of AI literacy of staff and other people who operate or use the system on your behalf. (Article 4(1), rule ai-literacy)
```

The example register has eight systems. They land in all four tiers:

| System | Tier | Why |
| --- | --- | --- |
| Call centre mood monitor (a proposal) | prohibited | Article 5(1)(f): inferring emotions in the workplace |
| CV screening bought from a vendor | high | Annex III, point 4(a) |
| Customer support chatbot | transparency | Article 50(1) and 50(2), Acme is the provider |
| Marketing image generator | transparency | Article 50(2) |
| Payment fraud scoring | minimal | Annex III, point 5(b) excludes fraud detection |
| Staff use of a chat assistant | minimal | Acme only deploys it |
| Meeting transcription | minimal | |
| Code assistant | minimal | |

The texts and dates behind the rules are listed in
[docs/LEGAL_SOURCES.md](docs/LEGAL_SOURCES.md). They reflect Regulation (EU)
2024/1689 as amended by Regulation (EU) 2026/1744, the Digital Omnibus on AI,
which moved the high-risk obligations for Annex III systems to 2 December 2027.

## How this differs from AI-BOM scanners

Open-source AI-BOM scanners already exist and they are good at their job:
[Trusera ai-bom](https://github.com/Trusera/ai-bom),
[Cisco aibom](https://github.com/cisco-ai-defense/aibom),
[AIROM](https://github.com/Vishwas-hub/airom) and
[Xelo](https://github.com/NuGuardAI/xelo). They read source code and list
components: SDKs, models, MCP servers.

Gummybear does not scan code. It covers what a scanner cannot see or decide:

- AI that is not in the codebase at all: SaaS tools that staff use, features
  switched on inside vendor products, a model reached through a supplier.
- Facts that are not in the code: purpose, owner, who is affected, what data
  goes in, whether a person reviews the output, whether the company is provider
  or deployer.
- The legal reading: which tier applies and which obligations follow.
- The paperwork: questionnaires from customers and auditors, answered from one
  source.

The two are complementary. Run a scanner, export CycloneDX, and give the file
to `gummybear drift`. It reports the gap between what the code contains and
what the register declares:

```console
$ gummybear drift examples/acme-ai-register/bom.cdx.json --path examples/acme-ai-register
10 component(s) in examples/acme-ai-register/bom.cdx.json, 8 recognised as AI, 2 undeclared.
                               AI components that no system declares                                
┏━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Component              ┃ Version ┃ Type                   ┃ Package URL                          ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ sentence-transformers  │ 5.4.0   │ library                │ pkg:pypi/sentence-transformers@5.4.0 │
│ BAAI/bge-small-en-v1.5 │ 1.5     │ machine-learning-model │ -                                    │
└────────────────────────┴─────────┴────────────────────────┴──────────────────────────────────────┘
Add each one to the `components` of a system, or register a new system for it.
```

## The web interface

```bash
uvx --from "gummybear[serve]" gummybear serve --path examples/acme-ai-register
```

Then open <http://127.0.0.1:8000>. You can browse the systems with the same
filters as the report, see the classification and its trace, and create or edit
a system through a form.

- The forms are generated from the model. Controlled vocabularies are
  dropdowns. Validation errors show next to the field.
- Saving writes the same YAML file the CLI reads. Only the values that changed
  are rewritten, so comments and key order survive and the git diff stays
  small.
- After a save, the page shows the file path and reminds you to commit. The
  tool never runs git for you.
- There is no delete button. To retire a system, set `status: retired`.
- It binds to `127.0.0.1`. There is no login. If you pass another `--host`, the
  tool warns you that there is no access control.

## Questionnaires

A questionnaire is a YAML file. Each question maps to fields of the register:

```yaml
- id: Q8
  text: What is your role under the EU AI Act, and what is the indicative risk tier?
  maps_to: [role, classification.tier, classification.articles]
```

```bash
gummybear answer examples/questionnaires/customer-ai-due-diligence.yaml \
  --path examples/acme-ai-register --out out
```

This writes the answers as Markdown and as CSV. A question whose fields are
empty for a system goes to a separate **Gaps** section, with the name of the
missing field. Nothing is guessed and nothing is generated. Two example
questionnaires, written for this project, are in
[examples/questionnaires](examples/questionnaires).

## Use it in CI

The repository is also a GitHub Action. It validates the register on every pull
request and, if you give it a CycloneDX file, fails when the code contains an AI
component that no system declares:

```yaml
- uses: actions/checkout@v4
- uses: cgrodrigues/gummybear@v0.1.0
  with:
    path: ai-register
    bom: bom.cdx.json   # optional
```

## Limits

- **Indicative only.** The result is an indicative classification, not legal
  advice. It depends on what you write in the register. A prohibited or high
  result needs legal review. See [DISCLAIMER.md](DISCLAIMER.md).
- **EU AI Act only.** There are no rules for ISO/IEC 42001, the NIST AI RMF or
  national laws. The loader accepts more rule packs as YAML files, but none is
  shipped.
- **Verified on a date.** The rules were checked against EUR-Lex on
  23 December 2026. The date is in the rules file and in every report. Later
  changes to the law are not reflected until the file is updated.
- **Not every provision.** The exceptions inside Article 5 and Article 50, the
  rules for general-purpose AI models and some others are left out on purpose.
  The list is in [docs/UNVERIFIED.md](docs/UNVERIFIED.md).
- **No inventory duty is claimed.** The EU AI Act does not say that every
  company must keep an inventory of AI systems. What is true: you cannot
  classify your systems, support AI literacy (Article 4) or meet the deployer
  duties (Article 26) without knowing which systems you have.
- **Alpha.** This is version 0.1. The file format may change before 1.0.

## Development

```bash
uv sync --extra serve
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pytest --cov=gummybear
```

The terminal recording is generated from [docs/demo.tape](docs/demo.tape) with
[vhs](https://github.com/charmbracelet/vhs). See
[CONTRIBUTING.md](CONTRIBUTING.md) for how to change a rule.

## Licence and citation

Apache License 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE). The authors are
listed in [AUTHORS](AUTHORS). To cite the project, use
[CITATION.cff](CITATION.cff).
