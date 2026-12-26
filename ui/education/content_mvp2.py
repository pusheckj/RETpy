"""Retirement Education Mode curriculum content (Modules 6-10).

Same data-only schema as ``content_mvp`` (Modules 1-5): plain dicts and
lists, no Streamlit, no financial calculations. ``MODULES`` here holds
numbers 6-10 only; integration concatenates it after the MVP modules.
``GLOSSARY`` and ``SOURCES`` hold only entries new to these modules, so
concatenating them with the MVP lists creates no duplicates; lessons may
reference glossary terms and source ids defined in either file.

Worked-example figures are illustrative, rounded, and stated with their
assumptions. Annually adjusted dollar amounts (tax brackets, Medicare
premiums, IRMAA thresholds) are deliberately not hard-coded; structural
rules state their years and point at the cited source. Where RETpy does
not model something (estate planning, survivor step-downs in the
simulation, coverage determinations), lessons say so plainly.
"""

from __future__ import annotations

CONTENT_VERSION = "1.1.0"


def _inp(name, label, unit, default, minimum, maximum):
    return {
        "name": name,
        "label": label,
        "unit": unit,
        "default": default,
        "minimum": minimum,
        "maximum": maximum,
    }


def _check(question, options, correct_index, explanation):
    return {
        "question": question,
        "options": options,
        "correct_index": correct_index,
        "explanation": explanation,
    }


def _lesson(
    id,
    title,
    minutes,
    covers,
    concept,
    why_it_matters,
    example,
    visualization,
    experiment,
    connect,
    knowledge_checks,
    summary,
    glossary_terms,
    source_ids,
):
    return {
        "id": id,
        "title": title,
        "minutes": minutes,
        "covers": covers,
        "concept": concept,
        "why_it_matters": why_it_matters,
        "example": example,
        "visualization": visualization,
        "experiment": experiment,
        "connect": connect,
        "knowledge_checks": knowledge_checks,
        "summary": summary,
        "glossary_terms": glossary_terms,
        "source_ids": source_ids,
    }


MODULES = [
    {
        "id": "market-risk-and-simulations",
        "number": 6,
        "title": "Market Risk and Retirement Simulations",
        "tagline": "What projections can tell you, and what they cannot.",
        "learning_outcome": (
            "You can interpret retirement projections and understand " "their limitations."
        ),
        "topics": [
            "Historical versus expected returns",
            "Average returns",
            "Volatility",
            "Standard deviation",
            "Sequence-of-returns risk",
            "Longevity risk",
            "Monte Carlo simulations",
            "Success rates",
            "Failure rates",
            "Historical stress testing",
            "Model assumptions",
            "Limitations of simulations",
        ],
        "lessons": [
            _lesson(
                "averages-volatility-standard-deviation",
                "Averages, volatility, and standard deviation",
                5,
                [
                    "Historical versus expected returns",
                    "Average returns",
                    "Volatility",
                    "Standard deviation",
                ],
                (
                    "Historical returns record what happened; expected returns assume the "
                    "future, based on yields, valuations, and growth, and promise nothing. "
                    "An average also conceals the path: few years land near it. Volatility, "
                    "measured as standard deviation, describes the spread. At 6% expected "
                    "return and 12% standard deviation, roughly two years in three fall "
                    "between -6% and +18%, with worse and better years outside."
                ),
                (
                    "A plan built only on the average looks smoother than reality. The "
                    "spread shows how severe an ordinary bad year can be, and therefore "
                    "what cash reserves and spending flexibility must withstand."
                ),
                {
                    "title": "The average is not what you keep",
                    "body": (
                        
                            "$100,000 gains 20% to $120,000, then loses 10% to $108,000. "
                            "The simple average is +5% a year, but growth totals 8% over "
                            "two years, about 3.9% compounded annually. Wider swings widen "
                            "this gap between simple and compounded returns. Called "
                            "volatility drag, it is arithmetic, not a fee."
                        
                    ),
                },
                {
                    "kind": "range",
                    "title": "Where yearly returns tend to land",
                    "description": (
                        
                            "Horizontal band centered on 6% expected return, spanning -6% "
                            "to +18% at one standard deviation (12%), with unusually bad "
                            "and good years marked beyond it."
                        
                    ),
                    "alt_text": (
                        
                            "Expected return 6%, standard deviation 12%. About two years in "
                            "three fall between -6% and +18%; roughly one in six is worse."
                        
                    ),
                },
                {
                    "title": "Widen the swings",
                    "instructions": (
                        
                            "Hold average return fixed and raise volatility. Observe the "
                            "widening outcome range, earlier balance dips, and lower median "
                            "result. Hypothetical only; your saved plan is unchanged."
                        
                    ),
                    "inputs": [
                        _inp(
                            "expected_return_pct", "Expected return", "percent per year", 6, 0, 12
                        ),
                        _inp(
                            "volatility_pct",
                            "Volatility (standard deviation)",
                            "percent",
                            12,
                            0,
                            30,
                        ),
                        _inp("starting_balance", "Starting balance", "USD", 500000, 0, 5000000),
                        _inp("years", "Years", "years", 30, 5, 50),
                    ],
                    "observe": (
                        "The same average with wider swings produces more "
                        "very good and very bad retirements, and a lower "
                        "typical (median) outcome."
                    ),
                },
                {
                    "prompt": (
                        
                            "What return and volatility assumptions does your projection "
                            "use for stocks and bonds, historical averages or "
                            "forward-looking estimates? If unknown, treat its result as the "
                            "middle of a wide range, not a forecast."
                        
                    ),
                    "profile_concepts": [
                        "expected return assumptions",
                        "volatility assumptions",
                        "asset allocation",
                    ],
                    "fallback": (
                        "If you cannot find them, treat any single-number "
                        "projection as the middle of a wide range, not a "
                        "forecast."
                    ),
                },
                [
                    _check(
                        (
                            "A portfolio gains 20 percent, then loses 10 percent. What "
                            "happened to $100,000?"
                        ),
                        [
                            "It grew to $110,000, matching the 5 percent average",
                            "It grew to $108,000, less than the simple average suggests",
                            "It stayed at $100,000",
                            "It fell to $90,000",
                        ],
                        1,
                        (
                            "$100,000 rises to $120,000, then falls to $108,000. "
                            "Compounding gives about 3.9% annually, below the +5% simple "
                            "average because losses shrink the base."
                        ),
                    ),
                    _check(
                        (
                            "An expected return of 6 percent with 12 percent standard "
                            "deviation means:"
                        ),
                        [
                            "Returns will be close to 6 percent most years",
                            "Returns cannot fall below minus 6 percent",
                            (
                                "Many years land far from 6 percent; minus 6 to plus 18 "
                                "percent covers only about two years in three"
                            ),
                            "The investment is guaranteed to average 6 percent over 30 years",
                        ],
                        2,
                        (
                            "Standard deviation measures spread: about one year in three "
                            "falls outside -6% to +18%, and an expected return guarantees "
                            "nothing."
                        ),
                    ),
                ],
                {
                    "learned": (
                        "Historical returns describe the past."
                    ),
                    "why_it_matters": (
                        
                            "expected returns assume the future. Volatility shows how far "
                            "individual years stray from the average. Ask any projection "
                            "for its average, spread, and basis."
                        
                    ),
                    "can_evaluate": (
                        "You can ask of any projection: what average, what "
                        "spread, and historical or forward-looking?"
                    ),
                },
                ["Volatility", "Standard deviation", "Expected return"],
                ["sec-investor-basics", "morningstar-safe-withdrawal"],
            ),
            _lesson(
                "sequence-and-longevity-risk",
                "Sequence risk and longevity risk",
                5,
                ["Sequence-of-returns risk", "Longevity risk"],
                (
                    "Sequence risk arises when poor returns arrive early in retirement, "
                    "while withdrawals are made. Selling after a fall locks in losses and "
                    "leaves fewer shares for recovery, so return order alone can change the "
                    "outcome. Longevity risk is outliving the plan: funding to 85 may fail "
                    "at 95, and SSA tables imply a substantial chance one member of a "
                    "healthy 65-year-old couple reaches their 90s. Together, they give "
                    "inflation longer to erode income."
                ),
                (
                    "Guardrails, cash reserves, delayed Social Security, and guaranteed "
                    "income exist largely to blunt these risks. A plan should be tested "
                    "against both, not against average returns and average lifespan alone."
                ),
                {
                    "title": "Same returns, different order",
                    "body": (
                        
                            "Two retirees start with $500,000 and withdraw $25,000 yearly "
                            "for ten years. Both receive returns averaging 6%: -15, -10, "
                            "20, 18, 15, 12, 10, 5, 3, and 2%. Worst-first ends near "
                            "$488,000; reversed, worst-last ends near $545,000, about "
                            "$57,000 more. Withdrawals after early losses removed money "
                            "before recovery; only timing differed."
                        
                    ),
                },
                {
                    "kind": "line",
                    "title": "Two paths, identical average return",
                    "description": (
                        
                            "Two ten-year balance paths from $500,000 using identical "
                            "returns: losses first dips early and remains below losses last "
                            "throughout, despite the same average."
                        
                    ),
                    "alt_text": (
                        
                            "Same ten returns averaging 6%, with $25,000 annual "
                            "withdrawals. Losses first ends near $488,000; losses last near "
                            "$545,000."
                        
                    ),
                },
                {
                    "title": "Reorder the returns",
                    "instructions": (
                        
                            "Run the same returns worst-first, then worst-last, and extend "
                            "retirement length. Compare ending balances and how long funds "
                            "last."
                        
                    ),
                    "inputs": [
                        _inp("starting_balance", "Starting balance", "USD", 500000, 0, 5000000),
                        _inp("annual_withdrawal", "Annual withdrawal", "USD", 25000, 0, 200000),
                        _inp("retirement_years", "Retirement length", "years", 30, 10, 50),
                    ],
                    "observe": (
                        "Early losses hurt far more than late losses, and "
                        "adding years to the plan lowers success even when "
                        "nothing else changes."
                    ),
                },
                {
                    "prompt": (
                        
                            "How long does your plan assume you live, and what happens "
                            "after a poor first five years? Consider planning to 95 for at "
                            "least one spouse, then assessing spending flexibility."
                        
                    ),
                    "profile_concepts": [
                        "planning horizon age",
                        "withdrawal amount",
                        "cash reserves",
                    ],
                    "fallback": (
                        "A common starting point is planning to age 95 for "
                        "at least one spouse, then checking what spending "
                        "flexibility you would have after a bad start."
                    ),
                },
                [
                    _check(
                        "Why do early-retirement losses hurt more than late ones?",
                        [
                            "Taxes are higher early in retirement",
                            "Withdrawals after losses remove money before it can recover",
                            "Inflation is always highest at retirement",
                            "They do not; only the average return matters",
                        ],
                        1,
                        (
                            "Withdrawing from a shrunken portfolio locks in losses and "
                            "removes money before recovery. Later losses act on a larger "
                            "base built through growth."
                        ),
                    ),
                    _check(
                        "Longevity risk is best described as:",
                        [
                            "The risk that markets fall in the year you retire",
                            "The risk of outliving your money by living longer than planned",
                            "The risk that inflation stops",
                            "A risk only for people without pensions",
                        ],
                        1,
                        (
                            "Living to 95 rather than 85 adds a decade of spending. "
                            "Pensions and Social Security reduce, but rarely eliminate, the "
                            "exposure."
                        ),
                    ),
                ],
                {
                    "learned": (
                        
                            "Early losses combined with withdrawals cause lasting damage, "
                            "while longer life stretches every assumption."
                        
                    ),
                    "why_it_matters": (
                        
                            "Flexibility early and lifetime income are the principal "
                            "defenses. test a bad first five years and age 95."
                        
                    ),
                    "can_evaluate": (
                        "You can stress a plan by asking what a bad first "
                        "five years and a 95th birthday would each do to it."
                    ),
                },
                ["Sequence-of-returns risk", "Longevity risk", "Cash reserve"],
                ["ssa-life-expectancy", "guyton-klinger-2006"],
            ),
            _lesson(
                "monte-carlo-success-rates",
                "Monte Carlo simulations and success rates",
                6,
                [
                    "Monte Carlo simulations",
                    "Success rates",
                    "Failure rates",
                ],
                (
                    "Monte Carlo simulation runs a plan hundreds or thousands of times, "
                    "drawing different return and sometimes inflation sequences from "
                    "assumed distributions. The success rate is the share meeting the "
                    "defined condition, usually lasting to the plan's end; failure is the "
                    "remainder. Thus 85% success is not an 85% guarantee: reality is one "
                    "path, the model approximates the world, and you may adapt. Failure "
                    "timing matters; exhaustion at 78 differs from trimming spending at 90."
                ),
                (
                    "RETpy success rates invite two errors: treating 95% as guaranteed and "
                    "oversaving, or treating 80% as failure when modest spending "
                    "adjustments would repair most unsuccessful paths."
                ),
                {
                    "title": "Reading an 85 percent success rate",
                    "body": (
                        
                            "In 1,000 simulations, 850 portfolios last to age 95 and 150 "
                            "run out earlier, mostly after 88 following poor early returns: "
                            "85% success, 15% failure. A real retiree would likely see "
                            "trouble years ahead and trim discretionary spending, so "
                            "modeled failures overstate the chance of reaching zero without "
                            "warning."
                        
                    ),
                },
                {
                    "kind": "bar",
                    "title": "1,000 modeled retirements",
                    "description": (
                        
                            "A bar dividing 1,000 modeled retirements into 850 successful "
                            "runs and 150 failures, with failures labeled by exhaustion "
                            "age, mostly after 88."
                        
                    ),
                    "alt_text": (
                        
                            "Of 1,000 simulations, 850 lasted to age 95; 150 ran out "
                            "earlier, mostly after 88. Success 85%, failure 15%."
                        
                    ),
                },
                {
                    "title": "Move the success rate",
                    "instructions": (
                        
                            "Change one input at a time, spending, length, allocation, "
                            "return, volatility, inflation, and note which moves success "
                            "most and what spending flexibility buys."
                        
                    ),
                    "inputs": [
                        _inp(
                            "annual_spending",
                            "Annual spending from portfolio",
                            "USD",
                            40000,
                            0,
                            300000,
                        ),
                        _inp("stock_pct", "Stock allocation", "percent", 60, 0, 100),
                        _inp(
                            "expected_return_pct", "Expected return", "percent per year", 6, 0, 12
                        ),
                        _inp("volatility_pct", "Volatility", "percent", 12, 0, 30),
                        _inp("inflation_pct", "Inflation", "percent per year", 2.5, 0, 8),
                        _inp("retirement_years", "Retirement length", "years", 30, 10, 50),
                    ],
                    "observe": (
                        "Spending and retirement length usually move the "
                        "success rate more than small changes in expected "
                        "return, and success rises quickly with modest "
                        "spending cuts."
                    ),
                },
                {
                    "prompt": (
                        
                            "What success condition and horizon does your projection use, "
                            "and when does money run out in failing runs? If only a "
                            "headline rate appears, ask what failure requires."
                        
                    ),
                    "profile_concepts": [
                        "success rate",
                        "planning horizon age",
                        "annual spending",
                    ],
                    "fallback": (
                        "If only a headline rate is shown, ask what "
                        "failure looks like and what spending change would "
                        "repair most failing paths."
                    ),
                },
                [
                    _check(
                        "A simulation reports 85 percent success. That means:",
                        [
                            "There is an 85 percent guarantee your retirement succeeds",
                            "85 percent of modeled scenarios met the defined success condition",
                            "You will keep 85 percent of your money",
                            "85 percent of retirees like you succeeded historically",
                        ],
                        1,
                        (
                            "It is the share of modeled scenarios meeting the stated "
                            "condition under stated assumptions, not a guarantee or "
                            "historical statistic for your single future."
                        ),
                    ),
                    _check(
                        "Two plans both show 85 percent success. What else should you compare?",
                        [
                            "Nothing; they are equally good",
                            "How bad failure is and when it happens in each",
                            "Which has the higher expected return assumption",
                            "Which ran more simulations",
                        ],
                        1,
                        (
                            "Failure at 90 after small trims differs fundamentally from "
                            "exhaustion at 75. Severity, timing, and capacity to adapt "
                            "matter alongside the headline rate."
                        ),
                    ),
                ],
                {
                    "learned": (
                        
                            "Monte Carlo estimates how often modeled futures meet a defined "
                            "condition."
                        
                    ),
                    "why_it_matters": (
                        
                            "Interpret success as a scenario share, examine failure "
                            "severity, and identify which inputs drive the result."
                        
                    ),
                    "can_evaluate": (
                        "You can ask what success means, what failure "
                        "looks like, and which inputs move the result."
                    ),
                },
                ["Monte Carlo simulation", "Success rate", "Failure rate"],
                ["sec-investor-basics", "trinity-study"],
            ),
            _lesson(
                "stress-testing-assumptions-limits",
                "Stress testing, assumptions, and model limits",
                5,
                [
                    "Historical stress testing",
                    "Model assumptions",
                    "Limitations of simulations",
                ],
                (
                    "Historical stress testing replays a plan through past sequences, "
                    "retiring before the 1973-74 bear market and high inflation, or the "
                    "2000-02 and 2008 declines, to ask whether it would have survived. "
                    "Simulations also depend on assumed returns, volatility, inflation, "
                    "taxes, spending, lifespan, and whether returns cluster realistically. "
                    "Most assume fixed inflation-adjusted spending, simplify taxes and "
                    "healthcare, omit behavior, and exclude structural market or policy "
                    "change. They compare choices under assumptions; they do not predict."
                ),
                (
                    "Assumptions determine how much confidence a result deserves. A plan "
                    "surviving historical stresses and varied assumptions is sturdier than "
                    "one tuned to a single optimistic input set."
                ),
                {
                    "title": "Retiring into 1973",
                    "body": (
                        
                            "A 1973 retiree faced steep stock losses while inflation, about "
                            "9% that year, reached double digits in 1974. Withdrawals "
                            "bought less from a shrinking portfolio. Fixed real spending "
                            "often failed this sequence at otherwise plausible withdrawal "
                            "rates. In illustrative replays, guardrail cuts near 10% after "
                            "poor years can enable survival, hence pairing stress tests "
                            "with adjustment rules."
                        
                    ),
                },
                {
                    "kind": "line",
                    "title": "One plan, three historical starts",
                    "description": (
                        
                            "Three balance paths for one plan beginning in 1973, 2000, and "
                            "2008; 1973 falls fastest as losses coincide with high "
                            "inflation."
                        
                    ),
                    "alt_text": (
                        
                            "The 1973 start struggles most, combining losses with "
                            "double-digit inflation. The 2000 and 2008 starts dip sharply, "
                            "then recover amid moderate inflation."
                        
                    ),
                },
                {
                    "title": "Break your own plan",
                    "instructions": (
                        
                            "Lower returns, raise inflation, and lengthen retirement "
                            "separately, then together. Identify what breaks the plan and "
                            "what spending adjustment repairs it."
                        
                    ),
                    "inputs": [
                        _inp(
                            "expected_return_pct", "Expected return", "percent per year", 6, 0, 12
                        ),
                        _inp("inflation_pct", "Inflation", "percent per year", 2.5, 0, 8),
                        _inp(
                            "annual_spending",
                            "Annual spending from portfolio",
                            "USD",
                            40000,
                            0,
                            300000,
                        ),
                        _inp("retirement_years", "Retirement length", "years", 30, 10, 50),
                    ],
                    "observe": (
                        "Combined stresses, low returns plus high inflation "
                        "plus long life, break plans that survive each "
                        "stress alone."
                    ),
                },
                {
                    "prompt": (
                        
                            "Which assumptions would hurt most if wrong, and would your "
                            "plan survive a 1973-style start? Test one pessimistic set; "
                            "survival with modest trims suggests robustness."
                        
                    ),
                    "profile_concepts": [
                        "return and inflation assumptions",
                        "spending flexibility",
                        "planning horizon age",
                    ],
                    "fallback": (
                        "Test one pessimistic set of assumptions; if the "
                        "plan still works with modest spending trims, it is "
                        "probably robust enough."
                    ),
                },
                [
                    _check(
                        "A historical stress test shows:",
                        [
                            "What will happen in the next downturn",
                            "Whether the plan would have survived a specific past sequence",
                            "The average return of the next 30 years",
                            "That history always repeats",
                        ],
                        1,
                        (
                            "It replays a specific past sequence, such as 1973, through the "
                            "plan. That tests robustness; it does not forecast the next "
                            "downturn."
                        ),
                    ),
                    _check(
                        "The biggest limitation of most retirement simulations is that they:",
                        [
                            "Run too many scenarios",
                            "Assume fixed spending and simplified taxes, health, and behavior",
                            "Use computers instead of formulas",
                            "Ignore market returns entirely",
                        ],
                        1,
                        (
                            "Real retirees adapt, while taxes, healthcare, behavior, and "
                            "policy are messier than modeled. Results compare choices under "
                            "assumptions, not predict an individual future."
                        ),
                    ),
                ],
                {
                    "learned": (
                        
                            "Stress tests replay adverse history, but assumptions govern "
                            "every result and models simplify spending, taxes, health, and "
                            "behavior."
                        
                    ),
                    "why_it_matters": (
                        
                            "Prefer robustness across assumptions to precision under one "
                            "optimistic set."
                        
                    ),
                    "can_evaluate": (
                        "You can name the assumptions that matter and ask "
                        "how the plan behaves when they are wrong together."
                    ),
                },
                ["Stress test", "Monte Carlo simulation", "Success rate"],
                ["bengen-1994", "morningstar-safe-withdrawal"],
            ),
        ],
    },
]

