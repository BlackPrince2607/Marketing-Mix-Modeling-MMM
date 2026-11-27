"""Read-only geography ↔ media contract checks.

IMPORTANT — allocation is NOT implemented.
This module only:
  - accepts Gold store population (or a local/exported frame)
  - validates province grain / cardinality for a diagnostic join guard
  - reports explicitly that media-to-store spend allocation is out of scope

Do not treat ``province_grain_join_guard`` as the final media-to-store integration.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

import pandas as pd

from common.logging_setup import get_logger

log = get_logger(__name__)

ALLOCATION_STATUS = "NOT_IMPLEMENTED"
ALLOCATION_MESSAGE = (
    "Media-to-store spend/impression allocation is NOT implemented. "
    "province_grain_join_guard is a diagnostic only — it does not allocate "
    "media metrics to stores and must not be treated as the final integration."
)


@dataclass
class JoinGuardReport:
    """Structured diagnostic result; always carries allocation_status=NOT_IMPLEMENTED."""

    status: str
    allocation_status: str = ALLOCATION_STATUS
    allocation_message: str = ALLOCATION_MESSAGE
    media_row_count: int = 0
    geo_row_count: int = 0
    media_provinces: list[str] = field(default_factory=list)
    geo_provinces: list[str] = field(default_factory=list)
    provinces_in_media_missing_from_geo: list[str] = field(default_factory=list)
    provinces_in_geo_missing_from_media: list[str] = field(default_factory=list)
    geo_stores_per_province: dict[str, int] = field(default_factory=dict)
    media_rows_per_province: dict[str, int] = field(default_factory=dict)
    cardinality_note: str = (
        "Geo is store-grain; media is typically province/banner/day grain. "
        "A naive join would fan out media rows across stores — allocation required first."
    )
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def province_grain_join_guard(
    media_df: pd.DataFrame,
    geo_store_df: pd.DataFrame,
    *,
    media_province_col: str = "province_name",
    geo_province_col: str = "province_name",
    geo_store_col: str = "store_id",
) -> JoinGuardReport:
    """Diagnostic cardinality / province coverage check.

    Explicitly does NOT allocate media to stores.
    """
    log.info(
        "province_grain_join_guard START media_rows=%s geo_rows=%s "
        "(allocation=%s)",
        len(media_df),
        len(geo_store_df),
        ALLOCATION_STATUS,
    )
    report = JoinGuardReport(
        status="OK",
        media_row_count=len(media_df),
        geo_row_count=len(geo_store_df),
    )

    if media_province_col not in media_df.columns:
        report.status = "FAILED"
        report.errors.append(f"Media missing column: {media_province_col}")
        log.error("Join guard FAILED: %s", report.errors[-1])
        return report
    if geo_province_col not in geo_store_df.columns:
        report.status = "FAILED"
        report.errors.append(f"Geo missing column: {geo_province_col}")
        log.error("Join guard FAILED: %s", report.errors[-1])
        return report

    media_prov = (
        media_df[media_province_col].dropna().astype(str).str.strip().unique().tolist()
    )
    geo_prov = (
        geo_store_df[geo_province_col].dropna().astype(str).str.strip().unique().tolist()
    )
    media_set = set(media_prov)
    geo_set = set(geo_prov)

    report.media_provinces = sorted(media_set)
    report.geo_provinces = sorted(geo_set)
    report.provinces_in_media_missing_from_geo = sorted(media_set - geo_set)
    report.provinces_in_geo_missing_from_media = sorted(geo_set - media_set)

    if geo_store_col in geo_store_df.columns:
        report.geo_stores_per_province = (
            geo_store_df.assign(
                **{geo_province_col: geo_store_df[geo_province_col].astype(str).str.strip()}
            )
            .groupby(geo_province_col)[geo_store_col]
            .nunique()
            .astype(int)
            .to_dict()
        )
    report.media_rows_per_province = (
        media_df.assign(
            **{media_province_col: media_df[media_province_col].astype(str).str.strip()}
        )
        .groupby(media_province_col)
        .size()
        .astype(int)
        .to_dict()
    )

    if report.provinces_in_media_missing_from_geo:
        report.status = "WARN"
        report.errors.append(
            "Media provinces with no geo coverage: "
            + ", ".join(report.provinces_in_media_missing_from_geo)
        )
        log.warning("Join guard WARN: %s", report.errors[-1])

    # Always reinforce: this is not allocation
    assert report.allocation_status == ALLOCATION_STATUS
    log.info(
        "province_grain_join_guard DONE status=%s allocation=%s "
        "media_provinces=%s geo_provinces=%s",
        report.status,
        report.allocation_status,
        len(report.media_provinces),
        len(report.geo_provinces),
    )
    return report


def summarize_guard(report: JoinGuardReport) -> str:
    """Human-readable summary including the non-allocation disclaimer."""
    lines = [
        f"Join guard status: {report.status}",
        f"Allocation: {report.allocation_status} — {report.allocation_message}",
        f"Media rows={report.media_row_count} Geo rows={report.geo_row_count}",
        report.cardinality_note,
    ]
    if report.errors:
        lines.append("Findings: " + "; ".join(report.errors))
    text = "\n".join(lines)
    log.debug("summarize_guard:\n%s", text)
    return text
