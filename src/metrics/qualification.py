"""Per-creator qualification progress for dual-campaign reward tracks."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from src.metrics.activation import (
    _aggregate_conversions,
    _first_present,
    _is_truthy,
    _normalize_publishers,
    _parse_date,
    _publisher_id,
    _publisher_name,
    _to_int,
    get_quarter_date_range,
    quarter_label,
)


@dataclass(frozen=True)
class QualificationTrack:
    key: str
    name: str
    reward: str
    description: str


ALWAYS_ON_STORY = QualificationTrack(
    key="always_on_story",
    name="Always On Story",
    reward="$100 FF",
    description="10 posts + 10 links shared + 2 sales",
)

YOUTUBE_SHORT = QualificationTrack(
    key="youtube_short",
    name="YouTube Short + Link",
    reward="$50 gift card",
    description="Post a YouTube Short with an affiliate link",
)

MULTI_PLATFORM = QualificationTrack(
    key="multi_platform",
    name="TikTok / Pinterest / IG",
    reward="$50 gift card",
    description="1 in-feed post + 2 story frames + 3 links (1 per post)",
)

TRACKS = (ALWAYS_ON_STORY, YOUTUBE_SHORT, MULTI_PLATFORM)

_MULTI_PLATFORM_NETWORKS = {"tiktok", "pinterest", "instagram", "ig"}


@dataclass
class QualificationSummary:
    quarter: str
    year: int
    campaign_ids: list[str]
    total_creators: int
    qualified_always_on: int
    qualified_youtube_short: int
    qualified_multi_platform: int
    any_qualified: int
    creator_records: list[dict[str, Any]] = field(default_factory=list)


def _post_network(post: dict[str, Any]) -> str:
    value = _first_present(
        post,
        "SocialNetwork",
        "socialNetwork",
        "social_network",
        "Network",
        "network",
        "Platform",
        "platform",
        default="",
    )
    return str(value).strip().lower()


def _post_type(post: dict[str, Any]) -> str:
    value = _first_present(
        post,
        "PostType",
        "postType",
        "post_type",
        "ContentType",
        "contentType",
        "MediaType",
        "mediaType",
        default="",
    )
    return str(value).strip().lower()


def _post_has_link(post: dict[str, Any]) -> bool:
    link_id = _first_present(post, "LinkId", "linkId", "link_id")
    requirement_linked = _first_present(post, "RequirementLinked", "requirementLinked")
    post_link = _first_present(post, "PostLink", "postLink", "post_link", "AffiliateLink")
    return bool(link_id or _is_truthy(requirement_linked) or post_link)


def _is_story_post(post_type: str) -> bool:
    if not post_type:
        return False
    return any(token in post_type for token in ("story", "stories", "storyframe", "story frame"))


def _is_in_feed_post(post_type: str) -> bool:
    if not post_type:
        return True
    if _is_story_post(post_type):
        return False
    return True


def _is_youtube_short(post: dict[str, Any]) -> bool:
    network = _post_network(post)
    post_type = _post_type(post)
    if "youtube" not in network and "yt" not in network:
        return False
    if any(token in post_type for token in ("short", "shorts", "reel")):
        return True
    duration = _to_int(_first_present(post, "Duration", "duration", "VideoDuration", "videoDuration"))
    return 0 < duration <= 60


def _in_reporting_period(post: dict[str, Any], start: date, end: date) -> bool:
    post_date = _first_present(
        post,
        "DateSubmitted",
        "dateSubmitted",
        "DateSubmittedUTC",
        "StartDate",
        "startDate",
        "CreatedAt",
        "createdAt",
    )
    parsed = _parse_date(post_date)
    return parsed is not None and start <= parsed <= end


def _aggregate_creator_activity(
    posts: list[dict[str, Any]],
    start: date,
    end: date,
) -> dict[str, dict[str, Any]]:
    by_publisher: dict[str, dict[str, Any]] = {}

    for post in posts:
        publisher_id = str(_first_present(post, "PublisherId", "publisherId", "publisher_id", default=""))
        if not publisher_id or not _in_reporting_period(post, start, end):
            continue

        bucket = by_publisher.setdefault(
            publisher_id,
            {
                "post_count": 0,
                "linked_post_count": 0,
                "sales_count": 0,
                "story_count": 0,
                "in_feed_count": 0,
                "youtube_short_linked": False,
                "multi_in_feed_linked": 0,
                "multi_story_linked": 0,
                "multi_linked_posts": 0,
                "last_post_date": None,
            },
        )

        post_type = _post_type(post)
        has_link = _post_has_link(post)
        network = _post_network(post)

        bucket["post_count"] += 1
        if has_link:
            bucket["linked_post_count"] += 1

        if _is_story_post(post_type):
            bucket["story_count"] += 1
        elif _is_in_feed_post(post_type):
            bucket["in_feed_count"] += 1

        if _is_youtube_short(post) and has_link:
            bucket["youtube_short_linked"] = True

        if network in _MULTI_PLATFORM_NETWORKS or any(n in network for n in _MULTI_PLATFORM_NETWORKS):
            if has_link:
                bucket["multi_linked_posts"] += 1
                if _is_story_post(post_type):
                    bucket["multi_story_linked"] += 1
                elif _is_in_feed_post(post_type):
                    bucket["multi_in_feed_linked"] += 1

        parsed = _parse_date(
            _first_present(
                post,
                "DateSubmitted",
                "dateSubmitted",
                "StartDate",
                "startDate",
                "CreatedAt",
                "createdAt",
            )
        )
        if parsed and (bucket["last_post_date"] is None or parsed > bucket["last_post_date"]):
            bucket["last_post_date"] = parsed

    return by_publisher


def _sales_count_for_publisher(conversion_stats: dict[str, Any]) -> int:
    conversions = _to_int(conversion_stats.get("conversions", 0))
    if conversions > 0:
        return conversions
    return 1 if conversion_stats.get("revenue", 0.0) > 0 else 0


def _track_progress(stats: dict[str, Any], sales: int) -> dict[str, Any]:
    always_on_posts = stats.get("post_count", 0)
    always_on_links = stats.get("linked_post_count", 0)

    multi_in_feed = stats.get("multi_in_feed_linked", 0)
    multi_story = stats.get("multi_story_linked", 0)
    multi_links = stats.get("multi_linked_posts", 0)

    always_on_qualified = always_on_posts >= 10 and always_on_links >= 10 and sales >= 2
    youtube_qualified = bool(stats.get("youtube_short_linked"))
    multi_qualified = multi_in_feed >= 1 and multi_story >= 2 and multi_links >= 3

    rewards: list[str] = []
    if always_on_qualified:
        rewards.append(ALWAYS_ON_STORY.reward)
    if youtube_qualified:
        rewards.append(YOUTUBE_SHORT.reward)
    if multi_qualified:
        rewards.append(MULTI_PLATFORM.reward)

    return {
        "posts": always_on_posts,
        "links_shared": always_on_links,
        "sales": sales,
        "always_on_progress": f"{always_on_posts}/10 posts · {always_on_links}/10 links · {sales}/2 sales",
        "always_on_qualified": always_on_qualified,
        "youtube_short_qualified": youtube_qualified,
        "multi_in_feed_linked": multi_in_feed,
        "multi_story_linked": multi_story,
        "multi_linked_posts": multi_links,
        "multi_platform_progress": (
            f"{multi_in_feed}/1 in-feed · {multi_story}/2 stories · {multi_links}/3 links"
        ),
        "multi_platform_qualified": multi_qualified,
        "rewards_earned": ", ".join(rewards) if rewards else "",
        "any_qualified": bool(rewards),
    }


def build_campaign_qualification_records(
    campaign_id: str,
    campaign_name: str,
    publishers: list[dict[str, Any]],
    posts: list[dict[str, Any]],
    conversions: list[dict[str, Any]],
    year: int,
    quarter: int,
) -> list[dict[str, Any]]:
    start, end = get_quarter_date_range(year, quarter)
    publisher_map = _normalize_publishers(publishers)
    activity_map = _aggregate_creator_activity(posts, start, end)
    conversion_map = _aggregate_conversions(conversions, start, end)

    records: list[dict[str, Any]] = []
    for publisher_id in sorted(publisher_map):
        publisher = publisher_map[publisher_id]
        stats = activity_map.get(publisher_id, {})
        conversion_stats = conversion_map.get(publisher_id, {})
        sales = _sales_count_for_publisher(conversion_stats)
        progress = _track_progress(stats, sales)

        records.append(
            {
                "campaign_id": campaign_id,
                "campaign_name": campaign_name,
                "publisher_id": publisher_id,
                "publisher_name": publisher.get("publisher_name", _publisher_name(publisher.get("raw", {}))),
                "username": publisher.get("username", ""),
                "social_network": publisher.get("social_network", ""),
                "status": publisher.get("status", ""),
                "verified": publisher.get("verified", False),
                "last_post_date": stats.get("last_post_date"),
                **progress,
            }
        )

    return records


def build_dual_campaign_summary(
    campaign_bundles: list[tuple[str, str, list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]],
    year: int,
    quarter: int,
) -> QualificationSummary:
    records: list[dict[str, Any]] = []
    campaign_ids: list[str] = []

    for campaign_id, campaign_name, publishers, posts, conversions in campaign_bundles:
        campaign_ids.append(campaign_id)
        records.extend(
            build_campaign_qualification_records(
                campaign_id=campaign_id,
                campaign_name=campaign_name,
                publishers=publishers,
                posts=posts,
                conversions=conversions,
                year=year,
                quarter=quarter,
            )
        )

    return QualificationSummary(
        quarter=quarter_label(year, quarter),
        year=year,
        campaign_ids=campaign_ids,
        total_creators=len(records),
        qualified_always_on=sum(1 for r in records if r["always_on_qualified"]),
        qualified_youtube_short=sum(1 for r in records if r["youtube_short_qualified"]),
        qualified_multi_platform=sum(1 for r in records if r["multi_platform_qualified"]),
        any_qualified=sum(1 for r in records if r["any_qualified"]),
        creator_records=records,
    )


def attach_campaign_to_posts(posts: list[dict[str, Any]], campaign_id: str) -> list[dict[str, Any]]:
    annotated: list[dict[str, Any]] = []
    for post in posts:
        row = dict(post)
        row.setdefault("CampaignId", campaign_id)
        annotated.append(row)
    return annotated


def filter_conversions_for_campaign(
    conversions: list[dict[str, Any]],
    campaign_id: str,
    publisher_ids: set[str],
) -> list[dict[str, Any]]:
    filtered: list[dict[str, Any]] = []
    cid = str(campaign_id)
    for conversion in conversions:
        conversion_campaign = str(
            _first_present(conversion, "CampaignId", "campaignId", "campaign_id", default="")
        )
        publisher_id = str(
            _first_present(
                conversion,
                "PublisherId",
                "publisherId",
                "publisher_id",
                "PartnerId",
                "partnerId",
                default="",
            )
        )
        if conversion_campaign == cid or (not conversion_campaign and publisher_id in publisher_ids):
            filtered.append(conversion)
    return filtered