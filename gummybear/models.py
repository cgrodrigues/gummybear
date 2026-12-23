# Copyright 2026 Carlos Rodrigues
# SPDX-License-Identifier: Apache-2.0
"""Pydantic models for the register: system, rule and questionnaire.

The system model is the single source for validation, for the prompts of
``gummybear add`` and for the forms of ``gummybear serve``. A field added here
shows up in all three.
"""

from __future__ import annotations

import datetime as dt
import re
from enum import StrEnum
from typing import Union

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Status(StrEnum):
    PLANNED = "planned"
    PILOT = "pilot"
    PRODUCTION = "production"
    RETIRED = "retired"


class Role(StrEnum):
    PROVIDER = "provider"
    DEPLOYER = "deployer"
    IMPORTER = "importer"
    DISTRIBUTOR = "distributor"


class Source(StrEnum):
    IN_HOUSE = "in_house"
    VENDOR_PRODUCT = "vendor_product"
    SAAS_TOOL = "saas_tool"
    OPEN_SOURCE_MODEL = "open_source_model"


class DataCategory(StrEnum):
    PERSONAL = "personal"
    SPECIAL_CATEGORY = "special_category"
    CONFIDENTIAL = "confidential"
    PUBLIC = "public"


class AffectedPeople(StrEnum):
    EMPLOYEES = "employees"
    CUSTOMERS = "customers"
    PUBLIC = "public"
    NONE = "none"


class UseArea(StrEnum):
    BIOMETRICS = "biometrics"
    CRITICAL_INFRASTRUCTURE = "critical_infrastructure"
    EDUCATION = "education"
    EMPLOYMENT = "employment"
    ESSENTIAL_SERVICES = "essential_services"
    LAW_ENFORCEMENT = "law_enforcement"
    MIGRATION_BORDER = "migration_border"
    JUSTICE_DEMOCRACY = "justice_democracy"
    NONE = "none"


class AnnexIIIExemption(StrEnum):
    NONE = "none"
    NARROW_PROCEDURAL_TASK = "narrow_procedural_task"
    IMPROVES_HUMAN_ACTIVITY = "improves_human_activity"
    DETECTS_DECISION_PATTERNS = "detects_decision_patterns"
    PREPARATORY_TASK = "preparatory_task"


class ProhibitedPractice(StrEnum):
    NONE = "none"
    MANIPULATION = "manipulation"
    EXPLOITING_VULNERABILITIES = "exploiting_vulnerabilities"
    SOCIAL_SCORING = "social_scoring"
    PREDICTIVE_POLICING_PROFILING = "predictive_policing_profiling"
    FACIAL_SCRAPING = "facial_scraping"
    EMOTION_INFERENCE_WORK_EDUCATION = "emotion_inference_work_education"
    BIOMETRIC_CATEGORISATION_SENSITIVE = "biometric_categorisation_sensitive"
    REALTIME_REMOTE_BIOMETRIC_ID = "realtime_remote_biometric_id"
    NON_CONSENSUAL_INTIMATE_CONTENT = "non_consensual_intimate_content"
    CSAM = "csam"


class OversightLevel(StrEnum):
    NONE = "none"
    REVIEW = "review"
    APPROVAL = "approval"


class Tier(StrEnum):
    PROHIBITED = "prohibited"
    HIGH = "high"
    TRANSPARENCY = "transparency"
    MINIMAL = "minimal"


#: Number of the Annex III point each use area stands for.
USE_AREA_POINT: dict[UseArea, str] = {
    UseArea.BIOMETRICS: "1",
    UseArea.CRITICAL_INFRASTRUCTURE: "2",
    UseArea.EDUCATION: "3",
    UseArea.EMPLOYMENT: "4",
    UseArea.ESSENTIAL_SERVICES: "5",
    UseArea.LAW_ENFORCEMENT: "6",
    UseArea.MIGRATION_BORDER: "7",
    UseArea.JUSTICE_DEMOCRACY: "8",
}

#: The use cases listed in Annex III of Regulation (EU) 2024/1689.
ANNEX_III_POINTS: frozenset[str] = frozenset(
    ["1(a)", "1(b)", "1(c)", "2"]
    + [f"3({c})" for c in "abcd"]
    + ["4(a)", "4(b)"]
    + [f"5({c})" for c in "abcd"]
    + [f"6({c})" for c in "abcde"]
    + [f"7({c})" for c in "abcd"]
    + ["8(a)", "8(b)"]
)

