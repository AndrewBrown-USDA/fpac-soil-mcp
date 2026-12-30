"""Typed request and metadata contracts for review-only draft PDF artifacts."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

FormType = Literal["AD-1006", "NRCS-CPA-106"]


class DraftFormTemplate(BaseModel):
    """Caller-supplied fillable PDF template."""

    model_config = ConfigDict(extra="forbid")

    media_type: Literal["application/pdf"]
    content_base64: str = Field(min_length=1)


class DraftFormMappingEntry(BaseModel):
    """Map one semantic value to a caller-named PDF field."""

    model_config = ConfigDict(extra="forbid")

    semantic_key: str = Field(min_length=1)
    pdf_field_name: str = Field(min_length=1)
    required: bool


class DraftFormMapping(BaseModel):
    """Versioned caller declaration of template identity and field mappings."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"]
    template_id: str = Field(min_length=1)
    template_revision: str = Field(min_length=1)
    mappings: list[DraftFormMappingEntry] = Field(min_length=1)


class DraftFormMetadata(BaseModel):
    """Project details supplied by the requesting agency for the draft."""

    model_config = ConfigDict(extra="forbid")

    project_name: str = Field(min_length=1)
    agency: str = Field(min_length=1)
    project_type: str = Field(min_length=1)
    county: str = Field(min_length=1)
    state: str = Field(min_length=1)
    date_received: str | None = None
    date_evaluated: str | None = None


class DraftFormProvenance(BaseModel):
    """Non-sensitive source path and caller attestation for a semantic key."""

    semantic_key: str
    source_kind: Literal["project_metadata", "preliminary_lesa", "additional_value"]
    source_path: str
    caller_attested: bool


class DraftFormResultMetadata(BaseModel):
    """Metadata-only structured result accompanying the embedded PDF resource."""

    schema_version: Literal["1.0"] = "1.0"
    form_type: FormType
    filename: str
    template_id: str
    template_revision: str
    template_sha256: str
    artifact_sha256: str
    populated_semantic_keys: list[str]
    missing_required_semantic_keys: list[str]
    missing_optional_semantic_keys: list[str]
    inputs_confirmed: bool
    provenance: list[DraftFormProvenance]
    watermark: str
    regulatory_notice: str
