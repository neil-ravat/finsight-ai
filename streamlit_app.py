"""Local research workspace. All evidence and calculations come through FastAPI."""

import json
from pathlib import Path

import httpx
import streamlit as st

from finsight.config import get_settings
from finsight.facts import FinancialFact
from finsight.research import ResearchAnswer, ResearchRequest
from finsight.ui import context_html, render_answer, render_coverage

API_URL = get_settings().api_base_url
EXAMPLES = [
    "Apple revenue in 2026",
    "Apple revenue growth from 2025 to 2026",
    "Apple net profit margin in 2026",
    "Why did iPhone net sales increase in 2026?",
    "Where does Apple rely on outsourced manufacturing?",
    "How can restrictions on international trade harm Apple's business?",
]


@st.cache_data(ttl=60, show_spinner=False)
def filing_context(api_url):
    """Use one indexed hit for context, never infer a filing from the calendar year."""
    response = httpx.post(
        f"{api_url}/search",
        json={"query": "business", "backend": "keyword", "limit": 1},
        timeout=10,
    )
    response.raise_for_status()
    hits = response.json()
    return hits[0] if hits else None


def choose_example():
    if st.session_state.example:
        st.session_state.question = st.session_state.example


st.set_page_config(page_title="FinSight AI | Apple research", page_icon="F", layout="wide")
st.html(f"<style>{Path(__file__).with_name('assets').joinpath('research.css').read_text()}</style>")
st.markdown(
    '<div class="fs-masthead"><div class="fs-brand"><span class="fs-mark">F</span>'
    'FinSight <span class="fs-brand-ai">AI</span></div>'
    '<span class="fs-environment">Local research workspace</span></div>',
    unsafe_allow_html=True,
)

try:
    response = httpx.get(f"{API_URL}/health", timeout=3)
    response.raise_for_status()
    health = response.json()
except (httpx.HTTPError, ValueError):
    st.error("The research API is unavailable. Start the API using the README instructions.")
    st.stop()

try:
    context = filing_context(API_URL)
    header = context_html(context)
except (httpx.HTTPError, ValueError, KeyError, TypeError):
    context = None
    header = context_html(None)
st.markdown(header, unsafe_allow_html=True)
if not all(health.get("artifacts_present", {}).values()):
    st.warning("Some research data is missing. Run the preparation command in the README.")

research_tab, coverage_tab = st.tabs(["Research", "Data coverage"])
with research_tab:
    heading, examples = st.columns([1, 1], vertical_alignment="bottom")
    with heading:
        st.subheader("Research Apple")
        st.caption("Ask about financial results or evidence in the indexed filing.")
    with examples:
        st.selectbox(
            "Example question",
            EXAMPLES,
            index=None,
            placeholder="Try a research question…",
            key="example",
            on_change=choose_example,
        )
    if "question" not in st.session_state:
        st.session_state.question = EXAMPLES[0]
    with st.form("research", border=False):
        question = st.text_area(
            "Research question",
            key="question",
            max_chars=2000,
            height=84,
            placeholder="Ask about Apple's annual results, risks, or operations…",
        )
        search_column, options_column, submit_column = st.columns([1.2, 2.5, 1])
        with search_column:
            backend = st.selectbox(
                "Filing search",
                ["Keyword", "Semantic"],
                key="backend",
                help="Keyword is the default. Semantic search can miss evidence.",
                label_visibility="collapsed",
            )
        with options_column:
            with st.expander("Research options"):
                cutoff = st.date_input(
                    "Latest permitted filing date",
                    value=None,
                    key="cutoff",
                    help="Optional. Filters by filing date, not the reporting period."
                    " Leave blank for all available filing dates.",
                )
                use_llm = st.checkbox(
                    "AI-assisted excerpt selection",
                    key="use_llm",
                    disabled=not health.get("llm_configured", False),
                    help="Optional provider. Financial calculations always remain deterministic.",
                )
                if not health.get("llm_configured", False):
                    st.caption("AI selection is not configured. Local research remains available.")
        with submit_column:
            submitted = st.form_submit_button("Research", type="primary", width="stretch")

    if submitted:
        st.session_state.pop("answer", None)
        st.session_state.pop("submitted_request", None)
        if len(question.strip()) < 3:
            st.error("Enter a question with at least 3 non-space characters.")
        else:
            request = ResearchRequest(
                question=question.strip(),
                backend=backend.lower(),
                use_llm=use_llm and health.get("llm_configured", False),
                as_of=cutoff,
            ).model_dump(mode="json")
            with st.spinner("Checking financial facts and filing evidence…"):
                try:
                    response = httpx.post(f"{API_URL}/ask", json=request, timeout=90)
                    response.raise_for_status()
                    answer = ResearchAnswer.model_validate(response.json())
                    # The answer envelope permits dict facts; validate those before rendering money.
                    for fact in answer.facts:
                        FinancialFact.model_validate(fact)
                    st.session_state.answer = answer.model_dump(mode="json")
                    st.session_state.submitted_request = request
                except httpx.TimeoutException:
                    st.error(
                        "The research request timed out. Try again or use Keyword filing search."
                    )
                except httpx.HTTPStatusError as exc:
                    if exc.response.status_code == 422:
                        st.error(
                            "The API rejected these inputs. Check the question and filing date."
                        )
                    else:
                        st.error(
                            "The research service could not complete the request."
                            " Check the API terminal and try again."
                        )
                except httpx.HTTPError:
                    st.error(
                        "The research API connection failed. Check that it is running and retry."
                    )
                except (ValueError, TypeError):
                    st.error(
                        "The API returned an invalid research response. No result was displayed."
                    )

    if result := st.session_state.get("answer"):
        render_answer(result, st.session_state.submitted_request, context)
        st.download_button(
            "Export answer & evidence (JSON)",
            json.dumps(result, indent=2),
            file_name="finsight-answer.json",
            mime="application/json",
            help="Includes original decimal strings, source links, and calculation operands.",
        )
    else:
        st.markdown(
            '<div class="fs-empty"><h3>Start with a question. Follow the evidence.</h3>'
            "<p>Research annual revenue, net income, assets, and liabilities; compare revenue "
            "growth or net profit margin; or inspect filing excerpts "
            "about risks and operations.</p>"
            "<p>Each available result includes its reporting period and original SEC sources.</p>"
            "</div>",
            unsafe_allow_html=True,
        )

with coverage_tab:
    render_coverage(health, context)

st.markdown(
    '<footer class="fs-footer">Apple only. Historical SEC evidence. '
    "Live market quotes and forecasts are unavailable.</footer>",
    unsafe_allow_html=True,
)