MODULES.append(
    {
        "id": "taxes-in-retirement",
        "number": 7,
        "title": "Taxes in Retirement",
        "tagline": "Which account you withdraw from changes what you keep.",
        "learning_outcome": (
            "You understand why the type of account you withdraw from "
            "matters and how taxes influence retirement income."
        ),
        "topics": [
            "Taxable versus tax-deferred versus tax-free accounts",
            "Traditional IRA and 401(k) taxation",
            "Roth IRA taxation",
            "Capital gains",
            "Dividends",
            "Ordinary income",
            "Marginal tax brackets",
            "Effective tax rates",
            "Standard deductions",
            "Required minimum distributions",
            "Social Security taxation",
            "Net Investment Income Tax (NIIT)",
            "Medicare IRMAA",
            "Roth conversions",
            "Withdrawal ordering",
            "Tax-efficient retirement income",
        ],
        "lessons": [
            _lesson(
                "account-tax-treatment",
                "Taxable, tax-deferred, and tax-free accounts",
                5,
                [
                    "Taxable versus tax-deferred versus tax-free accounts",
                    "Traditional IRA and 401(k) taxation",
                    "Roth IRA taxation",
                ],
                (
                    "Accounts differ in tax timing. Brokerage money is already taxed, then "
                    "taxed annually on interest, dividends, and gains when sold. "
                    "Traditional IRAs and 401(k)s may be pre-tax initially, although IRA "
                    "deductibility can be limited by workplace coverage for you or a "
                    "spouse, grow untaxed, and face ordinary tax on withdrawals, after-tax "
                    "basis recovered pro rata; RMDs apply. Roth contributions are "
                    "after-tax; qualified withdrawals, generally after 59½ and five years, "
                    "are federally tax-free, no owner RMDs."
                ),
                (
                    "Account location determines how much of each withdrawal you keep, your "
                    "control over annual taxable income, and exposure to future tax-rate "
                    "changes. Equal balances can have materially different after-tax value."
                ),
                {
                    "title": "Three accounts, three different dollars",
                    "body": (
                        
                            "Withdraw $10,000 from each at a 22% marginal rate, assuming "
                            "the traditional IRA is fully pre-tax. It adds $10,000 of "
                            "ordinary income and about $2,200 tax, leaving $7,800. A "
                            "qualified Roth withdrawal leaves $10,000. Selling $10,000 of "
                            "brokerage assets with $6,000 basis realizes a $4,000 gain; at "
                            "15%, tax is about $600, leaving $9,400."
                        
                    ),
                },
                {
                    "kind": "bar",
                    "title": "What $10,000 withdrawn leaves you",
                    "description": (
                        
                            "Bars comparing after-tax proceeds from $10,000 withdrawals: "
                            "traditional IRA about $7,800, brokerage about $9,400, and Roth "
                            "IRA $10,000 at illustrative rates."
                        
                    ),
                    "alt_text": (
                        
                            "Traditional IRA leaves $7,800 after about $2,200 tax; "
                            "brokerage leaves $9,400 after tax on a $4,000 gain; qualified "
                            "Roth leaves $10,000."
                        
                    ),
                },
                {
                    "title": "Compare the same withdrawal",
                    "instructions": (
                        
                            "Withdraw the same amount from traditional, Roth, and brokerage "
                            "accounts; vary marginal rate and brokerage basis to compare "
                            "after-tax spending money."
                        
                    ),
                    "inputs": [
                        _inp(
                            "withdrawal_amount",
                            "Withdrawal from each account",
                            "USD",
                            10000,
                            0,
                            200000,
                        ),
                        _inp("marginal_rate_pct", "Marginal ordinary rate", "percent", 22, 0, 40),
                        _inp("capital_gains_rate_pct", "Capital-gains rate", "percent", 15, 0, 30),
                        _inp(
                            "cost_basis_pct",
                            "Brokerage cost basis share",
                            "percent of sale",
                            60,
                            0,
                            100,
                        ),
                    ],
                    "observe": (
                        "The traditional account's tax depends on your "
                        "bracket that year, the brokerage tax only on the "
                        "gain portion, and the qualified Roth withdrawal "
                        "not at all."
                    ),
                },
                {
                    "prompt": (
                        
                            "How is your money divided among taxable, tax-deferred, and "
                            "Roth accounts? Total each separately: heavy traditional "
                            "balances generally allow less control over annual taxable "
                            "income."
                        
                    ),
                    "profile_concepts": [
                        "traditional account balances",
                        "Roth account balances",
                        "taxable brokerage balance and basis",
                    ],
                    "fallback": (
                        "Add up each type separately; a household heavy in "
                        "traditional accounts has less control over yearly "
                        "taxable income than one with Roth and brokerage "
                        "money too."
                    ),
                },
                [
                    _check(
                        "A qualified Roth IRA withdrawal is:",
                        [
                            "Taxed as ordinary income",
                            "Free of federal income tax",
                            "Taxed only on the gain portion",
                            "Subject to required minimum distributions for the owner",
                        ],
                        1,
                        (
                            "Roth contributions were taxed initially, so qualified "
                            "withdrawals are federally tax-free and original owners have no "
                            "RMDs. Traditional withdrawals are ordinary income."
                        ),
                    ),
                    _check(
                        (
                            "Why is $100,000 in a traditional IRA worth less than $100,000 "
                            "in a Roth IRA?"
                        ),
                        [
                            "Traditional IRAs charge higher fees by law",
                            "Tax is still owed on traditional withdrawals",
                            "Roth IRAs earn higher returns",
                            "It is not; they are identical",
                        ],
                        1,
                        (
                            "The traditional balance remains pre-tax: at 22%, roughly "
                            "$22,000 represents future tax. The Roth balance is already "
                            "after-tax, so equal balances differ materially."
                        ),
                    ),
                ],
                {
                    "learned": (
                        "Brokerage accounts face annual tax and tax on gains."
                    ),
                    "why_it_matters": (
                        
                            "traditional accounts are taxed on withdrawal. qualified Roth "
                            "withdrawals are tax-free. Compare withdrawals by proceeds "
                            "retained, not headline amount."
                        
                    ),
                    "can_evaluate": (
                        "You can compare withdrawals by what you keep, not "
                        "by the headline amount."
                    ),
                },
                ["Traditional IRA", "Roth IRA", "Taxable brokerage account"],
                ["irs-traditional-roth-iras"],
            ),
            _lesson(
                "income-types-gains-dividends",
                "Capital gains, dividends, and ordinary income",
                5,
                ["Capital gains", "Dividends", "Ordinary income"],
                (
                    "Ordinary income, wages, pensions, traditional withdrawals, interest, "
                    "and short-term gains, faces graduated rates. A capital gain is sale "
                    "proceeds above cost basis; assets held over one year receive "
                    "preferential federal rates of 0%, 15%, or 20%, depending on income. "
                    "Qualified dividends, generally from U.S. stocks held long enough, "
                    "receive those rates; nonqualified dividends and most interest are "
                    "ordinary. Capital losses offset gains, with a limited annual amount "
                    "against ordinary income and the remainder carried forward."
                ),
                (
                    "Income category determines its tax rate. Retirees can often choose "
                    "that category by selling appreciated assets, harvesting losses, or "
                    "using Roth funds, a lever rarely available while working."
                ),
                {
                    "title": "Same $20,000, different tax",
                    "body": (
                        
                            "Three retirees each receive $20,000. From a traditional IRA, "
                            "ordinary income costs about $4,400 at 22%. Selling long-held "
                            "brokerage shares with $12,000 basis creates an $8,000 "
                            "long-term gain, about $1,200 at 15%. Qualified dividends cost "
                            "about $3,000 at 15%, or potentially nothing within the 0% "
                            "capital-gains bracket."
                        
                    ),
                },
                {
                    "kind": "bar",
                    "title": "Tax on $20,000 by income type",
                    "description": (
                        
                            "Bars comparing tax on $20,000 as ordinary income, qualified "
                            "dividends, and a long-term gain within a sale, using stated "
                            "illustrative rates."
                        
                    ),
                    "alt_text": (
                        
                            "Tax is about $4,400 on ordinary income, $3,000 on qualified "
                            "dividends, and $1,200 on an $8,000 long-term gain; rates "
                            "illustrative."
                        
                    ),
                },
                {
                    "title": "Change the income type",
                    "instructions": (
                        
                            "Raise fixed spending money from each source in turn, vary "
                            "brokerage cost basis, and compare tax owed for identical "
                            "spending."
                        
                    ),
                    "inputs": [
                        _inp("amount_needed", "Spending money needed", "USD", 20000, 0, 300000),
                        _inp(
                            "cost_basis_pct",
                            "Brokerage cost basis share",
                            "percent of sale",
                            60,
                            0,
                            100,
                        ),
                        _inp("marginal_rate_pct", "Marginal ordinary rate", "percent", 22, 0, 40),
                    ],
                    "observe": (
                        "High-basis brokerage sales and qualified dividends "
                        "often cost less tax per spending dollar than "
                        "traditional withdrawals in higher brackets."
                    ),
                },
                {
                    "prompt": (
                        
                            "Which income types does your household receive annually, and "
                            "which can you time or choose? Classify last year's tax return; "
                            "controllable categories are your planning levers."
                        
                    ),
                    "profile_concepts": [
                        "dividend and interest income",
                        "brokerage cost basis",
                        "pension and Social Security income",
                    ],
                    "fallback": (
                        "List last year's income by type from your tax "
                        "return; the controllable types are your planning "
                        "levers."
                    ),
                },
                [
                    _check(
                        "A long-term capital gain is:",
                        [
                            (
                                "Profit on an asset held more than a year, usually taxed at "
                                "preferential rates"
                            ),
                            "Any profit, taxed as ordinary income",
                            "Tax-free if you are retired",
                            "Only possible inside an IRA",
                        ],
                        0,
                        (
                            "Holding over one year makes gains long-term, eligible for 0%, "
                            "15%, or 20% federal rates. Short-term gains are ordinary; IRA "
                            "gains are not taxed annually."
                        ),
                    ),
                    _check(
                        "Qualified dividends are taxed:",
                        [
                            "As ordinary income always",
                            "At the same preferential rates as long-term gains",
                            "Only by states",
                            "At a flat 25 percent",
                        ],
                        1,
                        (
                            "Qualified dividends receive capital-gains rates. Nonqualified "
                            "dividends and most interest are ordinary income, so the "
                            "classification on tax forms materially affects cost."
                        ),
                    ),
                ],
                {
                    "learned": (
                        
                            "Ordinary income, long-term gains, and qualified dividends face "
                            "different rates, and only a sale's gain is taxed."
                        
                    ),
                    "why_it_matters": (
                        "Estimate tax per spending dollar by source before choosing withdrawals."
                    ),
                    "can_evaluate": (
                        "You can estimate tax per spending dollar from "
                        "each account and income type."
                    ),
                },
                ["Capital gain", "Dividend", "Ordinary income", "Cost basis"],
                ["irs-capital-gains", "irs-dividends"],
            ),
            _lesson(
                "marginal-effective-brackets",
                "Marginal brackets, effective rates, and the standard deduction",
                5,
                [
                    "Marginal tax brackets",
                    "Effective tax rates",
                    "Standard deductions",
                ],
                (
                    "Federal tax is graduated by income slice. Marginal rate prices the "
                    "next dollar; effective rate, total tax divided by total income, is "
                    "usually lower through deductions and lower brackets, though credits or "
                    "a zero marginal rate can change that. The standard deduction taxes an "
                    "initial slice at zero, larger from 65. An enhanced senior deduction of "
                    "up to $6,000 per person 65+ applies for 2025-2028, phasing out at "
                    "higher modified AGI; check current IRS figures."
                ),
                (
                    "Confusing these rates causes costly errors: avoiding income from fear "
                    "of a bracket jump, although only dollars above a threshold face its "
                    "rate, or converting without noticing the top slice's cost."
                ),
                {
                    "title": "One household, two rates",
                    "body": (
                        
                            "A retired couple has $100,000 income and pays $12,000 federal "
                            "tax after deductions and lower brackets: a 12% effective rate. "
                            "Their next ordinary dollar falls in the 22% bracket, so "
                            "another $10,000 traditional withdrawal costs about $2,200, not "
                            "$1,200. Both rates are correct; they answer different "
                            "questions."
                        
                    ),
                },
                {
                    "kind": "stacked-bar",
                    "title": "Income sliced into brackets",
                    "description": (
                        
                            "Stacked bar of $100,000 income: standard deduction at zero, "
                            "then 10%, 12%, and 22% slices, with $12,000 total tax and "
                            "marginal slice labeled."
                        
                    ),
                    "alt_text": (
                        
                            "The deduction slice is untaxed; lower slices face 10% and 12%, "
                            "only the top 22%. Total tax $12,000 equals a 12% effective "
                            "rate."
                        
                    ),
                },
                {
                    "title": "Add income, watch both rates",
                    "instructions": (
                        
                            "Add ordinary income in steps; watch marginal rate jump at "
                            "thresholds, effective rate rise slowly, and measure room "
                            "remaining in the current bracket."
                        
                    ),
                    "inputs": [
                        _inp("base_income", "Existing taxable income", "USD", 80000, 0, 1000000),
                        _inp("extra_income", "Extra ordinary income", "USD", 10000, 0, 300000),
                    ],
                    "observe": (
                        "Tax on the extra income is set by the marginal "
                        "bracket it lands in, and bracket room is a "
                        "measurable quantity you can plan around."
                    ),
                },
                {
                    "prompt": (
                        
                            "What are your marginal and effective rates, and how much "
                            "bracket room remains this year? Your return gives effective "
                            "rate; filing-status tables give marginal rate."
                        
                    ),
                    "profile_concepts": [
                        "taxable income",
                        "filing status",
                        "standard deduction",
                    ],
                    "fallback": (
                        "Your last tax return shows total tax and taxable "
                        "income for the effective rate; the bracket tables "
                        "for your filing status give the marginal rate."
                    ),
                },
                [
                    _check(
                        "Crossing into a higher tax bracket means:",
                        [
                            "All your income is taxed at the higher rate",
                            "Only income above the threshold faces the higher rate",
                            "You owe a penalty",
                            "Your standard deduction disappears",
                        ],
                        1,
                        (
                            "Brackets are slices: one dollar into the 22% bracket is taxed "
                            "at 22%, leaving lower slices unchanged. Extra income alone "
                            "does not make you poorer."
                        ),
                    ),
                    _check(
                        "A Roth conversion decision should mainly be judged by:",
                        [
                            "Your effective rate",
                            "Your marginal rate on the converted amount, now versus later",
                            "Last year's tax refund",
                            "Your state sales tax rate",
                        ],
                        1,
                        (
                            "Converted dollars stack atop other income. Compare their "
                            "current marginal rate with the marginal rate expected when "
                            "traditional funds would otherwise be withdrawn."
                        ),
                    ),
                ],
                {
                    "learned": (
                        "Marginal rate prices the next dollar."
                    ),
                    "why_it_matters": (
                        
                            "effective rate summarizes the total bill. the standard "
                            "deduction zero-rates the first slice. Measure bracket room "
                            "before conversions or added withdrawals."
                        
                    ),
                    "can_evaluate": (
                        "You can price extra income correctly and measure "
                        "room left in a bracket."
                    ),
                },
                ["Marginal tax rate", "Effective tax rate", "Standard deduction"],
                ["irs-tax-brackets", "irs-standard-deduction"],
            ),
            _lesson(
                "rmds-social-security-niit-irmaa",
                "RMDs, Social Security taxation, NIIT, and IRMAA",
                6,
                [
                    "Required minimum distributions",
                    "Social Security taxation",
                    "Net Investment Income Tax (NIIT)",
                    "Medicare IRMAA",
                ],
                (
                    "RMDs from traditional accounts begin at 73 if born 1951-1959, or 75 if "
                    "born 1960 or later, using prior year-end balance and a life-expectancy "
                    "divisor. Rising combined income makes up to 85% of Social Security "
                    "taxable. NIIT adds 3.8% on investment income above non-indexed "
                    "modified AGI thresholds. IRMAA raises Medicare Part B and D premiums "
                    "in cliff-edged tiers based on income two years earlier. Together, "
                    "these can push effective marginal rates well above bracket rates."
                ),
                (
                    "Fill low brackets without tripping IRMAA, NIIT, or Social Security "
                    "phase-in, where an extra dollar can pull in 85 cents of benefits, and "
                    "reduce RMDs; shortfalls face 25% excise tax, generally 10% if timely "
                    "corrected."
                ),
                {
                    "title": "An RMD and a cliff edge",
                    "body": (
                        
                            "At 73, an $800,000 traditional IRA with divisor about 26.5 "
                            "requires roughly $30,200, taxed as ordinary income whether "
                            "needed or not. Separately, income one dollar above an IRMAA "
                            "threshold can cost a couple hundreds more in Medicare premiums "
                            "for a year, two years later. Near thresholds, small income "
                            "decisions have outsized costs."
                        
                    ),
                },
                {
                    "kind": "step",
                    "title": "Premiums step up at IRMAA thresholds",
                    "description": (
                        
                            "Step chart of Medicare premiums against income: flat within "
                            "IRMAA tiers, jumping at thresholds, with one dollar over "
                            "triggering the full step."
                        
                    ),
                    "alt_text": (
                        
                            "IRMAA premiums are flat within income tiers and jump at "
                            "thresholds. One dollar over raises premiums for a year, using "
                            "income from two years earlier."
                        
                    ),
                },
                {
                    "title": "Push income across thresholds",
                    "instructions": (
                        
                            "Add traditional withdrawals or conversions atop Social "
                            "Security; watch taxable benefits, NIIT exposure, and IRMAA "
                            "tiers as thresholds are crossed."
                        
                    ),
                    "inputs": [
                        _inp(
                            "social_security_income",
                            "Social Security benefits",
                            "USD",
                            40000,
                            0,
                            200000,
                        ),
                        _inp(
                            "extra_ordinary_income",
                            "Extra ordinary income",
                            "USD",
                            30000,
                            0,
                            500000,
                        ),
                        _inp("investment_income", "Investment income", "USD", 10000, 0, 500000),
                        _inp(
                            "traditional_balance",
                            "Traditional account balance",
                            "USD",
                            800000,
                            0,
                            10000000,
                        ),
                    ],
                    "observe": (
                        "The cost of extra income spikes in the Social "
                        "Security phase-in range and at IRMAA cliffs, then "
                        "falls back once thresholds are passed."
                    ),
                },
                {
                    "prompt": (
                        
                            "How close is your income to the next IRMAA tier, and how large "
                            "is your first RMD likely to be? Estimate it as traditional "
                            "balance divided by roughly 26 at 73; compare current Medicare "
                            "tiers."
                        
                    ),
                    "profile_concepts": [
                        "modified adjusted gross income",
                        "traditional account balances",
                        "Social Security benefits",
                    ],
                    "fallback": (
                        "Estimate the first RMD as the traditional balance "
                        "divided by roughly 26 at age 73, and compare your "
                        "income with the current IRMAA tiers on Medicare's "
                        "site."
                    ),
                },
                [
                    _check(
                        "IRMAA premium surcharges are based on:",
                        [
                            "Current-year income, gradually phased in",
                            "Income from two years earlier, in cliff-edged tiers",
                            "Your account balances",
                            "Your age alone",
                        ],
                        1,
                        (
                            "Medicare uses income from two years earlier and cliff-edged "
                            "tiers. A large conversion at 63 can therefore raise premiums "
                            "at 65."
                        ),
                    ),
                    _check(
                        "At most, what share of Social Security benefits is federally taxable?",
                        [
                            "50 percent",
                            "85 percent",
                            "100 percent",
                            "Benefits are never taxable",
                        ],
                        1,
                        (
                            "Combined income determines whether 0%, up to 50%, or up to 85% "
                            "of benefits are taxable. At least 15% is always excluded."
                        ),
                    ),
                ],
                {
                    "learned": (
                        
                            "RMDs force income, Social Security taxation phases in, NIIT "
                            "adds 3.8% above thresholds, and IRMAA cliffs use income from "
                            "two years prior."
                        
                    ),
                    "why_it_matters": (
                        "Identify ranges where extra dollars cost disproportionately."
                    ),
                    "can_evaluate": (
                        "You can spot income ranges where extra dollars "
                        "cost far more than the bracket rate."
                    ),
                },
                [
                    "Required minimum distribution (RMD)",
                    "Net Investment Income Tax (NIIT)",
                    "Income-Related Monthly Adjustment Amount (IRMAA)",
                ],
                ["irs-rmd", "irs-social-security-taxation", "irs-niit", "medicare-irmaa"],
            ),
            _lesson(
                "roth-conversions-withdrawal-ordering",
                "Roth conversions and tax-efficient withdrawal ordering",
                6,
                [
                    "Roth conversions",
                    "Withdrawal ordering",
                    "Tax-efficient retirement income",
                ],
                (
                    "A Roth conversion moves traditional funds to Roth, paying ordinary tax "
                    "now for tax-free qualified withdrawals and smaller future RMDs. It is "
                    "most attractive in low-income years, often after retirement but before "
                    "Social Security and RMDs, when bracket room is inexpensive. A common "
                    "withdrawal order is RMDs, brokerage, traditional to a bracket or IRMAA "
                    "threshold, then Roth; the optimum depends on current versus future "
                    "brackets, estate goals, and thresholds."
                ),
                (
                    "Ordering and conversions can change tax by tens of thousands over 30 "
                    "years without altering spending or investments. Fill low brackets, use "
                    "gains brackets and loss harvesting, watch IRMAA/NIIT, and preserve "
                    "Roth for high-expense years."
                ),
                {
                    "title": "Filling a bracket on purpose",
                    "body": (
                        
                            "A couple retires at 62, delays Social Security, and has little "
                            "other income. Converting about $60,000 annually within the 12% "
                            "bracket for eight years moves roughly $480,000 to Roth, well "
                            "short of filling that bracket after the standard deduction. "
                            "Future RMDs shrink, and Roth spending need not raise taxable "
                            "income. Later conversions might face 22% or 24%."
                        
                    ),
                },
                {
                    "kind": "bar",
                    "title": "Traditional balance with and without conversions",
                    "description": (
                        
                            "Bars comparing traditional IRA balance and first RMD at 73 "
                            "without conversions versus after eight years of "
                            "bracket-filling conversions annually."
                        
                    ),
                    "alt_text": (
                        
                            "Eight years converting within the 12% bracket moves about "
                            "$480,000 to Roth, leaving a much smaller traditional balance "
                            "and first RMD at 73."
                        
                    ),
                },
                {
                    "title": "Convert and reorder",
                    "instructions": (
                        
                            "Try conversions filling different brackets and compare "
                            "lifetime tax and RMDs; then reorder withdrawals and observe "
                            "taxable income by year."
                        
                    ),
                    "inputs": [
                        _inp(
                            "annual_conversion", "Annual Roth conversion", "USD", 60000, 0, 500000
                        ),
                        _inp("conversion_years", "Years of conversions", "years", 8, 0, 20),
                        _inp(
                            "traditional_balance",
                            "Traditional account balance",
                            "USD",
                            1000000,
                            0,
                            10000000,
                        ),
                        _inp("annual_spending", "Annual spending", "USD", 70000, 0, 300000),
                    ],
                    "observe": (
                        "Conversions help most when today's marginal rate "
                        "is below the rate future RMDs would face, and "
                        "hurt when they push income over IRMAA or bracket "
                        "thresholds."
                    ),
                },
                {
                    "prompt": (
                        
                            "Do low-income years before Social Security and RMDs offer a "
                            "conversion window, and which account funds spending first now? "
                            "Map annual income through age 75 to identify any valley."
                        
                    ),
                    "profile_concepts": [
                        "traditional and Roth balances",
                        "Social Security claiming age",
                        "current taxable income",
                    ],
                    "fallback": (
                        "Map income by year from now to age 75; the "
                        "low-income valley, if any, is the conversion "
                        "window."
                    ),
                },
                [
                    _check(
                        "Roth conversions are usually most attractive when:",
                        [
                            "Your income is at its lifetime peak",
                            "You have low-income years with cheap bracket room",
                            "You are already taking large RMDs",
                            "Tax rates are about to fall sharply",
                        ],
                        1,
                        (
                            "Low-income years offer inexpensive bracket room: pay lower "
                            "marginal rates now, reduce future RMDs, and avoid higher rates "
                            "later. Peak-income conversions reverse that logic."
                        ),
                    ),
                    _check(
                        "A common tax-efficient withdrawal order is:",
                        [
                            "Roth first, then traditional, then brokerage",
                            (
                                "RMDs first, then brokerage, then traditional to a "
                                "threshold, then Roth"
                            ),
                            "Traditional only, until it is empty",
                            "Whichever account is largest",
                        ],
                        1,
                        (
                            "As a guide, take forced income, use lightly taxed brokerage "
                            "funds, fill brackets with traditional withdrawals, and "
                            "preserve Roth flexibility; brackets may justify order changes."
                        ),
                    ),
                ],
                {
                    "learned": (
                        "Conversions exchange tax now for tax-free income and smaller RMDs."
                    ),
                    "why_it_matters": (
                        
                            "ordering manages brackets and thresholds. RETpy models "
                            "brackets, Social Security taxation, NIIT, and IRMAA, but "
                            "simplifies state rules and some credits. treat results as "
                            "estimates."
                        
                    ),
                    "can_evaluate": (
                        "You can identify conversion windows and judge an "
                        "ordering by marginal rates now versus later."
                    ),
                },
                ["Roth conversion", "Withdrawal ordering", "Marginal tax rate"],
                ["irs-roth-conversions", "irs-rmd"],
            ),
        ],
    }
)

