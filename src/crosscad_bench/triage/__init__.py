"""Failure triage classifier and deterministic report builder."""

from __future__ import annotations

from .classifier import (
    ALL_CATEGORIES,
    CAT_A,
    CAT_B,
    CAT_C,
    CAT_D,
    CAT_INFRA,
    CAT_PASS,
    annotate_records,
    classify_record,
    cluster_a_candidates,
    cluster_b_subreasons,
    cluster_c_subreasons,
    count_unsupported_feature_types,
)
from .report_builder import build_summary, render_summary_markdown, write_report_bundle

__all__ = [
    "ALL_CATEGORIES",
    "CAT_A",
    "CAT_B",
    "CAT_C",
    "CAT_D",
    "CAT_INFRA",
    "CAT_PASS",
    "annotate_records",
    "build_summary",
    "classify_record",
    "cluster_a_candidates",
    "cluster_b_subreasons",
    "cluster_c_subreasons",
    "count_unsupported_feature_types",
    "render_summary_markdown",
    "write_report_bundle",
]
