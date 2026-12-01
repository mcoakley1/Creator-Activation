# Campaign Qualification Dashboard

Streamlit dashboard for tracking **two CreatorIQ campaigns** and evaluating each creator against fixed reward qualification rules. The UI follows the same layout patterns as the [CreatorIQ ETL reference app](https://creatoriq-etl-4qpclxunlnyslk58ya9cnw.streamlit.app/): KPI cards, funnel and bar charts, filterable creator tables, and CSV export.

Designed for **up to 1,000 creators** across both campaigns by loading posts in bulk from `GET /api/v1/campaign/{id}/activity` instead of per-creator post calls.

## Qualification tracks

| Track | Requirement | Reward |
| --- | --- | --- |
| Always On Story | 10 posts + 10 links shared + 2 sales | $100 FF |
| YouTube Short | YouTube Short with affiliate link | $50 gift card |
| TikTok / Pinterest / IG | 1 in-feed post + 2 story frames + 3 linked posts (1 per post) | $50 gift card |

## Quick start

```bash
pip install -r requirements.txt
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
streamlit run app.py
```

Configure secrets:

```toml
[creatoriq]
api_key = "your_actual_api_key"
org_name = "your_organization_name"
campaign_id_1 = "1234567"
campaign_id_2 = "7654321"
```

Turn off **Demo mode** in the sidebar to load live data, then choose the two campaigns (or rely on `campaign_id_1` / `campaign_id_2`).

## CreatorIQ API endpoints

| Endpoint | Purpose |
| --- | --- |
| `GET /api/v1/campaigns` | List campaigns |
| `GET /api/v1/campaign/{id}/publishers` | Campaign creator roster |
| `GET /api/v1/campaign/{id}/activity` | Campaign posts / activity (bulk) |
| `GET /api/v1/conversions` | Sales and conversion counts |

Authentication uses the `api-key` header.

## Project structure

```
app.py
src/
  api/client.py
  metrics/qualification.py   # Per-creator qualification logic
  metrics/activation.py      # Shared date/quarter helpers
  data/qualification_demo.py # Two-campaign demo dataset (~160 creators)
tests/test_qualification.py
```

## Tests

```bash
python3 -m pytest tests/ -q
```

## License

MIT