MODULES.append(
    {
        "id": "social-security-and-pensions",
        "number": 8,
        "title": "Social Security and Pensions",
        "tagline": "Guaranteed income: how it is earned, claimed, and shared.",
        "learning_outcome": (
            "You understand how guaranteed retirement income works and "
            "how it affects your overall financial situation."
        ),
        "topics": [
            "How Social Security works",
            "Full retirement age",
            "Claiming early versus late",
            "Spousal benefits",
            "Survivor benefits",
            "Cost-of-living adjustments",
            "Pension income",
            "Pension COLAs",
            "Survivor pension options",
            "Guaranteed income",
        ],
        "lessons": [
            _lesson(
                "how-social-security-works",
                "How Social Security works and full retirement age",
                5,
                ["How Social Security works", "Full retirement age"],
                (
                    "Benefits are based on your highest 35 years of indexed earnings, "
                    "through a progressive formula replacing more income for lower earners. "
                    "Qualifying on your own record generally requires 40 quarters—about ten "
                    "years—of covered work. Full retirement age is 67 if born in 1960 or "
                    "later, 66–67 for earlier years. Current payroll taxes fund current "
                    "benefits; Congress can change the rules, and a projected 2030s "
                    "shortfall would reduce, not eliminate, payable benefits if "
                    "unaddressed."
                ),
                (
                    "This is inflation-adjusted lifetime income few households could buy "
                    "privately. Knowing how the amount is set—and that a full 35-year "
                    "record matters—frames work and claiming decisions."
                ),
                {
                    "title": "Thirty-five years count",
                    "body": (
                        
                            "Two workers earn the same salary; one works 35 years, the "
                            "other 25. The second has ten zero years in the average and a "
                            "materially lower benefit. Working longer late in a career can "
                            "replace zero or low early years, permanently raising the "
                            "benefit before claiming age is even considered."
                        
                    ),
                },
                {
                    "kind": "bar",
                    "title": "Earnings years that count",
                    "description": (
                        
                            "Thirty-five earnings bars for each worker, side by side: all "
                            "years counted for one, ten zero years included for the 25-year "
                            "worker."
                        
                    ),
                    "alt_text": (
                        
                            "Benefits use the highest 35 indexed years. Ten zero years "
                            "lower the 25-year worker's average and benefit versus an "
                            "identical 35-year worker."
                        
                    ),
                },
                {
                    "title": "Replace the zero years",
                    "instructions": (
                        
                            "Vary years of earnings and claiming age. Note separately how "
                            "replacing zero years raises the base benefit and how claiming "
                            "age scales it permanently."
                        
                    ),
                    "inputs": [
                        _inp("years_of_earnings", "Years of covered earnings", "years", 35, 10, 45),
                        _inp("claiming_age", "Claiming age", "years", 67, 62, 70),
                        _inp(
                            "full_benefit_monthly",
                            "Full benefit at full retirement age",
                            "USD per month",
                            2000,
                            0,
                            6000,
                        ),
                    ],
                    "observe": (
                        "Replacing zero years raises the base benefit; "
                        "claiming age then scales that base up or down "
                        "permanently."
                    ),
                },
                {
                    "prompt": (
                        
                            "How many earnings years are on your record, and what is your "
                            "estimated full-retirement-age benefit? Your ssa.gov statement "
                            "shows estimates at 62, full retirement age, and 70."
                        
                    ),
                    "profile_concepts": [
                        "Social Security benefit estimate",
                        "full retirement age",
                        "years of earnings",
                    ],
                    "fallback": (
                        "Your statement at ssa.gov shows your earnings "
                        "record and benefit estimates at 62, full "
                        "retirement age, and 70."
                    ),
                },
                [
                    _check(
                        "Social Security retirement benefits are based on:",
                        [
                            "Your final salary",
                            "Your highest 35 years of indexed earnings",
                            "How much you paid in total taxes, returned with interest",
                            "Your account balance at retirement",
                        ],
                        1,
                        (
                            "The highest 35 indexed years, through a progressive formula. "
                            "There is no personal account; current taxes fund current "
                            "benefits."
                        ),
                    ),
                    _check(
                        "Full retirement age for someone born in 1962 is:",
                        ["62", "65", "67", "70"],
                        2,
                        (
                            "It is 67 for those born in 1960 or later. Claiming earlier "
                            "reduces the benefit; delaying to 70 increases it."
                        ),
                    ),
                ],
                {
                    "learned": (
                        "Benefits reflect the highest 35 indexed years."
                    ),
                    "why_it_matters": (
                        
                            "full retirement age is 67 for those born in 1960 or later. The "
                            "pay-as-you-go system faces a projected shortfall, so test a "
                            "reduced-benefit scenario."
                        
                    ),
                    "can_evaluate": (
                        "You can read a benefit statement and know what " "moves the numbers."
                    ),
                },
                ["Full retirement age", "Guaranteed income"],
                ["ssa-retirement-benefits", "ssa-trustees"],
            ),
            _lesson(
                "claiming-early-versus-late",
                "Claiming early versus late, and COLAs",
                6,
                [
                    "Claiming early versus late",
                    "Cost-of-living adjustments",
                ],
                (
                    "You may claim at 62, permanently reducing the benefit about 30% versus "
                    "full retirement age 67. Delaying past 67 earns credits of about 8% a "
                    "year to 70—about 24% above the full amount. COLAs enter the "
                    "calculation from age 62 whether or not you claim; delayed credits are "
                    "separate, accruing only from full retirement age to 70. Delaying also "
                    "raises a spouse's survivor benefit. Health, longevity, cash needs, "
                    "taxes, and work all matter."
                ),
                (
                    "Claiming age can change lifetime income by six figures. It also "
                    "affects taxes, Roth-conversion room, portfolio withdrawals in your "
                    "60s, and the income a surviving spouse keeps."
                ),
                {
                    "title": "Three claiming ages",
                    "body": (
                        
                            "A $2,000 benefit at 67 becomes about $1,400 at 62 or $2,480 at "
                            "70, before COLAs. Claiming at 62 collects about $84,000 before "
                            "67; the $600 monthly gap closes it around age 79. Waiting to "
                            "70 forgoes about $72,000 versus 67 and catches up around "
                            "82–83. These breakevens ignore taxes, investment returns, and "
                            "survivor value."
                        
                    ),
                },
                {
                    "kind": "line",
                    "title": "Cumulative benefits by claiming age",
                    "description": (
                        
                            "Cumulative benefits for claiming at 62, 67, and 70 from a "
                            "$2,000 full benefit, crossing near ages 79 and 82–83."
                        
                    ),
                    "alt_text": (
                        
                            "Monthly benefits are about $1,400 at 62, $2,000 at 67, and "
                            "$2,480 at 70. Cumulative totals cross near 79 and 82–83, "
                            "before taxes and COLAs."
                        
                    ),
                },
                {
                    "title": "Compare claiming ages",
                    "instructions": (
                        
                            "Compare claiming at 62, 67, and 70: monthly income, cumulative "
                            "benefits by age, and the savings needed to bridge any delay."
                        
                    ),
                    "inputs": [
                        _inp(
                            "full_benefit_monthly",
                            "Full benefit at 67",
                            "USD per month",
                            2000,
                            0,
                            6000,
                        ),
                        _inp("claiming_age", "Claiming age", "years", 67, 62, 70),
                        _inp("life_expectancy_age", "Live to age", "years", 90, 70, 105),
                        _inp("annual_spending", "Annual spending", "USD", 70000, 0, 300000),
                    ],
                    "observe": (
                        "Delaying raises lifetime income if you live into "
                        "your 80s and beyond, but requires bridging income "
                        "from savings in your 60s."
                    ),
                },
                {
                    "prompt": (
                        
                            "What would claiming at 62, 67, and 70 each pay you, and what "
                            "would bridge the gap if you delay? Your ssa.gov statement "
                            "lists all three amounts."
                        
                    ),
                    "profile_concepts": [
                        "Social Security benefit estimates by age",
                        "portfolio balance",
                        "annual spending",
                    ],
                    "fallback": (
                        "Your ssa.gov statement lists all three amounts; "
                        "compare them against spending to see the bridging "
                        "need."
                    ),
                },
                [
                    _check(
                        "Claiming at 62 with full retirement age 67 reduces the benefit by about:",
                        ["10 percent", "20 percent", "30 percent", "50 percent"],
                        2,
                        (
                            "About 30%, permanently, with smaller COLA dollar amounts "
                            "thereafter. Delaying to 70 pays about 24% more than at 67."
                        ),
                    ),
                    _check(
                        "If you delay claiming past 62, COLAs:",
                        [
                            "Are lost for the years you wait",
                            "Still apply to your future benefit",
                            "Apply only after you claim",
                            "Replace delayed retirement credits",
                        ],
                        1,
                        (
                            "COLAs enter the calculation from age 62 whether or not you "
                            "claim. Delayed credits add about 8% yearly only from full "
                            "retirement age to 70."
                        ),
                    ),
                ],
                {
                    "learned": (
                        "Claiming at 62 cuts the benefit about 30%."
                    ),
                    "why_it_matters": (
                        
                            "delaying to 70 raises it about 24% above the full amount. "
                            "COLAs apply either way, and delaying strengthens survivor "
                            "income."
                        
                    ),
                    "can_evaluate": (
                        "You can compare claiming ages by monthly income, "
                        "breakeven age, and bridging cost."
                    ),
                },
                ["Cost-of-living adjustment (COLA)", "Full retirement age"],
                ["ssa-retirement-benefits", "ssa-cola"],
            ),
            _lesson(
                "spousal-and-survivor-benefits",
                "Spousal and survivor benefits",
                5,
                ["Spousal benefits", "Survivor benefits"],
                (
                    "A spousal benefit is up to 50% of the worker's full-retirement-age "
                    "benefit if claimed at the spouse's own full retirement age; earlier "
                    "claiming reduces it, the worker generally must claim first, and it "
                    "earns no delayed credits. Deemed filing means claiming spousal "
                    "generally counts as claiming your own benefit too—you receive the "
                    "higher applicable amount, not both in full. Survivor benefits can "
                    "reach 100%, including delayed credits."
                ),
                (
                    "Claim as a household, not two individuals. At the first death the "
                    "smaller benefit ends while many expenses continue and the survivor "
                    "files as single, so protecting survivor income is central."
                ),
                {
                    "title": "One check disappears",
                    "body": (
                        
                            "A couple receives $3,000 and $1,500 monthly. If the higher "
                            "earner dies, the survivor keeps $3,000; household benefits "
                            "fall by a third. Survivor benefits generally begin at 60 with "
                            "reductions, or 50 if disabled, and can precede switching to "
                            "one's own benefit. If the deceased claimed early, the survivor "
                            "benefit is generally capped at 82.5% of their full benefit."
                        
                    ),
                },
                {
                    "kind": "bar",
                    "title": "Household benefits before and after a death",
                    "description": (
                        
                            "Household benefits of $4,500 monthly while both spouses live, "
                            "falling to $3,000 for the survivor when the smaller benefit "
                            "ends."
                        
                    ),
                    "alt_text": (
                        
                            "Together the couple receives $3,000 plus $1,500. After the "
                            "higher earner dies, the survivor keeps $3,000—one third less "
                            "household benefit income."
                        
                    ),
                },
                {
                    "title": "Model losing one benefit",
                    "instructions": (
                        
                            "Enter both benefits and spending, then remove the smaller "
                            "benefit and apply single-filer tax brackets to see the "
                            "survivor's income gap."
                        
                    ),
                    "inputs": [
                        _inp(
                            "higher_benefit_monthly",
                            "Higher benefit",
                            "USD per month",
                            3000,
                            0,
                            6000,
                        ),
                        _inp(
                            "lower_benefit_monthly", "Lower benefit", "USD per month", 1500, 0, 6000
                        ),
                        _inp(
                            "annual_spending", "Annual household spending", "USD", 70000, 0, 300000
                        ),
                    ],
                    "observe": (
                        "Spending rarely falls as fast as income when a "
                        "spouse dies, and single-filer brackets raise the "
                        "tax rate on remaining income."
                    ),
                },
                {
                    "prompt": (
                        
                            "If either of you died this year, what would the survivor keep? "
                            "Divorced spouses may qualify after ten years of marriage; "
                            "remarriage generally ends that eligibility, except survivor "
                            "remarriage at 60 or later."
                        
                    ),
                    "profile_concepts": [
                        "both spouses' benefit estimates",
                        "pension survivor options",
                        "annual spending",
                    ],
                    "fallback": (
                        "Assume the survivor keeps the larger benefit only "
                        "and files as single; check spending against that "
                        "income."
                    ),
                },
                [
                    _check(
                        "When one spouse dies, household Social Security income:",
                        [
                            "Continues unchanged",
                            "Keeps the larger benefit and loses the smaller",
                            "Is cut exactly in half",
                            "Ends entirely",
                        ],
                        1,
                        (
                            "The survivor can receive up to 100% of the larger benefit, "
                            "including delayed credits. The smaller benefit stops; expenses "
                            "fall far less."
                        ),
                    ),
                    _check(
                        "The maximum spousal benefit is:",
                        [
                            "100 percent of the worker's benefit",
                            "50 percent of the worker's full-retirement-age benefit",
                            "50 percent of whatever the worker receives at 70",
                            "A flat amount set yearly",
                        ],
                        1,
                        (
                            "Up to 50% of the worker's full benefit at the spouse's full "
                            "retirement age. It excludes delayed credits; survivor benefits "
                            "include them."
                        ),
                    ),
                ],
                {
                    "learned": (
                        "Spousal benefits cap at 50% of the worker's full benefit."
                    ),
                    "why_it_matters": (
                        
                            "survivor benefits can reach 100%, including delayed credits. "
                            "The smaller benefit ends at the first death, making the higher "
                            "earner's claiming age pivotal."
                        
                    ),
                    "can_evaluate": (
                        "You can model survivor income and see why the "
                        "higher earner's delay matters."
                    ),
                },
                ["Spousal benefit", "Survivor benefit"],
                ["ssa-spousal-survivor", "ssa-retirement-benefits"],
            ),
            _lesson(
                "pensions-and-guaranteed-income",
                "Pensions, pension COLAs, and survivor options",
                5,
                [
                    "Pension income",
                    "Pension COLAs",
                    "Survivor pension options",
                    "Guaranteed income",
                ],
                (
                    "A defined-benefit pension pays monthly income for life, based on "
                    "salary and service. Its COLA may match inflation, be capped, or be "
                    "absent; without one, purchasing power roughly halves in 24 years at 3% "
                    "inflation. Single-life pays most and stops at death. "
                    "Joint-and-survivor options pay less, then continue 50%, 75%, or 100% "
                    "to a spouse; waiving survivor coverage usually requires spousal "
                    "consent."
                ),
                (
                    "The payout choice is usually irrevocable and shapes survivor income "
                    "for decades. Together with Social Security, guaranteed income forms "
                    "the floor under essential spending—if inflation does not erode it."
                ),
                {
                    "title": "Single-life versus joint-and-survivor",
                    "body": (
                        
                            "A pension offers $3,000 monthly single-life, or $2,700 with "
                            "100% continuing to a spouse. The couple gives up $300 while "
                            "both live to insure $2,700 for the survivor. Without a COLA, "
                            "at 3% inflation that $2,700 buys about what $1,500 buys today "
                            "after 20 years, leaving the portfolio to cover a growing "
                            "share."
                        
                    ),
                },
                {
                    "kind": "line",
                    "title": "A pension with and without a COLA",
                    "description": (
                        
                            "Real pension value over 30 years: level with a full COLA, "
                            "falling to about half in 24 years without one at 3% inflation."
                        
                    ),
                    "alt_text": (
                        
                            "A full COLA preserves purchasing power. Without one, 3% "
                            "inflation halves what a fixed pension buys in roughly 24 "
                            "years."
                        
                    ),
                },
                {
                    "title": "Compare pension structures",
                    "instructions": (
                        
                            "Compare single-life and survivor options, with and without a "
                            "COLA, for income while both live, survivor income, and real "
                            "value after 20 years."
                        
                    ),
                    "inputs": [
                        _inp(
                            "pension_monthly",
                            "Single-life pension",
                            "USD per month",
                            3000,
                            0,
                            15000,
                        ),
                        _inp("survivor_pct", "Survivor continuation", "percent", 100, 0, 100),
                        _inp("pension_cola_pct", "Pension COLA", "percent per year", 0, 0, 5),
                        _inp("inflation_pct", "Inflation", "percent per year", 3, 0, 8),
                    ],
                    "observe": (
                        "Survivor protection costs current income, and a "
                        "missing COLA quietly transfers spending burden to "
                        "the portfolio over time."
                    ),
                },
                {
                    "prompt": (
                        
                            "Does your pension include a COLA, and what survivor options "
                            "apply? Private pensions have PBGC insurance within limits; "
                            "public pensions depend on the sponsoring government. Compare "
                            "guaranteed income with essential spending."
                        
                    ),
                    "profile_concepts": [
                        "pension amount and start age",
                        "pension COLA",
                        "essential expenses",
                    ],
                    "fallback": (
                        "Your pension statement or plan summary lists the "
                        "COLA rule and payout options; compare guaranteed "
                        "income with essential spending."
                    ),
                },
                [
                    _check(
                        "A joint-and-survivor pension option:",
                        [
                            "Pays more now and stops at the first death",
                            "Pays less now and continues income to the surviving spouse",
                            "Is required to include a full COLA",
                            "Can be changed freely later",
                        ],
                        1,
                        (
                            "You trade current income for survivor income, usually "
                            "irrevocably. Spousal consent is typically required to waive "
                            "survivor coverage."
                        ),
                    ),
                    _check(
                        "A pension with no COLA at 3 percent inflation:",
                        [
                            "Keeps its purchasing power",
                            "Buys about half as much after roughly 24 years",
                            "Is adjusted by Social Security COLAs",
                            "Grows with the stock market",
                        ],
                        1,
                        (
                            "Fixed payments erode with inflation, halving in purchasing "
                            "power in about 24 years at 3%. Other income must fill the "
                            "growing gap."
                        ),
                    ),
                ],
                {
                    "learned": (
                        
                            "Pensions provide lifetime income, but COLA and survivor "
                            "choices determine its durability."
                        
                    ),
                    "why_it_matters": (
                        
                            "RETpy models amount, start age, COLA, and taxable share. "
                            "survivor percentage is recorded, not yet simulated as a "
                            "step-down at death."
                        
                    ),
                    "can_evaluate": (
                        "You can compare payout forms and COLA erosion "
                        "against essential expenses."
                    ),
                },
                ["Pension", "Guaranteed income", "Survivor benefit"],
                ["pbgc-pension-basics", "dol-pension"],
            ),
        ],
    }
)

