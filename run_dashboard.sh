#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

echo "=========================================="
echo " Campaign Qualification Dashboard — start"
echo "=========================================="
echo "Folder: $(pwd)"

if ! command -v python3 >/dev/null 2>&1; then
  echo "ERROR: python3 not found. Install Python from python.org"
  exit 1
fi

if [[ ! -d .venv ]]; then
  echo "Creating virtual environment (.venv)..."
  python3 -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate

echo "Installing dependencies..."
pip install -q -r requirements.txt

mkdir -p .streamlit
if [[ ! -f .streamlit/secrets.toml ]]; then
  echo "Creating .streamlit/secrets.toml — add your API key, then run this script again."
  cat > .streamlit/secrets.toml << 'EOF'
[creatoriq]
api_key = "PASTE_YOUR_API_KEY_HERE"
org_name = ""
EOF
  open -e .streamlit/secrets.toml 2>/dev/null || nano .streamlit/secrets.toml || true
  exit 0
fi

if grep -q "PASTE_YOUR_API_KEY_HERE\|your_api_key_here" .streamlit/secrets.toml 2>/dev/null; then
  echo "WARNING: Replace the placeholder API key in .streamlit/secrets.toml"
  open -e .streamlit/secrets.toml 2>/dev/null || nano .streamlit/secrets.toml || true
fi

echo ""
echo "Starting Streamlit — open http://localhost:8501 in your browser"
echo "Press Ctrl+C to stop."
echo ""

exec python3 -m streamlit run app.py