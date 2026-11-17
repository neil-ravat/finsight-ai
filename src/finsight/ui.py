"""Presentation only: no financial arithmetic, storage access, or tool routing."""

import re
from datetime import date
from decimal import Decimal
from html import escape

import streamlit as st


def format_amount(value):
    """Group a Decimal string without float conversion, rounding, or unit scaling."""
    amount = Decimal(value)
    if not amount.is_finite():
        raise ValueError("Non-finite financial amount")
    result = format(amount, ",f")
    return result.rstrip("0").rstrip(".") if "." in result else result


def formula_html(formula):
    """Format numeric literals only; retain the API's operators, order and precision."""
    number = r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?"
    term = rf"(?:[+×/\-]\s+)?\(?{number}\)?"
    parts, end = [], 0
    for match in re.finditer(term, formula):
        parts.append(escape(formula[end : match.start()]))
        if match[0].startswith("/ "):
            parts.append('<br class="fs-formula-break">')
        display = re.sub(number, lambda item: format_amount(item[0]), match[0])
        parts.append(f'<span class="fs-formula-term">{escape(display)}</span>')
        end = match.end()
    parts.append(escape(formula[end:]))
    return '<div class="fs-formula">' + "".join(parts) + "</div>"


def calculated_answer_html(text):
    """Emphasize the percentage already rounded by the API, without recalculating it."""
    match = re.fullmatch(r"(.+): (-?\d[\d,]*(?:\.\d+)?%)\.", text)
    if not match:
        return answer_html(text, 0)
    return (
        f'<span class="fs-calculated-label">{escape(match[1])}</span>'
        f'<strong class="fs-calculated-value">{escape(match[2])}</strong>'
    )


def date_label(value):
    return date.fromisoformat(str(value)).strftime("%d %b %Y")


def period_label(fact):
    end = date_label(fact["end_date"])
    return f"{date_label(fact['start_date'])} – {end}" if fact["start_date"] else f"As at {end}"


def context_html(context):
    if context:
        detail = (
            f"Indexed {escape(context['form'])}"
            f"<span>Period ended {date_label(context['report_date'])}</span>"
            f"<span>Filed {date_label(context['filing_date'])}</span>"
        )
    else:
        detail = (
            "Indexed filing context unavailable"
            "<span>Financial queries may still be available</span>"
        )
    return (
        '<div class="fs-company"><div><h1>Apple Inc.</h1><span class="fs-ticker">AAPL</span>'
        '<span class="fs-company-source">SEC filings &amp; Company Facts</span></div>'
        f'<div class="fs-context">{detail}</div></div>'
    )


def fact_table_html(facts, sources):
    rows = []
    for fact in facts:
        refs = (
            " ".join(
                f'<a href="#source-{i}" aria-label="Source {i}">[{i}]</a>'
                for i, source in enumerate(sources, 1)
                if source["id"] == fact["id"]
            )
            or "—"
        )
        rows.append(
            f'<tr><th scope="row">{escape(fact["metric"].replace("_", " ").title())}'
            f'<span class="fs-period-mobile">{escape(period_label(fact))}</span></th>'
            f'<td class="fs-period-column">{escape(period_label(fact))}</td>'
            f'<td class="fs-number">{escape(format_amount(fact["value"]))}</td>'
            f'<td class="fs-ref">{refs}</td></tr>'
        )
    return (
        '<div class="fs-table-scroll" role="region" aria-label="Reported financial facts" '
        'tabindex="0"><table class="fs-facts"><caption>Reported financial facts</caption>'
        '<thead><tr><th scope="col">Metric<span class="fs-period-mobile">Reporting period</span>'
        '</th><th scope="col" class="fs-period-column">Reporting period</th>'
        '<th scope="col" class="fs-number">Value (USD)</th><th scope="col">Source</th></tr></thead>'
        f"<tbody>{''.join(rows)}</tbody></table></div>"
    )


def answer_html(text, source_count):
    """Link only returned citation numbers, after escaping all answer content."""

    def cite(match):
        number = int(match[1])
        if 1 <= number <= source_count:
            return f'<a href="#source-{number}" aria-label="Source {number}">[{number}]</a>'
        return match[0]

    return re.sub(r"\[(\d+)\]", cite, escape(text))


