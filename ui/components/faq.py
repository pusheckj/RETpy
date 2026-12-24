"""FAQ sidebar component.

Renders a collapsible FAQ at the bottom of the sidebar explaining the
assumptions and controls used throughout the app.
"""
from __future__ import annotations


QUESTIONS: list[tuple[str, str]] = [
    (
        "What is a Monte Carlo simulation?",
        "Instead of assuming one average return, the simulation runs thousands of "
        "randomized year-by-year market sequences based on the average returns and "
        "ups and downs of stocks and bonds. Each one plays out a different possible "
        "future, and the plan counts how many succeed. \"80% success at age 55\" means 8 out of "
        "10 simulated futures last through your plan-until age (95 by default).",
    ),
    (
        "What's a good success target?",
        "80% is a common default. It balances not running out of money against "
        "working extra years for little gain. Many early retirees aim for "
        "90-95%. Past about 90%, each extra year of work adds very little.",
    ),
    (
        "What do Conservative, Historical, Pessimistic and Forward-looking mean?",
        "They are four sets of assumed returns, after inflation. "
        "**Historical** is the 1926-2025 US average (about 8.7% stocks, 3.1% "
        "bonds). **Conservative** is lower (about 7% and 2%). **Pessimistic** "
        "is a stress test (about 5% and 1%). **Forward-looking** uses investment "
        "firms' 2026 forecasts for the next 10-15 years (about 5.1% and 2.4%). "
        "It is low because stock prices are high compared with company earnings. "
        "These are average yearly returns. "
        "Ups and downs make money grow a little slower than the average "
        "(about 6.3% a year for an 80/20 mix in Historical). The simulation "
        "includes that. Many planners use Conservative. "
        "Treat a Historical result as the optimistic end of the range. "
        "Choose one under Investments.",
    ),
    (
        "What is the \"glide path\"?",
        "It's your mix of stocks and bonds over time. Mostly stocks grows "
        "faster but swings more. More bonds is steadier but grows slower. A "
        "glide path starts out stock-heavy and shifts toward bonds as you "
        "near retirement, reaching a more conservative mix by 75 or so. "
        "Target-date funds from Fidelity and Vanguard do this for you. "
        "You can set yours under Investments.",
    ),
    (
        "What are Roth conversions, and should I turn them on?",
        "A Roth conversion moves money from a traditional 401(k) or IRA into a "
        "Roth. You pay income tax on it now, but later withdrawals are "
        "tax-free and have no required minimum distributions (RMDs). It works "
        "best in early retirement, when your income is low and Social Security "
        "hasn't started. Turn it on if you'll have large traditional balances "
        "at retirement. The setting is under Investments.",
    ),
    (
        "What are \"spending guardrails\"?",
        "Rather than spend the same amount every year, the plan trims "
        "flexible spending when your portfolio falls below 70% of its target. "
        "It doesn't spend more when the portfolio is ahead. About 30% of "
        "non-housing spending counts as flexible, and the trim is 15% of that "
        "(about 4.5% of spending). Housing is never cut. Guardrails raise your "
        "chance of success, at the cost of tighter spending in bad markets.",
    ),
    (
        "What's a safe withdrawal rate?",
        "The classic \"4% rule\" says you can withdraw 4% of your starting "
        "portfolio each year, adjusted for inflation, and it should last 30 "
        "years. If you retire earlier and need it to last 40 years or more, "
        "3.25-3.5% is a safer starting point. The Withdrawal tab shows this "
        "for your plan.",
    ),
    (
        "Why does my Social Security estimate matter?",
        "Social Security adjusts for inflation and covers roughly 30-50% of "
        "retirement spending for a typical earner. An estimate that's off can "
        "move your earliest retirement age by 5 years or more. Get your own "
        "number at [ssa.gov/myaccount](https://www.ssa.gov/myaccount).",
    ),
    (
        "What if I claim Social Security while I still work?",
        "Before full retirement age (67), Social Security holds back \\$1 of benefits for "
        "every \\$2 you earn above \\$24,480 a year. In the year you turn 67 it holds back "
        "\\$1 for every \\$3 above \\$65,160 (2026 limits). The plan does the same, for "
        "you and your partner. The money is not lost: from 67 your benefit goes up as if "
        "you had claimed later.",
    ),
    (
        "Does the plan include survivor benefits or a widow's situation?",
        "No. The model assumes both of you live to the end of the plan. It pays no "
        "survivor benefit, and your filing status and costs do not change if one of you "
        "dies. If you are already a widow or widower, choose \"Just me\" under About you "
        "and enter the benefit you receive now as your full-age Social Security amount. "
        "Full retirement age follows your birth year: 67 for anyone born in 1960 or later, "
        "a little earlier before that.",
    ),
    (
        "What about healthcare costs?",
        "The years before Medicare (ages 50-64) are often the most expensive. "
        "ACA premiums can run \\$20k or more a year for a couple without "
        "subsidies. Enter a ZIP code under Assumptions to price them for where "
        "you live (2027 plan year). The extra subsidies of 2021-2025 have ended, so from 2026 "
        "there is no subsidy at all above 400% of the poverty line (about \\$84,600 "
        "for a couple). Medicare starts at 65: Part B is \\$202.90 a month per "
        "person in 2026, more at high incomes, and with a drug plan and a "
        "supplement a couple pays about \\$10-15k a year. The plan covers both phases.",
    ),
    (
        "What if I rent, or I'm single?",
        "If you rent, choose Renting under House and enter your rent. If "
        "you're single, choose \"Just me\" under About you. The partner inputs "
        "disappear, and the plan has no partner accounts, pay, savings or "
        "Social Security. If you and your partner aren't married, choose "
        "\"Me and my partner (not married)\".",
    ),
    (
        "What are the Freedom milestones?",
        "Markers of freedom you pass on the way: net worth rungs, **Coast FIRE** "
        "(stop saving and growth alone gets you to FIRE by your retirement age), "
        "**FIRE** (your investments pay for life at a withdrawal rate), and "
        "others such as the emergency fund. FIRE and Coast FIRE are shown for "
        "places you can edit, like the Midwest or Portugal. Each place's spending is "
        "built line by line: everyday costs are scaled against where you live now, "
        "and moving sells your home, then buys or rents there at that place's prices. "
        "The quick rule is an estimate. Press *Confirm with simulation* on a place to "
        "test the same move with the full model. The prices and abroad tax settings "
        "are rough estimates, so set your own.",
    ),
    (
        "How are debts handled?",
        "Add credit cards, student loans, car loans and other debts under Debts "
        "(your mortgage stays in House). The plan pays every minimum plus any extra "
        "each month. The extra goes to one debt at a time: highest rate first, or "
        "smallest balance first. When a debt is paid off, its payment moves to the "
        "next one, and once all are gone the money is saved instead. While you work, "
        "the payments come out of what you'd otherwise save; in retirement they're "
        "withdrawn like other spending. Payments are fixed in dollars, so inflation "
        "makes later ones a little cheaper in today's dollars. Student loan interest "
        "lowers your tax while you work (up to \\$2,500 a year, less at higher incomes). "
        "The Debt payoff section shows the dates, the interest, and what paying more saves.",
    ),
    (
        "How do I save my inputs?",
        "Open Settings (top right) and choose Save / Load profile. Download "
        "your inputs as a JSON file, then upload it later to restore them. The "
        "file stays on your computer.",
    ),
    (
        "How do patterns in an uploaded spending rules file work?",
        "In the Spending view, a rules file you upload matches plain text, not "
        "regular expressions. A pattern such as \"remoteville\" matches any "
        "description that contains it, in upper or lower case. Characters like "
        "`.` `*` `|` and `\\` mean themselves, so write `gadget.com/us`, not "
        "`GADGET\\.COM/US`. An empty pattern is refused. A file may hold at most "
        "500 patterns, each at most 200 characters (20,000 in total). The rules "
        "file in your own local spending folder still accepts full regular "
        "expressions.",
    ),
    (
        "What isn't modeled?",
        "Pensions, rental real estate, qualified charitable distributions, "
        "inherited IRAs, tax-loss harvesting, SEP-IRAs, solo 401(k)s, city and "
        "county income taxes, and tax credits other than the child tax credit "
        "(which is modeled in working years). All 50 states and DC "
        "have tax tables (some are approximate). If yours looks wrong, choose "
        "\"Another state (flat rate)\" under Taxes and enter a rate.",
    ),
]


def render(st) -> None:
    with st.expander("Settings FAQ", expanded=False, icon=":material/help:"):
        for question, answer in QUESTIONS:
            with st.expander(question, expanded=False):
                st.markdown(answer)
