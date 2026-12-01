# Fix secrets without Terminal

1. In Finder press **⌘ + Shift + G**
2. Paste: `~/Campaign-Qualification-Dashboard/.streamlit`
3. Open `secrets.toml` in TextEdit (Format → Make Plain Text)
4. Paste exactly:

```toml
[creatoriq]
api_key = "YOUR_KEY"
base_url = "https://apis.creatoriq.com"
org_name = "Wayfair"
```

5. Save, then run Streamlit **from this same folder**:

```bash
cd ~/Campaign-Qualification-Dashboard
python3 -m streamlit run app.py
```

If you use a different folder name (e.g. `Creator-Activation-cursor-...`), put `.streamlit/secrets.toml` in **that** folder instead — Streamlit reads secrets next to `app.py`.