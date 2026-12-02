"""
Atlas Funding Scholarship Intelligence Dashboard (Streamlit entrypoint).

Renders the exact same studio UI as `app/server.py` (local run) inside Streamlit,
so the deployed app (Streamlit Community Cloud) looks identical to the local one.
All data is read from the SQLite DB and embedded into the page; the page's
`fetch('/api/...')` calls are answered from that embedded data.

The previous native-widget Streamlit UI is kept in `app/app_native.py`.
"""
import json
import sys
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.database import (
    init_db,
    get_dashboard_metrics,
    get_all_scholarships,
    get_scholarship_by_id,
    get_scholarship_history,
)
import importlib.util

# Load server.py by file path ("import app" would resolve to this very file)
_spec = importlib.util.spec_from_file_location(
    "atlas_studio_server", Path(__file__).resolve().parent / "server.py"
)
_studio = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_studio)
HTML_TEMPLATE = _studio.HTML_TEMPLATE

st.set_page_config(
    page_title="Atlas Funding | Scholarship Intelligence",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Remove Streamlit chrome/padding so the embedded UI fills the page
st.markdown(
    """
    <style>
        header[data-testid="stHeader"], footer, #MainMenu {display: none;}
        .block-container {padding: 0 !important; max-width: 100% !important;}
        iframe {border: none;}
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False)
def build_payload(_db_mtime: float) -> str:
    init_db()
    records = get_all_scholarships()
    payload = {
        "metrics": get_dashboard_metrics(),
        "scholarships": records,
        "items": {r["id"]: get_scholarship_by_id(r["id"]) for r in records},
        "history": {r["id"]: get_scholarship_history(r["id"]) for r in records},
    }
    # Escape "</" so the JSON can never terminate the <script> tag early
    return json.dumps(payload, default=str).replace("</", "<\\/")


def build_html(payload_json: str) -> str:
    shim = """
<script>
  const __DATA__ = %s;
  const __orig_fetch = window.fetch;
  window.fetch = function (url) {
    const u = new URL(url, 'http://local');
    const id = u.searchParams.get('id');
    let body = {};
    if (u.pathname === '/api/metrics') body = __DATA__.metrics;
    else if (u.pathname === '/api/scholarships') body = __DATA__.scholarships;
    else if (u.pathname === '/api/scholarship') body = __DATA__.items[id] || {};
    else if (u.pathname === '/api/history') body = __DATA__.history[id] || [];
    else return __orig_fetch.apply(this, arguments);
    return Promise.resolve({ ok: true, json: () => Promise.resolve(body) });
  };
</script>
""" % payload_json
    return HTML_TEMPLATE.replace("<head>", "<head>" + shim, 1)


from src.config import DB_PATH

mtime = Path(DB_PATH).stat().st_mtime if Path(DB_PATH).exists() else 0.0
components.html(build_html(build_payload(mtime)), height=1500, scrolling=True)