MODULES.append(
    {
        "id": "medicare-and-healthcare",
        "number": 9,
        "title": "Medicare and Healthcare",
        "tagline": "Coverage parts, premiums, and the costs that surprise.",
        "learning_outcome": (
            "You understand the major components of retirement " "healthcare expenses."
        ),
        "topics": [
            "Medicare Part A",
            "Medicare Part B",
            "Medicare Part D",
            "Medicare Advantage",
            "Medigap",
            "Premiums",
            "Deductibles",
            "IRMAA",
            "Out-of-pocket expenses",
            "Healthcare inflation",
            "Long-term care",
            "Healthcare cost uncertainty",
        ],
        "lessons": [
            _lesson(
                "medicare-parts-a-and-b",
                "Medicare Part A and Part B",
                5,
                ["Medicare Part A", "Medicare Part B"],
                (
                    "Medicare is federal health insurance mainly from age 65. Part A covers "
                    "inpatient hospital care, hospice, some home health, and skilled "
                    "nursing after a qualifying inpatient stay of at least three "
                    "days—observation status does not count. Skilled nursing is limited to "
                    "100 days per benefit period, with coinsurance generally on days "
                    "21–100. Most people pay no Part A premium after ten years of Medicare "
                    "taxes by themselves or a spouse."
                ),
                (
                    "Part B covers doctors, outpatient care, prevention, and equipment for "
                    "a premium and deductible, typically with 20% coinsurance and no "
                    "out-of-pocket cap in Original Medicare. Enrollment errors can "
                    "permanently raise premiums."
                ),
                {
                    "title": "One illness, both parts",
                    "body": (
                        
                            "A retiree spends four days as a hospital inpatient, then sees "
                            "specialists for follow-up. Part A covers the stay after a "
                            "per-benefit-period deductible. Follow-up visits and tests fall "
                            "under Part B: after its annual deductible, Medicare generally "
                            "pays 80% and the retiree owes 20%, uncapped unless "
                            "supplemental coverage pays that share."
                        
                    ),
                },
                {
                    "kind": "diagram",
                    "title": "What each part covers",
                    "description": (
                        
                            "Two boxes: Part A for inpatient care, usually premium-free; "
                            "Part B for doctors and outpatient care, with premium, "
                            "deductible, and 20% coinsurance."
                        
                    ),
                    "alt_text": (
                        
                            "Part A covers inpatient care and skilled nursing after a "
                            "three-day stay, up to 100 days. Part B covers outpatient care "
                            "with uncapped 20% coinsurance."
                        
                    ),
                },
                {
                    "title": "Model a year of care",
                    "instructions": (
                        
                            "Build a year with routine visits and one hospital stay. "
                            "Compare premiums, deductibles, and 20% coinsurance with and "
                            "without supplemental coverage."
                        
                    ),
                    "inputs": [
                        _inp(
                            "part_b_premium_monthly",
                            "Part B premium",
                            "USD per month",
                            200,
                            0,
                            1000,
                        ),
                        _inp("outpatient_costs", "Outpatient care costs", "USD", 5000, 0, 100000),
                        _inp("hospital_stays", "Hospital stays", "stays", 1, 0, 5),
                    ],
                    "observe": (
                        "Premiums are predictable; the uncapped 20 percent "
                        "coinsurance is the financial risk supplemental "
                        "coverage exists to cover."
                    ),
                },
                {
                    "prompt": (
                        
                            "When do you each turn 65, and would qualifying employer "
                            "coverage change timing? Delaying Part B without it can cause "
                            "permanent penalties and gaps. Enrollment spans three months "
                            "before and after 65; verify at Medicare.gov."
                        
                    ),
                    "profile_concepts": [
                        "ages and birthdays",
                        "employer health coverage",
                        "healthcare budget",
                    ],
                    "fallback": (
                        "Mark the three months before and after the 65th "
                        "birthday as the enrollment window and verify rules "
                        "at Medicare.gov."
                    ),
                },
                [
                    _check(
                        "Medicare Part A mainly covers:",
                        [
                            "Prescription drugs",
                            "Inpatient hospital care",
                            "Doctor visits and outpatient care",
                            "Long-term custodial care",
                        ],
                        1,
                        (
                            "Part A is hospital insurance. Part B covers doctors and "
                            "outpatient care, Part D drugs; long-term custodial care is "
                            "generally uncovered."
                        ),
                    ),
                    _check(
                        "In Original Medicare, Part B cost-sharing is:",
                        [
                            "Capped at a yearly out-of-pocket maximum",
                            (
                                "Premium, deductible, and typically 20 percent coinsurance "
                                "with no cap"
                            ),
                            "Free after age 70",
                            "The same for everyone regardless of income",
                        ],
                        1,
                        (
                            "Original Medicare has no out-of-pocket maximum, and IRMAA "
                            "raises premiums with income. Supplemental coverage or "
                            "Advantage addresses the uncapped share differently."
                        ),
                    ),
                ],
                {
                    "learned": (
                        "Part A covers inpatient care, usually premium-free."
                    ),
                    "why_it_matters": (
                        
                            "Part B covers outpatient care with premium, deductible, and "
                            "uncapped 20% coinsurance. Enrollment timing has lasting "
                            "consequences. this is educational, not a coverage "
                            "determination."
                        
                    ),
                    "can_evaluate": (
                        "You can map a medical event to the parts that pay "
                        "and the share you would owe."
                    ),
                },
                ["Medicare Part A", "Medicare Part B", "Deductible"],
                ["medicare-parts", "medicare-enrollment"],
            ),
            _lesson(
                "part-d-advantage-medigap",
                "Part D, Medicare Advantage, and Medigap",
                5,
                ["Medicare Part D", "Medicare Advantage", "Medigap"],
                (
                    "Part D covers prescription drugs through private plans, each with its "
                    "own premium, deductible, formulary, and cost-sharing; delaying without "
                    "creditable coverage can bring a permanent penalty. Medicare Advantage "
                    "(Part C) delivers Parts A and B through a private plan, often "
                    "including Part D and extras, usually with networks, copays, and an "
                    "annual out-of-pocket maximum. Medigap supplements Original Medicare, "
                    "paying some deductibles and coinsurance for a premium."
                ),
                (
                    "Advantage and Medigap cannot be combined. The choice trades premiums "
                    "and networks against broad provider access and worst-case costs, and "
                    "it depends on where you live, travel, and receive care."
                ),
                {
                    "title": "Two ways to cover the gap",
                    "body": (
                        
                            "One retiree chooses Advantage: low premium, in-network "
                            "doctors, copays, and an annual out-of-pocket cap. Another "
                            "keeps Original Medicare with Medigap, paying monthly for "
                            "little point-of-care cost and access to specialists "
                            "nationwide. Advantage often costs less in healthy years; "
                            "Medigap may cost less—and restrict less—during major illness "
                            "far from home. Neither is universally better."
                        
                    ),
                },
                {
                    "kind": "table",
                    "title": "Advantage versus Original plus Medigap",
                    "description": (
                        
                            "Comparison of Advantage versus Original Medicare with Medigap "
                            "and Part D: premiums, provider choice, out-of-pocket limits, "
                            "drugs, and switching restrictions."
                        
                    ),
                    "alt_text": (
                        
                            "Advantage usually means lower premiums, networks, copays, an "
                            "out-of-pocket cap, and included drugs. Medigap means higher "
                            "premiums, broad provider choice, and separate Part D."
                        
                    ),
                },
                {
                    "title": "Compare coverage paths",
                    "instructions": (
                        
                            "Compare a healthy year and a major-illness year under "
                            "Advantage copays versus Medigap premiums, including "
                            "prescription-drug costs in both cases."
                        
                    ),
                    "inputs": [
                        _inp(
                            "medigap_premium_monthly",
                            "Medigap premium",
                            "USD per month",
                            180,
                            0,
                            1000,
                        ),
                        _inp(
                            "advantage_premium_monthly",
                            "Advantage premium",
                            "USD per month",
                            30,
                            0,
                            1000,
                        ),
                        _inp(
                            "annual_care_costs",
                            "Annual care costs before coverage",
                            "USD",
                            20000,
                            0,
                            300000,
                        ),
                        _inp(
                            "annual_drug_costs",
                            "Annual drug costs before coverage",
                            "USD",
                            3000,
                            0,
                            100000,
                        ),
                    ],
                    "observe": (
                        "Low premiums win in healthy years; predictable "
                        "premiums with low point-of-care costs win when "
                        "care is heavy or networks matter."
                    ),
                },
                {
                    "prompt": (
                        
                            "Do your doctors and prescriptions fit Advantage networks and "
                            "formularies? Medigap switching may face medical underwriting "
                            "outside protected windows; some states offer broader rights, "
                            "and first Advantage enrollment generally carries a 12-month "
                            "trial right."
                        
                    ),
                    "profile_concepts": [
                        "current doctors and prescriptions",
                        "residence and travel patterns",
                        "healthcare budget",
                    ],
                    "fallback": (
                        "Check your drugs and doctors against current "
                        "plans at Medicare.gov each fall; plans change "
                        "yearly."
                    ),
                },
                [
                    _check(
                        "Medigap policies:",
                        [
                            "Replace Original Medicare",
                            "Supplement Original Medicare by paying deductibles and coinsurance",
                            "Can be combined with Medicare Advantage",
                            "Include prescription drug coverage",
                        ],
                        1,
                        (
                            "Medigap fills Original Medicare's gaps for a premium. It "
                            "cannot combine with Advantage and excludes drugs, so Part D "
                            "remains necessary."
                        ),
                    ),
                    _check(
                        "Medicare Advantage plans typically have:",
                        [
                            "No provider networks",
                            "Provider networks, copays, and a yearly out-of-pocket maximum",
                            "No premiums of any kind, including Part B",
                            "Identical benefits in every county",
                        ],
                        1,
                        (
                            "Advantage plans use networks and copays with an out-of-pocket "
                            "cap, vary by county, and generally still require the Part B "
                            "premium."
                        ),
                    ),
                ],
                {
                    "learned": (
                        "Part D covers drugs; Advantage and Medigap differ in networks, "
                         "caps, and choice."
                    ),
                    "why_it_matters": (
                        "Plans change yearly by county—compare offerings at Medicare.gov."
                    ),
                    "can_evaluate": (
                        "You can compare paths by premium, network, drug "
                        "coverage, and worst-year cost."
                    ),
                },
                ["Medicare Part D", "Medicare Advantage", "Medigap"],
                ["medicare-parts", "medicare-advantage-medigap"],
            ),
            _lesson(
                "healthcare-costs-and-irmaa",
                "Premiums, deductibles, out-of-pocket costs, and IRMAA",
                5,
                [
                    "Premiums",
                    "Deductibles",
                    "IRMAA",
                    "Out-of-pocket expenses",
                ],
                (
                    "Healthcare spending layers premiums, deductibles, copays and "
                    "coinsurance, and uncovered care such as most dental, vision, and "
                    "hearing services. IRMAA raises Part B and Part D premiums in "
                    "cliff-edged tiers based on modified adjusted gross income from two "
                    "years earlier. A home sale, large Roth conversion, or deferred "
                    "compensation can therefore raise premiums for one year, two years "
                    "later."
                ),
                (
                    "Premiums are predictable; deductibles, coinsurance, uncovered care, "
                    "and IRMAA create the variance. Budget premiums plus a cost-sharing "
                    "reserve, rather than one average, and price income decisions near "
                    "IRMAA thresholds."
                ),
                {
                    "title": "A conversion echoes two years later",
                    "body": (
                        
                            "At 63, a couple makes a large Roth conversion, entering a "
                            "higher IRMAA tier. At 65, their Part B and Part D premiums "
                            "rise by hundreds of dollars each for that year, though income "
                            "has fallen. The conversion may still pay, but its cost "
                            "includes the surcharge—hence sizing conversions under a tier, "
                            "or completing them before 63."
                        
                    ),
                },
                {
                    "kind": "stacked-bar",
                    "title": "Layers of healthcare spending",
                    "description": (
                        
                            "Stacked annual healthcare spending each year: premiums at the "
                            "base, then deductibles, copays and coinsurance, and uncovered "
                            "dental and vision costs."
                        
                    ),
                    "alt_text": (
                        
                            "Premiums form the predictable base. Deductibles, copays, "
                            "coinsurance, and uncovered care such as most dental services "
                            "add variable costs above it."
                        
                    ),
                },
                {
                    "title": "Build a healthcare budget",
                    "instructions": (
                        
                            "Assemble premiums, cost-sharing, and uncovered care, then push "
                            "income across an IRMAA threshold and observe premiums stepping "
                            "up two years later."
                        
                    ),
                    "inputs": [
                        _inp(
                            "monthly_premiums",
                            "Total monthly premiums per person",
                            "USD",
                            450,
                            0,
                            2000,
                        ),
                        _inp(
                            "annual_cost_sharing",
                            "Deductibles, copays, coinsurance",
                            "USD",
                            2000,
                            0,
                            50000,
                        ),
                        _inp(
                            "uncovered_care",
                            "Uncovered care (dental, vision, hearing)",
                            "USD",
                            1500,
                            0,
                            50000,
                        ),
                        _inp(
                            "modified_agi",
                            "Modified adjusted gross income",
                            "USD",
                            180000,
                            0,
                            1000000,
                        ),
                    ],
                    "observe": (
                        "Crossing an IRMAA threshold by a small amount "
                        "raises premiums by a full tier step, so income "
                        "near thresholds deserves precise management."
                    ),
                },
                {
                    "prompt": (
                        
                            "What are your premiums, cost-sharing, and uncovered costs "
                            "yearly, and how near is income to an IRMAA tier? SSA-44 "
                            "appeals require listed events such as retirement or a spouse's "
                            "death—not conversions or home sales alone."
                        
                    ),
                    "profile_concepts": [
                        "healthcare spending",
                        "modified adjusted gross income",
                        "Medicare enrollment ages",
                    ],
                    "fallback": (
                        "Add premiums from statements and cost-sharing from "
                        "last year; compare income with current IRMAA tiers "
                        "at Medicare.gov."
                    ),
                },
                [
                    _check(
                        "IRMAA surcharges apply to:",
                        [
                            "Part A only",
                            "Part B and Part D premiums, based on income two years earlier",
                            "Medigap premiums set by insurers",
                            "Hospital deductibles",
                        ],
                        1,
                        (
                            "IRMAA raises Part B and Part D premiums in tiers using income "
                            "from two years prior. SSA-44 appeals require a listed "
                            "life-changing event."
                        ),
                    ),
                    _check(
                        "Out-of-pocket healthcare expenses include:",
                        [
                            "Only deductibles",
                            "Premiums, deductibles, copays, coinsurance, and uncovered care",
                            "Only costs above the out-of-pocket maximum",
                            "Nothing once on Medicare",
                        ],
                        1,
                        (
                            "Everything you pay yourself across all layers. Medicare "
                            "reduces healthcare spending; it does not eliminate it."
                        ),
                    ),
                ],
                {
                    "learned": (
                        
                            "Healthcare costs combine premiums, deductibles, cost-sharing, "
                            "and uncovered care."
                        
                    ),
                    "why_it_matters": (
                        
                            "IRMAA adds cliff-edged Part B and D surcharges based on income "
                            "two years earlier, so income from age 63 onward needs "
                            "deliberate sizing."
                        
                    ),
                    "can_evaluate": (
                        "You can budget healthcare in layers and price "
                        "income near IRMAA thresholds."
                    ),
                },
                [
                    "Income-Related Monthly Adjustment Amount (IRMAA)",
                    "Deductible",
                    "Out-of-pocket maximum",
                ],
                ["medicare-irmaa", "medicare-costs"],
            ),
            _lesson(
                "healthcare-inflation-and-long-term-care",
                "Healthcare inflation, long-term care, and uncertainty",
                6,
                [
                    "Healthcare inflation",
                    "Long-term care",
                    "Healthcare cost uncertainty",
                ],
                (
                    "Healthcare inflation has often outpaced general inflation, though the "
                    "gap varies; care affordable at 65 may cost materially more at 85. "
                    "Long-term care means help with daily activities at home, in assisted "
                    "living, or in a nursing home. Medicare generally does not pay for "
                    "custodial care. Medicaid may, under strict state income and asset "
                    "rules, including protections for a spouse at home, home-equity "
                    "treatment, and a five-year asset-transfer look-back. Costs vary by "
                    "setting and region."
                ),
                (
                    "These are the expenses most likely to break an otherwise sound plan: "
                    "uncertain, inflation-sensitive, and partly uninsured. The costly tail, "
                    "not the average outcome, is what planning must withstand."
                ),
                {
                    "title": "Two retirements, two bills",
                    "body": (
                        
                            "Two couples retire with identical finances. One stays healthy, "
                            "spends a few thousand yearly beyond premiums, and dies at 88. "
                            "The other faces a stroke at 82 and three years of nursing-home "
                            "care at an illustrative $110,000 a year—over $330,000, largely "
                            "uncovered by Medicare. Averages describe neither; the plan "
                            "must survive the second story."
                        
                    ),
                },
                {
                    "kind": "range",
                    "title": "Spread of lifetime healthcare costs",
                    "description": (
                        
                            "Lifetime out-of-pocket healthcare costs as a range: a modest "
                            "typical value and a long, expensive tail driven by long-term "
                            "care."
                        
                    ),
                    "alt_text": (
                        
                            "Typical lifetime healthcare spending beyond premiums is "
                            "manageable, but multi-year long-term care can add several "
                            "hundred thousand dollars, mostly uncovered by Medicare."
                        
                    ),
                },
                {
                    "title": "Stress the healthcare budget",
                    "instructions": (
                        
                            "Raise healthcare inflation above general inflation, then add "
                            "multi-year long-term care at different ages. Identify which "
                            "combination threatens the plan."
                        
                    ),
                    "inputs": [
                        _inp(
                            "annual_healthcare_spending",
                            "Annual healthcare spending at 65",
                            "USD",
                            8000,
                            0,
                            100000,
                        ),
                        _inp(
                            "healthcare_inflation_pct",
                            "Healthcare inflation",
                            "percent per year",
                            4,
                            0,
                            10,
                        ),
                        _inp("long_term_care_years", "Years of long-term care", "years", 3, 0, 10),
                        _inp(
                            "long_term_care_annual_cost",
                            "Long-term care cost per year",
                            "USD",
                            110000,
                            0,
                            300000,
                        ),
                    ],
                    "observe": (
                        "A long care event late in life, after decades of "
                        "healthcare inflation, is the scenario reserves and "
                        "insurance are meant to address."
                    ),
                },
                {
                    "prompt": (
                        
                            "If either of you needed years of care, what would pay—savings, "
                            "insurance or a hybrid policy, home equity, or family? RETpy "
                            "can model assumptions; it does not determine coverage or care "
                            "needs."
                        
                    ),
                    "profile_concepts": [
                        "healthcare budget",
                        "home equity",
                        "long-term care insurance",
                    ],
                    "fallback": (
                        "Price care in your area and decide explicitly "
                        "which assets are the backstop, rather than leaving "
                        "it implicit."
                    ),
                },
                [
                    _check(
                        "Medicare generally pays for long-term custodial care:",
                        [
                            "In full after age 80",
                            "For up to five years",
                            "It generally does not; Medicaid may after spend-down",
                            "Through Part D",
                        ],
                        2,
                        (
                            "Medicare covers skilled care only in limited circumstances, "
                            "not ongoing custodial care. Medicaid is the last-resort payer "
                            "under state asset rules."
                        ),
                    ),
                    _check(
                        "Healthcare cost uncertainty means:",
                        [
                            "Everyone spends about the average",
                            "Outcomes spread widely, with a costly tail from long-term care",
                            "Costs are unknowable so planning is pointless",
                            "Premiums are the only cost that matters",
                        ],
                        1,
                        (
                            "Averages hide the tail. Planning means reserves, insurance, or "
                            "a named backstop for the expensive minority of outcomes."
                        ),
                    ),
                ],
                {
                    "learned": (
                        
                            "Healthcare inflation can outpace general inflation, Medicare "
                            "excludes long-term custodial care, and individual costs spread "
                            "widely."
                        
                    ),
                    "why_it_matters": (
                        
                            "Name a backstop—reserves, insurance, home equity, or "
                            "family—and stress-test a multi-year care event."
                        
                    ),
                    "can_evaluate": (
                        "You can name your long-term care backstop and "
                        "stress-test healthcare inflation."
                    ),
                },
                ["Long-term care", "Healthcare inflation"],
                ["cms-healthcare-spending", "medicare-long-term-care", "acl-long-term-care"],
            ),
        ],
    }
)

