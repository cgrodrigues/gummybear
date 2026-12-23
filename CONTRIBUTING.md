# Contributing

Thank you for helping. This project is small on purpose. Changes that keep it
small are the easiest to accept.

## Set up

```bash
git clone https://github.com/cgrodrigues/gummybear.git
cd gummybear
uv sync --extra serve
```

## Before you open a pull request

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest --cov=gummybear
```

All four must pass. CI runs them on Python 3.11, 3.12 and 3.13.

## Changing or adding a rule

Rules are data. They live in `gummybear/rules/eu_ai_act.yaml`. The engine has
no legal logic and should stay that way.

1. Read the provision on EUR-Lex, in the consolidated text and in the Official
   Journal text. Do not rely on memory, summaries or blog posts.
2. Add or change the rule. Give it the article, a `source_url` with the anchor
   of the article, and the `applies_from` date from Article 113.
3. Add one positive and one negative case to `CASES` in `tests/test_rules.py`.
   A test fails if a rule has no case.
4. Update `docs/LEGAL_SOURCES.md`. If the change follows a new amendment,
   update `verified_on` and `consolidated_version` in the rules file.
5. If you cannot verify something, leave it out and add it to
   `docs/UNVERIFIED.md`.

In the pull request, quote the sentence of the regulation the rule rests on.

## Adding a field to the system model

Add it to `System` in `gummybear/models.py` with a title and a description. The
prompts of `gummybear add`, the web form, the report and the detail page pick
it up without more code. Give it a default so that existing registers stay
valid.

## Adding a rule pack

A rule pack for another framework is a new YAML file with the same format. A
register can load it by path through `rule_packs` in `gummybear.yaml`. Packs
that ship with the tool need the same level of source checking as the EU AI Act
pack.

## Style

- British English. Short sentences. No em dashes.
- No claims that the tool does not back up. "Indicative" stays in the output.
- Commit in small steps with clear messages.
- New files start with the copyright and SPDX lines used in the other files.

## Licence

By contributing you agree that your contribution is licensed under the
Apache License 2.0. Add yourself to `AUTHORS`.
