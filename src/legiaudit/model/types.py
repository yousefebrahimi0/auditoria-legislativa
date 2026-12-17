"""Data model for current consolidated texts, relations and findings.

Point-in-time version history is out of scope. Each act holds the latest DRE
consolidation only. Relation rows keep the links, dates and targets needed to
explain that text later.
"""

from datetime import date, datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ReferenceStatus(StrEnum):
    """How a citation was resolved. Unclear cases stay out of the candidate list."""

    resolved = "resolved"
    missing = "missing"
    repealed = "repealed"
    pending_repeal = "pending_repeal"
    ambiguous = "ambiguous"
    historical = "historical"
    eu = "eu"
    external_named = "external_named"
    not_ingested = "not_ingested"
    unverifiable_structure = "unverifiable_structure"


class FindingStatus(StrEnum):
    candidate = "candidate"
    reviewed = "reviewed"
    rechecked = "re-checked"
    proven_in_lean = "proven in Lean"
    published = "published"
    corrected = "corrected"


class TaxonomyClass(StrEnum):
    # Renamed from confirmed_enacted_defect. That label claimed a confirmed
    # defect; the Phase 4a sample put the class at about 0.53 precision.
    # Old rows used the old string. They are the same candidate class.
    enacted_reference_defect_candidate = "enacted_reference_defect_candidate"
    amending_formula = "amending_formula"
    consolidation_slip = "consolidation_slip"
    rectified_or_republished = "rectified_or_republished"
    repealed_placeholder = "repealed_placeholder"
    tagging_parser_gap = "tagging_parser_gap"
    editorial = "editorial"
    intent_obvious = "intent_obvious"
    silent_edit = "silent_edit"
    eu_transposition_gap = "eu_transposition_gap"
    saving_clause = "saving_clause"
    reference_redirected = "reference_redirected"
    numbering_body_mixup = "numbering_body_mixup"
    quoted_amending_text = "quoted_amending_text"
    spent_provision = "spent_provision"
    dre_state_conflict = "dre_state_conflict"
    non_provision_number = "non_provision_number"
    regional_or_series_mismatch = "regional_or_series_mismatch"
    regional_application = "regional_application"
    pending_repeal = "pending_repeal"
    entry_into_force = "entry_into_force"
    spent_transitional = "spent_transitional"
    consolidation_wording = "consolidation_wording"
    consolidation_added_absent = "consolidation_added_absent"
    consolidation_repeal_present = "consolidation_repeal_present"
    rectification_not_applied = "rectification_not_applied"
    republication_newer = "republication_newer"
    extinct_body = "extinct_body"
    obsolete_currency = "obsolete_currency"
    stale_reference = "stale_reference"


class RelationType(StrEnum):
    amends = "amends"
    rectifies = "rectifies"
    republishes = "republishes"
    repeals = "repeals"
    suspends = "suspends"
    transposes = "transposes"
    declared_unconstitutional_fog = "declared_unconstitutional_fog"
    amendment_note = "amendment_note"
    entry_into_force = "entry_into_force"


class ProvisionState(StrEnum):
    in_force = "in_force"
    repealed = "repealed"
    suspended = "suspended"
    unknown = "unknown"


class NumberingBodyKind(StrEnum):
    approving_decree = "approving_decree"
    annex = "annex"
    table = "table"
    other = "other"


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Provenance(_Model):
    source: Literal["dre"] = "dre"
    url: str
    fetched_at: datetime
    http_status: int
    version_token: str
    sitemap_lastmod: date | None = None
    parser_version: str
    raw_sha256: str
    storage_key: str


class RawArtifact(_Model):
    role: Literal["sitemap", "diploma", "tree", "timeline"]
    provenance: Provenance


class NumberingBody(_Model):
    """One article sequence inside a diploma.

    The approving decree and an annexed code each start at artigo 1.º.
    Provision ids include ``id`` so those articles stay distinct.
    """

    id: str
    kind: NumberingBodyKind
    title: str
    root_fragment_id: str | None = None


class ProvisionNumber(_Model):
    eId: str
    number: str
    text: str


class Division(_Model):
    eId: str
    body_id: str
    parent_eId: str | None = None
    kind: str
    label: str
    epigrafe: str | None = None
    text: str | None = None
    state: ProvisionState
    versao_estado_id: str | None = None
    entry_into_force: date | None = None
    dre_notes: list[str] = Field(default_factory=list)
    source_fragment_id: str
    source_parent_fragment_id: str | None = None


class Article(_Model):
    eId: str
    body_id: str
    parent_eId: str | None = None
    label: str
    number: str
    suffix: str | None = None
    epigrafe: str | None = None
    text: str
    numbers: list[ProvisionNumber] = Field(default_factory=list)
    numbers_split: bool = False
    state: ProvisionState
    versao_estado_id: str | None = None
    entry_into_force: date | None = None
    dre_notes: list[str] = Field(default_factory=list)
    source_fragment_id: str
    source_parent_fragment_id: str | None = None


class ContentUnit(_Model):
    """Annex heading, table heading, or HTML table found in the DRE fragment tree.

    ``table_cells`` is the cell text before the walk decides what to keep, so a
    later check can see whether that text survived in the article or division.
    """

    fragment_id: str
    role: Literal["annex", "table", "html_table"]
    label: str
    source_text_chars: int
    html_tables: int
    table_cells: list[str] = Field(default_factory=list)
    table_cells_truncated: bool = False


class NumberingNote(_Model):
    """A gap or a repeated article label, written down instead of left silent."""

    body_id: str
    kind: Literal["gap", "duplicate"]
    numbers: list[str]
    suffix: str | None = None
    reason: str


