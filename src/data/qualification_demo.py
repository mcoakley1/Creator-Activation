"""Demo data for the dual-campaign qualification dashboard."""

from __future__ import annotations

import random
from datetime import date, timedelta
from typing import Any

from src.metrics.qualification import attach_campaign_to_posts


def _quarter_months(year: int, quarter: int) -> list[date]:
    start_month = (quarter - 1) * 3 + 1
    return [date(year, start_month + offset, 10) for offset in range(3)]


def _rng(seed: int) -> random.Random:
    return random.Random(seed)


def _story_posts(
    rng: random.Random,
    publisher_id: int,
    count: int,
    months: list[date],
    *,
    network: str = "Instagram",
    linked: bool = True,
) -> list[dict[str, Any]]:
    posts: list[dict[str, Any]] = []
    for index in range(count):
        posts.append(
            {
                "PublisherId": publisher_id,
                "DateSubmitted": (months[index % len(months)] + timedelta(days=index)).isoformat(),
                "PostType": "Story",
                "SocialNetwork": network,
                "LinkId": f"LNK-{publisher_id}-S{index}" if linked else None,
                "RequirementLinked": linked,
            }
        )
    return posts


def _feed_posts(
    rng: random.Random,
    publisher_id: int,
    count: int,
    months: list[date],
    *,
    network: str = "Instagram",
    linked: bool = True,
    post_type: str = "Post",
) -> list[dict[str, Any]]:
    posts: list[dict[str, Any]] = []
    for index in range(count):
        posts.append(
            {
                "PublisherId": publisher_id,
                "DateSubmitted": (months[index % len(months)] + timedelta(days=index + 2)).isoformat(),
                "PostType": post_type,
                "SocialNetwork": network,
                "LinkId": f"LNK-{publisher_id}-F{index}" if linked else None,
                "RequirementLinked": linked,
            }
        )
    return posts


def generate_dual_campaign_demo_data(
    year: int,
    quarter: int,
    *,
    creators_per_campaign: int = 80,
) -> tuple[
    list[tuple[str, str, list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]],
    list[dict[str, Any]],
]:
    months = _quarter_months(year, quarter)
    rng = _rng(year * 10 + quarter)

    campaigns = [
        ("88001", "Always On Story — Core"),
        ("88002", "Gift Card Tracks — Social"),
    ]

    bundles: list[
        tuple[str, str, list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]
    ] = []

    for campaign_index, (campaign_id, campaign_name) in enumerate(campaigns):
        publishers: list[dict[str, Any]] = []
        posts: list[dict[str, Any]] = []
        conversions: list[dict[str, Any]] = []
        base_id = 20_000 + campaign_index * 10_000

        for offset in range(creators_per_campaign):
            publisher_id = base_id + offset
            network = rng.choice(["Instagram", "TikTok", "YouTube", "Pinterest"])
            publishers.append(
                {
                    "PublisherId": publisher_id,
                    "PublisherName": f"Creator {publisher_id}",
                    "UserName": f"creator_{publisher_id}",
                    "SocialNetwork": network,
                    "Status": "Accepted",
                    "Verified": rng.random() > 0.35,
                }
            )

            bucket = offset % 10
            if bucket == 0:
                posts.extend(_feed_posts(rng, publisher_id, 10, months, linked=True))
                posts.extend(_story_posts(rng, publisher_id, 10, months, linked=True))
                conversions.append(
                    {
                        "PublisherId": publisher_id,
                        "DateSubmitted": months[1].isoformat(),
                        "Conversions": 3,
                        "Revenue": 240.0,
                    }
                )
            elif bucket == 1:
                posts.append(
                    {
                        "PublisherId": publisher_id,
                        "DateSubmitted": months[0].isoformat(),
                        "PostType": "Short",
                        "SocialNetwork": "YouTube",
                        "LinkId": f"LNK-{publisher_id}-YT",
                        "RequirementLinked": True,
                        "Duration": 45,
                    }
                )
            elif bucket == 2:
                posts.extend(
                    _feed_posts(rng, publisher_id, 1, months, network="TikTok", linked=True, post_type="Video")
                )
                posts.extend(_story_posts(rng, publisher_id, 2, months, network="Instagram", linked=True))
                posts.append(
                    {
                        "PublisherId": publisher_id,
                        "DateSubmitted": months[2].isoformat(),
                        "PostType": "Pin",
                        "SocialNetwork": "Pinterest",
                        "LinkId": f"LNK-{publisher_id}-PIN",
                        "RequirementLinked": True,
                    }
                )
            elif bucket == 3:
                posts.extend(_feed_posts(rng, publisher_id, rng.randint(2, 6), months, linked=rng.random() > 0.4))
                if rng.random() > 0.7:
                    conversions.append(
                        {
                            "PublisherId": publisher_id,
                            "DateSubmitted": months[0].isoformat(),
                            "Conversions": 1,
                            "Revenue": 55.0,
                        }
                    )
            else:
                posts.extend(_feed_posts(rng, publisher_id, rng.randint(0, 3), months, linked=False))

        posts = attach_campaign_to_posts(posts, campaign_id)
        bundles.append((campaign_id, campaign_name, publishers, posts, conversions))

    campaign_rows = [
        {"CampaignId": campaign_id, "CampaignName": campaign_name, "CampaignStatus": "Active"}
        for campaign_id, campaign_name in campaigns
    ]
    return bundles, campaign_rows