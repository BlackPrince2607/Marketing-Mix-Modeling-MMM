"""Row-level Bronze → Silver standardization for one media channel.

Applies (in order, per row then batch):
  dates, geo/banner/campaign resolve, money/currency, quality flags,
  duplicate annotation, disposition rollup, 1:1 lineage metrics.

Does not write to UC — callers (runner / notebook) own publish.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

import pandas as pd

from common.logging_setup import get_logger
from media.quality.dispositions import QUARANTINE, VALID, WARNING, rollup_disposition
from media.quality.engine import QualityAccumulator, flag_fy_window, fiscal_label
from media.references.loader import ReferenceBundle
from media.transforms.currency import normalize_currency
from media.transforms.dates import parse_event_date
from media.transforms.duplicates import annotate_duplicates
from media.transforms.hashing import bronze_row_hash, lineage_key
from media.transforms.money import parse_money
from media.transforms.resolve import normalize_campaign_id, resolve_mapped
from media.transforms.strings import clean_string, fold_key
from media.transforms.values import to_native

log = get_logger(__name__)


def process_channel_frame(
    df: pd.DataFrame,
    *,
    channel_cfg: dict[str, Any],
    quality_cfg: dict[str, Any],
    refs: ReferenceBundle,
    silver_run_id: str,
    source_table: str,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Standardize one Bronze frame into Silver + issues + quarantine + metrics.

    Returns
    -------
    silver_df, issues_df, quarantine_df, metrics
        Row count of silver_df always equals Bronze input (1:1 invariant).
    """
    rules = quality_cfg["rules"]
    windows = quality_cfg.get("fiscal_windows", {})
    spike = Decimal(str(quality_cfg.get("spend_spike_abs_threshold", 100000)))
    prov_q = {x.casefold() for x in quality_cfg.get("province_quarantine_values", [])}
    ban_q = {x.casefold() for x in quality_cfg.get("banner_quarantine_values", [])}
    canon_prov = set(quality_cfg.get("canonical_provinces", []))
    canon_ban = set(quality_cfg.get("canonical_banners", []))

    id_col = channel_cfg["record_id_col"]
    date_col = channel_cfg["event_date_col"]
    geo_col = channel_cfg["geo_col"]
    banner_col = channel_cfg.get("banner_col")
    if banner_col in (None, "null"):
        banner_col = None
    camp_id_col = channel_cfg.get("campaign_id_col")
    camp_name_col = channel_cfg["campaign_name_col"]
    currency_col = channel_cfg.get("currency_col")
    measure_names = [m["name"] for m in channel_cfg["measures"]]
    identity_key = list(channel_cfg["identity_key"])
    conflict_action = channel_cfg.get("identity_conflict_action", "quarantine")
    platform = channel_cfg["platform_name"]
    dist_col = channel_cfg.get("distribution_type_col")

    log.info(
        "process_channel_frame START platform=%s silver_run_id=%s bronze_rows=%s source=%s",
        platform,
        silver_run_id,
        len(df),
        source_table,
    )

    required_cols = [id_col, date_col, geo_col, camp_name_col, *measure_names]
    if camp_id_col:
        required_cols.append(camp_id_col)
    if banner_col:
        required_cols.append(banner_col)
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        log.error("Missing required Bronze columns platform=%s missing=%s", platform, missing)
        raise ValueError(f"{platform}: missing required Bronze columns: {missing}")

    rows: list[dict[str, Any]] = []
    occurrence_counter: Counter[str] = Counter()
    records = df.to_dict(orient="records")

    for series in records:
        raw = {c: to_native(series[c]) for c in df.columns}
        acc = QualityAccumulator()

        source_record_id = raw.get(id_col)
        event_date_raw = raw.get(date_col)
        geo_raw = raw.get(geo_col)
        banner_raw = raw.get(banner_col) if banner_col else None
        campaign_id_raw = raw.get(camp_id_col) if camp_id_col else None
        campaign_name_raw = raw.get(camp_name_col)
        currency_raw = raw.get(currency_col) if currency_col else None

        payload_for_hash = {k: raw[k] for k in sorted(raw.keys())}
        br_hash = bronze_row_hash(payload_for_hash)
        occ_key = f"{source_record_id}|{br_hash}"
        occurrence = occurrence_counter[occ_key]
        occurrence_counter[occ_key] += 1
        lin = lineage_key(
            platform_name=platform,
            source_table=source_table,
            source_record_id=source_record_id,
            event_date_raw=event_date_raw,
            bronze_row_hash_material=br_hash,
            row_occurrence=occurrence,
        )

        dres = parse_event_date(event_date_raw)
        if dres.rule_code:
            acc.add(
                dres.rule_code,
                rules=rules,
                field_name=date_col,
                message=f"date status={dres.status}",
                raw_value=event_date_raw,
                std_value=str(dres.event_date) if dres.event_date else None,
            )
        flag_fy_window(dres.event_date, windows, acc, rules)

        geo = resolve_mapped(
            geo_raw,
            alias_map=refs.province_alias,
            canonical=canon_prov,
            quarantine_values=prov_q,
            resolved_rule="GEO_ALIAS_RESOLVED",
            unresolved_rule="GEO_UNRESOLVED",
        )
        if geo.rule_code:
            acc.add(
                geo.rule_code,
                rules=rules,
                field_name=geo_col,
                message=f"geo status={geo.status}",
                raw_value=geo_raw,
                std_value=geo.value,
            )

        if banner_col is None:
            banner = type(geo)(None, "not_applicable", "BANNER_MISSING_ALLOWED")
            acc.add(
                "BANNER_MISSING_ALLOWED",
                rules=rules,
                field_name="banner",
                message="banner not present in source (Google Ads policy)",
            )
        else:
            banner = resolve_mapped(
                banner_raw,
                alias_map=refs.banner_alias,
                canonical=canon_ban,
                quarantine_values=ban_q,
                resolved_rule="BANNER_ALIAS_RESOLVED",
                unresolved_rule="BANNER_UNRESOLVED",
            )
            if banner.rule_code:
                acc.add(
                    banner.rule_code,
                    rules=rules,
                    field_name=banner_col,
                    message=f"banner status={banner.status}",
                    raw_value=banner_raw,
                    std_value=banner.value,
                )

        cid_std, cid_status, cid_rule = normalize_campaign_id(campaign_id_raw)
        if cid_rule and cid_status == "recoverable":
            acc.add(
                cid_rule,
                rules=rules,
                field_name=camp_id_col or "campaign_id",
                message="campaign id normalized",
                raw_value=campaign_id_raw,
                std_value=cid_std,
            )

        campaign_name_std = None
        if cid_std and cid_std in refs.campaign_ids:
            campaign_name_std = refs.campaign_id_to_name.get(cid_std)
            name_clean = clean_string(campaign_name_raw)
            if name_clean and campaign_name_std and fold_key(name_clean) != fold_key(campaign_name_std):
                # alias may resolve name to same campaign
                aliased = refs.campaign_alias.get(fold_key(name_clean) or "")
                if aliased != campaign_name_std:
                    acc.add(
                        "CAMPAIGN_ID_NAME_MISMATCH",
                        rules=rules,
                        field_name="campaign_id_vs_name",
                        message="prefer campaign id canonical name",
                        raw_value=campaign_name_raw,
                        std_value=campaign_name_std,
                    )
        elif cid_std and cid_std not in refs.campaign_ids:
            acc.add(
                "CAMPAIGN_UNKNOWN",
                rules=rules,
                field_name=camp_id_col or "campaign_id",
                message="campaign id not in Campaign_Master",
                raw_value=campaign_id_raw,
                std_value=cid_std,
            )
        else:
            name_clean = clean_string(campaign_name_raw)
            if name_clean and name_clean in refs.campaign_names:
                campaign_name_std = name_clean
            elif name_clean and fold_key(name_clean) in refs.campaign_alias:
                campaign_name_std = refs.campaign_alias[fold_key(name_clean)]  # type: ignore[index]
                acc.add(
                    "CAMPAIGN_ID_NORMALIZED",
                    rules=rules,
                    field_name=camp_name_col,
                    message="campaign name alias resolved",
                    raw_value=campaign_name_raw,
                    std_value=campaign_name_std,
                )
            else:
                acc.add(
                    "CAMPAIGN_UNKNOWN",
                    rules=rules,
                    field_name=camp_name_col,
                    message="campaign not resolved",
                    raw_value=campaign_name_raw,
                )

        currency_std, cur_status = normalize_currency(currency_raw)

        measure_vals: dict[str, Decimal | None] = {}
        for mname in measure_names:
            mres = parse_money(raw.get(mname))
            measure_vals[mname] = mres.value
            if mres.rule_code:
                acc.add(
                    mres.rule_code,
                    rules=rules,
                    field_name=mname,
                    message=f"money status={mres.status}",
                    raw_value=raw.get(mname),
                    std_value=str(mres.value) if mres.value is not None else None,
                )
            if mres.value is not None and mres.value < 0:
                acc.add(
                    "NEGATIVE_SPEND",
                    rules=rules,
                    field_name=mname,
                    message="negative spend retained",
                    std_value=str(mres.value),
                )
            if mres.value is not None and abs(mres.value) >= spike:
                acc.add(
                    "SPEND_SPIKE",
                    rules=rules,
                    field_name=mname,
                    message="spend spike warning",
                    std_value=str(mres.value),
                )

        if {"gross_media_cost", "net_media_cost"} <= set(measure_vals):
            g, n = measure_vals.get("gross_media_cost"), measure_vals.get("net_media_cost")
            if g is not None and n is not None and n > g:
                acc.add(
                    "GROSS_LT_NET",
                    rules=rules,
                    field_name="gross_vs_net",
                    message="net_media_cost > gross_media_cost",
                    raw_value=f"gross={g}, net={n}",
                )

        dist_raw = raw.get(dist_col) if dist_col else None
        dist_std = None
        if dist_col:
            dkey = fold_key(dist_raw)
            if dkey and dkey in refs.distribution_alias:
                dist_std = refs.distribution_alias[dkey]
            elif clean_string(dist_raw):
                dist_std = clean_string(dist_raw)

        copies = raw.get("copies_distributed") if "copies_distributed" in raw else None
        try:
            copies_i = int(copies) if copies is not None and not pd.isna(copies) else None
        except (TypeError, ValueError):
            copies_i = None
        if copies_i is not None and copies_i < 0:
            acc.add(
                "INVALID_COPIES_NEGATIVE",
                rules=rules,
                field_name="copies_distributed",
                message="negative copies",
                raw_value=copies,
            )
        if copies_i is not None and copies_i >= 9999999:
            acc.add(
                "INVALID_COPIES_EXTREME",
                rules=rules,
                field_name="copies_distributed",
                message="extreme copies",
                raw_value=copies,
            )

        duration = raw.get("ad_duration_seconds") if "ad_duration_seconds" in raw else None
        try:
            duration_i = int(duration) if duration is not None and not pd.isna(duration) else None
        except (TypeError, ValueError):
            duration_i = None
        if duration_i is not None and duration_i < 0:
            acc.add(
                "AD_DURATION_NEGATIVE",
                rules=rules,
                field_name="ad_duration_seconds",
                message="negative duration",
                raw_value=duration,
            )
        if duration_i == 0:
            acc.add(
                "AD_DURATION_ZERO",
                rules=rules,
                field_name="ad_duration_seconds",
                message="zero duration",
                raw_value=duration,
            )

        spots = raw.get("spots_aired") if "spots_aired" in raw else None
        try:
            spots_i = int(spots) if spots is not None and not pd.isna(spots) else None
        except (TypeError, ValueError):
            spots_i = None
        if spots_i is not None and spots_i <= 0:
            acc.add(
                "SPOTS_NON_POSITIVE",
                rules=rules,
                field_name="spots_aired",
                message="non-positive spots",
                raw_value=spots,
            )
        if spots_i is not None and spots_i >= 99:
            acc.add(
                "SPOTS_OUTLIER",
                rules=rules,
                field_name="spots_aired",
                message="spots outlier",
                raw_value=spots,
            )

        out: dict[str, Any] = {
            "silver_run_id": silver_run_id,
            "platform_name": platform,
            "source_table": source_table,
            "source_record_id": source_record_id,
            "lineage_key": lin,
            "bronze_row_hash": br_hash,
            "row_occurrence": occurrence,
            "event_date_raw": None if event_date_raw is None else str(event_date_raw),
            "event_date": dres.event_date,
            "event_date_parse_status": dres.status,
            "event_date_mdy_candidate": dres.mdy_candidate,
            "event_date_dmy_candidate": dres.dmy_candidate,
            "geo_raw": clean_string(geo_raw),
            "geo_source_field": geo_col,
            "province_name_std": geo.value,
            "geo_resolve_status": geo.status,
            "banner_raw": clean_string(banner_raw) if banner_col else None,
            "banner_name_std": banner.value,
            "banner_resolve_status": banner.status,
            "campaign_id_raw": clean_string(campaign_id_raw),
            "campaign_id_nk_std": cid_std,
            "campaign_name_raw": clean_string(campaign_name_raw),
            "campaign_name_std": campaign_name_std,
            "currency_code_raw": clean_string(currency_raw),
            "currency_code_std": currency_std,
            "fiscal_year_label": fiscal_label(dres.event_date, windows),
            "is_exact_duplicate": False,
            "is_same_key_duplicate": False,
            "is_conflicting_duplicate": False,
            "is_possible_identity_collision": False,
            "duplicate_group_id": None,
            "duplicate_class": None,
            "processed_at": datetime.now(timezone.utc).isoformat(),
            "_issues": acc.issues,
            "_dup_rules": [],
        }
        for mname, mval in measure_vals.items():
            out[mname] = float(mval) if mval is not None else None
            out[f"{mname}_raw"] = raw.get(mname)

        if dist_col:
            out["distribution_type_raw"] = clean_string(dist_raw)
            out["distribution_type_std"] = dist_std
        if "copies_distributed" in raw or channel_cfg["platform_name"] == "Flyers":
            out["copies_distributed"] = copies_i
        if "radio_station" in raw:
            out["radio_station"] = clean_string(raw.get("radio_station"))
        if duration_i is not None or "ad_duration_seconds" in raw:
            out["ad_duration_seconds"] = duration_i
        if spots_i is not None or "spots_aired" in raw:
            out["spots_aired"] = spots_i
        if "tv_network" in raw:
            out["tv_network"] = clean_string(raw.get("tv_network"))
        for extra in channel_cfg.get("extra_retain") or []:
            if extra in raw and extra not in out:
                out[extra] = raw.get(extra)

        rows.append(out)

    exclude_payload = {
        "silver_run_id",
        "processed_at",
        "lineage_key",
        "bronze_row_hash",
        "row_occurrence",
        "_issues",
        "_dup_rules",
        "_payload_hash",
        "_identity_key_complete",
        "is_exact_duplicate",
        "is_same_key_duplicate",
        "is_conflicting_duplicate",
        "is_possible_identity_collision",
        "duplicate_group_id",
        "duplicate_class",
        "record_disposition",
        "gold_eligible",
        "quality_issue_codes",
    }
    # payload hash for exact dups should use bronze-like content: use measure raw + std keys excluding meta
    annotate_duplicates(
        rows,
        identity_key=identity_key,
        measure_names=measure_names,
        identity_conflict_action=conflict_action,
        exclude_from_payload=exclude_payload | {id_col} | {f"{m}_raw" for m in measure_names},
    )

    silver_rows = []
    issue_rows = []
    quarantine_rows = []

    for row in rows:
        acc_codes = []
        dispositions = []
        for issue in row["_issues"]:
            dispositions.append(issue.disposition)
            acc_codes.append(issue.rule_code)
            issue_rows.append(
                {
                    "silver_run_id": silver_run_id,
                    "platform_name": platform,
                    "source_table": source_table,
                    "source_record_id": row["source_record_id"],
                    "lineage_key": row["lineage_key"],
                    "rule_code": issue.rule_code,
                    "severity": issue.severity,
                    "disposition": issue.disposition,
                    "field_name": issue.field_name,
                    "message": issue.message,
                    "raw_value": None if issue.raw_value is None else str(issue.raw_value),
                    "std_value": None if issue.std_value is None else str(issue.std_value),
                }
            )
        for code in row.get("_dup_rules") or []:
            meta = rules.get(code, {})
            dispositions.append(meta.get("disposition", WARNING))
            acc_codes.append(code)
            issue_rows.append(
                {
                    "silver_run_id": silver_run_id,
                    "platform_name": platform,
                    "source_table": source_table,
                    "source_record_id": row["source_record_id"],
                    "lineage_key": row["lineage_key"],
                    "rule_code": code,
                    "severity": meta.get("severity", "warning"),
                    "disposition": meta.get("disposition", WARNING),
                    "field_name": "duplicate",
                    "message": code,
                    "raw_value": row.get("duplicate_group_id"),
                    "std_value": row.get("duplicate_class"),
                }
            )

        disposition = rollup_disposition(dispositions or [VALID])
        gold_eligible = disposition != QUARANTINE
        row["record_disposition"] = disposition
        row["gold_eligible"] = gold_eligible
        row["quality_issue_codes"] = "|".join(sorted(set(acc_codes)))
        clean = {k: v for k, v in row.items() if not k.startswith("_")}
        silver_rows.append(clean)
        if disposition == QUARANTINE:
            quarantine_rows.append(
                {
                    "silver_run_id": silver_run_id,
                    "platform_name": platform,
                    "source_table": source_table,
                    "source_record_id": row["source_record_id"],
                    "lineage_key": row["lineage_key"],
                    "record_disposition": disposition,
                    "quality_issue_codes": row["quality_issue_codes"],
                    "event_date_raw": row["event_date_raw"],
                    "geo_raw": row["geo_raw"],
                    "banner_raw": row["banner_raw"],
                    "campaign_id_raw": row["campaign_id_raw"],
                    "campaign_name_raw": row["campaign_name_raw"],
                    "duplicate_class": row["duplicate_class"],
                    "duplicate_group_id": row["duplicate_group_id"],
                }
            )

    silver_df = pd.DataFrame(silver_rows)
    issues_df = pd.DataFrame(issue_rows)
    quarantine_df = pd.DataFrame(quarantine_rows)

    # lineage uniqueness check
    lin_n = silver_df["lineage_key"].nunique() if len(silver_df) else 0
    metrics = {
        "bronze_row_count": len(df),
        "silver_row_count": len(silver_df),
        "valid_count": int((silver_df["record_disposition"] == VALID).sum()) if len(silver_df) else 0,
        "warning_count": int((silver_df["record_disposition"] == WARNING).sum()) if len(silver_df) else 0,
        "quarantine_count": int((silver_df["record_disposition"] == QUARANTINE).sum()) if len(silver_df) else 0,
        "gold_eligible_count": int(silver_df["gold_eligible"].sum()) if len(silver_df) else 0,
        "exact_duplicate_count": int(silver_df["is_exact_duplicate"].sum()) if len(silver_df) else 0,
        "same_key_duplicate_count": int(silver_df["is_same_key_duplicate"].sum()) if len(silver_df) else 0,
        "conflicting_duplicate_count": int(silver_df["is_conflicting_duplicate"].sum()) if len(silver_df) else 0,
        "possible_identity_collision_count": int(silver_df["is_possible_identity_collision"].sum())
        if len(silver_df)
        else 0,
        "lineage_key_unique": lin_n == len(silver_df),
        "lineage_key_distinct": lin_n,
        "measure_sums_all": {m: float(silver_df[m].fillna(0).sum()) if m in silver_df else 0.0 for m in measure_names},
        "measure_sums_gold_eligible": {
            m: float(silver_df.loc[silver_df["gold_eligible"], m].fillna(0).sum()) if m in silver_df else 0.0
            for m in measure_names
        },
    }
    log.info(
        "process_channel_frame DONE platform=%s silver=%s valid=%s warning=%s "
        "quarantine=%s gold_eligible=%s lineage_unique=%s issue_rows=%s",
        platform,
        metrics["silver_row_count"],
        metrics["valid_count"],
        metrics["warning_count"],
        metrics["quarantine_count"],
        metrics["gold_eligible_count"],
        metrics["lineage_key_unique"],
        len(issues_df),
    )
    return silver_df, issues_df, quarantine_df, metrics