class StructureNote(_Model):
    """A DRE parent id that is not a fragment of this tree."""

    fragment_id: str
    parent_fragment_id: str | None = None
    reason: str


class CitationSelector(_Model):
    """One article, n.º or alínea named by a citation. A range uses the ``_end`` field."""

    article: str | None = None
    suffix: str | None = None
    number: str | None = None
    alinea: str | None = None
    subalinea: str | None = None
    article_end: str | None = None
    number_end: str | None = None
    alinea_end: str | None = None


class CitationStructure(_Model):
    """Parsed citation. ``target_act`` is ``this``, a canonical id, or an unresolved label."""

    target_act: str
    numbering_body: str | None = None
    relative: Literal[
        "previous_article",
        "next_article",
        "this_article",
        "previous_number",
        "next_number",
        "previous_numbers",
        "this_act",
    ] | None = None
    selectors: list[CitationSelector] = Field(default_factory=list)


class Reference(_Model):
    """A citation span extracted from one article or n.º."""

    id: str
    source_eId: str
    raw: str
    start: int | None = None
    end: int | None = None
    status: ReferenceStatus | None = None
    target_canonical_id: str | None = None
    target_eId: str | None = None
    structure: CitationStructure | None = None
    note: str | None = None
    source_repealed: bool = False


class Act(_Model):
    schema_version: Literal["1"] = "1"
    canonical_id: str
    eli: str | None = None
    eli_url: str | None = None
    type_slug: str
    eli_type: str | None = None
    number: str
    year: int | None = None
    region: Literal["p", "a", "m"]
    title: str
    approved_title: str | None = None
    designacao: str | None = None
    sumario: str | None = None
    issuer: str | None = None
    series: str | None = None
    publication_date: date | None = None
    consolidation_date: date | None = None
    dre_consolidation_state_id: str | None = None
    dr_diploma_legis_id: str
    dr_diploma_frag_id: str
    consolidated_key: str
    source_url: str
    version_token: str
    sitemap_lastmod: date | None = None
    fetched_at: datetime
    numbering_bodies: list[NumberingBody]
    divisions: list[Division]
    articles: list[Article]
    references: list[Reference] = Field(default_factory=list)
    source_fragment_ids: list[str] = Field(default_factory=list)
    source_article_ids: list[str] = Field(default_factory=list)
    content_units: list[ContentUnit] = Field(default_factory=list)
    numbering_notes: list[NumberingNote] = Field(default_factory=list)
    structure_notes: list[StructureNote] = Field(default_factory=list)
    artifacts: list[RawArtifact]


class Relation(_Model):
    schema_version: Literal["1"] = "1"
    id: str
    type: RelationType
    dre_note: str
    source_canonical_id: str
    source_label: str
    source_type: str | None = None
    source_number: str | None = None
    source_dr_id: str | None = None
    source_url: str | None = None
    target_canonical_id: str
    publication_date: date | None = None
    effective_date: date | None = None
    affected_label: str | None = None
    affected_path: str | None = None
    target_fragment_version_id: str | None = None
    version_token: str
    sitemap_lastmod: date | None = None
    provenance: Provenance


class Finding(_Model):
    schema_version: Literal["1"] = "1"
    id: str
    status: FindingStatus
    taxonomy_class: TaxonomyClass
    summary: str
    canonical_id: str | None = None
    eId: str | None = None
    sits_in: Literal["enacted_text", "dre_consolidation", "unknown"] = "unknown"


class RelationEvidence(_Model):
    """One relation row kept inside a finding's evidence pack."""

    id: str | None = None
    type: str | None = None
    source_canonical_id: str | None = None
    target_canonical_id: str | None = None
    effective_date: str | None = None
    affected_label: str | None = None


class EvidencePack(_Model):
    """What a reviewer needs in order to check a candidate without re-parsing the act."""

    quote: str
    source_text: str
    target_text: str | None = None
    absence_proof: str | None = None
    relation_rows: list[RelationEvidence] = Field(default_factory=list)
    dre_url: str
    span_start: int | None = None
    span_end: int | None = None


class AuditFinding(_Model):
    """A detector candidate. Not a reviewed legal conclusion.

    ``status`` stays ``candidate`` until a Lean proof of the extracted fault list
    promotes a numbering finding to ``proven in Lean``. Public text must keep the
    disclaimer: these rows are AI-generated and not lawyer-reviewed.
    """

    schema_version: Literal["1"] = "1"
    id: str
    detector: Literal[
        "broken_reference",
        "numbering_integrity",
        "temporal",
        "consolidation",
        "stale",
    ]
    status: FindingStatus = FindingStatus.candidate
    canonical_id: str
    eId: str | None = None
    quote: str
    span_start: int | None = None
    span_end: int | None = None
    taxonomy_class: TaxonomyClass
    reference_status: ReferenceStatus | None = None
    group_key: str
    evidence: EvidencePack
    corpus_release_sha256: str
    disclaimer: str = "Candidate finding, AI-generated, not lawyer-reviewed."


class CorpusManifestRow(_Model):
    corpus_tag: str
    canonical_id: str | None = None
    role: Literal["sitemap", "diploma", "tree", "timeline", "normalized", "relations"]
    sha256: str
    url: str | None = None
    fetched_at: datetime
    version_token: str | None = None
    sitemap_lastmod: date | None = None
    storage_key: str | None = None
    repo_path: str | None = None
    bytes: int
    source: Literal["dre", "repo"]