#: Short explanations of the controlled values, shown by `add` and by the forms.
VALUE_HELP: dict[str, dict[str, str]] = {
    "role": {
        "provider": "develops the system, or has it developed, and puts it into service under its own name",
        "deployer": "uses the system under its own authority",
        "importer": "places on the Union market a system from a provider outside the Union",
        "distributor": "makes the system available on the Union market, without being provider or importer",
    },
    "use_area": {
        "biometrics": "Annex III point 1: remote identification, categorisation, emotion recognition",
        "critical_infrastructure": "Annex III point 2: safety component of critical infrastructure",
        "education": "Annex III point 3: admission, evaluation, level assessment, exam monitoring",
        "employment": "Annex III point 4: recruitment, selection, decisions on workers, monitoring",
        "essential_services": "Annex III point 5: public benefits, credit scoring, life and health "
        "insurance pricing, emergency triage",
        "law_enforcement": "Annex III point 6",
        "migration_border": "Annex III point 7",
        "justice_democracy": "Annex III point 8: courts, elections",
        "none": "no use case listed in Annex III",
    },
    "annex_iii_exemption": {
        "none": "no exemption claimed",
        "narrow_procedural_task": "Article 6(3)(a)",
        "improves_human_activity": "Article 6(3)(b): improves the result of a completed human activity",
        "detects_decision_patterns": "Article 6(3)(c): detects decision patterns, does not replace "
        "the human assessment",
        "preparatory_task": "Article 6(3)(d): preparatory task to an assessment",
    },
    "prohibited_practice": {
        "none": "none of the practices of Article 5(1)",
        "manipulation": "5(1)(a): subliminal, manipulative or deceptive techniques causing harm",
        "exploiting_vulnerabilities": "5(1)(b): exploits age, disability or social situation",
        "social_scoring": "5(1)(c)",
        "predictive_policing_profiling": "5(1)(d): predicts criminal offences from profiling alone",
        "facial_scraping": "5(1)(e): untargeted scraping of facial images",
        "emotion_inference_work_education": "5(1)(f): infers emotions at work or in education",
        "biometric_categorisation_sensitive": "5(1)(g): deduces race, beliefs, orientation from biometrics",
        "realtime_remote_biometric_id": "5(1)(h): real-time remote identification in public for law enforcement",
        "non_consensual_intimate_content": "5(1)(ba): intimate or sexually explicit material without consent",
        "csam": "5(1)(bb): child sexual abuse material",
    },
    "human_oversight.level": {
        "none": "nobody checks the output",
        "review": "a person can review the output afterwards",
        "approval": "a person approves the output before it has effect",
    },
}

_ID_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"


class HumanOversight(BaseModel):
    """How people check what the system does."""

    model_config = ConfigDict(extra="forbid")

    level: OversightLevel = Field(title="Oversight level")
    description: str | None = Field(
        default=None,
        title="Oversight description",
        description="Who checks the output, when, and what they can change.",
        json_schema_extra={"widget": "textarea"},
    )