MODULES.append(
    {
        "id": "planning-for-the-unexpected",
        "number": 10,
        "title": "Planning for the Unexpected",
        "tagline": "Finding the weak points before life does.",
        "learning_outcome": (
            "You understand how unexpected events can affect your "
            "retirement and how to identify financial vulnerabilities."
        ),
        "topics": [
            "Longevity risk",
            "Unexpected expenses",
            "Market downturns",
            "Long-term care",
            "Survivor finances",
            "Beneficiaries",
            "Estate planning fundamentals",
            "Inherited retirement accounts",
            "Housing changes",
            "Financial emergencies",
        ],
        "lessons": [
            _lesson(
                "longevity-and-unexpected-expenses",
                "Longevity, unexpected expenses, and emergencies",
                5,
                [
                    "Longevity risk",
                    "Unexpected expenses",
                    "Financial emergencies",
                ],
                (
                    "Longevity risk is outliving your money. A healthy couple at 65 has a "
                    "substantial chance one partner reaches the mid-90s, so plans must fund "
                    "decades. Expenses are also lumpy: a roof, car, dental work, or help "
                    "for an adult child arrives all at once, not monthly. A cash reserve, "
                    "insurance against catastrophic losses, and spending you can pause turn "
                    "most emergencies into inconveniences."
                ),
                (
                    "Plans rarely fail in an average year. They fail when a long life meets "
                    "a few expensive, badly timed surprises, forcing sales or borrowing. At "
                    "the worst moment."
                ),
                {
                    "title": "One expensive year",
                    "body": (
                        
                            "In one year, a couple pays $18,000 for a roof, $12,000 extra "
                            "for a car, and $6,000 for uncovered dental work: $36,000 over "
                            "budget, as markets fall. A cash reserve covers it; they refill "
                            "savings later. Without one, they sell investments after the "
                            "fall or borrow at high interest. The expenses were ordinary. "
                            "The timing was the emergency."
                        
                    ),
                },
                {
                    "kind": "bar",
                    "title": "Spending is lumpy, not smooth",
                    "description": (
                        
                            "Yearly spending bars around a smooth budget line, with one "
                            "year spiking $36,000 above budget from a roof, car, and dental "
                            "work."
                        
                    ),
                    "alt_text": (
                        
                            "Most years sit near budget; one spikes $36,000 above it. A "
                            "cash reserve absorbs the spike without forced selling."
                        
                    ),
                },
                {
                    "title": "Add a shock year",
                    "instructions": (
                        
                            "Add a large one-time expense at different ages, with and "
                            "without a cash reserve, and extend the plan to 95. Compare the "
                            "cost."
                        
                    ),
                    "inputs": [
                        _inp(
                            "shock_expense", "One-time unexpected expense", "USD", 36000, 0, 500000
                        ),
                        _inp("shock_age", "Age when it happens", "years", 72, 60, 100),
                        _inp("cash_reserve", "Cash reserve", "USD", 50000, 0, 500000),
                        _inp("plan_to_age", "Plan to age", "years", 95, 80, 105),
                    ],
                    "observe": (
                        "Shocks early in retirement and longer horizons "
                        "hurt most; a reserve converts forced selling into "
                        "a refill problem."
                    ),
                },
                {
                    "prompt": (
                        
                            "What is your cash reserve today, which lumpy expenses are "
                            "foreseeable in the next decade, and to what age does your plan "
                            "currently run, exactly?"
                        
                    ),
                    "profile_concepts": [
                        "cash reserves",
                        "planning horizon age",
                        "insurance coverage",
                    ],
                    "fallback": (
                        "List roof, car, appliances, and dental work with "
                        "rough years and costs; fund a reserve against the "
                        "list."
                    ),
                },
                [
                    _check(
                        "The main purpose of a cash emergency reserve in retirement is:",
                        [
                            "Earning the highest return",
                            (
                                "Avoiding forced selling or high-interest borrowing when "
                                "expenses spike"
                            ),
                            "Replacing insurance",
                            "Timing the market",
                        ],
                        1,
                        (
                            "Reserves buy time, keeping a bad year from becoming permanent "
                            "damage through selling after a fall or borrowing expensively."
                        ),
                    ),
                    _check(
                        "Planning to age 95 instead of 85:",
                        [
                            "Only matters for the very wealthy",
                            "Adds a decade of spending and inflation the plan must fund",
                            "Guarantees you will live that long",
                            "Raises Social Security automatically",
                        ],
                        1,
                        (
                            "A longer horizon insures against longevity risk. It lowers "
                            "safe spending somewhat but protects against still needing "
                            "money at 95."
                        ),
                    ),
                ],
                {
                    "learned": (
                        "Long lives and lumpy expenses are normal in retirement."
                    ),
                    "why_it_matters": (
                        
                            "Cash reserves, insurance, and flexible spending are the "
                            "defenses. surviving the bad combination tests a plan."
                        
                    ),
                    "can_evaluate": (
                        "You can size a reserve and stress a plan with "
                        "shock expenses at advanced ages."
                    ),
                },
                ["Longevity risk", "Cash reserve", "Emergency fund"],
                ["ssa-life-expectancy", "cfpb-net-worth"],
            ),
            _lesson(
                "downturns-and-housing-changes",
                "Market downturns and housing changes",
                5,
                ["Market downturns", "Housing changes"],
                (
                    "Stock downturns of 20 percent or more occur roughly once or twice a "
                    "decade; recovery takes months to years. Early in retirement, they "
                    "create sequence risk. Defenses: cash reserves, guardrail spending "
                    "cuts, rebalancing instead of panic selling, and guaranteed income "
                    "covering essentials. Downsizing releases home equity but costs "
                    "transaction fees and possibly tax above the exclusion; staying "
                    "concentrates wealth in an illiquid home. Equity, via downsizing or a "
                    "reverse mortgage, is a backstop."
                ),
                (
                    "Downturns test behavior as much as arithmetic, and housing is usually "
                    "the largest asset and expense. Decide both calmly, in advance, not "
                    "under pressure. At the worst moment."
                ),
                {
                    "title": "Spending through a downturn",
                    "body": (
                        
                            "A portfolio falls from $800,000 to $640,000. Social Security "
                            "and a pension cover essentials, and two years of discretionary "
                            "spending sits in cash. The couple pauses a large trip, spends "
                            "from cash, and rebalances into cheaper stocks. Their share "
                            "count survives for the recovery. A neighbor funding all "
                            "spending from the portfolio sold throughout and locked in the "
                            "loss."
                        
                    ),
                },
                {
                    "kind": "line",
                    "title": "Portfolio through a downturn, two behaviors",
                    "description": (
                        
                            "Two balance lines through a 20 percent fall and recovery: "
                            "spending from cash preserves the recovery; selling throughout "
                            "leaves a permanently lower balance."
                        
                    ),
                    "alt_text": (
                        
                            "Both portfolios fall 20 percent. Spending from cash and "
                            "guaranteed income recovers fully; selling for all spending "
                            "ends well below the start."
                        
                    ),
                },
                {
                    "title": "Ride out a downturn",
                    "instructions": (
                        
                            "Impose a downturn in year two; vary cash reserves and spending "
                            "cuts. Then model downsizing at different ages, net of costs."
                        
                    ),
                    "inputs": [
                        _inp("portfolio_balance", "Portfolio balance", "USD", 800000, 0, 10000000),
                        _inp("downturn_pct", "Market downturn", "percent", 20, 0, 60),
                        _inp("cash_reserve_years", "Years of spending in cash", "years", 2, 0, 5),
                        _inp("home_value", "Home value", "USD", 500000, 0, 3000000),
                        _inp("mortgage_balance", "Mortgage balance", "USD", 100000, 0, 3000000),
                    ],
                    "observe": (
                        "Reserves and small spending cuts protect the "
                        "portfolio; downsizing releases equity but costs "
                        "several percent in transaction expenses."
                    ),
                },
                {
                    "prompt": (
                        
                            "If markets fell 25 percent this year, what would you spend "
                            "from first, what would you pause, and is downsizing planned or "
                            "a last resort?"
                        
                    ),
                    "profile_concepts": [
                        "cash reserves",
                        "essential versus discretionary spending",
                        "home value and mortgage",
                    ],
                    "fallback": (
                        "Write the downturn playbook now: reserve first, "
                        "named spending pauses, no panic selling."
                    ),
                },
                [
                    _check(
                        "During an early-retirement downturn, the most protective combination is:",
                        [
                            "Selling stocks to stop losses",
                            (
                                "Cash reserves, guaranteed income for essentials, and "
                                "flexible discretionary spending"
                            ),
                            "Borrowing to invest more",
                            "Stopping all spending immediately",
                        ],
                        1,
                        (
                            "Reserves and guaranteed income avoid forced selling; modest "
                            "discretionary cuts preserve shares for recovery. Selling after "
                            "a fall locks in sequence damage."
                        ),
                    ),
                    _check(
                        "Downsizing to release home equity:",
                        [
                            "Is costless",
                            (
                                "Involves transaction costs and possibly taxes on gains "
                                "above the exclusion"
                            ),
                            "Is always better than staying",
                            "Has no effect on expenses",
                        ],
                        1,
                        (
                            "Selling, moving, and buying cost money, and gains above the "
                            "home-sale exclusion can be taxed. It may still be right; it is "
                            "not free."
                        ),
                    ),
                ],
                {
                    "learned": (
                        "Downturn damage depends on reserves and behavior, not just markets."
                    ),
                    "why_it_matters": (
                        
                            "Housing releases equity at a cost. Written plans prevent "
                            "expensive decisions under stress. That preparation is cheap "
                            "insurance."
                        
                    ),
                    "can_evaluate": (
                        "You can state your downturn playbook and the net "
                        "equity downsizing would actually release."
                    ),
                },
                ["Home equity", "Cash reserve", "Sequence-of-returns risk"],
                ["sec-investor-basics", "irs-home-sale"],
            ),
            _lesson(
                "survivor-finances-and-long-term-care",
                "Survivor finances and long-term care",
                6,
                ["Survivor finances", "Long-term care"],
                (
                    "When a spouse dies, the smaller Social Security benefit ends; a "
                    "pension may step down or stop. Expenses fall less; housing and bills "
                    "continue. Filing single, with brackets and IRMAA thresholds roughly "
                    "half married levels, can tax that RMD harder. Long-term care gets "
                    "likelier without a partner's help; Medicaid requires state income and "
                    "asset rules and reviews transfers over a five-year look-back. RETpy "
                    "records survivor percentages but does not step income down; estimate "
                    "separately."
                ),
                (
                    "The survivor transition is predictable and commonly underplanned. "
                    "Seeing the numbers early allows gentler adjustments, including Roth "
                    "conversions while married brackets are wider and both spouses live."
                ),
                {
                    "title": "The widow's tax trap",
                    "body": (
                        
                            "A couple has $110,000 of income: $54,000 Social Security "
                            "($36,000 plus $18,000), a $26,000 pension, and $30,000 of "
                            "RMDs. After one death, the $18,000 benefit ends and the "
                            "pension steps down to $14,000: income falls to $80,000, but "
                            "single brackets are about half as wide. Tax can stay nearly "
                            "unchanged, IRMAA arrives sooner, and housing costs persist. "
                            "Earlier Roth conversions would have shrunk the RMDs."
                        
                    ),
                },
                {
                    "kind": "bar",
                    "title": "Income and tax before and after a death",
                    "description": (
                        
                            "Bars comparing $110,000 of married household income with "
                            "$80,000 for the survivor, with tax nearly unchanged under "
                            "narrower single brackets."
                        
                    ),
                    "alt_text": (
                        
                            "Married income $110,000; survivor income $80,000. Tax falls "
                            "little because single brackets and IRMAA thresholds are "
                            "roughly half as wide."
                        
                    ),
                },
                {
                    "title": "Model the survivor year",
                    "instructions": (
                        
                            "Remove the smaller benefit, step the pension to its survivor "
                            "percentage, switch to single brackets, and add paid care "
                            "costs. Compare."
                        
                    ),
                    "inputs": [
                        _inp(
                            "higher_benefit_monthly",
                            "Higher Social Security benefit",
                            "USD per month",
                            3000,
                            0,
                            6000,
                        ),
                        _inp(
                            "lower_benefit_monthly",
                            "Lower Social Security benefit",
                            "USD per month",
                            1500,
                            0,
                            6000,
                        ),
                        _inp(
                            "pension_monthly",
                            "Pension while both live",
                            "USD per month",
                            2000,
                            0,
                            15000,
                        ),
                        _inp(
                            "pension_survivor_pct",
                            "Pension survivor percentage",
                            "percent",
                            50,
                            0,
                            100,
                        ),
                        _inp("annual_spending", "Annual spending", "USD", 70000, 0, 300000),
                    ],
                    "observe": (
                        "Income falls faster than spending, and single "
                        "brackets raise the tax rate on what remains; "
                        "Roth money and smaller RMDs ease both."
                    ),
                },
                {
                    "prompt": (
                        
                            "What would each of you live on as a survivor, including "
                            "pension step-downs and taxes, and who would provide or pay for "
                            "long-term care? If that became necessary?"
                        
                    ),
                    "profile_concepts": [
                        "both benefit estimates",
                        "pension survivor percentage",
                        "traditional account balances",
                    ],
                    "fallback": (
                        "Run the survivor estimate by hand: larger benefit "
                        "only, pension at survivor percentage, single tax "
                        "brackets."
                    ),
                },
                [
                    _check(
                        "After a spouse dies, the survivor's tax situation typically:",
                        [
                            "Improves because income falls",
                            "Worsens relative to income because single brackets are narrower",
                            "Stays identical",
                            "Ends because benefits are tax-free",
                        ],
                        1,
                        (
                            "Income falls but brackets and IRMAA thresholds roughly halve, "
                            "so tax can stay similar on less income. Conversions while "
                            "married can help."
                        ),
                    ),
                    _check(
                        "RETpy's handling of survivor scenarios is:",
                        [
                            "Fully modeled, including estate effects",
                            (
                                "Partial: survivor percentages are recorded but income is "
                                "not stepped down in the simulation"
                            ),
                            "Modeled only for pensions",
                            "Not mentioned anywhere",
                        ],
                        1,
                        (
                            "The survivor percentage is stored, but the simulation does not "
                            "yet reduce income at a death, and estate effects are not "
                            "modeled."
                        ),
                    ),
                ],
                {
                    "learned": (
                        
                            "Survivor income falls, single brackets raise relative tax, "
                            "expenses persist, and paid care becomes likelier."
                        
                    ),
                    "why_it_matters": (
                        
                            "RETpy does not yet simulate the income step-down. Run those "
                            "numbers separately, early."
                        
                    ),
                    "can_evaluate": (
                        "You can estimate survivor income and tax and name " "the care backstop."
                    ),
                },
                ["Survivor benefit", "Long-term care", "Guaranteed income"],
                ["ssa-spousal-survivor", "acl-long-term-care"],
            ),
            _lesson(
                "beneficiaries-estate-inherited-accounts",
                "Beneficiaries, estate basics, and inherited accounts",
                6,
                [
                    "Beneficiaries",
                    "Estate planning fundamentals",
                    "Inherited retirement accounts",
                ],
                (
                    "Beneficiary designations generally override your will; outdated forms "
                    "misdirect retirement, insurance, and transfer-on-death accounts. Most "
                    "non-spouse beneficiaries must empty an inherited IRA within ten years. "
                    "Exceptions: a spouse (can generally treat it as their own); owner's "
                    "minor child until 21, then ten years; disabled beneficiaries. If owner "
                    "died on or after the required beginning date, distributions are "
                    "generally required in years 1-9; before it, none until year ten. RETpy "
                    "doesn't model taxes; get attorney review."
                ),
                (
                    "Beneficiary forms are small documents with large consequences for "
                    "families. Inherited-account rules also decide how much tax heirs pay, "
                    "and how quickly they must pay it."
                ),
                {
                    "title": "The form that overruled the will",
                    "body": (
                        
                            "A retiree's will leaves everything to his children from a "
                            "second marriage, but his largest IRA still names his first "
                            "spouse. The IRA passes to the named beneficiary, not through "
                            "the will. Workplace plans differ: federal ERISA law generally "
                            "makes the current spouse the default 401(k) beneficiary unless "
                            "that spouse consents in writing to someone else. Reviewing "
                            "designations after every family change prevents this."
                        
                    ),
                },
                {
                    "kind": "diagram",
                    "title": "How assets pass at death",
                    "description": (
                        
                            "Flow diagram: designated accounts pass directly to named "
                            "people, joint assets to the co-owner, and remaining assets "
                            "through the will and probate."
                        
                    ),
                    "alt_text": (
                        
                            "Designations control retirement accounts and insurance "
                            "regardless of the will. Joint assets pass to the co-owner; the "
                            "rest passes through the will."
                        
                    ),
                },
                {
                    "title": "Audit your designations",
                    "instructions": (
                        
                            "List each account and beneficiary against your current wishes. "
                            "Then model an heir emptying an inherited IRA over ten years."
                        
                    ),
                    "inputs": [
                        _inp(
                            "inherited_ira_balance",
                            "Inherited traditional IRA",
                            "USD",
                            500000,
                            0,
                            10000000,
                        ),
                        _inp(
                            "heir_marginal_rate_pct", "Heir marginal tax rate", "percent", 24, 0, 40
                        ),
                        _inp(
                            "distribution_years", "Years to empty the account", "years", 10, 1, 10
                        ),
                    ],
                    "observe": (
                        "Spreading distributions over the ten years "
                        "usually beats one large withdrawal that bunches "
                        "income into top brackets."
                    ),
                },
                {
                    "prompt": (
                        
                            "When did you last review beneficiary designations, your will, "
                            "and powers of attorney, and do they still match your family "
                            "and wishes today? Check every account, not just the largest."
                        
                    ),
                    "profile_concepts": [
                        "account beneficiaries",
                        "will and directives",
                        "family structure",
                    ],
                    "fallback": (
                        "Check designations on every retirement account and "
                        "insurance policy first; they override the will."
                    ),
                },
                [
                    _check(
                        "An IRA beneficiary designation:",
                        [
                            "Is overridden by your will",
                            "Generally controls who receives the IRA, regardless of the will",
                            "Matters only if there is no will",
                            "Expires after ten years",
                        ],
                        1,
                        (
                            "Designations pass those assets directly. Outdated forms after "
                            "marriage, divorce, or death are a common, costly estate "
                            "mistake."
                        ),
                    ),
                    _check(
                        "Most non-spouse beneficiaries who inherit an IRA must:",
                        [
                            "Empty it within ten years, with limited exceptions",
                            "Take it all in the first year",
                            "Wait until age 73",
                            "Pay no tax on distributions",
                        ],
                        0,
                        (
                            "The ten-year rule covers most designated beneficiaries, with "
                            "exceptions such as spouses and disabled beneficiaries. "
                            "Inherited traditional distributions are taxable income."
                        ),
                    ),
                ],
                {
                    "learned": (
                        "Designations override wills for those assets."
                    ),
                    "why_it_matters": (
                        
                            "wills, powers of attorney, and healthcare directives cover the "
                            "rest and incapacity. Most heirs face the ten-year rule. RETpy "
                            "does not model estate outcomes."
                        
                    ),
                    "can_evaluate": (
                        "You can audit designations and explain the " "ten-year rule to your heirs."
                    ),
                },
                ["Beneficiary", "Inherited IRA", "Estate planning"],
                ["irs-inherited-ira", "cfpb-estate-basics"],
            ),
        ],
    }
)

