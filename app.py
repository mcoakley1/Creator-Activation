"""Streamlit dashboard for dual-campaign creator qualification tracking."""

from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.api.client import CreatorIQAPIError, CreatorIQClient
from src.config import credentials_configured, get_creatoriq_credentials, get_default_campaign_ids
from src.data.qualification_demo import generate_dual_campaign_demo_data
from src.metrics.activation import get_quarter_date_range, quarter_label
from src.metrics.qualification import (
    ALWAYS_ON_STORY,
    MULTI_PLATFORM,
    TRACKS,
    YOUTUBE_SHORT,
    build_dual_campaign_summary,
)

st.set_page_config(
    page_title="Campaign Qualification Dashboard",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded",
)

CURRENT_YEAR = date.today().year
QUARTER_OPTIONS = {1: "Q1 (Jan–Mar)", 2: "Q2 (Apr–Jun)", 3: "Q3 (Jul–Sep)", 4: "Q4 (Oct–Dec)"}


def _metric_card(label: str, value: str | int | float, help_text: str = "") -> None:
    st.metric(label=label, value=value, help=help_text)


def _campaign_name(campaign: dict[str, Any]) -> tuple[str, str]:
    campaign_id = str(campaign.get("CampaignId") or campaign.get("id") or campaign.get("Id") or "")
    name = str(
        campaign.get("CampaignName") or campaign.get("name") or campaign.get("Name") or f"Campaign {campaign_id}"
    )
    return campaign_id, name


@st.cache_data(show_spinner=False, ttl=300)
def load_live_campaigns(api_key: str, org_name: str) -> list[dict[str, Any]]:
    client = CreatorIQClient(api_key=api_key, org_name=org_name or None)
    return client.get_campaigns()


@st.cache_data(show_spinner=False, ttl=300)
def load_live_dual_campaign_data(
    api_key: str,
    org_name: str,
    campaign_id_1: str,
    campaign_id_2: str,
) -> list[tuple[str, str, list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]]:
    client = CreatorIQClient(api_key=api_key, org_name=org_name or None)
    bundles: list[tuple[str, str, list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]] = []
    campaigns = {cid: cname for cid, cname in ( _campaign_name(row) for row in client.get_campaigns())}

    for campaign_id in (campaign_id_1, campaign_id_2):
        publishers, posts, conversions = client.load_campaign_qualification_data(campaign_id)
        name = campaigns.get(campaign_id, f"Campaign {campaign_id}")
        bundles.append((campaign_id, name, publishers, posts, conversions))
    return bundles


@st.cache_data(show_spinner=False)
def load_demo_dual_campaign_data(year: int, quarter: int):
    return generate_dual_campaign_demo_data(year, quarter, creators_per_campaign=80)


def _qualification_funnel(summary) -> go.Figure:
    stages = [
        "Creators in program",
        f"Qualified — {ALWAYS_ON_STORY.reward}",
        f"Qualified — {YOUTUBE_SHORT.reward}",
        f"Qualified — {MULTI_PLATFORM.reward}",
        "Any track qualified",
    ]
    values = [
        summary.total_creators,
        summary.qualified_always_on,
        summary.qualified_youtube_short,
        summary.qualified_multi_platform,
        summary.any_qualified,
    ]
    fig = go.Figure(go.Funnel(y=stages, x=values, textinfo="value+percent initial"))
    fig.update_layout(margin=dict(l=20, r=20, t=30, b=20), height=380)
    return fig


def _qualification_mix_chart(records: list[dict[str, Any]]) -> go.Figure:
    df = pd.DataFrame(records)
    if df.empty:
        return px.bar(title="No creator data")

    labels = [track.name for track in TRACKS]
    counts = [
        int(df["always_on_qualified"].sum()),
        int(df["youtube_short_qualified"].sum()),
        int(df["multi_platform_qualified"].sum()),
    ]
    chart_df = pd.DataFrame({"track": labels, "qualified_creators": counts})
    fig = px.bar(
        chart_df,
        x="track",
        y="qualified_creators",
        color="track",
        labels={"track": "Qualification track", "qualified_creators": "Qualified creators"},
    )
    fig.update_layout(showlegend=False, margin=dict(l=20, r=20, t=30, b=20), height=360)
    return fig


