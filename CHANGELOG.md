# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-12-23

### Added

- The register: one YAML file per AI system in `ai-register/systems/`, with a
  `gummybear.yaml` config file. Validated with Pydantic. Unknown keys are
  errors.
- `gummybear init`, `add` and `validate`. `validate` exits with code 1 on any
  problem, for CI.
- A deterministic rules engine. Rules are data, in
  `gummybear/rules/eu_ai_act.yaml`: 18 rules for the EU AI Act covering the
  prohibited practices of Article 5(1), high-risk systems under Article 6 with
  Annex I and Annex III, the Article 6(3) derogation, the transparency duties
  of Article 50 and AI literacy under Article 4. Each rule has its article, a
  EUR-Lex link, its date of application and its obligations per role.
- The rules reflect Regulation (EU) 2024/1689 as amended by Regulation (EU)
  2026/1744 (Digital Omnibus on AI), verified on 23 December 2026. The sources
  are in `docs/LEGAL_SOURCES.md`. What is not covered is in
  `docs/UNVERIFIED.md`.
- `gummybear classify`, with `--explain <id>` for the trace of every rule and
  `--format json` for scripts. The output always says "indicative
  classification" and asks for legal review on a prohibited or high result.
- `gummybear report`: the register as Markdown and as one self-contained HTML
  file with a summary, filters, search and a detail view per system.
- `gummybear serve` (optional extra `serve`): a local web interface to browse,
  create and edit systems. Forms are generated from the model. Saving edits the
  YAML in place and keeps comments and key order. Bound to `127.0.0.1` by
  default, with a warning for any other address.
- `gummybear answer`: draft answers to a questionnaire as Markdown and CSV,
  with a separate list of gaps. Two example questionnaires.
- `gummybear drift`: AI components of a CycloneDX file that no system
  declares, with `--fail-on-drift` for CI.
- A reusable GitHub Action (`action.yml`) that runs `validate` and, optionally,
  `drift`.
- The example register of the fictional Acme Biscuits Ltd, with eight systems
  across all four tiers and a CycloneDX file with two undeclared components.
- Apache-2.0 licence, `NOTICE`, `AUTHORS`, `CITATION.cff`, `DISCLAIMER.md`,
  `CONTRIBUTING.md`, `QUICKSTART.md` and this changelog.
- GitHub Actions CI: secret scan (gitleaks), lint (ruff), type check
  (mypy --strict), tests on Python 3.11 to 3.13, dependency audit (pip-audit)
  and vulnerability check (bandit). Dependabot for the dependencies and the
  actions.

[Unreleased]: https://github.com/cgrodrigues/gummybear/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/cgrodrigues/gummybear/releases/tag/v0.1.0
