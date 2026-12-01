"""Streamlit dashboard for dual-campaign creator qualification tracking."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.api.client import CreatorIQAPIError, CreatorIQClient
from src.config import (
    campaigns_configured,
    config_sources,
    credentials_configured,
    get_campaign_display_names,
    get_creatoriq_credentials,
    get_default_campaign_ids,
    secrets_diagnostics,
    using_session_api_key,
)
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
def load_live_dual_campaign_data(
    api_key: str,
    org_name: str,
    base_url: str,
    campaign_id_1: str,
    campaign_id_2: str,
    display_name_1: str,
    display_name_2: str,
) -> list[tuple[str, str, list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]]:
    client = CreatorIQClient(api_key=api_key, org_name=org_name or None, base_url=base_url)
    bundles = client.load_dual_campaigns(campaign_id_1, campaign_id_2)
    labels = {campaign_id_1: display_name_1, campaign_id_2: display_name_2}
    relabeled: list[tuple[str, str, list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]] = []
    for campaign_id, name, publishers, posts, conversions in bundles:
        display = labels.get(campaign_id) or name
        relabeled.append((campaign_id, display, publishers, posts, conversions))
    return relabeled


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

    if "demo_mode" not in st.session_state:
        st.session_state.demo_mode = not credentials_configured()

    if st.sidebar.button("Use live CreatorIQ data", type="primary", use_container_width=True):
        st.session_state.demo_mode = False
        st.rerun()

    use_demo = st.sidebar.toggle(
        "Demo mode",
        key="demo_mode",
        help="Sample two campaigns with ~160 creators",
    )
    api_key, org_name, base_url = get_creatoriq_credentials()

    diag = secrets_diagnostics()
    if diag.get("exists") and not credentials_configured():
        st.sidebar.error(
            "Secrets file found but API key not loaded. Fix the file shown below and refresh the page."
        )
        st.sidebar.code(str(diag.get("path", "")), language=None)
        st.sidebar.caption(
            f"File exists: {diag.get('exists')} · Valid TOML: {diag.get('toml_valid')} · "
            f"Has api_key line: {diag.get('has_api_key_line')} · Has CRM base_url: {diag.get('has_base_url')}"
        )
        st.sidebar.markdown(
            "Expected contents:\n"
            "```toml\n[creatoriq]\n"
            'api_key = "..."\n'
            'base_url = "https://apis.creatoriq.com"\n'
            'org_name = "Wayfair"\n'
            "```"
        )
    default_1, default_2 = get_default_campaign_ids()

    if not use_demo:
        sources = config_sources()
        if credentials_configured() and campaigns_configured():
            if sources["secrets_file_api_key"] or sources["secrets_file_campaigns"]:
                st.sidebar.success("API key and campaigns loaded from `.streamlit/secrets.toml`.")
            else:
                st.sidebar.success("API key and campaigns loaded from Terminal environment variables.")
        elif credentials_configured():
            if using_session_api_key():
                st.sidebar.success("API key entered this session only (not saved to disk).")
            else:
                st.sidebar.success("API key loaded — campaigns 3014175 and 3012397.")
        else:
            st.sidebar.markdown("**CreatorIQ API key**")
            st.sidebar.caption("Optional: use hosted Secrets on Streamlit Cloud instead of any local file.")
            st.sidebar.text_input(
                "Paste API key (session only — not saved)",
                type="password",
                key="creatoriq_api_key",
                help="Key stays in memory for this browser session and is not written to secrets.toml.",
            )

    year = st.sidebar.selectbox("Year", options=list(range(CURRENT_YEAR - 2, CURRENT_YEAR + 2)), index=2)
    quarter = st.sidebar.selectbox(
        "Quarter",
        options=list(QUARTER_OPTIONS.keys()),
        format_func=lambda q: QUARTER_OPTIONS[q],
        index=((date.today().month - 1) // 3),
    )

    display_1, display_2 = get_campaign_display_names()
    campaign_id_1 = default_1
    campaign_id_2 = default_2

    if use_demo:
        campaign_options: dict[str, str] = {}
        for campaign in campaign_rows:
            cid, name = _campaign_name(campaign)
            if cid:
                campaign_options[f"{name} ({cid})"] = cid
        option_keys = list(campaign_options.keys())
        if len(option_keys) >= 2:
            selected_1 = st.sidebar.selectbox("Campaign 1", options=option_keys, index=0)
            remaining = [key for key in option_keys if key != selected_1] or option_keys
            selected_2 = st.sidebar.selectbox("Campaign 2", options=remaining, index=0)
            campaign_id_1 = campaign_options[selected_1]
            campaign_id_2 = campaign_options[selected_2]
    else:
        if campaigns_configured():
            st.sidebar.caption("**Locked campaigns** (from secrets — no catalog lookup)")
            st.sidebar.text(f"Campaign 1: {display_1 or '…'} ({campaign_id_1})")
            st.sidebar.text(f"Campaign 2: {display_2 or '…'} ({campaign_id_2})")
        else:
            st.sidebar.caption("Campaigns **3014175** and **3012397** (fixed for this dashboard).")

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
        "base_url": base_url,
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

    if settings["use_demo"]:
        bundles = [
            row
            for row in demo_bundles
            if row[0] in {settings["campaign_id_1"], settings["campaign_id_2"]}
        ] or demo_bundles
        st.info(
            "Demo mode is on (~160 sample creators). "
            "Click **Use live CreatorIQ data** in the sidebar, or turn **Demo mode** off."
        )
    else:
        if not credentials_configured():
            st.warning(
                "Live mode is on. Paste your API key in the **sidebar** under "
                "*Paste API key (session only — not saved)*, then click outside that box to refresh."
            )
            st.stop()

        if not campaigns_configured():
            st.error(
                "Set `campaign_id_1` and `campaign_id_2` in `.streamlit/secrets.toml`. "
                "Live mode only loads those two campaigns."
            )
            st.stop()

        try:
            display_1, display_2 = get_campaign_display_names()
            with st.spinner("Loading only your two campaigns (publishers, activity, conversions)…"):
                bundles = load_live_dual_campaign_data(
                    settings["api_key"],
                    settings["org_name"],
                    settings["base_url"],
                    settings["campaign_id_1"],
                    settings["campaign_id_2"],
                    display_1,
                    display_2,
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

        sorted_filtered = filtered.sort_values(
            ["any_qualified", "rewards_earned", "campaign_name"],
            ascending=[False, False, True],
        )
        st.dataframe(
            sorted_filtered[display_cols],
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
            campaign_df = pd.DataFrame(campaign_records)
            st.dataframe(
                campaign_df.sort_values(["any_qualified", "publisher_name"], ascending=[False, True])[display_cols],
                use_container_width=True,
                hide_index=True,
            )

    with st.expander("Qualification definitions & data sources"):
        st.markdown(
            """
            **CreatorIQ endpoints (live mode uses only your two campaign IDs)**
            - `GET /api/v1/campaign/{id}` — campaign title
            - `GET /api/v1/campaign/{id}/publishers` — creator roster per campaign
            - `GET /api/v1/campaign/{id}/activity` — posts/activity in bulk
            - `GET /api/v1/conversions?campaignId={id}` — sales for that campaign only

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