def _campaign_split_chart(records: list[dict[str, Any]]) -> go.Figure:
    df = pd.DataFrame(records)
    if df.empty:
        return px.pie(title="No campaign data")
    grouped = (
        df.groupby("campaign_name", as_index=False)
        .agg(
            creators=("publisher_id", "count"),
            qualified=("any_qualified", "sum"),
        )
        .rename(columns={"campaign_name": "Campaign"})
    )
    fig = px.bar(
        grouped,
        x="Campaign",
        y=["creators", "qualified"],
        barmode="group",
        labels={"value": "Count", "variable": "Metric"},
    )
    fig.update_layout(margin=dict(l=20, r=20, t=30, b=20), height=360)
    return fig


def render_sidebar(campaign_rows: list[dict[str, Any]]) -> dict[str, Any]:
    st.sidebar.header("Settings")

    use_demo = st.sidebar.toggle("Demo mode", value=True, help="Sample two campaigns with ~160 creators")
    api_key, org_name = get_creatoriq_credentials()
    default_1, default_2 = get_default_campaign_ids()

    if not use_demo:
        if credentials_configured():
            st.sidebar.success("CreatorIQ credentials loaded from secrets.")
        else:
            st.sidebar.warning(
                "Add your API key to `.streamlit/secrets.toml` (see `.streamlit/secrets.toml.example`)."
            )

    year = st.sidebar.selectbox("Year", options=list(range(CURRENT_YEAR - 2, CURRENT_YEAR + 2)), index=2)
    quarter = st.sidebar.selectbox(
        "Quarter",
        options=list(QUARTER_OPTIONS.keys()),
        format_func=lambda q: QUARTER_OPTIONS[q],
        index=((date.today().month - 1) // 3),
    )

    campaign_options: dict[str, str] = {}
    for campaign in campaign_rows:
        cid, name = _campaign_name(campaign)
        if cid:
            campaign_options[f"{name} ({cid})"] = cid

    if len(campaign_options) < 2 and not use_demo:
        st.sidebar.info("Load live campaigns by turning off demo mode with valid API credentials.")

    option_keys = list(campaign_options.keys())
    campaign_id_1 = default_1
    campaign_id_2 = default_2

    if len(option_keys) >= 2:
        idx_1 = next((i for i, key in enumerate(option_keys) if campaign_options[key] == default_1), 0)
        idx_2 = next(
            (i for i, key in enumerate(option_keys) if campaign_options[key] == default_2),
            1 if len(option_keys) > 1 else 0,
        )
        selected_1 = st.sidebar.selectbox("Campaign 1", options=option_keys, index=min(idx_1, len(option_keys) - 1))
        remaining = [key for key in option_keys if key != selected_1] or option_keys
        idx_2_in_remaining = next(
            (i for i, key in enumerate(remaining) if campaign_options[key] == default_2),
            min(1, len(remaining) - 1),
        )
        selected_2 = st.sidebar.selectbox(
            "Campaign 2",
            options=remaining,
            index=min(idx_2_in_remaining, len(remaining) - 1),
        )
        campaign_id_1 = campaign_options[selected_1]
        campaign_id_2 = campaign_options[selected_2]

    st.sidebar.markdown("---")
    st.sidebar.markdown(
        """
        **Qualification tracks**
        - **Always On Story** — 10 posts, 10 links shared, 2 sales → **$100 FF**
        - **YouTube Short** — Short with affiliate link → **$50 gift card**
        - **TikTok / Pinterest / IG** — 1 in-feed, 2 story frames, 3 linked posts → **$50 gift card**
        """
    )

    return {
        "use_demo": use_demo,
        "api_key": api_key,
        "org_name": org_name,
        "year": year,
        "quarter": quarter,
        "campaign_id_1": campaign_id_1,
        "campaign_id_2": campaign_id_2,
    }


def render_campaign_panel(records: list[dict[str, Any]], campaign_name: str) -> None:
    df = pd.DataFrame(records)
    if df.empty:
        st.info("No creators found for this campaign.")
        return

    cols = st.columns(5)
    cols[0].metric("Creators", len(df))
    cols[1].metric(f"{ALWAYS_ON_STORY.reward} qualified", int(df["always_on_qualified"].sum()))
    cols[2].metric(f"{YOUTUBE_SHORT.reward} qualified", int(df["youtube_short_qualified"].sum()))
    cols[3].metric(f"{MULTI_PLATFORM.reward} qualified", int(df["multi_platform_qualified"].sum()))
    cols[4].metric("Any reward", int(df["any_qualified"].sum()))
    st.caption(campaign_name)


def main() -> None:
    demo_bundles, demo_campaign_rows = load_demo_dual_campaign_data(CURRENT_YEAR, ((date.today().month - 1) // 3) + 1)
    settings = render_sidebar(demo_campaign_rows)

    st.title("Campaign Qualification Dashboard")
    st.caption(
        "Track two CreatorIQ campaigns and evaluate each creator against story, YouTube Short, "
        "and multi-platform gift card qualification rules."
    )

    bundles: list[tuple[str, str, list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]] = []
    campaign_rows = demo_campaign_rows

    if settings["use_demo"]:
        bundles = demo_bundles
        st.info(
            "Demo mode is on with two sample campaigns (~160 creators). "
            "Configure `.streamlit/secrets.toml` and turn off demo mode for live CreatorIQ data."
        )
    else:
        if not credentials_configured():
            st.warning("CreatorIQ credentials are not configured. Enable demo mode or add secrets.")
            st.stop()

        if not settings["campaign_id_1"] or not settings["campaign_id_2"]:
            st.error("Select two campaigns in the sidebar, or set `campaign_id_1` and `campaign_id_2` in secrets.")
            st.stop()

        try:
            with st.spinner("Loading campaign publishers, posts, and conversions…"):
                campaign_rows = load_live_campaigns(settings["api_key"], settings["org_name"])
                bundles = load_live_dual_campaign_data(
                    settings["api_key"],
                    settings["org_name"],
                    settings["campaign_id_1"],
                    settings["campaign_id_2"],
                )
        except CreatorIQAPIError as exc:
            st.error(f"CreatorIQ API error: {exc}")
            st.stop()

    bundles = [
        row
        for row in bundles
        if row[0] in {settings["campaign_id_1"], settings["campaign_id_2"]}
    ] or bundles

    summary = build_dual_campaign_summary(bundles, settings["year"], settings["quarter"])
    records = summary.creator_records

    st.subheader(quarter_label(settings["year"], settings["quarter"]))
    start, end = get_quarter_date_range(settings["year"], settings["quarter"])
    st.caption(
        f"Reporting period: {start.isoformat()} to {end.isoformat()} · "
        f"Campaigns: {', '.join(summary.campaign_ids)} · Up to {summary.total_creators:,} creators loaded"
    )

    top = st.columns(6)
    top[0].metric("Total creators", f"{summary.total_creators:,}")
    top[1].metric(ALWAYS_ON_STORY.reward, summary.qualified_always_on)
    top[2].metric(YOUTUBE_SHORT.reward, summary.qualified_youtube_short)
    top[3].metric(MULTI_PLATFORM.reward, summary.qualified_multi_platform)
    top[4].metric("Any qualified", summary.any_qualified)
    top[5].metric(
        "Qualification rate",
        f"{(summary.any_qualified / summary.total_creators * 100):.1f}%" if summary.total_creators else "0.0%",
    )

    chart_left, chart_right = st.columns(2)
    with chart_left:
        st.plotly_chart(_qualification_funnel(summary), use_container_width=True)
    with chart_right:
        st.plotly_chart(_qualification_mix_chart(records), use_container_width=True)

    st.plotly_chart(_campaign_split_chart(records), use_container_width=True)

    tab_all, tab_c1, tab_c2 = st.tabs(["All creators", "Campaign 1 detail", "Campaign 2 detail"])

    display_cols = [
        "campaign_name",
        "publisher_name",
        "username",
        "social_network",
        "posts",
        "links_shared",
        "sales",
        "always_on_progress",
        "always_on_qualified",
        "youtube_short_qualified",
        "multi_platform_progress",
        "multi_platform_qualified",
        "rewards_earned",
        "last_post_date",
    ]

    detail_df = pd.DataFrame(records)
    if detail_df.empty:
        st.info("No creator records found for the selected campaigns and period.")
        return

    with tab_all:
        st.subheader("Creator qualification detail")
        qualification_filter = st.multiselect(
            "Show creators qualified for",
            options=["Always On ($100)", "YouTube Short ($50)", "Multi-platform ($50)", "Not yet qualified"],
            default=["Always On ($100)", "YouTube Short ($50)", "Multi-platform ($50)", "Not yet qualified"],
        )
        campaign_filter = st.multiselect(
            "Campaign",
            options=sorted(detail_df["campaign_name"].unique()),
            default=list(sorted(detail_df["campaign_name"].unique())),
        )
        search = st.text_input("Search creator name or username", "")

        filtered = detail_df[detail_df["campaign_name"].isin(campaign_filter)]
        if search.strip():
            needle = search.strip().lower()
            filtered = filtered[
                filtered["publisher_name"].str.lower().str.contains(needle, na=False)
                | filtered["username"].str.lower().str.contains(needle, na=False)
            ]

        mask = pd.Series(False, index=filtered.index)
        if "Always On ($100)" in qualification_filter:
            mask |= filtered["always_on_qualified"]
        if "YouTube Short ($50)" in qualification_filter:
            mask |= filtered["youtube_short_qualified"]
        if "Multi-platform ($50)" in qualification_filter:
            mask |= filtered["multi_platform_qualified"]
        if "Not yet qualified" in qualification_filter:
            mask |= ~filtered["any_qualified"]
        filtered = filtered[mask]

        st.dataframe(
            filtered[display_cols].sort_values(
                ["any_qualified", "rewards_earned", "campaign_name"],
                ascending=[False, False, True],
            ),
            use_container_width=True,
            hide_index=True,
        )

        csv = filtered.to_csv(index=False).encode("utf-8")
        st.download_button(
            "Download filtered CSV",
            data=csv,
            file_name=f"campaign_qualification_{settings['year']}_Q{settings['quarter']}.csv",
            mime="text/csv",
        )

    campaign_names = sorted(detail_df["campaign_name"].unique())
    panels = [tab_c1, tab_c2]
    for index, tab in enumerate(panels):
        campaign_name = campaign_names[index] if index < len(campaign_names) else None
        if not campaign_name:
            continue
        with tab:
            campaign_records = [row for row in records if row["campaign_name"] == campaign_name]
            render_campaign_panel(campaign_records, campaign_name)
            st.dataframe(
                pd.DataFrame(campaign_records)[display_cols].sort_values(["any_qualified", "publisher_name"], ascending=[False, True]),
                use_container_width=True,
                hide_index=True,
            )

    with st.expander("Qualification definitions & data sources"):
        st.markdown(
            """
            **CreatorIQ endpoints**
            - `GET /api/v1/campaigns`
            - `GET /api/v1/campaign/{id}/publishers` — full creator roster per campaign (designed for 1,000+ creators)
            - `GET /api/v1/campaign/{id}/activity` — campaign posts/activity in bulk (avoids per-creator post calls)
            - `GET /api/v1/conversions` — sales/conversion counts per publisher

            **How each track is evaluated (per creator, within the selected quarter)**
            - *Always On Story ($100 FF)* — at least 10 posts, 10 posts with affiliate links, and 2 sales/conversions
            - *YouTube Short ($50)* — at least one YouTube Short with an affiliate link
            - *Multi-platform ($50)* — on TikTok, Pinterest, or Instagram: ≥1 linked in-feed post, ≥2 linked story frames,
              and ≥3 linked posts total (one link per qualifying post)

            Posts are classified using CreatorIQ `PostType`, `SocialNetwork`, link fields (`LinkId`, `RequirementLinked`),
            and conversion fields (`Conversions`, `Orders`, `Revenue`).
            """
        )


if __name__ == "__main__":
    main()