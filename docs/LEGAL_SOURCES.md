# Legal sources

Every rule and every date in `gummybear/rules/eu_ai_act.yaml` comes from the
texts listed here. Nothing was written from memory. This file records what was
read, where, and when.

**Verified on: 23 December 2026.**

`gummybear` is not legal advice. See `DISCLAIMER.md`.

## Texts

| Text | Reference | URL |
|---|---|---|
| AI Act, as published | Regulation (EU) 2024/1689 of 13 June 2024, OJ L, 12.7.2024 | <https://eur-lex.europa.eu/eli/reg/2024/1689/oj/eng> |
| Digital Omnibus on AI | Regulation (EU) 2026/1744 of 8 July 2026, OJ L, 24.7.2026 | <https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng> |
| AI Act, consolidated | CELEX 02024R1689-20260727 (consolidated on 27 July 2026) | <https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:02024R1689-20260727> |

Regulation (EU) 2026/1744 entered into force on the third day after its
publication (its Article 4). EUR-Lex dates the consolidated version 27 July
2026.

The rules link to the **consolidated** text, because it is the one that
contains the amended wording and dates. EUR-Lex states that consolidated texts
are documentation tools and that only the Official Journal versions are
authentic. Each amendment used below was therefore also read in the Official
Journal text of Regulation (EU) 2026/1744.

Article links use the anchors of the EUR-Lex HTML page: `#art_6` for Article 6,
`#anx_III` for Annex III. All anchors used by the rules were checked to exist
in the consolidated page.

## Provisions the rules rely on

Base URL: `https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:02024R1689-20260727`

| Provision | What the rules take from it | Anchor | Amended by 2026/1744? |
|---|---|---|---|
| Article 3(3), (4), (6), (7) | Definitions of provider, deployer, importer, distributor. Used for the `role` field. | `#art_3` | No (other points were) |
| Article 4 | AI literacy duty of providers and deployers. | `#art_4` | Yes, replaced. Article 1(5) |
| Article 5(1)(a) to (h) | The prohibited practices. | `#art_5` | No |
| Article 5(1)(ba), (bb), 5(1a), 5(1b) | Two new prohibited practices: non-consensual intimate or sexually explicit material of an identifiable person, and child sexual abuse material. | `#art_5` | Yes, inserted. Article 1(7) |
| Article 6(1) and Annex I | High-risk: safety component of a product under Annex I that needs third-party conformity assessment. | `#art_6`, `#anx_I` | Yes. Paragraphs 1a to 1c inserted, Annex I changed. Article 1(8), 1(41) |
| Article 6(2) and Annex III | High-risk: the use cases listed in Annex III, points 1 to 8. | `#art_6`, `#anx_III` | No |
| Article 6(3) | Derogation: an Annex III system is not high-risk under four conditions, never when it profiles natural persons. | `#art_6` | No |
| Article 6(4) and Article 49(2) | A provider relying on Article 6(3) documents its assessment and registers the system. | `#art_6`, `#art_49` | No |
| Article 16 | Obligations of providers of high-risk systems. | `#art_16` | No |
| Article 23 | Obligations of importers. | `#art_23` | No |
| Article 24 | Obligations of distributors. | `#art_24` | No |
| Article 26 | Obligations of deployers of high-risk systems. | `#art_26` | No |
| Article 27 | Fundamental rights impact assessment, for the deployers it names. | `#art_27` | Yes, paragraphs 4 and 5. Article 1(13) |
| Article 49 | Registration in the EU database. | `#art_49` | No |
| Article 50(1) to (5) | Transparency obligations. Paragraphs 1 and 2 bind providers, 3 and 4 bind deployers. | `#art_50` | No (only paragraph 7) |
| Article 111(4) | Transitional period for Article 50(2). | `#art_111` | Yes, added. Article 1(39) |
| Article 113 | Dates of application. | `#art_113` | Yes. Article 1(40) |

## Dates of application

All from Article 113 of the consolidated text, unless stated.

| What | Applies from | Source |
|---|---|---|
| Chapters I and II: Article 4 (AI literacy) and Article 5(1)(a) to (h) (prohibitions) | 2 February 2025 | Article 113, third paragraph, point (a) |
| Article 5(1)(ba) and (bb), Article 5(1a) and (1b) | 2 December 2026 | Article 113, third paragraph, point (a), as amended |
| Article 50 (transparency) | 2 August 2026 | Article 113, second paragraph (general date) |
| Article 50(2), for systems placed on the market before 2 August 2026 | Comply by 2 December 2026 | Article 111(4), as added |
| Chapter III, Sections 1 to 3, for systems that are high-risk under Article 6(2) and Annex III. This includes Articles 16, 23, 24, 26 and 27. | 2 December 2027 | Article 113, third paragraph, point (c)(i), as amended |
| Chapter III, Sections 1 to 3, for systems that are high-risk under Article 6(1) and Annex I | 2 August 2028 | Article 113, third paragraph, point (c)(ii), as amended |
| High-risk systems intended for public authorities, already on the market | Comply by 2 August 2030 | Article 111(2), as amended |

### What the Omnibus changed in the dates

Before Regulation (EU) 2026/1744, the high-risk obligations for Annex III
systems applied from the general date, 2 August 2026, and Article 6(1) applied
from 2 August 2027. Both dates moved: to 2 December 2027 and 2 August 2028.
The Article 50 date did not move. The rules file uses the amended dates only.

## Points where the brief and the legal text differ

The brief says the legal text wins. These are the changes made for that reason.
They are described in `docs/SPEC.md`, section 4.

1. **Tiers are not exclusive.** Article 50(6) says the transparency duties do
   not affect the requirements of Chapter III. A system can be high-risk and
   also carry Article 50 duties. The engine reports the highest tier and lists
   the obligations of every matched rule.
2. **Article 50 depends on the role.** Paragraphs 1 and 2 bind the provider.
   Paragraphs 3 and 4 bind the deployer. A company that only deploys a
   vendor's chatbot does not carry the Article 50(1) design duty. The rules
   test `role`. Article 50(4) binds deployers only for deep fakes and for text
   published to inform the public, so a field
   `publishes_deep_fake_or_public_interest_text` is added.
3. **Annex III lists use cases, not sectors.** A system used in HR is not
   high-risk for that reason alone. `use_area` therefore means "the intended
   purpose is one of the use cases listed under this point of Annex III".
4. **Article 6(3) can take a system out of high-risk.** The brief has no field
   for it. Two fields are added: `annex_iii_exemption` and `profiling`.
5. **The prohibitions cannot be derived from the brief's fields.** A field
   `prohibited_practice` is added, with one value per point of Article 5(1).
6. **Article 6(1) needs its own field.** `annex_i_safety_component` is added.
7. **Fraud detection is carved out of Annex III, point 5(b).** The example
   fraud scoring model is therefore not high-risk on that ground. The example
   register uses it to show a negative result.
8. **Article 4 was reworded.** It now asks for "measures to support the
   development of AI literacy" and states that no specific level has to be
   guaranteed. The obligation text in the rules follows the new wording.

## What the regulation does not say

The AI Act does not contain a general duty for every company to keep an
inventory of its AI systems. What is true: a company cannot classify its
systems, meet the AI literacy duty of Article 4, or meet the deployer duties of
Article 26 without knowing which systems it has. The README and the reports use
this wording.

## Not covered

See `docs/UNVERIFIED.md` for rules that were left out because they could not be
reduced to a check on register fields, or were not verified.
