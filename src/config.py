"""Load CreatorIQ credentials from Streamlit secrets."""

from __future__ import annotations

import streamlit as st


def get_creatoriq_credentials() -> tuple[str, str]:
    """Return API key and org name from st.secrets, or empty strings if not configured."""
    try:
        creatoriq = st.secrets["creatoriq"]
        api_key = str(creatoriq.get("api_key", "") or "")
        org_name = str(creatoriq.get("org_name", "") or "")
        return api_key, org_name
    except (KeyError, FileNotFoundError, AttributeError):
        return "", ""


def credentials_configured() -> bool:
    api_key, _ = get_creatoriq_credentials()
    return bool(api_key and api_key != "your_api_key_here")


def get_default_campaign_ids() -> tuple[str, str]:
    """Fixed campaign ids from Streamlit secrets (required for live mode)."""
    try:
        creatoriq = st.secrets["creatoriq"]
        first = str(creatoriq.get("campaign_id_1", "") or "").strip()
        second = str(creatoriq.get("campaign_id_2", "") or "").strip()
        return first, second
    except (KeyError, FileNotFoundError, AttributeError):
        return "", ""


def campaigns_configured() -> bool:
    first, second = get_default_campaign_ids()
    return bool(first and second and first != second)


def get_campaign_display_names() -> tuple[str, str]:
    """Optional friendly labels when CreatorIQ campaign title is not needed in the UI."""
    try:
        creatoriq = st.secrets["creatoriq"]
        name_1 = str(creatoriq.get("campaign_name_1", "") or "").strip()
        name_2 = str(creatoriq.get("campaign_name_2", "") or "").strip()
        return name_1, name_2
    except (KeyError, FileNotFoundError, AttributeError):
        return "", ""
