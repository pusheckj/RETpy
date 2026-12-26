"""Contextual explanations: short answer, expanded explanation, example, lesson link.

Usable from the main planner next to a number ("What does this percentage
mean?") without leaving the screen. Pure data + lookup; Streamlit rendering
is lazy so the module imports in tests without a running app.
"""
from __future__ import annotations

from education.md import esc

EXPLANATIONS = {
    "success-rate": {
        "question": "What does this percentage mean?",
        "short": "It is the share of simulated futures in which your plan met its goal.",
        "expanded": (
            "RETpy runs many simulated retirements with different market returns. "
            "If 85% succeed, then in 85 of every 100 modeled scenarios the money "
            "lasted as defined. That is not an 85% guarantee about your actual "
            "retirement: the real future is one path, and the result depends on "
            "the return, inflation, spending, and lifespan assumptions you chose."
        ),
        "example": "At 85% success with 1,000 simulations, 850 simulated retirements funded spending to the end and 150 ran short at some point.",
        "lesson_id": "sequence-risk-and-depletion",
        "module_id": "withdrawing-money-in-retirement",
    },
    "withdrawal-rate": {
        "question": "How is my withdrawal rate calculated?",
        "short": "Annual portfolio withdrawal divided by the portfolio balance it came from.",
        "expanded": (
            "Withdrawing $40,000 from a $1,000,000 portfolio is a 4% initial "
            "withdrawal rate. The rate rises when the balance falls or spending "
            "rises, which is why the same spending can become harder to sustain "
            "after a market decline. The 4% rule is a historical rule of thumb, "
            "not a guarantee."
        ),
        "example": "$40,000 from $1,000,000 is 4%. After a decline to $800,000, the same $40,000 is 5%.",
        "lesson_id": "withdrawal-rate-and-4-percent-rule",
        "module_id": "withdrawing-money-in-retirement",
    },
    "balance-change": {
        "question": "Why does my balance change over time?",
        "short": "Returns add or subtract, withdrawals subtract, and inflation changes what the balance can buy.",
        "expanded": (
            "Each year the balance is moved by investment returns, reduced by "
            "withdrawals, taxes, and fees, and compared against spending that "
            "usually rises with inflation. Early losses combined with withdrawals "
            "do more damage than the same losses later, because fewer dollars "
            "remain to recover. This is sequence-of-returns risk."
        ),
        "example": "A $1,000,000 portfolio losing 20% then withdrawing $40,000 falls to $760,000; the same loss after a 20% gain leaves $920,000.",
        "lesson_id": "sequence-risk-and-depletion",
        "module_id": "withdrawing-money-in-retirement",
    },
    "withdrawal-taxes": {
        "question": "Why am I paying taxes on this withdrawal?",
        "short": "Traditional IRA and 401(k) withdrawals are taxed as ordinary income; qualified Roth withdrawals are not.",
        "expanded": (
            "Money in traditional accounts went in before tax, so withdrawals are "
            "taxed when they come out, and they can also make more of your Social "
            "Security taxable and raise Medicare premiums through IRMAA. Roth "
            "money went in after tax, so qualified withdrawals are tax-free. "
            "Brokerage withdrawals are part return of your own cost basis (not "
            "taxed) and part capital gain (taxed, usually at lower rates)."
        ),
        "example": "A $40,000 traditional IRA withdrawal might owe roughly $4,000-$9,000 of federal tax depending on other income; a qualified $40,000 Roth withdrawal owes $0.",
        "lesson_id": "account-types-and-taxes",
        "module_id": "understanding-your-money",
    },
    "inflation": {
        "question": "Why do future costs look so much higher?",
        "short": "Inflation compounds: at 3%, prices roughly double in 24 years.",
        "expanded": (
            "A cost that rises 3% a year is about 34% higher in 10 years, 81% "
            "higher in 20 years, and 143% higher in 30 years. Income that does "
            "not rise with inflation, such as a pension without a cost-of-living "
            "adjustment, buys less every year."
        ),
        "example": "$70,000 of spending today costs about $94,000 in 10 years and $126,000 in 20 years at 3% inflation.",
        "lesson_id": "inflation-compounds",
        "module_id": "inflation-and-purchasing-power",
    },
    "income-gap": {
        "question": "What is my income gap?",
        "short": "Spending minus guaranteed income: the part investments must fund.",
        "expanded": (
            "Social Security and pensions arrive regardless of markets. Whatever "
            "spending they do not cover must come from savings and investments, "
            "so the gap, not total spending, is what your portfolio has to "
            "support. Shrinking the gap or growing guaranteed income both reduce "
            "pressure on the portfolio."
        ),
        "example": "$75,000 spending with $30,000 Social Security and a $15,000 pension leaves a $30,000 gap for investments.",
        "lesson_id": "cash-flow-and-income-gaps",
        "module_id": "how-retirement-income-works",
    },
}


def get_explanation(topic: str) -> dict:
    """Return the explanation for ``topic``; raise KeyError with choices."""
    try:
        return EXPLANATIONS[topic]
    except KeyError:
        raise KeyError(
            f"unknown explanation {topic!r}; choose from {sorted(EXPLANATIONS)}"
        ) from None


def render_explanation(topic: str, *, lesson_link=None) -> None:
    """Render an expander next to a planner number. ``lesson_link`` is an
    optional callable(module_id, lesson_id) supplied by the dashboard so the
    planner need not know education navigation internals."""
    import streamlit as st

    item = get_explanation(topic)
    with st.expander(item["question"]):
        st.markdown(f"**In short:** {esc(item['short'])}")
        st.markdown(esc(item["expanded"]))
        st.markdown(f"**Example:** {esc(item['example'])}")
        if lesson_link is not None:
            if st.button("Open the full lesson", key=f"explain-{topic}"):
                lesson_link(item["module_id"], item["lesson_id"])
        else:
            st.caption(f"Full lesson: {item['lesson_id'].replace('-', ' ')}")
