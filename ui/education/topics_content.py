"""RETpy Learn topic content (data; overlaid by topics.py): six sections, fifteen decision topics.

Data only. This module reorganizes the existing 42 lessons into the
``Retirement, understood`` structure without discarding them: every topic
names the legacy lesson ids it absorbs in ``legacy_lesson_ids``.

Every topic uses the same template, in ``TEMPLATE_ORDER``:

    question        one practical retirement question (the title)
    context         why the decision matters, in a few sentences
    analysis        the flagship tool, chart, metrics, and comparisons
    assumptions     adjustable inputs, explained defaults, and limits
    interpretation  what to examine, the trade-offs, what not to conclude
    further_detail  optional depth: mechanics, rules, and caveats
    related_topics  topic ids elsewhere in Learn

There are deliberately no quizzes, scores, correct answers, or completion
gates. Analysis belongs to the five flagship tools, which calculate with the
RETpy engine; this file contains no formulas and no hard-coded outcomes.
Worked figures mentioned in prose are illustrative starting points only.

Input provenance is part of the contract: renderers must label each value
as user-provided, RETpy-derived, or an illustrative default (see
``INPUT_PROVENANCE``), and must label dollars nominal or inflation-adjusted
(``dollar_basis`` per topic). Tax descriptions use tax year 2026 structure;
annually adjusted amounts are not hard-coded here.
"""

from __future__ import annotations

CONTENT_VERSION = "2.0.0"

DISCLAIMER = (
    "Education and analysis only: general principles, not individualized "
    "financial, tax, or legal advice. Rules change and vary by situation; "
    "check the cited source and tax year before acting."
)

TAX_YEAR_NOTE = (
    "Tax descriptions reflect tax year 2026 rule structure. Brackets, "
    "deductions, and limits that adjust annually come from the cited IRS "
    "pages and the RETpy tax engine, not from figures quoted here."
)

TEMPLATE_ORDER = (
    "question",
    "context",
    "analysis",
    "assumptions",
    "interpretation",
    "further_detail",
    "related_topics",
)

LAYERS = (
    ("understand", "Understand", "Concise explanation of the decision."),
    ("explore", "Explore", "Interactive model with adjustable assumptions."),
    ("evaluate", "Evaluate", "Trade-offs and implications of each choice."),
)

INPUT_PROVENANCE = (
    ("user", "Your input", "A value you entered or loaded from your plan."),
    ("derived", "RETpy-derived", "Calculated by RETpy from your inputs."),
    (
        "illustrative",
        "Illustrative default",
        "A starting example, replaced when you enter your own value.",
    ),
)

# The five flagship analytical tools. Topics link to these instead of
# carrying their own mini-calculators.
TOOLS = [
    {
        "id": "retirement-income-planner",
        "title": "Retirement Income Planner",
        "purpose": "Income sources, spending, and portfolio withdrawals.",
        "topic_numbers": [1, 2, 4, 5, 6],
    },
    {
        "id": "portfolio-stress-tester",
        "title": "Portfolio Stress Tester",
        "purpose": "Allocation, sequence risk, and purchasing power.",
        "topic_numbers": [7, 8, 9],
    },
    {
        "id": "tax-withdrawal-laboratory",
        "title": "Tax & Withdrawal Laboratory",
        "purpose": "Account sequencing, conversions, RMDs, and lifetime tax.",
        "topic_numbers": [3, 10, 11, 12],
    },
    {
        "id": "healthcare-longevity-planner",
        "title": "Healthcare & Longevity Planner",
        "purpose": "Medicare costs, healthcare inflation, and lifespan risk.",
        "topic_numbers": [13, 14],
    },
    {
        "id": "financial-resilience-analyzer",
        "title": "Financial Resilience Analyzer",
        "purpose": "Survivor finances, shocks, liquidity, and protection.",
        "topic_numbers": [15],
    },
]

SECTIONS = [
    {
        "id": "understanding-your-finances",
        "number": 1,
        "title": "Understanding your retirement finances",
        "purpose": "Establish a clear picture of your financial position.",
        "subject": "Financial overview",
        "topic_ids": ["retirement-balance-sheet", "retirement-cash-flow", "account-structure"],
    },
    {
        "id": "sustainable-income",
        "number": 2,
        "title": "Creating sustainable retirement income",
        "purpose": "Turn accumulated wealth into dependable income.",
        "subject": "Income planning",
        "topic_ids": ["income-sources", "safe-withdrawal", "managing-income-over-time"],
    },
    {
        "id": "investing-in-retirement",
        "number": 3,
        "title": "Investing during retirement",
        "purpose": "Portfolio construction, risk, and market behavior.",
        "subject": "Investing",
        "topic_ids": ["asset-allocation", "sequence-of-returns", "inflation-and-purchasing-power"],
    },
    {
        "id": "taxes-and-withdrawals",
        "number": 4,
        "title": "Taxes and retirement withdrawals",
        "purpose": "How account types and timing affect after-tax wealth.",
        "subject": "Taxes",
        "topic_ids": ["retirement-taxation", "withdrawal-sequencing", "roth-conversions-and-rmds"],
    },
    {
        "id": "healthcare-and-longevity",
        "number": 5,
        "title": "Healthcare, longevity, and life changes",
        "purpose": "Expenses and circumstances that change the picture.",
        "subject": "Healthcare",
        "topic_ids": ["medicare-and-healthcare-costs", "longevity-and-long-term-care"],
    },
    {
        "id": "protecting-your-wealth",
        "number": 6,
        "title": "Protecting and managing your wealth",
        "purpose": "Survivor finances, reserves, debt, estate, and fraud.",
        "subject": "Financial protection",
        "topic_ids": ["survivor-planning-and-resilience"],
    },
]


def _topic(
    number,
    topic_id,
    section_id,
    short_title,
    question,
    context,
    analysis,
    assumptions,
    interpretation,
    further_detail,
    related_topics,
    source_ids,
    legacy_lesson_ids,
):
    return {
        "id": topic_id,
        "number": number,
        "section_id": section_id,
        "short_title": short_title,
        "question": question,
        "context": context,
        "analysis": analysis,
        "assumptions": assumptions,
        "interpretation": interpretation,
        "further_detail": further_detail,
        "related_topics": related_topics,
        "source_ids": source_ids,
        "legacy_lesson_ids": legacy_lesson_ids,
    }


def _analysis(tool_id, prompt, chart, metrics, comparisons, profile_concepts):
    return {
        "tool_id": tool_id,
        "prompt": prompt,
        "chart": chart,
        "metrics": metrics,
        "comparisons": comparisons,
        "profile_concepts": profile_concepts,
    }


def _assumptions(dollar_basis, defaults, limitations):
    return {
        "dollar_basis": dollar_basis,
        "defaults": defaults,
        "limitations": limitations,
    }


def _interpretation(look_for, tradeoffs, cannot_conclude):
    return {
        "look_for": look_for,
        "tradeoffs": tradeoffs,
        "cannot_conclude": cannot_conclude,
    }


