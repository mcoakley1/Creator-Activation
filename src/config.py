"""Load CreatorIQ credentials from Streamlit secrets or environment variables."""

from __future__ import annotations

import os
from pathlib import Path

import streamlit as st

# Dashboard scope — only these two campaigns (change here if IDs change)
DEFAULT_CAMPAIGN_ID_1 = "3014175"
DEFAULT_CAMPAIGN_ID_2 = "3012397"
DEFAULT_BASE_URL = "https://apis.creatoriq.com"


def _secrets_file_path() -> Path:
    return Path(__file__).resolve().parent.parent / ".streamlit" / "secrets.toml"


def _load_toml_file() -> dict:
    path = _secrets_file_path()
    if not path.is_file():
        return {}
    try:
        import tomllib

        data = tomllib.loads(path.read_text(encoding="utf-8"))
        section = data.get("creatoriq")
        if isinstance(section, dict):
            return dict(section)
    except Exception:
        pass
    return {}


def secrets_diagnostics() -> dict[str, str | bool]:
    path = _secrets_file_path()
    text = ""
    if path.is_file():
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            text = ""
    return {
        "path": str(path),
        "exists": path.is_file(),
        "has_api_key_line": 'api_key = "' in text and 'api_key = ""' not in text,
        "has_base_url": "apis.creatoriq.com" in text,
        "toml_valid": bool(_load_toml_file()) if path.is_file() else False,
    }


def _creatoriq_toml() -> dict:
    try:
        section = st.secrets["creatoriq"]
        if isinstance(section, dict):
            return dict(section)
    except (KeyError, FileNotFoundError, AttributeError, TypeError):
        pass
    return _load_toml_file()


def _session_api_key() -> str:
    try:
        return str(st.session_state.get("creatoriq_api_key", "") or "").strip()
    except (AttributeError, RuntimeError):
        return ""


def get_creatoriq_credentials() -> tuple[str, str, str]:
    """API key, org name, and base URL from session > secrets.toml > environment."""
    toml = _creatoriq_toml()
    api_key = str(
        _session_api_key()
        or toml.get("api_key", "")
        or os.environ.get("CREATORIQ_API_KEY", "")
        or os.environ.get("Uploading", "")
        or ""
    ).strip()
    org_name = str(toml.get("org_name", "") or os.environ.get("CREATORIQ_ORG_NAME", "") or "").strip()
    base_url = str(
        toml.get("base_url", "")
        or os.environ.get("CREATORIQ_BASE_URL", "")
        or DEFAULT_BASE_URL
    ).strip()
    return api_key, org_name, base_url


def credentials_configured() -> bool:
    api_key, _, _ = get_creatoriq_credentials()
    return bool(api_key and api_key not in {"your_api_key_here", "PASTE_YOUR_API_KEY_HERE"})


def using_session_api_key() -> bool:
    return bool(_session_api_key())


def get_default_campaign_ids() -> tuple[str, str]:
    """Campaign ids from secrets/env, else built-in defaults for this dashboard."""
    toml = _creatoriq_toml()
    first = str(
        toml.get("campaign_id_1", "")
        or os.environ.get("CREATORIQ_CAMPAIGN_ID_1", "")
        or DEFAULT_CAMPAIGN_ID_1
    ).strip()
    second = str(
        toml.get("campaign_id_2", "")
        or os.environ.get("CREATORIQ_CAMPAIGN_ID_2", "")
        or DEFAULT_CAMPAIGN_ID_2
    ).strip()
    return first, second


def campaigns_configured() -> bool:
    first, second = get_default_campaign_ids()
    return bool(first and second and first != second)


def get_campaign_display_names() -> tuple[str, str]:
    toml = _creatoriq_toml()
    name_1 = str(toml.get("campaign_name_1", "") or "").strip()
    name_2 = str(toml.get("campaign_name_2", "") or "").strip()
    return name_1, name_2


def config_sources() -> dict[str, bool]:
    """Which inputs are populated (for sidebar status, never exposes secrets)."""
    toml = _creatoriq_toml()
    return {
        "secrets_file_api_key": bool(
            str(toml.get("api_key", "") or "").strip()
            and str(toml.get("api_key", "")).strip() not in {"your_api_key_here", "PASTE_YOUR_API_KEY_HERE"}
        ),
        "env_api_key": bool(
            os.environ.get("CREATORIQ_API_KEY", "").strip() or os.environ.get("Uploading", "").strip()
        ),
        "secrets_file_campaigns": bool(
            str(toml.get("campaign_id_1", "") or "").strip() and str(toml.get("campaign_id_2", "") or "").strip()
        ),
        "env_campaigns": bool(
            os.environ.get("CREATORIQ_CAMPAIGN_ID_1", "").strip()
            and os.environ.get("CREATORIQ_CAMPAIGN_ID_2", "").strip()
        ),
    }