import json
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from research import (
    MODELS,
    InputError,
    ask,
    create_report,
    get_model,
    get_secret,
    public_report,
    study_materials,
)

st.set_page_config(page_title="Orbit · Research Studio", page_icon="📒", layout="wide")
load_dotenv()
UI = Path(__file__).parent / "ui"
state = st.session_state
state.setdefault("reports", {})
state.setdefault("response", None)


def respond():
    request = state.orbit.request
    response = {"token": request["token"]}
    state.response = response
    try:
        if request["action"] == "clear":
            state.reports.clear()
            return
        model = get_model(request["model"], request.get("key", ""))
        if request["action"] == "research":
            report = create_report(request, model)
            state.reports[report["id"]] = report
        else:
            report = state.reports[request["id"]]
        response["id"] = report["id"]
        if request["action"] == "chat":
            ask(report, request["question"], model)
        else:
            study_materials(report, request["sections"], model)
    except InputError as exc:
        response["error"] = str(exc)
    except Exception as exc:  # noqa: BLE001 - sanitize errors from provider-specific SDKs
        # Provider errors can contain credentials or document content.
        if getattr(exc, "status_code", None) in (402, 429):
            response["error"] = "Provider limit reached. Try another model in Settings."
        else:
            response["error"] = (
                "Request failed. Check your provider key and connection, then try again."
            )


st.html("""
<style>
header[data-testid="stHeader"], #MainMenu, footer {display:none}
[data-testid="stMainBlockContainer"] {padding:0;max-width:none}
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] {gap:0}
@font-face{font-family:Inter;src:url("app/static/inter.woff2");font-weight:100 900;font-display:swap}
@font-face{font-family:Jakarta;src:url("app/static/jakarta.woff2");font-weight:200 800;font-display:swap}
@font-face{font-family:Newsreader;src:url("app/static/newsreader.woff2");font-weight:200 800;font-display:swap}
@font-face{font-family:Newsreader;src:url("app/static/newsreader-italic.woff2");font-weight:200 800;font-style:italic;font-display:swap}
</style>
""")
studio = st.components.v2.component(
    "research_studio",
    html='<div id="studio"></div>',
    css=(UI / "studio.css").read_text(),
    js=(UI / "studio.js").read_text(),
)
studio(
    key="orbit",
    data={
        "art": {svg.stem: svg.read_text() for svg in (UI / "art").glob("*.svg")},
        "icons": json.loads((UI / "icons.json").read_text()),
        "lessons": [
            public_report(item)
            for item in json.loads((UI / "lessons.json").read_text())
        ],
        "models": {name: bool(get_secret(*keys)) for name, keys in MODELS.items()},
        "reports": [public_report(item) for item in state.reports.values()],
        "response": state.response,
    },
    on_request_change=respond,
)