GLOSSARY = [
    {
        "term": "Standard deviation",
        "definition": (
            "A measure of how widely yearly returns spread around their average; larger means "
            "wider "
            "swings."
        ),
        "module_numbers": [6],
    },
    {
        "term": "Expected return",
        "definition": (
            "An assumed future average return used in projections, built from yields, valuations, "
            "and growth estimates; not a promise."
        ),
        "module_numbers": [6],
    },
    {
        "term": "Longevity risk",
        "definition": "The risk of living longer than your money lasts.",
        "module_numbers": [6, 10],
    },
    {
        "term": "Monte Carlo simulation",
        "definition": (
            "A method that runs a plan many times with different randomly drawn market sequences "
            "to "
            "show a range of outcomes."
        ),
        "module_numbers": [6],
    },
    {
        "term": "Success rate",
        "definition": (
            "The share of modeled scenarios that met the defined success condition, such as the "
            "portfolio lasting to the end of the plan."
        ),
        "module_numbers": [6],
    },
    {
        "term": "Failure rate",
        "definition": (
            "The share of modeled scenarios that did not meet the success condition; how and when "
            "failure happens matters as much as the rate."
        ),
        "module_numbers": [6],
    },
    {
        "term": "Stress test",
        "definition": (
            "Replaying a plan through a specific bad historical sequence, such as retiring in "
            "1973, "
            "to check robustness."
        ),
        "module_numbers": [6],
    },
    {
        "term": "Cost basis",
        "definition": (
            "What you paid for an investment, used to calculate taxable gain or loss when you sell."
        ),
        "module_numbers": [7],
    },
    {
        "term": "Marginal tax rate",
        "definition": (
            "The tax rate applied to your next dollar of income, set by the highest bracket you "
            "reach."
        ),
        "module_numbers": [7],
    },
    {
        "term": "Effective tax rate",
        "definition": (
            "Total tax divided by total income; usually lower than the marginal rate when "
            "deductions and lower brackets apply, though credits or a zero marginal rate can "
            "change that."
        ),
        "module_numbers": [7],
    },
    {
        "term": "Standard deduction",
        "definition": (
            "An amount of income taxed at zero for most filers, larger at age 65 and older; the "
            "figure is adjusted periodically."
        ),
        "module_numbers": [7],
    },
    {
        "term": "Net Investment Income Tax (NIIT)",
        "definition": (
            "An additional 3.8 percent federal tax on investment income above modified adjusted "
            "gross income thresholds."
        ),
        "module_numbers": [7],
    },
    {
        "term": "Income-Related Monthly Adjustment Amount (IRMAA)",
        "definition": (
            "Surcharges that raise Medicare Part B and Part D premiums in income tiers, based on "
            "income from two years earlier."
        ),
        "module_numbers": [7, 9],
    },
    {
        "term": "Roth conversion",
        "definition": (
            "Moving money from a traditional retirement account to a Roth account, paying income "
            "tax now for tax-free qualified withdrawals later."
        ),
        "module_numbers": [7],
    },
    {
        "term": "Full retirement age",
        "definition": (
            "The age at which Social Security pays the full benefit amount; 67 for those born in "
            "1960 or later."
        ),
        "module_numbers": [8],
    },
    {
        "term": "Spousal benefit",
        "definition": (
            "A Social Security benefit of up to 50 percent of a worker's full-retirement-age "
            "benefit, payable to their spouse."
        ),
        "module_numbers": [8],
    },
    {
        "term": "Survivor benefit",
        "definition": (
            "A Social Security benefit of up to 100 percent of a deceased worker's benefit, "
            "including delayed credits, payable to a surviving spouse."
        ),
        "module_numbers": [8, 10],
    },
    {
        "term": "Medicare Part A",
        "definition": (
            "Hospital insurance covering inpatient care, skilled nursing after a qualifying stay, "
            "and hospice; usually premium-free."
        ),
        "module_numbers": [9],
    },
    {
        "term": "Medicare Part B",
        "definition": (
            "Medical insurance covering doctors and outpatient care, with a premium, deductible, "
            "and typically 20 percent coinsurance."
        ),
        "module_numbers": [9],
    },
    {
        "term": "Medicare Part D",
        "definition": (
            "Prescription drug coverage through private plans, each with its own premium, "
            "deductible, and formulary."
        ),
        "module_numbers": [9],
    },
    {
        "term": "Medicare Advantage",
        "definition": (
            "Part C: private plans that deliver Parts A and B, often with drug coverage, provider "
            "networks, copays, and an out-of-pocket maximum."
        ),
        "module_numbers": [9],
    },
    {
        "term": "Medigap",
        "definition": (
            "Medicare Supplement insurance that pays some or all of Original Medicare's "
            "deductibles "
            "and coinsurance for a monthly premium."
        ),
        "module_numbers": [9],
    },
    {
        "term": "Deductible",
        "definition": (
            "The amount you pay for covered care each year or benefit period before insurance "
            "begins paying."
        ),
        "module_numbers": [9],
    },
    {
        "term": "Out-of-pocket maximum",
        "definition": (
            "The most you pay for covered care in a year before a plan pays the rest; Original "
            "Medicare has none."
        ),
        "module_numbers": [9],
    },
    {
        "term": "Long-term care",
        "definition": (
            "Ongoing help with daily activities at home, in assisted living, or in a nursing home; "
            "generally not covered by Medicare."
        ),
        "module_numbers": [9, 10],
    },
    {
        "term": "Healthcare inflation",
        "definition": (
            "The rate at which medical prices and premiums rise, historically often faster than "
            "general inflation."
        ),
        "module_numbers": [9],
    },
    {
        "term": "Emergency fund",
        "definition": (
            "Cash set aside for unexpected expenses so investments need not be sold at a bad time."
        ),
        "module_numbers": [10],
    },
    {
        "term": "Beneficiary",
        "definition": (
            "The person named to receive an account or insurance payout at the owner's death; "
            "designations generally override a will."
        ),
        "module_numbers": [10],
    },
    {
        "term": "Inherited IRA",
        "definition": (
            "A retirement account passed to a beneficiary at the owner's death; most non-spouse "
            "beneficiaries must empty it within ten years."
        ),
        "module_numbers": [10],
    },
    {
        "term": "Estate planning",
        "definition": (
            "Arranging wills, beneficiary designations, and incapacity documents so assets pass as "
            "intended and decisions can be made for you."
        ),
        "module_numbers": [10],
    },
]

