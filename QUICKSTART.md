# Quickstart

From zero to your own AI register in ten minutes. The first three steps use the
example register of the fictional Acme Biscuits Ltd. The rest builds yours.

## 1. Install

```bash
pipx install "gummybear[serve]"
```

This installs the command line tool and the local web interface. Leave out
`[serve]` if you only want the command line. It needs Python 3.11 or later.
With [uv](https://docs.astral.sh/uv/) you can also run it without installing:
put `uvx` in front of every command below.

To follow steps 2 and 3 you need the example files:

```bash
git clone https://github.com/cgrodrigues/gummybear.git
cd gummybear
```

## 2. Classify the example

```bash
gummybear classify --path examples/acme-ai-register
```

You get one row per system with its tier, the article and the obligations for
Acme's role. Eight systems, four tiers. Now ask why one of them is high-risk:

```bash
gummybear classify --path examples/acme-ai-register --explain cv-screening
```

The trace lists every rule, each condition, the value found in the file and
whether it matched. The end of the output:

```text
[MATCH   ] high-annex-iii  (high, Article 6(2) and Annex III, point 4(a))
    yes  all of
        yes  use_area not_equals none (value: employment)
        yes  any of
            yes  annex_iii_exemption equals none (value: none)
            yes  profiling equals true (value: true)
...
Result: high
Obligations:
  - Use the system in accordance with its instructions for use. (Article 26(1), rule high-annex-iii)
  ...
Get legal review before relying on this result.
```

## 3. Report, answer, compare

```bash
gummybear report --path examples/acme-ai-register --out out
```

Open `out/register.html` in a browser. It is one file with no external
requests, so you can email it or put it on an intranet. `out/register.md` is
the same register as Markdown.

```bash
gummybear answer examples/questionnaires/customer-ai-due-diligence.yaml \
  --path examples/acme-ai-register --out out
```

Open `out/customer-ai-due-diligence.answers.md`. The last section, **Gaps**,
lists the questions the register could not answer, with the missing field.
For example, the image generator has no owner, so "Who is accountable?" is a
gap for it.

```bash
gummybear drift examples/acme-ai-register/bom.cdx.json --path examples/acme-ai-register
```

The example CycloneDX file contains `sentence-transformers` and an embedding
model that no system declares. Someone added a search prototype and did not
register it. That is drift.

## 4. Start your own register

Go to the repository where you want to keep the register and run:

```bash
gummybear init
```

It creates:

| Path | Content |
|---|---|
| `ai-register/gummybear.yaml` | The name of your organisation, the rule packs and the review period. |
| `ai-register/systems/example-chatbot.yaml` | One example system, with a comment on every choice. |

Open `ai-register/gummybear.yaml` and set `organisation`. Then look at the
example system and classify it:

```bash
gummybear classify
```

## 5. Add your systems

Three ways. They all write the same YAML files.

**Copy and edit.** Copy `example-chatbot.yaml`, rename it, change the `id` to
match the new file name and edit the fields.

**Answer prompts.**

```bash
gummybear add
```

**Use the form.**

```bash
gummybear serve
```

Open <http://127.0.0.1:8000> and choose "Add a system". The classification
updates next to the form while you fill it in. After saving, the page shows the
file that was written. Nothing is committed for you.

Do not start with the code. Start with what the code does not show: the tools
your colleagues use in the browser, the AI features inside the products you
buy, and the systems a supplier runs for you.

Three fields decide most of the classification. Take care with them:

- `role`. You are the **provider** if you built the system, or had it built,
  and run it under your own name. You are the **deployer** if you use a system
  that someone else provides.
- `use_area`. Choose an area only when the intended purpose is one of the use
  cases listed under that point of Annex III. A chatbot that answers HR
  questions is not an "employment" system. A tool that ranks job applicants is.
- `prohibited_practice`. Declare it if the system does one of the practices of
  Article 5(1). The tool cannot work this out from the other fields.

## 6. Check and commit

```bash
gummybear validate
git add ai-register
git commit -m "Add the AI register"
```

`validate` prints the file, the field and the problem, and exits with code 1 if
anything is wrong.

## 7. Keep it honest in CI

Add this to a GitHub Actions workflow. It fails the pull request when a file is
invalid and, if you give it a CycloneDX file from an AI-BOM scanner, when the
code contains an AI component that no system declares.

```yaml
jobs:
  ai-register:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: cgrodrigues/gummybear@v0.1.0
        with:
          path: ai-register
          bom: bom.cdx.json   # optional
```

When `drift` reports a component, either add its name to the `components` list
of the system it belongs to, or register a new system for it.

## 8. Write your own questionnaire

Copy one of the files in `examples/questionnaires` and change the questions.
`maps_to` takes a field name, a path such as `human_oversight.level`, one of
the derived values `classification.tier`, `classification.articles`,
`classification.rules` and `classification.obligations`, or a list of those.
Set `scope: system` for one section per system, or `scope: register` for one
section per question.

## What to remember

The classification is indicative. It is not legal advice. A result in the
prohibited or high tier needs legal review. Read [DISCLAIMER.md](DISCLAIMER.md)
and the [limits](README.md#limits).