TOPICS = [
    _topic(
        1,
        "retirement-balance-sheet",
        "understanding-your-finances",
        "Your retirement balance sheet",
        "What do you own, what do you owe, and what can actually fund " "spending?",
        "Net worth mixes spendable accounts with a home and other assets "
        "that cannot pay monthly bills without selling or borrowing. "
        "Separating investable assets, home equity, cash reserves, and "
        "debts shows which part of your wealth supports your lifestyle "
        "and how much liquidity stands behind it.",
        _analysis(
            "retirement-income-planner",
            "Build the consolidated overview from your entered accounts, "
            "home, debts, income, and spending.",
            "Stacked bars: investable assets by tax type, home equity, "
            "other assets, and liabilities, with net worth marked.",
            [
                "Total investable assets",
                "Home equity",
                "Cash reserves in months of spending",
                "Net worth",
                "Estimated annual portfolio withdrawal",
            ],
            [
                "Net worth versus investable assets",
                "With and without home equity counted as spendable",
            ],
            ["account balances by type", "home value and mortgage", "cash savings", "other debts"],
        ),
        _assumptions(
            "Today's dollars; balances as entered, not projected.",
            [
                "Entered plan values seed every field; the illustrative "
                "household ($1,040,000 net worth, $750,000 investable) is "
                "only a fallback example."
            ],
            [
                "Home value is an estimate before selling costs and taxes.",
                "Belongings and vehicles are excluded unless entered.",
            ],
        ),
        _interpretation(
            [
                "How much of net worth is investable rather than tied up " "in the home.",
                "Whether cash reserves cover near-term spending without " "selling investments.",
            ],
            [
                "Counting home equity raises the apparent resource base "
                "but requires a sale, downsizing, or borrowing to use."
            ],
            [
                "A balance sheet alone says nothing about whether spending "
                "is sustainable; that needs income and horizon (Topics 2, 5)."
            ],
        ),
        {
            "body": "Liquidity is the practical distinction: savings "
            "convert to cash at a predictable value, while a home "
            "takes time, costs, and a housing decision. Debt "
            "reduces net worth and also claims future cash flow, "
            "so both views matter.",
            "points": [
                "Investable assets fund withdrawals; net worth does not.",
                "Cash reserves are part of the portfolio decision, not "
                "separate from it (Topic 7).",
                "Beneficiary designations, not the balance sheet, decide "
                "where accounts go (Topic 15).",
            ],
        },
        ["retirement-cash-flow", "account-structure", "safe-withdrawal"],
        ["cfpb-net-worth", "fdic-deposit-insurance"],
        ["net-worth-balance-sheet"],
    ),
    _topic(
        2,
        "retirement-cash-flow",
        "understanding-your-finances",
        "Understanding retirement cash flow",
        "How much of your spending must the portfolio supply each year?",
        "Retirement spending is funded by recurring income first and "
        "portfolio withdrawals for the remainder. That remainder — the "
        "income gap — is the number the portfolio must sustain, and it "
        "changes as Social Security, pensions, taxes, and healthcare "
        "costs start, stop, or grow.",
        _analysis(
            "retirement-income-planner",
            "Compare essential and discretionary spending with recurring " "income year by year.",
            "Stacked annual bars: Social Security, pension, other income, "
            "and portfolio withdrawal against total spending.",
            [
                "Monthly and annual income by source",
                "Essential versus discretionary expenses",
                "Annual portfolio withdrawal requirement",
                "Initial withdrawal rate",
            ],
            [
                "Before and after Social Security or pension start dates",
                "Essential-only spending versus full spending",
            ],
            ["spending", "Social Security and pension income", "other recurring income"],
        ),
        _assumptions(
            "Inflation-adjusted (real) dollars unless labeled nominal.",
            [
                "Spending and income seed from your plan; inflation and "
                "horizon defaults are RETpy-derived and shown on the chart."
            ],
            [
                "Taxes and healthcare premiums are separate lines, not "
                "inside spending, unless you enter them there.",
                "Irregular expenses (roof, car, travel) need explicit "
                "entries; a smooth average hides timing.",
            ],
        ),
        _interpretation(
            [
                "The size and timing of the gap, not just its first year.",
                "How much spending is essential and therefore hard to cut " "in a downturn.",
            ],
            [
                "Delaying a benefit can raise later income while widening "
                "the early gap the portfolio must bridge."
            ],
            [
                "A first-year gap that looks small does not prove the plan "
                "lasts; sequence and longevity decide that (Topics 8, 14)."
            ],
        ),
        {
            "body": "Cash flow and net worth answer different questions: "
            "one is a rate, the other a stock. A household can be "
            "asset-rich and cash-flow tight, or the reverse. "
            "Guaranteed income covers essentials more reliably "
            "than variable withdrawals of the same average size.",
            "points": [
                "Separate gross income from after-tax, after-premium cash.",
                "Mark every start and stop date; gaps are rarely flat.",
                "Discretionary spending is the main flexibility lever " "(Topic 6).",
            ],
        },
        ["retirement-balance-sheet", "income-sources", "safe-withdrawal"],
        ["cfpb-net-worth", "ssa-retirement-benefits"],
        ["cash-flow-vs-net-worth", "cash-flow-and-income-gaps"],
    ),
    _topic(
        3,
        "account-structure",
        "understanding-your-finances",
        "Understanding your account structure",
        "Where does your money sit for tax purposes, and why does the "
        "location matter as much as the amount?",
        "A dollar in a traditional IRA, a Roth account, and a taxable "
        "brokerage account is three different after-tax dollars. The mix "
        "across taxable, tax-deferred, and tax-free accounts determines "
        "your flexibility to control taxable income each year.",
        _analysis(
            "tax-withdrawal-laboratory",
            "View balances by tax treatment and the after-tax value of "
            "each pool under your entered assumptions.",
            "Stacked bar of taxable, tax-deferred, and Roth balances, "
            "with an estimated after-tax overlay.",
            [
                "Balance and share by tax treatment",
                "Embedded deferred tax estimate",
                "Taxable cost basis where entered",
            ],
            [
                "Pre-tax balances versus estimated after-tax value",
                "Current mix versus after a conversion program (Topic 12)",
            ],
            ["account balances by type", "taxable cost basis", "filing status"],
        ),
        _assumptions(
            "Today's dollars; tax year 2026 structure for estimates.",
            [
                "Balances seed from your plan. Unknown taxable basis uses "
                "a labeled RETpy default, never presented as your figure."
            ],
            [
                "After-tax overlays are estimates at an assumed rate, not "
                "a valuation; actual tax depends on withdrawal timing.",
                "Workplace-plan rules vary; the model treats balances by "
                "tax treatment, not by plan document.",
            ],
        ),
        _interpretation(
            [
                "Whether one tax type dominates, limiting future choices.",
                "How much income you can raise without raising taxable "
                "income (Roth and basis) versus only with it.",
            ],
            [
                "Tax-deferred growth postpones tax but concentrates it "
                "later through RMDs; Roth flexibility was prepaid."
            ],
            ["The largest balance is not necessarily the most valuable " "pool after tax."],
        ),
        {
            "body": "Traditional contributions were typically pre-tax and "
            "withdrawals are ordinary income; qualified Roth "
            "withdrawals are tax-free; taxable accounts tax "
            "dividends and realized gains, with basis returned "
            "untaxed. Designated Roth workplace accounts share "
            "the Roth tax treatment with their own rules.",
            "points": [
                "Ownership matters: IRAs are individual, even in a " "household plan.",
                "Beneficiaries inherit the tax treatment, not just the " "balance (Topic 15).",
                "Account location of assets is a second-order decision "
                "behind the overall allocation (Topic 7).",
            ],
        },
        ["retirement-taxation", "withdrawal-sequencing", "roth-conversions-and-rmds"],
        ["irs-traditional-roth-iras", "irs-capital-gains"],
        ["account-types-and-taxes"],
    ),
    _topic(
        4,
        "income-sources",
        "sustainable-income",
        "Where retirement income comes from",
        "Which parts of your income are guaranteed, which vary, and "
        "which keep up with inflation?",
        "Social Security, pensions, annuities, and portfolio withdrawals "
        "differ in reliability, inflation adjustment, survivor treatment, "
        "and tax. Knowing which layer pays for essentials — and which "
        "layer absorbs surprises — is the core income decision.",
        _analysis(
            "retirement-income-planner",
            "Lay each income source over time, including claiming-age " "and survivor variants.",
            "Stacked income-by-source chart over the planning horizon, "
            "guaranteed and variable layers distinguished by label.",
            [
                "Income by source and year",
                "Share of essentials covered " "by guaranteed income",
                "Survivor income",
            ],
            [
                "Claim Social Security at different ages",
                "Pension single-life versus joint-and-survivor options",
            ],
            [
                "Social Security estimates",
                "pension amount and COLA",
                "annuity or other recurring income",
            ],
        ),
        _assumptions(
            "Inflation-adjusted dollars; COLAs applied as entered.",
            [
                "Benefit amounts seed from your plan; claiming ages are "
                "yours to vary. Illustrative defaults are labeled."
            ],
            [
                "Annuity comparisons show income only, not contract terms, "
                "fees, surrender rules, or insurer strength.",
                "Pension guarantees have statutory limits; plan health is " "not modeled.",
            ],
        ),
        _interpretation(
            [
                "How much essential spending depends on markets.",
                "What each source pays a survivor, not just the household " "today.",
            ],
            [
                "Higher guaranteed income usually costs liquidity or "
                "legacy value; flexibility has the opposite price."
            ],
            ["Equal average income from guaranteed and variable sources " "is not equal security."],
        ),
        {
            "body": "Social Security adjusts with a cost-of-living "
            "adjustment and pays a survivor benefit; many "
            "pensions do neither unless elected. Claiming age "
            "permanently scales the Social Security benefit, so "
            "the decision interacts with taxes, longevity, and "
            "the bridge years the portfolio must fund.",
            "points": [
                "Check each source for COLA, survivor share, and tax " "treatment separately.",
                "Spousal and survivor rules can outweigh a simple " "break-even age.",
                "Home equity is a contingent reserve, not income, until "
                "a deliberate decision converts it.",
            ],
        },
        ["retirement-cash-flow", "managing-income-over-time", "survivor-planning-and-resilience"],
        ["ssa-retirement-benefits", "ssa-cola", "pbgc-pension-basics", "dol-pension"],
        [
            "guaranteed-income-and-home-equity",
            "sources-of-retirement-income",
            "gross-net-fixed-variable",
            "how-social-security-works",
            "claiming-early-versus-late",
            "pensions-and-guaranteed-income",
        ],
    ),
    _topic(
        5,
        "safe-withdrawal",
        "sustainable-income",
        "How much can you safely withdraw?",
        "What withdrawal rate gives your portfolio a reasonable chance "
        "of lasting as long as you need it?",
        "There is no universally safe rate: sustainability depends on "
        "horizon, allocation, fees, taxes, spending flexibility, and "
        "the returns that actually arrive. The useful question is how "
        "the outcome distribution changes as the rate changes.",
        _analysis(
            "retirement-income-planner",
            "Run deterministic and Monte Carlo projections at several "
            "withdrawal rates on identical starting conditions.",
            "Portfolio balance paths with percentile bands; simulation "
            "count and assumptions printed on the chart.",
            [
                "Initial withdrawal rate",
                "Share of modeled scenarios " "funding the full horizon",
                "Median and low-percentile " "ending balance",
                "Depletion age where applicable",
            ],
            [
                "Fixed real withdrawals versus fixed percentage of balance",
                "30-year versus longer horizons",
            ],
            ["portfolio value", "annual spending", "allocation", "planning horizon"],
        ),
        _assumptions(
            "Inflation-adjusted withdrawals in real dollars.",
            [
                "Portfolio and spending seed from your plan; return and "
                "inflation assumptions are RETpy-derived and displayed."
            ],
            [
                "Monte Carlo results are only as good as the return model; "
                "a success share is not a guarantee or a probability of "
                "personal success.",
                "Taxes and fees reduce spendable withdrawals unless " "included in the run.",
            ],
        ),
        _interpretation(
            [
                "How sharply outcomes deteriorate as the rate rises.",
                "The low-percentile path, not only the median.",
            ],
            [
                "A lower rate buys durability with spending forgone; "
                "flexibility can substitute for a lower starting rate."
            ],
            ["Historical 4% research does not certify any current " "household's rate."],
        ),
        {
            "body": "The 4% guideline came from historical U.S. data for "
            "a 30-year horizon before taxes and fees. Longer "
            "horizons, lower expected returns, or inflexible "
            "spending argue lower; guaranteed income covering "
            "essentials or planned spending cuts argue the "
            "portfolio can carry more risk.",
            "points": [
                "State the horizon before quoting any rate.",
                "Success means not depleting in modeled scenarios; it "
                "says nothing about spending cuts along the way.",
                "Revisit the rate as balances and health change; it is "
                "a control, not a contract.",
            ],
        },
        ["managing-income-over-time", "sequence-of-returns", "longevity-and-long-term-care"],
        ["bengen-1994", "trinity-study", "morningstar-safe-withdrawal"],
        [
            "withdrawal-rate-and-4-percent-rule",
            "withdrawal-methods-compared",
            "monte-carlo-success-rates",
        ],
    ),
    _topic(
        6,
        "managing-income-over-time",
        "sustainable-income",
        "Managing income over time",
        "How should withdrawals adapt as inflation, markets, and life " "change the plan?",
        "A fixed inflation-adjusted withdrawal ignores what markets "
        "deliver; a fixed percentage of balance never depletes but "
        "makes income volatile. Guardrail rules split the difference: "
        "spending adjusts modestly when the withdrawal rate drifts too "
        "far from its starting point.",
        _analysis(
            "retirement-income-planner",
            "Compare withdrawal rules on the same return sequences, "
            "including an early-crash path.",
            "Spending and balance paths per rule, with adjustment years " "marked.",
            [
                "Spending path and variability",
                "Number and size of " "adjustments",
                "Ending balance",
                "Lowest spending year",
            ],
            [
                "Fixed real versus fixed percentage versus guardrails",
                "Calm sequence versus early-crash sequence",
            ],
            ["spending", "inflation assumption", "cash reserves", "allocation"],
        ),
        _assumptions(
            "Real dollars; inflation assumption shown with each run.",
            [
                "Guardrail defaults (adjust 10% when the rate drifts 20% "
                "from initial) follow the cited research and are editable."
            ],
            [
                "Rules assume you actually make the cuts; essential "
                "spending may not allow them.",
                "Cash reserves delay selling but earn less while held.",
            ],
        ),
        _interpretation(
            [
                "How much spending variability each rule asks you to " "accept, and when.",
                "Whether adjustments fall on discretionary spending only.",
            ],
            [
                "Stability of income and durability of the portfolio trade "
                "directly against each other."
            ],
            ["A rule that wins on one sequence is not proven best; " "compare across sequences."],
        ),
        {
            "body": "Inflation assumptions quietly drive long-horizon "
            "results: at 3% inflation, prices roughly double in "
            "24 years, so a nominally flat pension loses about "
            "half its purchasing power. Spending often changes "
            "shape with age as well, which a single inflation "
            "rate cannot capture.",
            "points": [
                "Decide in advance what gets cut first; rules work " "better pre-committed.",
                "Bridge years before benefits start need their own " "withdrawal plan.",
                "Review after large market moves, not on a fixed " "calendar alone.",
            ],
        },
        ["safe-withdrawal", "inflation-and-purchasing-power", "sequence-of-returns"],
        ["guyton-klinger-2006", "morningstar-safe-withdrawal", "federal-reserve-inflation"],
        ["dynamic-spending-guardrails", "inflation-assumptions-in-projections"],
    ),
    _topic(
        7,
        "asset-allocation",
        "investing-in-retirement",
        "Asset allocation in retirement",
        "How much stock-market risk does your plan need, and how much " "can it withstand?",
        "Allocation sets both expected growth and the depth of declines "
        "you must live through while withdrawing. In retirement the "
        "question is not maximizing return; it is matching risk to the "
        "spending the portfolio must support and the horizon it must "
        "support it for.",
        _analysis(
            "portfolio-stress-tester",
            "Compare allocations under identical market conditions and " "identical withdrawals.",
            "Balance paths per allocation with maximum drawdown and " "recovery time annotated.",
            [
                "Ending real balance",
                "Maximum drawdown",
                "Lowest portfolio value",
                "Recovery time",
                "Total withdrawals funded",
            ],
            [
                "Conservative versus balanced versus growth allocations",
                "With and without a cash reserve sleeve",
            ],
            ["allocation", "portfolio value", "annual withdrawal"],
        ),
        _assumptions(
            "Real (inflation-adjusted) balances unless labeled nominal.",
            [
                "Allocation seeds from your plan; return assumptions are "
                "RETpy-derived and printed with results."
            ],
            [
                "Asset classes are modeled broadly; individual securities, "
                "active management, and fees beyond entered values are "
                "not represented.",
                "Bonds can fall with stocks when inflation drives rates; "
                "diversification is not a floor.",
            ],
        ),
        _interpretation(
            [
                "Whether a deeper drawdown is survivable given your " "spending flexibility.",
                "How much ending wealth the extra risk actually buys in "
                "poor sequences, not only on average.",
            ],
            [
                "More stocks raise expected longevity of the portfolio and "
                "the chance of a painful early decline at the same time."
            ],
            ["Past allocation performance does not rank future safety."],
        ),
        {
            "body": "Diversification spreads risk across return sources; "
            "rebalancing maintains the chosen mix by trimming "
            "what grew. Fees compound against you with certainty, "
            "unlike returns. Cash reserves are an allocation "
            "choice with an expected-return cost and a behavioral "
            "and sequencing benefit.",
            "points": [
                "Judge allocation against the income gap it must fund " "(Topic 2).",
                "Guaranteed income covering essentials can justify more "
                "or less portfolio risk; decide which logic you follow.",
                "Write down the rebalancing rule before markets test it.",
            ],
        },
        ["sequence-of-returns", "inflation-and-purchasing-power", "safe-withdrawal"],
        ["sec-diversification-allocation", "sec-investor-basics", "finra-bonds", "finra-fund-fees"],
        [
            "stocks-bonds-cash",
            "funds-etfs-index-fees",
            "diversification-allocation-rebalancing",
            "risk-return-compounding-in-retirement",
            "averages-volatility-standard-deviation",
        ],
    ),
    _topic(
        8,
        "sequence-of-returns",
        "investing-in-retirement",
        "Sequence-of-returns risk",
        "Why can the same average return produce very different " "retirements?",
        "When you are withdrawing, the order of returns matters: early "
        "losses shrink the base that later gains compound on, and "
        "withdrawals after a decline sell more shares at low prices. "
        "Two portfolios with identical returns in different orders can "
        "end far apart.",
        _analysis(
            "portfolio-stress-tester",
            "Run the same annual returns forward and reversed, with "
            "identical starting balance and withdrawals.",
            "Two balance paths, same returns in opposite order, with " "withdrawals marked.",
            [
                "Ending balance per order",
                "Lowest balance and year",
                "Total withdrawals funded",
                "Depletion year if any",
            ],
            [
                "Early losses versus late losses, same return set",
                "Historical periods starting 1973, 2000, and 2007",
            ],
            ["portfolio value", "annual withdrawal", "allocation"],
        ),
        _assumptions(
            "Real dollars; illustrative starting point $1,000,000 with "
            "$50,000 annual withdrawal, editable.",
            [
                "Defaults are illustrative until replaced by your entered "
                "values; spending inflation default is shown, not hidden."
            ],
            [
                "Reversed historical returns are a teaching construction, "
                "not a forecast or a plausible future path.",
                "The comparison holds spending fixed; real households " "adjust (Topic 6).",
            ],
        ),
        _interpretation(
            [
                "How far the portfolio falls in the first few years.",
                "Whether withdrawals, not returns alone, drive the " "divergence.",
                "How much the final result changes when only the order " "changes.",
            ],
            [
                "Protecting early years (reserves, flexibility, lower "
                "initial rate) costs expected return or spending."
            ],
            ["Average return alone cannot describe retirement risk."],
        ),
        {
            "body": "Sequence risk is highest near the retirement date, "
            "when the balance is largest and withdrawals begin. "
            "It fades as the horizon shortens. Stress tests "
            "show exposure; they do not assign probabilities to "
            "specific histories repeating.",
            "points": [
                "Early-retirement flexibility is worth more than the " "same flexibility later.",
                "Cash reserves and guardrails target this risk directly.",
                "Longevity extends the window in which a bad sequence " "can occur (Topic 14).",
            ],
        },
        ["asset-allocation", "safe-withdrawal", "managing-income-over-time"],
        ["bengen-1994", "morningstar-safe-withdrawal", "guyton-klinger-2006"],
        [
            "sequence-risk-and-depletion",
            "sequence-and-longevity-risk",
            "stress-testing-assumptions-limits",
        ],
    ),
    _topic(
        9,
        "inflation-and-purchasing-power",
        "investing-in-retirement",
        "Inflation, volatility, and purchasing power",
        "What will your income actually buy in twenty or thirty years?",
        "Inflation compounds quietly: at 3% a year, a fixed payment "
        "loses about 26% of its purchasing power in ten years and "
        "about 45% in twenty. Nominal balances can rise while real "
        "spending power falls, so every long-horizon comparison needs "
        "a stated dollar basis.",
        _analysis(
            "portfolio-stress-tester",
            "Project income sources and balances in nominal and real " "dollars side by side.",
            "Paired nominal/real paths for portfolio balance and each "
            "income source, basis labeled on every series.",
            [
                "Ending real purchasing power",
                "Real value of fixed " "income at horizon",
                "Real withdrawal path",
            ],
            ["Inflation at 2%, 3%, and 5%", "COLA-adjusted versus fixed pension income"],
            ["inflation assumption", "pension COLA", "allocation", "horizon"],
        ),
        _assumptions(
            "Both bases shown and labeled; never mixed in one series.",
            [
                "Inflation default is a RETpy assumption, displayed and "
                "editable; it is not a forecast."
            ],
            [
                "A single inflation rate cannot represent healthcare, "
                "housing, and general prices moving differently.",
                "Personal inflation depends on your spending mix.",
            ],
        ),
        _interpretation(
            [
                "Which income sources hold purchasing power and which " "erode.",
                "Whether nominal growth is real growth after inflation.",
            ],
            [
                "Inflation protection (equities, COLAs, real assets) "
                "usually brings volatility or lower starting income."
            ],
            [
                "A projection in nominal dollars cannot be compared with "
                "today's spending without conversion."
            ],
        ),
        {
            "body": "Volatility and inflation are different risks: one "
            "is visible year to year, the other is cumulative. "
            "Cash avoids the first and guarantees exposure to "
            "the second. Healthcare costs have historically "
            "risen faster than general prices, which is why "
            "Topic 13 models them separately.",
            "points": [
                "Ask of every figure: nominal or real, and as of when?",
                "Fixed nominal debt becomes cheaper in real terms; "
                "fixed nominal income becomes smaller.",
                "Tax brackets and thresholds that are not indexed "
                "tighten in real terms over time.",
            ],
        },
        ["managing-income-over-time", "asset-allocation", "medicare-and-healthcare-costs"],
        ["bls-cpi", "federal-reserve-inflation", "ssa-cola"],
        ["what-inflation-is", "inflation-compounds", "fixed-income-and-healthcare-inflation"],
    ),
    _topic(
        10,
        "retirement-taxation",
        "taxes-and-withdrawals",
        "Understanding retirement taxation",
        "How is each kind of retirement income taxed, and what is your " "actual marginal rate?",
        "Ordinary income, qualified dividends, long-term capital gains, "
        "tax-exempt interest, and Social Security benefits each follow "
        "different rules, and they stack: one extra dollar of ordinary "
        "income can also pull more Social Security into taxation or "
        "push gains into a higher rate.",
        _analysis(
            "tax-withdrawal-laboratory",
            "Build a year of retirement income by type and see federal "
            "tax, effective rate, and marginal rate together.",
            "Stacked taxable-income bar by type with bracket thresholds "
            "for the stated tax year marked.",
            [
                "Annual taxable income",
                "Estimated federal tax",
                "Effective tax rate",
                "Marginal rate on the next dollar",
                "State tax where supported",
            ],
            [
                "Income with and without an added traditional withdrawal",
                "Married filing jointly versus single (survivor preview)",
            ],
            ["filing status", "income by type", "state", "account balances by type"],
        ),
        _assumptions(
            "Tax year 2026 structure; nominal dollars for tax figures.",
            [
                "Filing status and state seed from your plan; bracket and "
                "deduction amounts come from the RETpy tax engine."
            ],
            [
                "A simplified estimate is not a tax return: credits, "
                "itemized deductions, and special situations may be "
                "omitted and are listed with results.",
                "Future tax law is assumed unchanged unless you model a " "change explicitly.",
            ],
        ),
        _interpretation(
            [
                "The marginal rate on the next withdrawal dollar, which "
                "can exceed the bracket rate.",
                "How much room remains in the current bracket.",
            ],
            [
                "Filling a low bracket now can prevent higher rates later, "
                "or waste deductions that would have sheltered income."
            ],
            ["Effective rate alone cannot price the next decision."],
        ),
        {
            "body": "Qualified dividends and long-term gains receive "
            "preferential federal rates that stack on top of "
            "ordinary income. Up to 85% of Social Security can "
            "be taxable depending on combined income. The Net "
            "Investment Income Tax and Medicare IRMAA add "
            "further thresholds at higher incomes (Topic 12).",
            "points": [
                "Identify the tax character of every income source "
                "before sequencing withdrawals.",
                "State treatment of Social Security and pensions varies " "widely.",
                "Withholding and estimated payments are cash-flow "
                "mechanics, not the tax itself.",
            ],
        },
        ["account-structure", "withdrawal-sequencing", "roth-conversions-and-rmds"],
        [
            "irs-capital-gains",
            "irs-dividends",
            "irs-tax-brackets",
            "irs-standard-deduction",
            "irs-social-security-taxation",
        ],
        ["account-tax-treatment", "income-types-gains-dividends", "marginal-effective-brackets"],
    ),
    _topic(
        11,
        "withdrawal-sequencing",
        "taxes-and-withdrawals",
        "Withdrawal sequencing",
        "Which account should fund this year's spending?",
        "The order you draw taxable, traditional, and Roth accounts "
        "changes lifetime taxes even when spending is identical. "
        "Spending one type first is simple; managing taxable income "
        "year by year usually preserves more after-tax wealth but "
        "requires annual attention.",
        _analysis(
            "tax-withdrawal-laboratory",
            "Compare withdrawal orders at identical net spending, " "grossed up for tax each year.",
            "Account balances over time per strategy, with cumulative "
            "tax and after-tax ending wealth.",
            [
                "Cumulative estimated taxes",
                "After-tax ending balance",
                "Annual taxable income path",
                "RMD size later in life",
            ],
            [
                "Taxable-first versus traditional-first versus Roth-first",
                "Proportional withdrawals versus bracket-managed",
            ],
            [
                "balances by tax type",
                "taxable basis",
                "spending need",
                "other taxable income",
                "ages and filing status",
            ],
        ),
        _assumptions(
            "Tax year 2026 rules held constant in nominal terms as "
            "labeled; balances in real dollars.",
            [
                "Balances and spending seed from your plan; basis default "
                "is labeled when unknown."
            ],
            [
                "Ending balances include an estimated deferred-tax "
                "adjustment so postponing tax does not look free; the "
                "rate assumed is displayed.",
                "Estate and beneficiary tax effects are excluded unless " "modeled in Topic 15.",
            ],
        ),
        _interpretation(
            [
                "Lifetime tax and after-tax wealth together, not either " "alone.",
                "Whether a strategy wins only by deferring tax past the " "horizon.",
            ],
            [
                "Roth-first minimizes current tax and maximizes later "
                "RMDs; traditional-first does the reverse."
            ],
            ["Lowest tax this year is not the same as lowest lifetime " "tax."],
        ),
        {
            "body": "Bracket-managed withdrawals draw traditional "
            "accounts up to a chosen bracket top, then use "
            "taxable or Roth money. Required minimum "
            "distributions eventually force traditional income "
            "whether needed or not, so early sequencing is "
            "partly about shrinking that future obligation.",
            "points": [
                "Keep enough taxable or Roth money for years when "
                "extra ordinary income is costly.",
                "Revisit the order when filing status, state, or law " "changes.",
                "Charitable giving from IRAs, where eligible, changes "
                "the ordering logic; check current rules.",
            ],
        },
        ["retirement-taxation", "roth-conversions-and-rmds", "account-structure"],
        ["irs-traditional-roth-iras", "irs-rmd", "irs-capital-gains"],
        ["cash-reserves-and-withdrawal-ordering", "roth-conversions-withdrawal-ordering"],
    ),
    _topic(
        12,
        "roth-conversions-and-rmds",
        "taxes-and-withdrawals",
        "Roth conversions, RMDs, and tax brackets",
        "When does paying tax now on a Roth conversion beat paying it " "later?",
        "A conversion moves money from tax-deferred to tax-free at "
        "today's marginal rate. It pays when that rate is below the "
        "rate the money would otherwise face — through RMDs, a "
        "survivor's single brackets, or heirs' tax bills — and it "
        "interacts with Social Security taxation and Medicare "
        "premiums along the way.",
        _analysis(
            "tax-withdrawal-laboratory",
            "Model conversion amounts by year against no conversion, " "on identical spending.",
            "Taxable income and bracket room by year; account balances "
            "and cumulative tax per scenario.",
            [
                "Conversion tax cost by year",
                "Future RMDs avoided",
                "Cumulative lifetime tax",
                "After-tax ending wealth",
                "IRMAA tier exposure where supported",
            ],
            [
                "Convert to the top of successive brackets",
                "Convert before versus after Social Security and RMDs",
            ],
            ["traditional and Roth balances", "ages", "filing status", "other income", "state"],
        ),
        _assumptions(
            "Tax year 2026 structure; RMD ages by birth year per IRS " "rules cited below.",
            [
                "Conversion amounts are yours to set; the tool shows "
                "bracket room rather than prescribing an amount."
            ],
            [
                "IRMAA uses income from two years earlier; a conversion "
                "can raise premiums two years later.",
                "State tax on conversions and any move between states "
                "must be entered; not every state is modeled.",
            ],
        ),
        _interpretation(
            [
                "The true marginal rate on converted dollars, including "
                "Social Security and IRMAA side effects.",
                "Who ultimately pays the deferred tax: you, a survivor, "
                "or heirs, and at what likely rate.",
            ],
            [
                "Converting trades certain tax now for flexibility and "
                "lower forced income later; liquidity to pay the tax "
                "matters."
            ],
            [
                "A conversion is not automatically beneficial because "
                "Roth withdrawals are tax-free; the entry price decides."
            ],
        ),
        {
            "body": "RMDs begin at age 73 for those born 1951-1959 and "
            "75 for those born 1960 or later under current law, "
            "with a 25% excise tax on shortfalls (10% if "
            "corrected timely). Conversions have their own "
            "five-year rules, and each conversion is ordinary "
            "income in its year.",
            "points": [
                "Low-income years between retirement and RMDs are the " "usual conversion window.",
                "Paying conversion tax from taxable funds preserves "
                "more Roth principal than withholding from the "
                "conversion.",
                "Roth conversions are generally irrevocable; size them " "deliberately.",
            ],
        },
        ["withdrawal-sequencing", "retirement-taxation", "medicare-and-healthcare-costs"],
        ["irs-roth-conversions", "irs-rmd", "irs-niit", "medicare-irmaa"],
        ["required-minimum-distributions", "rmds-social-security-niit-irmaa"],
    ),
    _topic(
        13,
        "medicare-and-healthcare-costs",
        "healthcare-and-longevity",
        "Medicare and healthcare costs",
        "What will healthcare actually cost each year, beyond the " "premiums?",
        "Medicare is several programs with separate premiums, "
        "deductibles, and cost-sharing, and the choice between "
        "Original Medicare with supplemental coverage and Medicare "
        "Advantage trades premium predictability against networks and "
        "out-of-pocket exposure. Income-related premiums add a "
        "tax-planning dimension.",
        _analysis(
            "healthcare-longevity-planner",
            "Project premiums, deductibles, and other healthcare "
            "spending as separate lines over time.",
            "Stacked annual healthcare cost bars: premiums, "
            "cost-sharing, and other spending, with IRMAA tiers marked.",
            [
                "Annual premiums by part",
                "Expected out-of-pocket costs",
                "Healthcare share of spending",
                "IRMAA exposure",
            ],
            [
                "Original Medicare plus supplement versus Advantage-style " "cost pattern",
                "Healthcare inflation above general " "inflation",
            ],
            ["ages", "healthcare spending", "income for IRMAA", "coverage choices"],
        ),
        _assumptions(
            "Current-year premium structure inflated at the entered "
            "healthcare rate; real dollars labeled.",
            [
                "Premium and deductible figures are RETpy-derived from "
                "CMS sources for the stated year and update annually; "
                "your entered healthcare spending replaces illustrative "
                "defaults."
            ],
            [
                "Plan availability, networks, and formularies vary by "
                "county and year and are not modeled.",
                "Averages hide variance: a single hospital year costs " "far more than the mean.",
            ],
        ),
        _interpretation(
            [
                "Total expected cost and worst-year exposure, not premium " "alone.",
                "How conversion or withdrawal income moves IRMAA tiers " "two years later.",
            ],
            [
                "Higher premiums buy predictability; lower premiums "
                "retain more variance and network constraint."
            ],
            ["Medicare does not cover most long-term custodial care " "(Topic 14)."],
        ),
        {
            "body": "Part A covers hospital care, Part B medical care, "
            "Part D prescription drugs; Medigap supplements "
            "Original Medicare cost-sharing, while Medicare "
            "Advantage bundles coverage through private plans. "
            "Enrollment windows and late penalties make timing "
            "decisions hard to reverse, and Medigap switching "
            "rights are limited in most states.",
            "points": [
                "Budget premiums, cost-sharing, dental/vision/hearing, "
                "and drugs as separate lines.",
                "Coordinate large income years with IRMAA lookback.",
                "Re-check plan terms annually; formularies and " "networks change.",
            ],
        },
        [
            "longevity-and-long-term-care",
            "roth-conversions-and-rmds",
            "inflation-and-purchasing-power",
        ],
        [
            "medicare-parts",
            "medicare-enrollment",
            "medicare-advantage-medigap",
            "medicare-costs",
            "medicare-irmaa",
        ],
        ["medicare-parts-a-and-b", "part-d-advantage-medigap", "healthcare-costs-and-irmaa"],
    ),
    _topic(
        14,
        "longevity-and-long-term-care",
        "healthcare-and-longevity",
        "Longevity and long-term care",
        "What if retirement lasts much longer than the average — and " "includes years of care?",
        "Planning to average life expectancy leaves roughly half of "
        "households outliving the plan, and couples should expect at "
        "least one partner to live well past it. Long-term care is "
        "the largest uninsured expense most households face, and its "
        "timing matters as much as its size.",
        _analysis(
            "healthcare-longevity-planner",
            "Model longer horizons and care-cost trajectories against "
            "the same portfolio and spending.",
            "Balance paths by horizon (to 85, 95, 105) with care-cost " "episodes overlaid.",
            [
                "Portfolio remaining at each horizon",
                "Years of care the plan can fund",
                "Spending coverage in late years",
                "Shortfall size and timing",
            ],
            [
                "Care at home versus facility cost patterns",
                "Care starting early versus late in retirement",
            ],
            [
                "ages and health assumptions",
                "portfolio and spending",
                "home equity",
                "insurance where entered",
            ],
        ),
        _assumptions(
            "Real dollars; care costs inflated at the entered " "healthcare rate.",
            [
                "Horizon defaults extend beyond average life expectancy; "
                "care costs seed from cited survey ranges, labeled "
                "illustrative."
            ],
            [
                "Care need, duration, and family caregiving are deeply "
                "uncertain; scenarios are stress tests, not predictions.",
                "Medicaid rules, asset protection, and insurance " "underwriting are not modeled.",
            ],
        ),
        _interpretation(
            [
                "Sensitivity: how much outcome changes per added decade.",
                "Whether late-life shortfalls fall on essentials or " "discretionary spending.",
            ],
            [
                "Self-funding care preserves flexibility and legacy if "
                "care is never needed; insurance trades premiums for "
                "certainty."
            ],
            ["Average life expectancy is not a planning horizon."],
        ),
        {
            "body": "Medicare covers limited skilled care after a "
            "qualifying hospital stay, not ongoing custodial "
            "care. Home equity, reduced late-life spending, "
            "family support, insurance, and public programs "
            "are the usual funding layers, each with costs and "
            "constraints that deserve explicit modeling rather "
            "than assumption.",
            "points": [
                "Plan the couple's horizon on the longer-lived partner.",
                "Decide which assets are earmarked for care before a " "crisis decides.",
                "Legal documents for incapacity are part of the " "financial plan (Topic 15).",
            ],
        },
        ["medicare-and-healthcare-costs", "safe-withdrawal", "survivor-planning-and-resilience"],
        [
            "ssa-life-expectancy",
            "acl-long-term-care",
            "medicare-long-term-care",
            "cms-healthcare-spending",
        ],
        ["healthcare-inflation-and-long-term-care", "longevity-and-unexpected-expenses"],
    ),
    _topic(
        15,
        "survivor-planning-and-resilience",
        "protecting-your-wealth",
        "Survivor planning and financial resilience",
        "What changes after a spouse dies — or a major surprise hits?",
        "A survivor typically loses the smaller Social Security "
        "benefit and possibly part of a pension, while housing and "
        "many other costs barely fall, and taxes move to single "
        "filing brackets. The same resilience lens covers one-time "
        "expenses, income loss, debt, estate readiness, and fraud.",
        _analysis(
            "financial-resilience-analyzer",
            "Recalculate income, expenses, taxes, and portfolio needs "
            "for a survivor household and for shock scenarios.",
            "Before/after bars: income by source, expenses, and "
            "required withdrawal, joint versus survivor.",
            [
                "Survivor income versus expenses",
                "Change in required withdrawal rate",
                "Liquidity after a one-time expense",
                "Years the survivor plan remains funded",
            ],
            [
                "Survivor at different ages",
                "One-time expense or income loss of entered size",
                "With and without pension survivor option",
            ],
            [
                "both partners' benefits and pensions",
                "spending",
                "balances by type",
                "home and debts",
                "reserves",
            ],
        ),
        _assumptions(
            "Real dollars; survivor tax figures use single filing "
            "status under tax year 2026 structure.",
            [
                "Household values seed from your plan; shock sizes are "
                "yours to set and labeled illustrative."
            ],
            [
                "Estate, probate, and beneficiary outcomes depend on "
                "documents and state law; the analyzer flags gaps, it "
                "does not settle them.",
                "Fraud and exploitation losses cannot be modeled as a "
                "rate; prevention is procedural, below.",
            ],
        ),
        _interpretation(
            [
                "Whether the survivor's essentials remain covered by " "guaranteed income.",
                "How much liquidity survives a shock without forced " "selling.",
            ],
            [
                "Joint-and-survivor pension options and delayed claiming "
                "cost income now to protect the survivor later."
            ],
            [
                "A plan that works jointly is not automatically a plan "
                "that works for either partner alone."
            ],
        ),
        {
            "body": "Protection is mostly preparation: emergency "
            "reserves sized to the income gap, debt decisions "
            "weighed against liquidity rather than rate alone, "
            "beneficiaries and titles reviewed, incapacity "
            "documents in place, and fraud defenses — trusted "
            "contacts, transaction alerts, skepticism of "
            "urgency and guaranteed high returns — set before "
            "they are needed. Inherited retirement accounts "
            "carry their own distribution deadlines for heirs.",
            "points": [
                "Run the survivor case for each partner, not one " "generic case.",
                "Keep reserves where a survivor can reach them without " "legal delay.",
                "Major purchases belong in the plan as dated expenses, " "not surprises.",
                "Verify investment offers and professionals through "
                "regulator databases before sending money.",
            ],
        },
        ["income-sources", "longevity-and-long-term-care", "retirement-balance-sheet"],
        [
            "ssa-spousal-survivor",
            "irs-inherited-ira",
            "cfpb-estate-basics",
            "sec-avoid-investment-fraud",
            "cfpb-elder-financial-abuse",
            "cfpb-reverse-mortgage-debt",
        ],
        [
            "spousal-and-survivor-benefits",
            "downturns-and-housing-changes",
            "survivor-finances-and-long-term-care",
            "beneficiaries-estate-inherited-accounts",
        ],
    ),
]