SOURCES = [
    {
        "id": "ssa-life-expectancy",
        "publisher": "Social Security Administration (SSA)",
        "title": "Life expectancy calculator and cohort life tables",
        "url": "https://www.ssa.gov/oact/population/longevity.html",
        "applies": (
            "Current SSA mortality data as of 2026; individual longevity varies with health and "
            "family history."
        ),
    },
    {
        "id": "ssa-trustees",
        "publisher": "Social Security Administration (SSA)",
        "title": "The 2025 OASDI Trustees Report summary",
        "url": "https://www.ssa.gov/oact/trsum/",
        "applies": (
            "Long-range program projections current as of the latest Trustees report; law changes "
            "can alter outcomes."
        ),
    },
    {
        "id": "ssa-spousal-survivor",
        "publisher": "Social Security Administration (SSA)",
        "title": "Benefits for family members and survivors",
        "url": "https://www.ssa.gov/benefits/retirement/planner/applying7.html",
        "applies": "Program rules current as of 2026 for spousal and survivor benefits.",
    },
    {
        "id": "irs-dividends",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Topic No. 404, Dividends",
        "url": "https://www.irs.gov/taxtopics/tc404",
        "applies": (
            "General IRS guidance on qualified and nonqualified dividends, checked in "
            "2026; rates and thresholds can change."
        ),
    },
    {
        "id": "irs-tax-brackets",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Federal income tax rates and brackets",
        "url": "https://www.irs.gov/filing/federal-income-tax-rates-and-brackets",
        "applies": (
            "Bracket thresholds are adjusted periodically; see the IRS page for the "
            "current tax year rather than relying on figures here."
        ),
    },
    {
        "id": "irs-standard-deduction",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Topic No. 551, Standard deduction",
        "url": "https://www.irs.gov/taxtopics/tc551",
        "applies": (
            "Standard deduction amounts including age 65 and older additions and the temporary "
            "senior deduction; figures change yearly, so check the current tax year."
        ),
    },
    {
        "id": "irs-niit",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Net Investment Income Tax",
        "url": "https://www.irs.gov/individuals/net-investment-income-tax",
        "applies": (
            "General IRS guidance on the 3.8 percent rate and thresholds, checked in 2026; "
            "thresholds are not inflation-indexed."
        ),
    },
    {
        "id": "irs-roth-conversions",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Roth conversions and rollovers",
        "url": "https://www.irs.gov/retirement-plans/roth-iras",
        "applies": (
            "General IRS guidance on conversions, five-year rules, and taxation, "
            "checked in 2026; rules can change."
        ),
    },
    {
        "id": "irs-home-sale",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Topic No. 701, Sale of your home",
        "url": "https://www.irs.gov/taxtopics/tc701",
        "applies": (
            "General IRS guidance on the home-sale exclusion, checked in 2026; "
            "exclusion rules can change."
        ),
    },
    {
        "id": "irs-inherited-ira",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Retirement topics: beneficiary and inherited IRAs",
        "url": (
            "https://www.irs.gov/retirement-plans/plan-participant-employee/retirement-topics-beneficiary"
        ),
        "applies": (
            "General IRS guidance including the ten-year rule and eligible "
            "designated "
            "beneficiaries."
        ),
    },
    {
        "id": "dol-pension",
        "publisher": "U.S. Department of Labor (DOL)",
        "title": "Retirement plans, benefits and savings",
        "url": "https://www.dol.gov/general/topic/retirement",
        "applies": "Pension rights and survivor-option rules current as of 2026.",
    },
    {
        "id": "medicare-parts",
        "publisher": "Centers for Medicare & Medicaid Services (CMS), Medicare.gov",
        "title": "Parts of Medicare",
        "url": (
            "https://www.medicare.gov/basics/get-started-with-medicare/medicare-basics/parts-of-medicare"
        ),
        "applies": "Coverage structure current as of 2026; premiums and deductibles change yearly.",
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
        "applies": (
            "Plan types and switching rules current as of 2026; availability varies by county and "
            "year."
        ),
    },
    {
        "id": "medicare-irmaa",
        "publisher": "Centers for Medicare & Medicaid Services (CMS), Medicare.gov",
        "title": "2026 Medicare costs and income-related premiums",
        "url": "https://www.medicare.gov/basics/costs/medicare-costs",
        "applies": (
            "IRMAA tiers based on income from two years earlier; thresholds and premiums change "
            "yearly."
        ),
    },
    {
        "id": "medicare-costs",
        "publisher": "Centers for Medicare & Medicaid Services (CMS), Medicare.gov",
        "title": "Medicare costs at a glance",
        "url": "https://www.medicare.gov/basics/costs",
        "applies": "Premiums, deductibles, and coinsurance structure current as of 2026.",
    },
    {
        "id": "medicare-long-term-care",
        "publisher": "Centers for Medicare & Medicaid Services (CMS), Medicare.gov",
        "title": "Long-term care coverage",
        "url": "https://www.medicare.gov/coverage/long-term-care",
        "applies": "Medicare long-term care coverage limits current as of 2026.",
    },
    {
        "id": "acl-long-term-care",
        "publisher": "Administration for Community Living (ACL), LongTermCare.gov",
        "title": "Costs of long-term care",
        "url": "https://acl.gov/ltc/costs-and-who-pays/costs-of-care",
        "applies": "Care cost surveys current as of 2026; costs vary widely by setting and region.",
    },
    {
        "id": "cfpb-estate-basics",
        "publisher": "Consumer Financial Protection Bureau (CFPB)",
        "title": "What is a revocable living trust?",
        "url": "https://www.consumerfinance.gov/ask-cfpb/what-is-a-revocable-living-trust-en-1775/",
        "applies": (
            "General consumer education current as of 2026; state law governs wills and probate."
        ),
    },
]