def render_sources(result, context):
    st.subheader("Evidence & sources")
    st.caption("Citation numbers connect each fact or excerpt to its SEC record.")
    facts = {fact["id"]: fact for fact in result["facts"]}
    for number, source in enumerate(result["sources"], 1):
        fact = facts.get(source["id"])
        if fact:
            title = f"{fact.get('form', 'Filing')} · {fact['metric'].replace('_', ' ').title()}"
            detail = f"{period_label(fact)} · Filed {date_label(fact['filed'])}"
        else:
            title = source["label"].split(" · ")[0]
            title += {"Item 1A": " · Risk Factors", "Item 7": " · MD&A"}.get(title, "")
            detail = source["label"]
            if context and context["accession"] == source["accession"]:
                detail = (
                    f"Period ended {date_label(context['report_date'])}"
                    f" · Filed {date_label(context['filing_date'])}"
                )
        st.markdown(
            f'<div id="source-{number}" class="fs-source"><a href="{escape(source["url"])}" '
            'target="_blank" rel="noopener noreferrer">'
            f'<span class="fs-cite">[{number}]</span> {escape(title)}</a>'
            f'<p>{escape(detail)}</p><p class="fs-accession">Accession '
            f"{escape(source['accession'])}</p></div>",
            unsafe_allow_html=True,
        )
    if not result["sources"]:
        st.caption("No supporting sources were returned for this request.")
    else:
        with st.expander("Inspect source records"):
            for number, source in enumerate(result["sources"], 1):
                st.markdown(f"**Source [{number}]**")
                st.text(source["label"])
                fact = facts.get(source["id"])
                if fact:
                    st.text(f"XBRL concept: {fact['concept']}")
                    st.link_button(f"Company Facts record [{number}]", fact["source_url"])
                    st.caption(f"Snapshot retrieved: {fact.get('retrieved_at', 'not supplied')}")
                if source.get("quote"):
                    st.text(source["quote"])
                if source.get("start_char") is not None:
                    st.caption(f"Source text offsets: {source['start_char']}–{source['end_char']}")
                if source.get("source_sha256"):
                    st.caption("Source SHA-256")
                    st.code(source["source_sha256"], language=None, wrap_lines=True)


def render_answer(result, request, context):
    st.divider()
    st.markdown(
        f'<div class="fs-result-question">Result for <strong>{escape(request["question"])}</strong>'
        "</div>",
        unsafe_allow_html=True,
    )
    cutoff = date_label(request["as_of"]) if request.get("as_of") else "All available filing dates"
    st.caption(f"{request['backend'].title()} filing search · {cutoff}")
    answer_column, sources_column = st.columns([1.75, 1], gap="large")
    with answer_column:
        if result["status"] != "answered":
            titles = {
                "unavailable": "Evidence unavailable",
                "unsupported": "Outside current coverage",
                "needs_clarification": "Refine your question",
            }
            st.subheader(titles[result["status"]])
            st.info(result["answer"])
        else:
            title = (
                "Calculated result"
                if result["calculation"]
                else "Reported financial result"
                if result["facts"]
                else "Filing evidence"
            )
            st.subheader(title)
            # Keep backend wording/rounding; only the formula's numeric display is formatted.
            text = result["answer"]
            if result["calculation"]:
                text = text.split(" Calculation:", 1)[0]
            content = (
                calculated_answer_html(text)
                if result["calculation"]
                else answer_html(text, len(result["sources"]))
            )
            st.markdown(
                f'<div class="fs-answer">{content}</div>',
                unsafe_allow_html=True,
            )
            if result["facts"]:
                st.markdown(
                    fact_table_html(result["facts"], result["sources"]), unsafe_allow_html=True
                )
                st.caption(
                    "Exact reported USD amounts; no display scaling. "
                    "Periods identify each observation."
                )
            if calculation := result["calculation"]:
                st.markdown("**Calculation**")
                st.markdown(formula_html(calculation["formula"]), unsafe_allow_html=True)
                st.caption(
                    "Calculated by the research service. The summary is rounded;"
                    " JSON retains the full Decimal result and operands."
                )
        for limitation in result["limitations"]:
            st.caption(limitation)
        llm_status = result["llm_status"]
        st.caption(
            "Deterministic research; AI selection not requested."
            if llm_status == "not requested"
            else llm_status
        )
    with sources_column:
        render_sources(result, context)


def render_coverage(health, context):
    st.subheader("Research coverage")
    st.write(
        "This local workspace covers Apple. It uses a dated SEC snapshot, not a live market feed."
    )
    st.markdown(
        "| Evidence | Available behavior |\n| --- | --- |\n"
        "| Financial facts | Company-wide USD revenue, net income, assets, and liabilities. "
        "Questions use annual periods; balance-sheet facts use a period-end date. |\n"
        "| Calculations | Revenue growth and net profit margin, "
        "with exact operands and formulas. |\n"
        "| Filing excerpts | Indexed Item 1A (Risk Factors) and Item 7 (MD&A). "
        "These are selected excerpts, not exhaustive analysis. |\n"
        "| Search | Keyword is the default. "
        "Experimental semantic search can miss relevant passages. |\n"
        "| Filing cutoff | Only evidence filed on or before the selected date is eligible. |\n"
        "| Market data | Unavailable. No licensed market-data provider is configured. |\n"
        "| Forecasts and other companies | Unsupported. |"
    )
    if context:
        st.caption(
            f"Indexed filing accession: {context['accession']}. "
            "Header context comes from one indexed search hit; it is not a filing catalog."
        )
    st.subheader("Optional capabilities")
    st.write(
        "Local filing extraction and deterministic research are implemented. "
        "Live LlamaParse and live LLM-assisted reasoning are not verified. "
        "RAGAS faithfulness has not been measured. Remote deployment is not implemented."
    )
    st.caption(
        "AI selection configuration detected; live functionality is not verified."
        if health.get("llm_configured")
        else (
            "AI-assisted excerpt selection is not configured. "
            "No paid key is required for local research."
        )
    )
    st.caption(
        "The health check reports service and artifact presence, not data quality or completeness."
    )
