"""Streamlit UI — course-style layout (pipeline cards + stage results + download),
adapted for Pakistan Jobs Briefing Desk (Scout → Librarian → Editor → Reviewer).
"""

from __future__ import annotations

import html
import time
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st

from src.agents.agents import (
    build_editor_chain,
    build_librarian_agent,
    build_rewrite_chain,
    build_reviewer_chain,
    build_scout_agent,
)
from src.pipelines.pipeline import (
    _last_text,
    _needs_revision,
    _with_rate_limit_retry,
)

OUTPUTS = Path(__file__).resolve().parent / "outputs"
MAX_REWRITE_ROUNDS = 2

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Pakistan Jobs Briefing Desk",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Custom CSS (similar structure to course example, different look) ──────────
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&family=IBM+Plex+Sans:wght@300;400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap');

html, body, [class*="css"] {
  font-family: 'IBM Plex Sans', sans-serif;
  color: #1a2332;
}

.stApp {
  background:
    radial-gradient(ellipse at 10% 0%, rgba(14, 116, 144, 0.08), transparent 45%),
    radial-gradient(ellipse at 90% 20%, rgba(180, 83, 9, 0.06), transparent 40%),
    linear-gradient(180deg, #f4f7fb 0%, #e8eef5 100%);
}

#MainMenu, footer, header { visibility: hidden; }
.block-container { padding: 1.5rem 2.5rem 3rem; max-width: 1180px; }

.hero {
  text-align: center;
  padding: 2.2rem 0 1.6rem;
}
.hero-eyebrow {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 0.72rem;
  letter-spacing: 0.22em;
  text-transform: uppercase;
  color: #0e7490;
  margin-bottom: 0.7rem;
}
.hero h1 {
  font-family: 'Fraunces', serif;
  font-size: clamp(2.1rem, 4.5vw, 3.4rem);
  font-weight: 700;
  line-height: 1.1;
  color: #0f172a;
  margin: 0 0 0.75rem;
}
.hero h1 span { color: #0e7490; }
.hero-sub {
  font-size: 1rem;
  font-weight: 300;
  color: #475569;
  max-width: 560px;
  margin: 0 auto;
  line-height: 1.6;
}

.divider {
  height: 1px;
  background: linear-gradient(90deg, transparent, rgba(14,116,144,0.35), transparent);
  margin: 1.4rem 0;
}

.stTextInput > div > div > input {
  background: #fff !important;
  border: 1px solid #cbd5e1 !important;
  border-radius: 10px !important;
  color: #0f172a !important;
  font-size: 1rem !important;
  padding: 0.75rem 1rem !important;
}
.stTextInput > div > div > input:focus {
  border-color: #0e7490 !important;
  box-shadow: 0 0 0 3px rgba(14,116,144,0.15) !important;
}
.stTextInput > label {
  font-family: 'IBM Plex Mono', monospace !important;
  font-size: 0.72rem !important;
  letter-spacing: 0.12em !important;
  text-transform: uppercase !important;
  color: #0e7490 !important;
}

.stButton > button {
  background: #0e7490 !important;
  color: #fff !important;
  font-family: 'IBM Plex Sans', sans-serif !important;
  font-weight: 600 !important;
  border: none !important;
  border-radius: 10px !important;
  padding: 0.75rem 1.5rem !important;
  box-shadow: 0 6px 18px rgba(14,116,144,0.22) !important;
}
.stButton > button:hover {
  background: #155e75 !important;
  transform: translateY(-1px);
}

.step-card {
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  padding: 1.1rem 1.25rem;
  margin-bottom: 0.85rem;
  position: relative;
  overflow: hidden;
  box-shadow: 0 2px 10px rgba(15,23,42,0.04);
}
.step-card.active {
  border-color: #0e7490;
  background: #f0f9fb;
}
.step-card.done {
  border-color: #16a34a;
  background: #f0fdf4;
}
.step-card::before {
  content: '';
  position: absolute;
  left: 0; top: 0; bottom: 0;
  width: 4px;
  background: #e2e8f0;
}
.step-card.active::before { background: #0e7490; }
.step-card.done::before { background: #16a34a; }

.step-header {
  display: flex;
  align-items: center;
  gap: 0.65rem;
  margin-bottom: 0.25rem;
}
.step-num {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 0.68rem;
  color: #0e7490;
  letter-spacing: 0.08em;
}
.step-title {
  font-family: 'Fraunces', serif;
  font-size: 1.02rem;
  font-weight: 600;
  color: #0f172a;
}
.step-status {
  margin-left: auto;
  font-family: 'IBM Plex Mono', monospace;
  font-size: 0.68rem;
  letter-spacing: 0.06em;
}
.status-waiting { color: #94a3b8; }
.status-running { color: #0e7490; }
.status-done { color: #16a34a; }
.step-desc {
  font-size: 0.86rem;
  color: #64748b;
  margin: 0;
}

.section-heading {
  font-family: 'Fraunces', serif;
  font-size: 1.35rem;
  font-weight: 700;
  color: #0f172a;
  margin: 1.5rem 0 0.8rem;
}

.result-panel {
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  padding: 1.2rem 1.4rem;
  margin: 0.6rem 0 1rem;
}
.result-panel-title {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 0.7rem;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: #0e7490;
  margin-bottom: 0.7rem;
  padding-bottom: 0.5rem;
  border-bottom: 1px solid #e2e8f0;
}
.result-content {
  font-size: 0.92rem;
  line-height: 1.7;
  color: #334155;
  white-space: pre-wrap;
}

.report-panel, .feedback-panel {
  background: #fff;
  border-radius: 16px;
  padding: 1.5rem 1.7rem;
  margin-top: 0.8rem;
  border: 1px solid #e2e8f0;
}
.report-panel { border-color: #99f6e4; }
.feedback-panel { border-color: #bbf7d0; }
.panel-label {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 0.7rem;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  margin-bottom: 0.9rem;
  padding-bottom: 0.5rem;
}
.panel-label.teal {
  color: #0e7490;
  border-bottom: 1px solid #ccfbf1;
}
.panel-label.green {
  color: #16a34a;
  border-bottom: 1px solid #bbf7d0;
}

.example-chip {
  display: inline-block;
  background: #fff;
  border: 1px solid #cbd5e1;
  border-radius: 999px;
  padding: 0.35rem 0.85rem;
  margin: 0.2rem 0.25rem 0.2rem 0;
  font-size: 0.82rem;
  color: #334155;
}
.try-label {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 0.68rem;
  letter-spacing: 0.12em;
  color: #64748b;
  margin-bottom: 0.4rem;
}
.notice {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 0.72rem;
  color: #64748b;
  text-align: center;
  margin-top: 2.5rem;
  letter-spacing: 0.06em;
}
.pipeline-label {
  font-family: 'IBM Plex Mono', monospace;
  font-size: 0.72rem;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: #0e7490;
  margin-bottom: 0.8rem;
}
</style>
""",
    unsafe_allow_html=True,
)


def step_card(num: str, title: str, state: str, desc: str = "") -> None:
    status_map = {
        "waiting": ("WAITING", "status-waiting"),
        "running": ("● RUNNING", "status-running"),
        "done": ("✓ DONE", "status-done"),
    }
    label, cls = status_map.get(state, ("", ""))
    card_cls = {"running": "active", "done": "done"}.get(state, "")
    desc_html = f'<p class="step-desc">{html.escape(desc)}</p>' if desc else ""
    st.markdown(
        f"""
<div class="step-card {card_cls}">
  <div class="step-header">
    <span class="step-num">{html.escape(num)}</span>
    <span class="step-title">{html.escape(title)}</span>
    <span class="step-status {cls}">{label}</span>
  </div>
  {desc_html}
</div>
""",
        unsafe_allow_html=True,
    )


def _escape_panel(text: str) -> str:
    return html.escape(text or "")


# ── Session state ─────────────────────────────────────────────────────────────
for key, default in (
    ("results", {}),
    ("running", False),
    ("done", False),
    ("error", None),
):
    if key not in st.session_state:
        st.session_state[key] = default

# ── Hero ──────────────────────────────────────────────────────────────────────
st.markdown(
    """
<div class="hero">
  <div class="hero-eyebrow">Multi-agent research · Pakistan</div>
  <h1>Jobs Briefing <span>Desk</span></h1>
  <p class="hero-sub">
    Scout searches, Librarian scrapes, Editor drafts, Reviewer scores —
    focused on Islamabad, Lahore, and Rawalpindi tech / AI hiring.
  </p>
</div>
<div class="divider"></div>
""",
    unsafe_allow_html=True,
)

# ── Layout: input left, pipeline right ────────────────────────────────────────
col_input, col_spacer, col_pipeline = st.columns([5, 0.4, 4])

with col_input:
    topic = st.text_input(
        "Research Topic",
        placeholder="e.g. Software and AI job market in Pakistan 2026",
        key="topic_input",
    )
    run_btn = st.button("Run Briefing Pipeline", use_container_width=True)

    st.markdown('<div class="try-label">TRY →</div>', unsafe_allow_html=True)
    examples = [
        "Software and AI job market in Pakistan 2026 (ISB / LHE / RWP)",
        "Fresh graduate software roles in Lahore and Islamabad",
        "Remote vs onsite tech hiring in Rawalpindi–Islamabad",
    ]
    for ex in examples:
        st.markdown(
            f'<span class="example-chip">{html.escape(ex)}</span>',
            unsafe_allow_html=True,
        )

with col_pipeline:
    st.markdown('<div class="pipeline-label">Pipeline</div>', unsafe_allow_html=True)
    r = st.session_state.results
    steps = ["scout", "librarian", "editor", "reviewer"]

    def step_state(step: str) -> str:
        if step in r:
            return "done"
        if st.session_state.running:
            for k in steps:
                if k not in r:
                    return "running" if k == step else "waiting"
        return "waiting"

    step_card("01", "Scout", step_state("scout"), "Web search (Tavily) across three cities")
    step_card("02", "Librarian", step_state("librarian"), "Scrapes 2–3 strongest URLs")
    step_card("03", "Editor", step_state("editor"), "Drafts the tri-city jobs briefing")
    step_card("04", "Reviewer", step_state("reviewer"), "Scores report · may request rewrite")

# ── Kick off run ──────────────────────────────────────────────────────────────
if run_btn:
    if not (topic or "").strip():
        st.warning("Please enter a research topic first.")
    else:
        st.session_state.results = {}
        st.session_state.running = True
        st.session_state.done = False
        st.session_state.error = None
        st.rerun()

# ── Execute pipeline stages (live) ────────────────────────────────────────────
if st.session_state.running and not st.session_state.done:
    results: dict[str, str] = {}
    topic_val = (st.session_state.topic_input or "").strip()

    try:
        with st.spinner("Scout is searching…"):
            scout = build_scout_agent()
            scout_out = _with_rate_limit_retry(
                "Scout",
                lambda: scout.invoke(
                    {
                        "messages": [
                            (
                                "user",
                                "Research this topic with focus on Islamabad, "
                                f"Lahore, and Rawalpindi:\n{topic_val}",
                            )
                        ]
                    }
                ),
            )
            results["scout"] = _last_text(scout_out)
            st.session_state.results = dict(results)

        time.sleep(6)

        with st.spinner("Librarian is scraping sources…"):
            librarian = build_librarian_agent()
            search_snip = results["scout"][:1500]
            lib_out = _with_rate_limit_retry(
                "Librarian",
                lambda: librarian.invoke(
                    {
                        "messages": [
                            (
                                "user",
                                "From these search results, pick 2–3 strongest URLs "
                                "and scrape them.\n\n"
                                f"Topic: {topic_val}\n\nSearch results:\n{search_snip}",
                            )
                        ]
                    }
                ),
            )
            results["librarian"] = _last_text(lib_out)
            st.session_state.results = dict(results)

        time.sleep(6)

        research_combined = (
            f"SEARCH RESULTS:\n{results['scout'][:2000]}\n\n"
            f"SCRAPED / DETAILED NOTES:\n{results['librarian'][:3000]}"
        )

        with st.spinner("Editor is drafting the briefing…"):
            editor = build_editor_chain()
            results["editor"] = _with_rate_limit_retry(
                "Editor",
                lambda: editor.invoke(
                    {"topic": topic_val, "research": research_combined}
                ),
            )
            st.session_state.results = dict(results)

        time.sleep(6)

        with st.spinner("Reviewer is scoring the report…"):
            reviewer = build_reviewer_chain()
            rewriter = build_rewrite_chain()
            feedback = _with_rate_limit_retry(
                "Reviewer",
                lambda: reviewer.invoke(
                    {"report": results["editor"], "research": research_combined}
                ),
            )

            rounds = 0
            while _needs_revision(feedback) and rounds < MAX_REWRITE_ROUNDS:
                rounds += 1
                with st.spinner(f"Editor rewrite round {rounds}…"):
                    results["editor"] = _with_rate_limit_retry(
                        f"Rewrite {rounds}",
                        lambda fb=feedback: rewriter.invoke(
                            {
                                "topic": topic_val,
                                "research": research_combined,
                                "report": results["editor"],
                                "feedback": fb,
                            }
                        ),
                    )
                    feedback = _with_rate_limit_retry(
                        f"Reviewer {rounds}",
                        lambda: reviewer.invoke(
                            {
                                "report": results["editor"],
                                "research": research_combined,
                            }
                        ),
                    )

            results["reviewer"] = feedback
            st.session_state.results = dict(results)

        # Persist like CLI pipeline
        OUTPUTS.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        body = (
            f"# Jobs Briefing\n\n"
            f"**Topic:** {topic_val}\n\n"
            f"{results['editor']}\n\n"
            f"---\n\n## Reviewer feedback\n\n{results['reviewer']}\n"
        )
        (OUTPUTS / f"report-{stamp}.md").write_text(body, encoding="utf-8")
        (OUTPUTS / "report.md").write_text(body, encoding="utf-8")
        results["download_body"] = body
        st.session_state.results = dict(results)

        st.session_state.running = False
        st.session_state.done = True
        st.rerun()

    except Exception as exc:  # noqa: BLE001
        st.session_state.running = False
        st.session_state.done = False
        st.session_state.error = str(exc)
        st.rerun()

if st.session_state.error:
    st.error(f"Pipeline error: {st.session_state.error}")

# ── Results ───────────────────────────────────────────────────────────────────
r = st.session_state.results
if r and not st.session_state.running:
    st.markdown('<div class="divider"></div>', unsafe_allow_html=True)
    st.markdown('<div class="section-heading">Results</div>', unsafe_allow_html=True)

    if "scout" in r:
        with st.expander("Search results (Scout)", expanded=False):
            st.markdown(
                f"""
<div class="result-panel">
  <div class="result-panel-title">Scout output</div>
  <div class="result-content">{_escape_panel(r["scout"])}</div>
</div>
""",
                unsafe_allow_html=True,
            )

    if "librarian" in r:
        with st.expander("Scraped content (Librarian)", expanded=False):
            st.markdown(
                f"""
<div class="result-panel">
  <div class="result-panel-title">Librarian output</div>
  <div class="result-content">{_escape_panel(r["librarian"])}</div>
</div>
""",
                unsafe_allow_html=True,
            )

    if "editor" in r:
        st.markdown(
            """
<div class="report-panel">
  <div class="panel-label teal">Final jobs briefing</div>
</div>
""",
            unsafe_allow_html=True,
        )
        st.markdown(r["editor"])

        download_data = r.get("download_body") or r["editor"]
        st.download_button(
            label="Download report (.md)",
            data=download_data,
            file_name=f"jobs_briefing_{int(time.time())}.md",
            mime="text/markdown",
            use_container_width=False,
        )

    if "reviewer" in r:
        st.markdown(
            """
<div class="feedback-panel">
  <div class="panel-label green">Reviewer feedback</div>
</div>
""",
            unsafe_allow_html=True,
        )
        st.markdown(r["reviewer"])

st.markdown(
    """
<div class="notice">
  Pakistan Jobs Briefing Desk · Scout → Librarian → Editor → Reviewer · Streamlit
</div>
""",
    unsafe_allow_html=True,
)
