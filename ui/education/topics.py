"""Learn topic catalog: 6 sections, 15 numbered topics, 5 flagship tools.

This is the architecture contract for the Learn rebuild ("Retirement,
understood."). It replaces the school-style 10-module dashboard as the
navigation model while keeping the existing 42 lessons reachable: every
topic lists the legacy lesson ids that cover its ground, so no content is
lost while topic prose is rewritten (Agent 2) and tools land (Agents 3-5).

Product rules encoded here, not just documented:
- Three layers per topic -- Understand / Explore / Evaluate -- and free
  navigation: nothing is gated, scored, or required in order.
- One standard topic template (see ``topic_view.render_topic``): question,
  context, analysis, assumptions, interpretation, further detail, related.
- Five flagship tools, each supporting several topics. Tools register a
  renderer (``register_tool_renderer``); until one registers, the topic
  shows the tool's purpose/inputs/outputs instead of a fake calculator.
- No financial calculation lives here. Tools reuse the RETpy engine.

Section 6 note: the specification numbers topics 1-15 across sections 1-5
and lists five protection subjects in section 6 without numbers. Those are
modelled as unnumbered reference topics (``number=None``) so the numbered
curriculum stays exactly 15 while protection content has a home.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass

LAYERS = ("understand", "explore", "evaluate")


@dataclass(frozen=True)
class Section:
    id: str
    number: int
    title: str
    purpose: str          # one line: what this section establishes
    key_output: str       # the question the reader can answer afterwards


@dataclass(frozen=True)
class ToolSpec:
    """One flagship analytical tool and the topics it supports."""

    id: str
    title: str
    purpose: str
    topic_numbers: tuple[int, ...] = ()
    supports_protection: bool = False
    inputs: tuple[str, ...] = ()
    outputs: tuple[str, ...] = ()
    key_output: str = ""
    # Where the owning agent implements it; renderer registers at runtime.
    module_hint: str = ""
    aliases: tuple[str, ...] = ()


@dataclass(frozen=True)
class Topic:
    id: str
    section_id: str
    title: str
    question: str         # the practical retirement question (template head)
    context: str          # why this matters, concise, adult
    examine: tuple[str, ...]       # "What to examine" in the analysis
    interpretation: str   # what results mean -- and do not mean
    key_output: str
    tool_id: str
    number: int | None = None      # 1-15; None for protection reference
    related: tuple[str, ...] = ()  # topic ids
    legacy_lessons: tuple[str, ...] = ()  # existing lesson ids, still live
    sources: tuple[str, ...] = ()  # source ids in the registry, when cited
    # Richer prose overlaid from topics_content.py (numbered topics).
    analysis_prompt: str = ""
    assumptions_note: str = ""
    further_detail: str = ""
    tradeoffs: tuple[str, ...] = ()
    cannot_conclude: tuple[str, ...] = ()

    @property
    def eyebrow(self) -> str:
        section = SECTIONS_BY_ID[self.section_id]
        label = f"Topic {self.number:02d}" if self.number else "Reference"
        return f"{section.title} · {label}"


SECTIONS: tuple[Section, ...] = (
    Section("understanding-finances", 1, "Understanding your retirement finances",
            "Establish a clear picture of your financial position.",
            "How does the household currently fund its lifestyle?"),
    Section("sustainable-income", 2, "Creating sustainable retirement income",
            "Turn accumulated wealth into dependable income.",
            "How much of the lifestyle depends on the portfolio?"),
    Section("investing", 3, "Investing during retirement",
            "Portfolio construction, risk, and market behaviour.",
            "How exposed is the plan to unfavourable markets?"),
    Section("taxes-withdrawals", 4, "Taxes and retirement withdrawals",
            "How account types and withdrawal choices affect after-tax wealth.",
            "How do today's withdrawal choices affect lifetime after-tax wealth?"),
    Section("healthcare-longevity", 5, "Healthcare, longevity, and life changes",
            "Expenses and circumstances that can change the picture.",
            "What could materially change the retirement lifestyle?"),
    Section("protecting-wealth", 6, "Protecting and managing your wealth",
            "The broader decisions that affect retirement security.",
            "How resilient is the household to financial surprises?"),
)
SECTIONS_BY_ID = {s.id: s for s in SECTIONS}

TOOLS: tuple[ToolSpec, ...] = (
    ToolSpec(
        "income-planner", "Retirement Income Planner",
        "Income, spending, and the portfolio withdrawal that bridges them. "
        "Its opening view is the Retirement Financial Overview: investable "
        "assets, home equity, income, essential/discretionary spending, "
        "cash reserves, and estimated annual withdrawals.",
        # Spec table lists 1, 2, 4, 5, 6; topic 3 is served by the
        # Financial Overview opening view of this same tool.
        topic_numbers=(1, 2, 3, 4, 5, 6),
        inputs=("Portfolio value", "Annual spending", "Social Security and "
                "pension income", "Other recurring income", "Inflation",
                "Retirement duration"),
        outputs=("Annual portfolio withdrawal", "Initial withdrawal rate",
                 "Income by source over time", "Portfolio balance over time",
                 "Spending coverage under different assumptions"),
        key_output="How much of the lifestyle depends on the portfolio?",
        module_hint="education.income_planner",
        aliases=("financial-overview",),
    ),
    ToolSpec(
        "stress-tester", "Portfolio Stress Tester",
        "Allocation, historical periods, hypothetical return sequences, and "
        "Monte Carlo -- including the same returns in a different order.",
        topic_numbers=(7, 8, 9),
        inputs=("Stock/bond/cash allocation", "Historical period or return "
                "sequence", "Withdrawal amount and inflation adjustment"),
        outputs=("Balance over time", "Maximum drawdown", "Lowest value",
                 "Recovery time", "Total withdrawals",
                 "Ending real purchasing power"),
        key_output="How exposed is the plan to unfavourable markets?",
        module_hint="education.stress_tester",
    ),
    ToolSpec(
        "tax-withdrawal-lab", "Tax and Withdrawal Laboratory",
        "Account sequencing and Roth conversions on after-tax wealth. "
        "Tax-year assumptions are explicit; a simplified estimate is "
        "labelled as such and is never presented as a tax return.",
        topic_numbers=(10, 11, 12),
        inputs=("Balances by tax treatment", "Annual spending need",
                "Other taxable income", "Filing status", "Age",
                "Withdrawal strategy"),
        outputs=("Annual taxable income", "Estimated federal tax",
                 "State tax where supported", "Effective and marginal rates",
                 "Balances by account over time", "Cumulative taxes"),
        key_output="How do withdrawal choices affect lifetime after-tax wealth?",
        module_hint="education.tax_lab",
    ),
    ToolSpec(
        "healthcare-longevity-planner", "Healthcare and Longevity Planner",
        "Premiums, deductibles, and other healthcare spending kept "
        "separate, across different planning horizons.",
        topic_numbers=(13, 14),
        inputs=("Planning horizon", "Healthcare spending path",
                "Long-term care cost and duration", "One-time expenses"),
        outputs=("Projected household expenses", "Remaining portfolio",
                 "Potential shortfalls", "Sensitivity to longevity"),
        key_output="What healthcare and lifespan exposure is unplanned for?",
        module_hint="education.healthcare_planner",
    ),
    ToolSpec(
        "resilience-analyzer", "Financial Resilience Analyzer",
        "One-time expenses, income changes, asset changes, and survivor "
        "finances: liquidity, withdrawal need, and sustainability.",
        topic_numbers=(15,), supports_protection=True,
        inputs=("One-time expense", "Income change", "Asset change",
                "Survivor income and filing-status change"),
        outputs=("Liquidity after the shock", "Withdrawal requirement",
                 "Survivor income versus expenses", "Shortfalls"),
        key_output="How resilient is the household to financial surprises?",
        module_hint="education.resilience",
    ),
)
TOOLS_BY_ID = {t.id: t for t in TOOLS}
for _tool in TOOLS:
    for _alias in _tool.aliases:
        TOOLS_BY_ID[_alias] = _tool


def _t(number, section, tid, title, question, context, examine,
       interpretation, key_output, tool, related=(), legacy=()):
    return Topic(id=tid, section_id=section, title=title, question=question,
                 context=context, examine=tuple(examine),
                 interpretation=interpretation, key_output=key_output,
                 tool_id=tool, number=number, related=tuple(related),
                 legacy_lessons=tuple(legacy))


TOPICS: tuple[Topic, ...] = (
    _t(1, "understanding-finances", "retirement-balance-sheet",
       "Your retirement balance sheet",
       "What do we own, what do we owe, and how much of it is actually "
       "available to spend?",
       "Assets, liabilities, and liquidity are different things. A paid-off "
       "home is security, not income; cash is flexibility that inflation "
       "quietly taxes. The balance sheet separates the spendable pool from "
       "everything else before any withdrawal decision makes sense.",
       ("Investable assets versus home equity and other illiquid assets",
        "Cash reserves measured in months of spending",
        "Debts that must be serviced from income"),
       "Net worth alone does not say whether a lifestyle is funded. What "
       "matters is the liquid, investable share and how it compares with "
       "the spending it has to support.",
       "A clear picture of how the household funds its lifestyle.",
       "income-planner",
       related=("retirement-cash-flow", "account-structure"),
       legacy=("net-worth-balance-sheet", "guaranteed-income-and-home-equity")),
    _t(2, "understanding-finances", "retirement-cash-flow",
       "Understanding retirement cash flow",
       "Each year, what comes in, what goes out, and what fills the gap?",
       "Retirement is a cash-flow problem before it is an investment "
       "problem. Guaranteed income covers part of spending; the portfolio "
       "funds the rest. The size and stability of that gap drive almost "
       "every later decision.",
       ("Income by source, guaranteed versus variable",
        "Essential versus discretionary spending",
        "The annual gap the portfolio must fill"),
       "A gap that is small relative to the portfolio is a different "
       "retirement from one that is large, even at the same net worth. "
       "Flexibility in discretionary spending is itself a form of insurance.",
       "The annual withdrawal the portfolio is being asked for.",
       "income-planner",
       related=("retirement-balance-sheet", "income-sources",
                "managing-income-over-time"),
       legacy=("cash-flow-vs-net-worth", "cash-flow-and-income-gaps",
               "gross-net-fixed-variable")),
    _t(3, "understanding-finances", "account-structure",
       "Understanding your account structure",
       "Where does the money sit -- taxable, tax-deferred, or Roth -- and "
       "why does that change what it is worth?",
       "A dollar in a traditional IRA and a dollar in a Roth IRA are not "
       "the same dollar: one carries a future tax bill, the other does "
       "not. Account structure determines withdrawal options, required "
       "distributions, and how much control you have over taxable income.",
       ("Balances by tax treatment",
        "Which accounts force distributions, and when",
        "How much spending can be funded without raising taxable income"),
       "Two households with identical balances can have materially "
       "different after-tax wealth. Structure is a planning variable, "
       "not just a record of past saving.",
       "After-tax value and flexibility by account type.",
       "income-planner",
       related=("retirement-taxation", "withdrawal-sequencing"),
       legacy=("account-types-and-taxes", "account-tax-treatment")),
    _t(4, "sustainable-income", "income-sources",
       "Where retirement income comes from",
       "Which parts of our income are guaranteed, which vary, and which "
       "keep up with inflation?",
       "Social Security, pensions, annuities, and portfolio withdrawals "
       "behave very differently: some are inflation-adjusted for life, "
       "some are fixed in nominal terms, and some depend on markets. "
       "Mixing them up overstates security.",
       ("Guaranteed versus market-dependent income",
        "Inflation-adjusted versus fixed nominal income",
        "Income that ends at a spouse's death"),
       "The question is not only how much income arrives, but how "
       "dependable each source is across inflation, markets, and "
       "household change.",
       "Income by source, labelled by dependability.",
       "income-planner",
       related=("retirement-cash-flow", "survivor-planning"),
       legacy=("sources-of-retirement-income", "how-social-security-works",
               "pensions-and-guaranteed-income",
               "claiming-early-versus-late")),
    _t(5, "sustainable-income", "safe-withdrawal",
       "How much can you safely withdraw?",
       "What withdrawal rate gives the portfolio a reasonable chance of "
       "lasting as long as we do?",
       "Withdrawal rates trade spending today against the risk of running "
       "short later. There is no single safe number: horizon, allocation, "
       "flexibility, and the return sequence all move the answer, and any "
       "success probability is a statement about a model, not a promise.",
       ("Initial withdrawal rate against portfolio size",
        "How the outcome changes with horizon and allocation",
        "What a modelled success rate does and does not claim"),
       "A higher rate is not wrong and a lower rate is not automatically "
       "wise -- underspending has a cost too. Judge the rate against "
       "flexibility: plans that can trim spending tolerate more risk.",
       "A withdrawal rate with its uncertainty made visible.",
       "income-planner",
       related=("managing-income-over-time", "sequence-risk"),
       legacy=("withdrawal-rate-and-4-percent-rule",
               "withdrawal-methods-compared", "dynamic-spending-guardrails",
               "monte-carlo-success-rates")),
    _t(6, "sustainable-income", "managing-income-over-time",
       "Managing income over time",
       "How should withdrawals adapt as inflation, markets, and spending "
       "change over a long retirement?",
       "A fixed inflation-adjusted withdrawal is simple and rigid; a "
       "fixed percentage of the balance never runs out but can cut income "
       "sharply. Guardrails and other adaptive rules sit between them. "
       "The choice is about which kind of variability you prefer.",
       ("Inflation-adjusted versus fixed nominal withdrawals",
        "Income paths under adaptive rules after a market fall",
        "Where income gaps open or close over time"),
       "Compare rules on the income they deliver year by year, not only "
       "on the ending balance. A plan that ends wealthy by starving "
       "spending in bad years may not be the plan you want.",
       "An income path, not just an ending balance.",
       "income-planner",
       related=("safe-withdrawal", "inflation-purchasing-power"),
       legacy=("dynamic-spending-guardrails", "withdrawal-methods-compared",
               "cash-flow-and-income-gaps")),
    _t(7, "investing", "asset-allocation",
       "Asset allocation in retirement",
       "What mix of stocks, bonds, and cash fits a portfolio that must "
       "both grow and pay out?",
       "Allocation is the main lever on both return and drawdown. In "
       "retirement the portfolio has two jobs -- fund near-term spending "
       "reliably and keep up with inflation over decades -- and no single "
       "asset does both.",
       ("Same market period across different allocations",
        "Drawdown depth and recovery time, not only average return",
        "Cash held for spending versus cash as drag"),
       "A more conservative mix reduces falls and long-run growth at the "
       "same time. Whether that trade helps depends on the withdrawal "
       "rate it has to support.",
       "Allocation judged against the withdrawals it must fund.",
       "stress-tester",
       related=("sequence-risk", "inflation-purchasing-power"),
       legacy=("stocks-bonds-cash", "diversification-allocation-rebalancing",
               "funds-etfs-index-fees",
               "risk-return-compounding-in-retirement")),
    _t(8, "investing", "sequence-risk",
       "Sequence-of-returns risk",
       "Why can the same average return leave one retiree comfortable "
       "and another short?",
       "When you are withdrawing, the order of returns matters as much "
       "as their average. A significant decline early in retirement "
       "leaves fewer assets to participate in the recovery, and "
       "withdrawals during the decline amplify the damage.",
       ("How far the portfolio falls in the first few years",
        "Withdrawals as spending rises with inflation",
        "Whether the portfolio recovers, and the final gap between "
         "the two orderings"),
       "The two sequences use identical returns and identical "
       "withdrawals; only the order differs. The gap between outcomes "
       "is the cost of bad timing, and it is why early-retirement "
       "flexibility is worth more than late-retirement flexibility.",
       "Exposure to an unfavourable early sequence, in dollars.",
       "stress-tester",
       related=("asset-allocation", "safe-withdrawal"),
       legacy=("sequence-risk-and-depletion", "sequence-and-longevity-risk",
               "stress-testing-assumptions-limits")),
    _t(9, "investing", "inflation-purchasing-power",
       "Inflation, volatility, and purchasing power",
       "What will our income actually buy in ten or twenty years?",
       "Nominal returns flatter; purchasing power is what spends. "
       "Inflation compounds quietly, fixed income loses real value, and "
       "healthcare costs often rise faster than general prices. "
       "Projections that mix nominal and real dollars mislead.",
       ("Real (today's-dollar) versus nominal balances, labelled",
        "Fixed pensions and annuities under inflation",
        "Volatility around the average, not just the average"),
       "Always ask which dollars a chart is drawn in. A balance that "
       "grows nominally while shrinking in purchasing power is not "
       "keeping up, whatever the statement says.",
       "Outcomes in purchasing power, clearly labelled.",
       "stress-tester",
       related=("managing-income-over-time", "asset-allocation"),
       legacy=("what-inflation-is", "inflation-compounds",
               "fixed-income-and-healthcare-inflation",
               "inflation-assumptions-in-projections",
               "averages-volatility-standard-deviation")),
    _t(10, "taxes-withdrawals", "retirement-taxation",
       "Understanding retirement taxation",
       "Which of our income is taxed as ordinary income, which at "
       "capital-gains rates, and which not at all?",
       "Retirement income is taxed by type: traditional withdrawals and "
       "most pension income as ordinary income, qualified dividends and "
       "long-term gains at preferential rates, Roth withdrawals not at "
       "all. Social Security taxation and Medicare premium tiers add "
       "further thresholds worth knowing before they are crossed.",
       ("Taxable income by type, for a stated tax year",
        "Effective rate versus marginal rate",
        "Thresholds where one more dollar costs more than its bracket"),
       "The marginal rate prices the next decision; the effective rate "
       "summarises the whole return. Confusing them leads to both "
       "over- and under-reacting to tax.",
       "Tax by income type, with the tax year stated.",
       "tax-withdrawal-lab",
       related=("account-structure", "withdrawal-sequencing"),
       legacy=("income-types-gains-dividends",
               "marginal-effective-brackets",
               "rmds-social-security-niit-irmaa")),
    _t(11, "taxes-withdrawals", "withdrawal-sequencing",
       "Withdrawal sequencing",
       "Which account should fund this year's spending -- taxable, "
       "traditional, or Roth?",
       "The order accounts are drawn changes lifetime tax, required "
       "distributions later, and the value left to heirs. Spending the "
       "tax-free account first feels cheap and can be expensive; "
       "deferring traditional withdrawals defers tax, it does not "
       "abolish it.",
       ("Lifetime tax under each ordering at identical net spending",
        "Balances by account over time, after estimated deferred tax",
        "How sequencing interacts with brackets and thresholds"),
       "Compare strategies on after-tax wealth over the whole horizon. "
       "An ordering that wins only by pushing tax past the end of the "
       "chart has not won.",
       "Lifetime after-tax wealth by withdrawal order.",
       "tax-withdrawal-lab",
       related=("retirement-taxation", "roth-rmds-brackets"),
       legacy=("roth-conversions-withdrawal-ordering",
               "cash-reserves-and-withdrawal-ordering")),
    _t(12, "taxes-withdrawals", "roth-rmds-brackets",
       "Roth conversions, RMDs, and tax brackets",
       "When is it worth paying tax now -- on a conversion or a larger "
       "withdrawal -- to pay less later?",
       "Required minimum distributions eventually force taxable income "
       "whether it is needed or not. Conversions and bracket-managed "
       "withdrawals move income into years and brackets of your "
       "choosing, at a known current cost, against an uncertain future "
       "rate.",
       ("Conversion tax cost now versus distributions avoided later",
        "Required distributions by age and account",
        "Bracket room available each year before thresholds"),
       "A conversion is a bet that today's rate beats tomorrow's, "
       "including survivor and heir brackets. It can be right without "
       "being certain; size it to the bracket, not to enthusiasm.",
       "Conversion cost against future tax avoided.",
       "tax-withdrawal-lab",
       related=("withdrawal-sequencing", "survivor-planning"),
       legacy=("required-minimum-distributions",
               "roth-conversions-withdrawal-ordering",
               "rmds-social-security-niit-irmaa")),
    _t(13, "healthcare-longevity", "medicare-healthcare-costs",
       "Medicare and healthcare costs",
       "What will healthcare actually cost -- premiums, deductibles, "
       "supplemental coverage, and out-of-pocket spending?",
       "Healthcare is several budgets wearing one label. Premiums are "
       "predictable, deductibles and cost-sharing vary with health, and "
       "income-related premium tiers link healthcare cost back to tax "
       "decisions. Separating the parts makes each plannable.",
       ("Premiums versus deductibles versus other out-of-pocket costs",
        "Supplemental coverage against uncovered exposure",
        "Income tiers that raise premiums"),
       "Budget the predictable parts as income needs and the variable "
       "parts as reserves. A single average healthcare number hides "
       "both.",
       "Healthcare cost split into plannable parts.",
       "healthcare-longevity-planner",
       related=("longevity-long-term-care", "retirement-taxation"),
       legacy=("medicare-parts-a-and-b", "part-d-advantage-medigap",
               "healthcare-costs-and-irmaa")),
    _t(14, "healthcare-longevity", "longevity-long-term-care",
       "Longevity and long-term care",
       "What changes if retirement lasts much longer than expected -- "
       "or care is needed for years?",
       "Longevity is the risk that makes every other risk bigger: more "
       "years of inflation, withdrawals, and healthcare. Long-term care "
       "is the concentrated version -- large costs, uncertain timing, "
       "and only partly insurable after the fact.",
       ("Outcomes at several planning horizons",
        "Care costs layered onto ordinary spending",
        "Which shortfalls appear only in long lives"),
       "Planning to an average life expectancy fails about half the "
       "time by construction. Choose a horizon deliberately and know "
       "what the plan does beyond it.",
       "Sensitivity of the plan to a longer life.",
       "healthcare-longevity-planner",
       related=("medicare-healthcare-costs", "safe-withdrawal"),
       legacy=("healthcare-inflation-and-long-term-care",
               "longevity-and-unexpected-expenses",
               "survivor-finances-and-long-term-care")),
    _t(15, "healthcare-longevity", "survivor-planning",
       "Survivor planning",
       "After one spouse dies, what income remains, what spending "
       "remains, and what tax bracket applies?",
       "Household income usually falls more than household spending: "
       "one Social Security benefit ends, pensions may step down, and "
       "the survivor files as a single taxpayer on similar income. "
       "Plans that work for a couple can quietly fail for the survivor.",
       ("Survivor income versus survivor expenses",
        "Single-filer brackets on household income",
        "Beneficiary and account-title readiness"),
       "Run the survivor year explicitly, in both directions. It is "
       "the most common way a sound-looking plan turns out to have a "
       "hole in it.",
       "Survivor income, expenses, and tax, recalculated.",
       "resilience-analyzer",
       related=("income-sources", "roth-rmds-brackets",
                "estate-beneficiaries"),
       legacy=("spousal-and-survivor-benefits",
               "survivor-finances-and-long-term-care")),
    # Section 6: unnumbered protection reference topics.
    _t(None, "protecting-wealth", "emergency-reserves",
       "Emergency reserves and liquidity",
       "How much cash is enough, and what is it costing to hold?",
       "Reserves turn surprises into inconveniences instead of forced "
       "sales. Beyond a point, though, idle cash is a slow loss to "
       "inflation. The right size depends on income dependability and "
       "spending flexibility, not a universal rule.",
       ("Months of essential spending held in cash",
        "Liquidity after a one-time expense",
        "Return forgone on oversized reserves"),
       "Judge reserves against the shocks they are for. Cash that "
       "prevents selling in a downturn earns its keep; cash beyond "
       "that is an allocation decision.",
       "Liquidity measured against plausible shocks.",
       "resilience-analyzer",
       related=("retirement-balance-sheet", "major-purchases"),
       legacy=("cash-reserves-and-withdrawal-ordering",)),
    _t(None, "protecting-wealth", "debt-mortgage",
       "Debt and mortgage decisions",
       "Should the mortgage be paid off, kept, or refinanced in "
       "retirement?",
       "A mortgage in retirement is a fixed claim on variable income, "
       "and paying it off is a guaranteed return equal to its rate -- "
       "bought with liquidity. The comparison is rate against "
       "portfolio, and certainty against flexibility.",
       ("Withdrawal need with and without the payment",
        "Liquidity remaining after a payoff",
        "Tax treatment of the accounts funding a payoff"),
       "Neither answer is universally right. What matters is whether "
       "the remaining liquid portfolio still funds spending through a "
       "bad sequence.",
       "Payoff judged on liquidity and withdrawal need.",
       "resilience-analyzer",
       related=("emergency-reserves", "retirement-cash-flow"),
       legacy=("downturns-and-housing-changes",
               "guaranteed-income-and-home-equity")),
    _t(None, "protecting-wealth", "estate-beneficiaries",
       "Estate and beneficiary considerations",
       "Will accounts pass as intended, and what tax will heirs face?",
       "Beneficiary designations override wills for most retirement "
       "accounts, and inherited traditional accounts carry compressed "
       "distribution timelines for many heirs. Titles and designations "
       "are financial decisions, not paperwork.",
       ("Designations current on every account",
        "Heirs' likely tax on inherited traditional balances",
        "Roth share as a tax-free inheritance"),
       "The cheapest estate work is keeping designations and titles "
       "aligned with intent. Account-type mix then decides how much "
       "of the inheritance arrives after tax.",
       "Inheritance after tax, by account type.",
       "resilience-analyzer",
       related=("survivor-planning", "account-structure"),
       legacy=("beneficiaries-estate-inherited-accounts",)),
    _t(None, "protecting-wealth", "fraud-investment-risk",
       "Financial fraud and investment risk",
       "How do we protect the plan from scams, unsuitable products, "
       "and our own worst week?",
       "Retirees are targeted because balances are large and decisions "
       "feel urgent. Cooling-off rules, verification habits, and "
       "scepticism toward guaranteed high returns protect more wealth "
       "than most product choices.",
       ("Verification steps before any large transfer",
        "Products whose costs or lock-ins are hard to state plainly",
        "Trusted-contact and account-alert arrangements"),
       "Any opportunity that cannot survive a week of checking is "
       "not an opportunity. Process, decided in advance, beats "
       "judgement under pressure.",
       "A verification process decided before it is needed.",
       "resilience-analyzer",
       related=("emergency-reserves",),
       legacy=("stress-testing-assumptions-limits",)),
    _t(None, "protecting-wealth", "major-purchases",
       "Planning for major purchases and unexpected expenses",
       "What does a large one-time expense do to the rest of the plan?",
       "Roofs, cars, family help, and the trip of a lifetime are "
       "legitimate uses of retirement wealth -- priced properly. The "
       "question is what a lump sum does to withdrawal need and "
       "liquidity in the years after it.",
       ("Withdrawal rate before and after the expense",
        "Which account funds it, and at what tax cost",
        "Liquidity remaining for the next surprise"),
       "A purchase the plan absorbs with a small rate increase is "
       "affordable in the only sense that matters. Price it in "
       "withdrawal-rate terms, not only in dollars.",
       "One-time expenses priced against sustainability.",
       "resilience-analyzer",
       related=("emergency-reserves", "safe-withdrawal"),
       legacy=("longevity-and-unexpected-expenses",
               "downturns-and-housing-changes")),
)

def _overlay_content(topics):
    """Merge Agent-2 prose (topics_content, keyed by number) into the
    catalog. Arch ids/tool assignment/legacy mapping stay authoritative;
    content supplies question/context/examine/interpretation/detail."""
    from dataclasses import replace

    try:
        from education.topics_content import TOPICS as _CONTENT
    except ImportError:  # ui.education package import (tests)
        from ui.education.topics_content import TOPICS as _CONTENT
    by_number = {t["number"]: t for t in _CONTENT}
    merged = []
    for topic in topics:
        content = by_number.get(topic.number)
        if content is None:
            merged.append(topic)
            continue
        interp = content["interpretation"]
        assum = content["assumptions"]
        detail = content["further_detail"]
        merged.append(replace(
            topic,
            question=content["question"],
            context=content["context"],
            examine=tuple(interp["look_for"]),
            interpretation=" ".join(interp["tradeoffs"]),
            analysis_prompt=content["analysis"]["prompt"],
            assumptions_note=" ".join(
                [assum["dollar_basis"], *assum["defaults"],
                 *assum["limitations"]]),
            further_detail=" ".join([detail["body"], *detail["points"]]),
            tradeoffs=tuple(interp["tradeoffs"]),
            cannot_conclude=tuple(interp["cannot_conclude"]),
            sources=tuple(content["source_ids"]),
        ))
    return tuple(merged)


TOPICS = _overlay_content(TOPICS)

TOPICS_BY_ID = {t.id: t for t in TOPICS}
NUMBERED_TOPICS = tuple(t for t in TOPICS if t.number is not None)

# Dashboard subjects (spec section 6): five doors plus the full library.
SUBJECTS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("Income planning", "Income sources and withdrawals",
     ("understanding-finances", "sustainable-income")),
    ("Investing", "Portfolio risk and returns", ("investing",)),
    ("Taxes", "Withdrawals and tax strategy", ("taxes-withdrawals",)),
    ("Healthcare", "Medicare and longevity", ("healthcare-longevity",)),
    ("Financial protection", "Unexpected events and risks",
     ("protecting-wealth",)),
    ("All topics", "Browse the full reference library",
     tuple(s.id for s in SECTIONS)),
)


def topics_in_section(section_id: str) -> tuple[Topic, ...]:
    return tuple(t for t in TOPICS if t.section_id == section_id)


def topics_for_subject(name: str) -> tuple[Topic, ...]:
    for subject, _blurb, section_ids in SUBJECTS:
        if subject == name:
            return tuple(t for t in TOPICS if t.section_id in section_ids)
    return ()


def topic_by_number(number: int) -> Topic | None:
    return next((t for t in NUMBERED_TOPICS if t.number == number), None)


def tool_for_topic(topic: Topic) -> ToolSpec:
    return TOOLS_BY_ID[topic.tool_id]


def topics_for_tool(tool_id: str) -> tuple[Topic, ...]:
    tool = TOOLS_BY_ID[tool_id]
    return tuple(t for t in TOPICS if t.tool_id == tool.id)


def topic_neighbors(topic_id: str) -> tuple[Topic | None, Topic | None]:
    """Previous/next in catalog order. A hint only; nothing is gated."""
    ids = [t.id for t in TOPICS]
    if topic_id not in ids:
        return None, None
    i = ids.index(topic_id)
    return (TOPICS[i - 1] if i else None,
            TOPICS[i + 1] if i + 1 < len(TOPICS) else None)


def search_topics(query: str) -> list[Topic]:
    needle = (query or "").strip().lower()
    if not needle:
        return []
    return [t for t in TOPICS
            if needle in t.title.lower() or needle in t.question.lower()
            or needle in t.context.lower()]


def continue_target(progress) -> Topic | None:
    """Topic to resume: last topic viewed, else the Start-here topic.

    ``progress`` is duck-typed (``last_topic_id`` attribute or mapping key)
    so this module never imports the persistence layer.
    """
    last = getattr(progress, "last_topic_id", None)
    if last is None and isinstance(progress, dict):
        last = progress.get("last_topic_id")
    if last in TOPICS_BY_ID:
        return TOPICS_BY_ID[last]
    return TOPICS_BY_ID["retirement-balance-sheet"]


# -- tool renderer registry (Agents 3-5 register; dashboard dispatches) --
_RENDERERS: dict[str, Callable] = {}


def register_tool_renderer(tool_id: str, renderer: Callable) -> None:
    """Register ``renderer(st, topic)`` for a flagship tool.

    Duplicate registration raises: two tools claiming one id is an
    integration bug, not a coin flip.
    """
    tool = TOOLS_BY_ID.get(tool_id)
    if tool is None:
        raise ValueError(f"unknown tool {tool_id!r}")
    if tool.id in _RENDERERS:
        raise ValueError(f"tool renderer already registered: {tool.id}")
    _RENDERERS[tool.id] = renderer


def tool_renderer(tool_id: str) -> Callable | None:
    tool = TOOLS_BY_ID.get(tool_id)
    return _RENDERERS.get(tool.id) if tool else None


def validate_catalog(topics: Iterable[Topic] = TOPICS,
                     sections: Iterable[Section] = SECTIONS,
                     tools: Iterable[ToolSpec] = TOOLS) -> None:
    """Raise ValueError on any catalog defect. Run in tests, not per render."""
    topics, sections, tools = list(topics), list(sections), list(tools)
    if len(sections) != 6:
        raise ValueError(f"expected 6 sections, got {len(sections)}")
    numbers = sorted(t.number for t in topics if t.number is not None)
    if numbers != list(range(1, 16)):
        raise ValueError(f"numbered topics must be 1..15, got {numbers}")
    ids = [t.id for t in topics]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate topic id")
    section_ids = {s.id for s in sections}
    tool_ids = {t.id for t in tools}
    if len(tools) != 5:
        raise ValueError(f"expected 5 flagship tools, got {len(tools)}")
    for topic in topics:
        where = f"topic {topic.id!r}"
        if topic.section_id not in section_ids:
            raise ValueError(f"{where}: unknown section {topic.section_id!r}")
        if topic.tool_id not in tool_ids:
            raise ValueError(f"{where}: unknown tool {topic.tool_id!r}")
        for name in ("title", "question", "context", "interpretation",
                     "key_output"):
            if not getattr(topic, name).strip():
                raise ValueError(f"{where}: empty {name}")
        if not topic.examine:
            raise ValueError(f"{where}: empty examine list")
        for related in topic.related:
            if related not in ids or related == topic.id:
                raise ValueError(f"{where}: bad related topic {related!r}")
        if topic.number is not None:
            tool = next(t for t in tools if t.id == topic.tool_id)
            if topic.number not in tool.topic_numbers:
                raise ValueError(
                    f"{where}: tool {tool.id} does not claim topic "
                    f"{topic.number}")
    for section in sections:
        if not any(t.section_id == section.id for t in topics):
            raise ValueError(f"section {section.id!r} has no topics")