# Authoritative sources, same shape as content_mvp.SOURCES. Entries carried
# over from the existing curriculum keep their ids so citations resolve
# across old and new content; three protection sources are new.
SOURCES = [
    {
        "id": "cfpb-net-worth",
        "publisher": "Consumer Financial Protection Bureau (CFPB)",
        "title": "Tools and resources for managing money and debt",
        "url": "https://www.consumerfinance.gov/consumer-tools/",
        "applies": "General consumer education (2026).",
    },
    {
        "id": "fdic-deposit-insurance",
        "publisher": "Federal Deposit Insurance Corporation (FDIC)",
        "title": "Deposit insurance",
        "url": "https://www.fdic.gov/resources/deposit-insurance",
        "applies": "2026: generally $250,000 per depositor, insured bank, ownership " "category.",
    },
    {
        "id": "ssa-retirement-benefits",
        "publisher": "Social Security Administration (SSA)",
        "title": "Retirement benefits",
        "url": "https://www.ssa.gov/benefits/retirement/",
        "applies": "2026 rules; amounts vary by earnings record/claiming age.",
    },
    {
        "id": "irs-traditional-roth-iras",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Traditional and Roth IRAs",
        "url": "https://www.irs.gov/retirement-plans/traditional-and-roth-iras",
        "applies": "Tax year 2026 structure; periodically adjusted limits: see IRS.",
    },
    {
        "id": "irs-capital-gains",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Topic No. 409, Capital gains and losses",
        "url": "https://www.irs.gov/taxtopics/tc409",
        "applies": "Tax year 2026; rates/thresholds vary by income/filing status.",
    },
    {
        "id": "ssa-cola",
        "publisher": "Social Security Administration (SSA)",
        "title": "Cost-of-living adjustment (COLA)",
        "url": "https://www.ssa.gov/news/cola/",
        "applies": "Annual COLA from Consumer Price Index; see SSA current year.",
    },
    {
        "id": "pbgc-pension-basics",
        "publisher": "Pension Benefit Guaranty Corporation (PBGC)",
        "title": "Pension basics and PBGC guarantees",
        "url": "https://www.pbgc.gov/workers-retirees/learn",
        "applies": "2026 defined-benefit guarantees, within statutory limits.",
    },
    {
        "id": "dol-pension",
        "publisher": "U.S. Department of Labor (DOL)",
        "title": "Retirement plans, benefits and savings",
        "url": "https://www.dol.gov/general/topic/retirement",
        "applies": "Pension rights and survivor-option rules current as of 2026.",
    },
    {
        "id": "bengen-1994",
        "publisher": "Journal of Financial Planning (William P. Bengen)",
        "title": "Determining withdrawal rates using historical data (1994)",
        "url": "https://www.financialplanningassociation.org/learning/publications/journal",
        "applies": "Historical U.S. data; origin of 4% rule, not guarantee.",
    },
    {
        "id": "trinity-study",
        "publisher": "AAII Journal (Cooley, Hubbard, and Walz)",
        "title": "Retirement savings: choosing a withdrawal rate that is sustainable (1998, "
        "updated later)",
        "url": "https://www.aaii.com/journal",
        "applies": "Historical U.S. portfolio success-rate study; past performance ≠ future "
        "results.",
    },
    {
        "id": "morningstar-safe-withdrawal",
        "publisher": "Morningstar",
        "title": "State of retirement income: safe withdrawal rate research",
        "url": "https://assets.contentstack.io/v3/assets/blt9415ea4cc4157833/"
        "bltb73b87c5d0c70ead/The_State_of_Retirement_Income_2025.pdf",
        "applies": "2025 edition (Sep 30, 2025 data): 3.9% base-case starting rate, 30 "
        "years, 90% modeled success, forward-looking assumptions; varies yearly, "
        "not guarantee.",
    },
    {
        "id": "guyton-klinger-2006",
        "publisher": "Journal of Financial Planning (Guyton and Klinger)",
        "title": "Decision rules and maximum initial withdrawal rates (2006)",
        "url": "https://www.financialplanningassociation.org/sites/default/files/"
        "2020-05/5%20Decision%20Rules%20and%20Maximum%20Initial%20Withdrawal%"
        "20Rates.pdf",
        "applies": "Monte Carlo dynamic-withdrawal research; capital-preservation/prosperity "
        "guardrails trigger 10% adjustments if current rate deviates >20% from "
        "initial.",
    },
    {
        "id": "federal-reserve-inflation",
        "publisher": "Board of Governors of the Federal Reserve System",
        "title": "What is inflation and how does the Federal Reserve evaluate changes in the "
        "rate of inflation?",
        "url": "https://www.federalreserve.gov/faqs/economy_14400.htm",
        "applies": "2026 explanation, incl. 2% longer-run inflation goal.",
    },
    {
        "id": "sec-diversification-allocation",
        "publisher": "U.S. Securities and Exchange Commission (SEC), Investor.gov",
        "title": "Asset allocation and diversification",
        "url": "https://www.investor.gov/introduction-investing/getting-started/asset-allocation",
        "applies": "General investor education (2026).",
    },
    {
        "id": "sec-investor-basics",
        "publisher": "U.S. Securities and Exchange Commission (SEC), Investor.gov",
        "title": "Introduction to investing",
        "url": "https://www.investor.gov/introduction-investing",
        "applies": "General investor education (2026).",
    },
    {
        "id": "finra-bonds",
        "publisher": "Financial Industry Regulatory Authority (FINRA)",
        "title": "Bonds",
        "url": "https://www.finra.org/investors/investing/investment-products/bonds",
        "applies": "General investor education (2026).",
    },
    {
        "id": "finra-fund-fees",
        "publisher": "Financial Industry Regulatory Authority (FINRA)",
        "title": "Mutual fund fees and expenses",
        "url": "https://www.finra.org/investors/investing/investment-products/mutual-funds/fees",
        "applies": "General investor education (2026).",
    },
    {
        "id": "bls-cpi",
        "publisher": "U.S. Bureau of Labor Statistics (BLS)",
        "title": "Consumer Price Index",
        "url": "https://www.bls.gov/cpi/",
        "applies": "Monthly price data; see BLS latest/methodology.",
    },
    {
        "id": "irs-dividends",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Topic No. 404, Dividends",
        "url": "https://www.irs.gov/taxtopics/tc404",
        "applies": "General IRS guidance on qualified and nonqualified dividends, checked in "
        "2026; rates and thresholds can change.",
    },
    {
        "id": "irs-tax-brackets",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Federal income tax rates and brackets",
        "url": "https://www.irs.gov/filing/federal-income-tax-rates-and-brackets",
        "applies": "Bracket thresholds are adjusted periodically; see the IRS page for the "
        "current tax year rather than relying on figures here.",
    },
    {
        "id": "irs-standard-deduction",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Topic No. 551, Standard deduction",
        "url": "https://www.irs.gov/taxtopics/tc551",
        "applies": "Standard deduction amounts including age 65 and older additions and the "
        "temporary senior deduction; figures change yearly, so check the current "
        "tax year.",
    },
    {
        "id": "irs-social-security-taxation",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Topic No. 423, Social Security and equivalent railroad retirement benefits",
        "url": "https://www.irs.gov/taxtopics/tc423",
        "applies": "Tax year 2026; up to 85% taxable, by combined income.",
    },
    {
        "id": "irs-rmd",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Required minimum distributions",
        "url": "https://www.irs.gov/retirement-plans/required-minimum-distributions",
        "applies": "Tax year 2026 law: age 73 if born 1951-1959, 75 if born 1960+.",
    },
    {
        "id": "irs-roth-conversions",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Roth conversions and rollovers",
        "url": "https://www.irs.gov/retirement-plans/roth-iras",
        "applies": "General IRS guidance on conversions, five-year rules, and taxation, "
        "checked in 2026; rules can change.",
    },
    {
        "id": "irs-niit",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Net Investment Income Tax",
        "url": "https://www.irs.gov/individuals/net-investment-income-tax",
        "applies": "General IRS guidance on the 3.8 percent rate and thresholds, checked in "
        "2026; thresholds are not inflation-indexed.",
    },
    {
        "id": "medicare-irmaa",
        "publisher": "Centers for Medicare & Medicaid Services (CMS), Medicare.gov",
        "title": "2026 Medicare costs and income-related premiums",
        "url": "https://www.medicare.gov/basics/costs/medicare-costs",
        "applies": "IRMAA tiers based on income from two years earlier; thresholds and "
        "premiums change yearly.",
    },
    {
        "id": "medicare-parts",
        "publisher": "Centers for Medicare & Medicaid Services (CMS), Medicare.gov",
        "title": "Parts of Medicare",
        "url": "https://www.medicare.gov/basics/get-started-with-medicare/"
        "medicare-basics/parts-of-medicare",
        "applies": "Coverage structure current as of 2026; premiums and deductibles change "
        "yearly.",
    },
    {
        "id": "medicare-enrollment",
        "publisher": "Centers for Medicare & Medicaid Services (CMS), Medicare.gov",
        "title": "When to sign up for Medicare",
        "url": "https://www.medicare.gov/basics/get-started-with-medicare/sign-up",
        "applies": "Enrollment periods and late-enrollment penalties current as of 2026.",
    },
    {
        "id": "medicare-advantage-medigap",
        "publisher": "Centers for Medicare & Medicaid Services (CMS), Medicare.gov",
        "title": "Medicare Advantage and Medigap",
        "url": "https://www.medicare.gov/health-drug-plans/medigap",
        "applies": "Plan types and switching rules current as of 2026; availability varies "
        "by county and year.",
    },
    {
        "id": "medicare-costs",
        "publisher": "Centers for Medicare & Medicaid Services (CMS), Medicare.gov",
        "title": "Medicare costs at a glance",
        "url": "https://www.medicare.gov/basics/costs",
        "applies": "Premiums, deductibles, and coinsurance structure current as of 2026.",
    },
    {
        "id": "ssa-life-expectancy",
        "publisher": "Social Security Administration (SSA)",
        "title": "Life expectancy calculator and cohort life tables",
        "url": "https://www.ssa.gov/oact/population/longevity.html",
        "applies": "Current SSA mortality data as of 2026; individual longevity varies with "
        "health and family history.",
    },
    {
        "id": "acl-long-term-care",
        "publisher": "Administration for Community Living (ACL), LongTermCare.gov",
        "title": "Costs of long-term care",
        "url": "https://acl.gov/ltc/costs-and-who-pays/costs-of-care",
        "applies": "Care cost surveys current as of 2026; costs vary widely by setting and "
        "region.",
    },
    {
        "id": "medicare-long-term-care",
        "publisher": "Centers for Medicare & Medicaid Services (CMS), Medicare.gov",
        "title": "Long-term care coverage",
        "url": "https://www.medicare.gov/coverage/long-term-care",
        "applies": "Medicare long-term care coverage limits current as of 2026.",
    },
    {
        "id": "cms-healthcare-spending",
        "publisher": "Centers for Medicare & Medicaid Services (CMS)",
        "title": "National health expenditure data",
        "url": "https://www.cms.gov/data-research/statistics-trends-and-reports/"
        "national-health-expenditure-data",
        "applies": "Historical spending through latest CMS release; not household forecast.",
    },
    {
        "id": "ssa-spousal-survivor",
        "publisher": "Social Security Administration (SSA)",
        "title": "Benefits for family members and survivors",
        "url": "https://www.ssa.gov/benefits/retirement/planner/applying7.html",
        "applies": "Program rules current as of 2026 for spousal and survivor benefits.",
    },
    {
        "id": "irs-inherited-ira",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Retirement topics: beneficiary and inherited IRAs",
        "url": "https://www.irs.gov/retirement-plans/plan-participant-employee/"
        "retirement-topics-beneficiary",
        "applies": "General IRS guidance including the ten-year rule and eligible designated "
        "beneficiaries.",
    },
    {
        "id": "cfpb-estate-basics",
        "publisher": "Consumer Financial Protection Bureau (CFPB)",
        "title": "What is a revocable living trust?",
        "url": "https://www.consumerfinance.gov/ask-cfpb/what-is-a-revocable-living-trust-en-1775/",
        "applies": "General consumer education current as of 2026; state law governs wills "
        "and probate.",
    },
    {
        "id": "sec-avoid-investment-fraud",
        "publisher": "U.S. Securities and Exchange Commission (SEC), Investor.gov",
        "title": "What You Can Do to Avoid Investment Fraud",
        "url": "https://www.investor.gov/protect-your-investments/fraud/"
        "how-avoid-fraud/what-you-can-do-avoid-investment-fraud",
        "applies": "General investor education current as of 2026; red flags and "
        "verification steps.",
    },
    {
        "id": "cfpb-elder-financial-abuse",
        "publisher": "Consumer Financial Protection Bureau (CFPB)",
        "title": "Reporting elder financial abuse",
        "url": "https://www.consumerfinance.gov/consumer-tools/educator-tools/"
        "resources-for-older-adults/reporting-elder-financial-abuse-guide/",
        "applies": "General consumer education current as of 2026; prevention and reporting "
        "routes vary by state.",
    },
    {
        "id": "cfpb-reverse-mortgage-debt",
        "publisher": "Consumer Financial Protection Bureau (CFPB)",
        "title": "Should I use a reverse mortgage to consolidate my debts?",
        "url": "https://www.consumerfinance.gov/ask-cfpb/"
        "should-i-use-a-reverse-mortgage-to-consolidate-my-debts-en-1219/",
        "applies": "Home Equity Conversion Mortgages; page last reviewed 2023-06-27, checked "
        "2026.",
    },
]
