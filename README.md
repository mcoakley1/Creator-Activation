# Creator-Activation

## Campaign qualification dashboard

Streamlit app for tracking **two CreatorIQ campaigns** and evaluating each creator against fixed reward qualification rules. The UI follows the same layout patterns as the [CreatorIQ ETL reference app](https://creatoriq-etl-4qpclxunlnyslk58ya9cnw.streamlit.app/): KPI cards, funnel and bar charts, filterable creator tables, and CSV export.

Designed for **up to 1,000 creators** across both campaigns by loading posts in bulk from `GET /api/v1/campaign/{id}/activity` instead of per-creator post calls.

### Qualification tracks

| Track | Requirement | Reward |
| --- | --- | --- |
| Always On Story | 10 posts + 10 links shared + 2 sales | $100 FF |
| YouTube Short | YouTube Short with affiliate link | $50 gift card |
| TikTok / Pinterest / IG | 1 in-feed post + 2 story frames + 3 linked posts (1 per post) | $50 gift card |

### Run the dashboard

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

### Tests

```bash
python3 -m pytest tests/ -q
```

---

## Import publishers onto a campaign

Save a CSV with a `PublisherId` column, then tell a Cursor agent the campaign id and attach the file:

> Import this list to campaign 2991466

The agent follows `.cursor/skills/import-campaign-publishers` and runs:

```bash
python3 scripts/import_campaign_publishers.py --campaign 2991466 --csv publishers.csv
```

The CreatorIQ API key stays in the environment (`CREATORIQ_API_KEY`, or the existing `Uploading` cloud secret). It is sent as the `x-api-key` header and is not stored in this repo.

Publishers already on the campaign are left in place. New publishers are added with status `Accepted` unless you pass `--status Invited`, `--status Selected`, or `--status Declined`. Add `--dry-run` to preview the change without assigning anyone.

---

## Project structure

```
app.py                         # Streamlit qualification dashboard
scripts/import_campaign_publishers.py
src/api/client.py              # ExchangeIQ client (dashboard)
src/metrics/qualification.py
src/data/qualification_demo.py
tests/
```

Dashboard auth uses Streamlit `api-key` header; the import script uses CRM `x-api-key` on `https://apis.creatoriq.com`.

## License

MIT