class System(BaseModel):
    """One AI system of the register. One YAML file each."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(
        title="Id",
        description="Lower case letters, digits and hyphens. It is also the file name.",
        pattern=_ID_PATTERN,
        max_length=80,
    )
    name: str = Field(title="Name", min_length=1)
    description: str = Field(title="Description", min_length=1, json_schema_extra={"widget": "textarea"})
    status: Status = Field(title="Status")
    owner: str | None = Field(default=None, title="Owner", description="A person or a team.")
    business_purpose: str = Field(
        title="Business purpose", min_length=1, json_schema_extra={"widget": "textarea"}
    )
    role: Role = Field(title="Role", description="Role of the company, as defined in Article 3.")
    source: Source = Field(title="Source")
    vendor: str | None = Field(default=None, title="Vendor")
    model: str | None = Field(default=None, title="Model")
    hosting_region: str | None = Field(default=None, title="Hosting region")
    data_categories: list[DataCategory] = Field(default_factory=list, title="Data categories")
    affected_people: list[AffectedPeople] = Field(default_factory=list, title="Affected people")
    use_area: UseArea = Field(
        title="Use area",
        description="Choose an area only when the intended purpose is a use case listed under "
        "that point of Annex III. Working in the sector is not enough.",
    )
    annex_iii_point: str | None = Field(
        default=None,
        title="Annex III point",
        description="The exact use case, for example 4(a). Optional.",
    )
    annex_iii_exemption: AnnexIIIExemption = Field(
        default=AnnexIIIExemption.NONE,
        title="Article 6(3) exemption",
        description="A condition under which an Annex III system is not high-risk.",
    )
    profiling: bool = Field(
        default=False,
        title="Profiles natural persons",
        description="An Annex III system that profiles people is always high-risk.",
    )
    annex_i_safety_component: bool = Field(
        default=False,
        title="Annex I safety component",
        description="Safety component of a product covered by the legislation in Annex I, "
        "or itself such a product, which needs a third-party conformity assessment.",
    )
    prohibited_practice: ProhibitedPractice = Field(
        default=ProhibitedPractice.NONE,
        title="Prohibited practice",
        description="Declare it if the system does one of the practices of Article 5(1).",
    )
    interacts_with_people: bool = Field(
        default=False,
        title="Interacts with people",
        description="Intended to interact directly with natural persons (Article 50(1)).",
    )
    generates_synthetic_content: bool = Field(
        default=False,
        title="Generates synthetic content",
        description="Generates synthetic audio, image, video or text (Article 50(2)).",
    )
    emotion_or_biometric: bool = Field(
        default=False,
        title="Emotion recognition or biometric categorisation",
        description="Article 50(3).",
    )
    publishes_deep_fake_or_public_interest_text: bool = Field(
        default=False,
        title="Publishes deep fakes or public-interest text",
        description="Deep fakes, or generated text published to inform the public (Article 50(4)).",
    )
    human_oversight: HumanOversight = Field(title="Human oversight")
    components: list[str] = Field(
        default_factory=list,
        title="Components",
        description="Package or model names found in the code. Used by `gummybear drift`.",
    )
    last_reviewed: dt.date | None = Field(default=None, title="Last reviewed")

    @field_validator("owner", "vendor", "model", "hosting_region", "annex_iii_point", mode="before")
    @classmethod
    def _blank_is_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("annex_iii_point")
    @classmethod
    def _known_point(cls, value: str | None) -> str | None:
        if value is None:
            return None
        point = re.sub(r"\s+", "", value).lower()
        if point not in ANNEX_III_POINTS:
            raise ValueError(f"'{value}' is not a point of Annex III, for example 4(a)")
        return point

    @model_validator(mode="after")
    def _consistent(self) -> System:
        if self.annex_iii_point is not None:
            expected = USE_AREA_POINT.get(self.use_area)
            if expected is None:
                raise ValueError("annex_iii_point is set but use_area is 'none'")
            if not self.annex_iii_point.startswith(expected):
                raise ValueError(
                    f"annex_iii_point {self.annex_iii_point} does not belong to use_area "
                    f"'{self.use_area.value}' (Annex III point {expected})"
                )
        if self.annex_iii_exemption is not AnnexIIIExemption.NONE and self.use_area is UseArea.NONE:
            raise ValueError("annex_iii_exemption is set but use_area is 'none'")
        if AffectedPeople.NONE in self.affected_people and len(self.affected_people) > 1:
            raise ValueError("affected_people cannot combine 'none' with other values")
        return self


class RegisterConfig(BaseModel):
    """Content of ``gummybear.yaml``."""

    model_config = ConfigDict(extra="forbid")

    organisation: str = "My organisation"
    rule_packs: list[str] = Field(default_factory=lambda: ["eu_ai_act"])
    review_period_months: int = Field(default=12, ge=1)


# --- Rules -----------------------------------------------------------------

Scalar = str | bool | int


class Check(BaseModel):
    """A test on one field of the system. Exactly one operator is set."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    field: str
    equals: Scalar | None = None
    not_equals: Scalar | None = None
    in_: list[Scalar] | None = Field(default=None, alias="in")
    not_in: list[Scalar] | None = None
    contains: Scalar | None = None

    @model_validator(mode="after")
    def _one_operator(self) -> Check:
        operators = self.model_fields_set - {"field"}
        if len(operators) != 1:
            raise ValueError(
                "a check needs exactly one of: equals, not_equals, in, not_in, contains"
            )
        return self


class AllOf(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    all_: list[Condition] = Field(alias="all", min_length=1)


class AnyOf(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    any_: list[Condition] = Field(alias="any", min_length=1)


class Not(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    not_: Condition = Field(alias="not")


Condition = Union[Check, AllOf, AnyOf, Not]  # noqa: UP007  (recursive alias, resolved by model_rebuild)

AllOf.model_rebuild()
AnyOf.model_rebuild()
Not.model_rebuild()


class Obligation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str
    roles: list[Role] = Field(default_factory=list)
    article: str | None = None
    source_url: str | None = None


class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=_ID_PATTERN)
    tier: Tier
    title: str
    when: Condition
    article: str
    point_field: str | None = None
    source_url: str
    applies_from: dt.date
    obligations: list[Obligation] = Field(default_factory=list)
    note: str | None = None


class RulePack(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pack: str
    title: str
    verified_on: dt.date
    regulations: list[str]
    consolidated_version: str | None = None
    source_url: str | None = None
    rules: list[Rule]

    @model_validator(mode="after")
    def _unique_ids(self) -> RulePack:
        ids = [rule.id for rule in self.rules]
        duplicates = sorted({i for i in ids if ids.count(i) > 1})
        if duplicates:
            raise ValueError(f"duplicate rule ids: {', '.join(duplicates)}")
        return self


# --- Questionnaires --------------------------------------------------------


class QuestionnaireScope(StrEnum):
    SYSTEM = "system"
    REGISTER = "register"


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    text: str
    maps_to: str | list[str]

    @property
    def fields(self) -> list[str]:
        return [self.maps_to] if isinstance(self.maps_to, str) else list(self.maps_to)


class Questionnaire(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=_ID_PATTERN)
    title: str
    description: str | None = None
    scope: QuestionnaireScope = QuestionnaireScope.SYSTEM
    questions: list[Question] = Field(min_length=1)
