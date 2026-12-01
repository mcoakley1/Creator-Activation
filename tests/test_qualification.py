"""Tests for campaign qualification metrics."""

from __future__ import annotations

from src.data.qualification_demo import generate_dual_campaign_demo_data
from src.metrics.qualification import build_dual_campaign_summary


def test_build_dual_campaign_summary_counts_tracks():
    bundles, _ = generate_dual_campaign_demo_data(2026, 1, creators_per_campaign=20)
    summary = build_dual_campaign_summary(bundles, year=2026, quarter=1)

    assert summary.total_creators == 40
    assert summary.qualified_always_on >= 1
    assert summary.qualified_youtube_short >= 1
    assert summary.qualified_multi_platform >= 1
    assert summary.any_qualified >= summary.qualified_always_on


def test_creator_record_has_progress_fields():
    bundles, _ = generate_dual_campaign_demo_data(2026, 2, creators_per_campaign=10)
    summary = build_dual_campaign_summary(bundles, year=2026, quarter=2)
    record = summary.creator_records[0]

    for key in (
        "always_on_progress",
        "multi_platform_progress",
        "always_on_qualified",
        "youtube_short_qualified",
        "multi_platform_qualified",
        "campaign_id",
        "campaign_name",
    ):
        assert key in record