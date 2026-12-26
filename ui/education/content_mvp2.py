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

CONTENT_VERSION = "1.0.0"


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
                8,
                [
                    "Historical versus expected returns",
                    "Average returns",
                    "Volatility",
                    "Standard deviation",
                ],
                "A historical return is what an investment actually earned "
                "in the past. An expected return is an assumption about "
                "the future, often built from current yields, valuations, "
                "and growth estimates; it is not a promise and is usually "
                "lower or higher than the historical average depending on "
                "starting conditions. An average return also hides the "
                "path: markets rarely deliver the average in any single "
                "year. Volatility measures how widely returns swing around "
                "that average, and standard deviation is its common unit. "
                "If a portfolio has an expected return of 6 percent and a "
                "standard deviation of 12 percent, a rough rule is that "
                "about two years in three land within 12 points of 6 "
                "percent, meaning roughly between minus 6 and plus 18 "
                "percent, with worse and better years outside that range.",
                "Retirement plans built on a single average return look "
                "smoother than real life. Knowing the spread around the "
                "average tells you how bad a normal bad year can be, which "
                "is what your cash reserves and spending flexibility have "
                "to survive.",
                {
                    "title": "The average is not what you keep",
                    "body": (
                        "Start with $100,000. A gain of 20 percent takes it "
                        "to $120,000; a loss of 10 percent the next year "
                        "takes it to $108,000. The simple average of +20 "
                        "and -10 is +5 percent a year, but the money grew "
                        "only 8 percent over two years, about 3.9 percent "
                        "a year compounded. The wider the swings, the more "
                        "the compounded result falls below the simple "
                        "average. That gap is sometimes called volatility "
                        "drag, and it is arithmetic, not a fee."
                    ),
                },
                {
                    "kind": "range",
                    "title": "Where yearly returns tend to land",
                    "description": (
                        "A horizontal band centered on a 6 percent expected "
                        "return, spanning minus 6 to plus 18 percent for "
                        "one standard deviation of 12 percent, with markers "
                        "for unusually bad and good years beyond the band."
                    ),
                    "alt_text": (
                        "Expected return 6 percent, standard deviation 12 "
                        "percent. Roughly two years in three fall between "
                        "minus 6 percent and plus 18 percent; about one "
                        "year in six is worse than minus 6 percent."
                    ),
                },
                {
                    "title": "Widen the swings",
                    "instructions": (
                        "Hold the average return fixed and raise volatility "
                        "in the sandbox. Watch how the range of outcomes "
                        "widens and how often the balance dips early, even "
                        "though the average never changed. These are "
                        "hypothetical settings; your saved plan is not "
                        "changed."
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
                        "What return and volatility assumptions does your "
                        "own projection use for stocks and bonds, and are "
                        "they historical averages or forward-looking "
                        "estimates?"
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
                        "A portfolio gains 20 percent, then loses 10 percent. What happened to "
                        "$100,000?",
                        [
                            "It grew to $110,000, matching the 5 percent average",
                            "It grew to $108,000, less than the simple average suggests",
                            "It stayed at $100,000",
                            "It fell to $90,000",
                        ],
                        1,
                        "Correct: $100,000 becomes $120,000, then $108,000. "
                        "The simple average is +5 percent a year, but "
                        "compounding the actual path gives about 3.9 "
                        "percent a year. Losses shrink the base that later "
                        "gains build on.",
                    ),
                    _check(
                        "An expected return of 6 percent with 12 percent standard deviation means:",
                        [
                            "Returns will be close to 6 percent most years",
                            "Returns cannot fall below minus 6 percent",
                            "Many years land far from 6 percent; minus 6 to plus 18 percent covers "
                            "only about two years in three",
                            "The investment is guaranteed to average 6 percent over 30 years",
                        ],
                        2,
                        "Correct: standard deviation describes the spread. "
                        "About one year in three falls outside the "
                        "one-standard-deviation band, and nothing about an "
                        "expected return is guaranteed.",
                    ),
                ],
                {
                    "learned": (
                        "Historical returns describe the past, expected "
                        "returns assume the future, and volatility "
                        "(standard deviation) describes how far individual "
                        "years stray from the average."
                    ),
                    "why_it_matters": (
                        "Plans fail in bad sequences, not on average, so "
                        "the spread matters as much as the center."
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
                8,
                ["Sequence-of-returns risk", "Longevity risk"],
                "Sequence-of-returns risk is the danger that poor market "
                "returns arrive early in retirement, while you are "
                "withdrawing. Selling investments after a fall locks in "
                "losses and leaves fewer shares to recover, so the same "
                "set of returns in a different order can produce very "
                "different ending balances. Longevity risk is the risk of "
                "living longer than your money: a plan that works to age "
                "85 may fail at 95, and SSA life tables imply a "
                "substantial chance that at least one member of a "
                "healthy 65-year-old couple lives into their 90s. The two risks "
                "compound each other, because a long "
                "retirement gives a bad early sequence more years to do "
                "damage, and gives inflation more years to erode fixed "
                "income.",
                "These are the two risks a retirement plan most needs to "
                "respect. Guardrails, cash reserves, delaying Social "
                "Security, and guaranteed income all exist largely to "
                "blunt one or both of them.",
                {
                    "title": "Same returns, different order",
                    "body": (
                        "Two retirees each start with $500,000 and withdraw "
                        "$25,000 at the end of each year. Both earn the same "
                        "ten yearly returns, in percent: minus 15, minus 10, "
                        "20, 18, 15, 12, 10, 5, 3, and 2, averaging 6 "
                        "percent. One gets them in that order, worst first; "
                        "the other gets the exact reverse, worst last. The "
                        "unlucky-first retiree ends with about $488,000 "
                        "versus about $545,000, roughly $57,000 less, "
                        "because withdrawals after losses removed money "
                        "before the recovery. Nothing differed except timing."
                    ),
                },
                {
                    "kind": "line",
                    "title": "Two paths, identical average return",
                    "description": (
                        "Two balance lines over ten years starting at "
                        "$500,000: the bad-years-first line dips early and "
                        "stays below the bad-years-last line for the whole "
                        "decade despite identical average returns."
                    ),
                    "alt_text": (
                        "Both paths use the same ten returns averaging 6 "
                        "percent, with $25,000 yearly withdrawals. Losses "
                        "first ends near $488,000; losses last near "
                        "$545,000, about $57,000 higher."
                    ),
                },
                {
                    "title": "Reorder the returns",
                    "instructions": (
                        "In the sandbox, run the same return set with the "
                        "worst years first, then last, then extend the "
                        "retirement length. Compare ending balances and how "
                        "long the money lasts in each case."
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
                        "How long does your plan assume you live, and what "
                        "happens in it if the first five years are poor?"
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
                        "Correct: withdrawing from a shrunken portfolio "
                        "locks in the loss. The same returns later, after "
                        "years of growth, leave a larger base intact.",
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
                        "Correct: living to 95 instead of 85 adds a decade "
                        "of spending. Pensions and Social Security reduce "
                        "the risk but rarely remove it, since expenses and "
                        "inflation continue.",
                    ),
                ],
                {
                    "learned": (
                        "Order matters: early losses plus withdrawals do "
                        "lasting damage, and a longer life stretches every "
                        "assumption in the plan."
                    ),
                    "why_it_matters": (
                        "Flexibility early and income that lasts for life "
                        "are the main defenses against both risks."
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
                9,
                [
                    "Monte Carlo simulations",
                    "Success rates",
                    "Failure rates",
                ],
                "A Monte Carlo simulation runs your plan hundreds or "
                "thousands of times, each time drawing a different "
                "sequence of market returns (and sometimes inflation) "
                "from assumed distributions. Each run either meets the "
                "defined success condition, usually that the portfolio "
                "lasts to the end of the plan, or it does not. The "
                "success rate is the share of modeled scenarios that met "
                "that condition. If a simulation reports 85 percent "
                "success, it means 85 percent of the modeled scenarios "
                "met the defined success condition. It is not an 85 "
                "percent guarantee that your retirement will succeed: the "
                "real future is one path, drawn from a world the model "
                "only approximates, and you will adapt along the way in "
                "ways the model may not. The failure rate is simply the "
                "other share, and what failure looks like, running out "
                "at 78 versus trimming spending at 90, matters more than "
                "the headline number.",
                "Success rates are the main output of tools like RETpy, "
                "so reading them correctly prevents two mistakes: "
                "treating 95 percent as a guarantee and oversaving, or "
                "treating 80 percent as doom when small spending "
                "adjustments would fix most failing paths.",
                {
                    "title": "Reading an 85 percent success rate",
                    "body": (
                        "A plan is simulated 1,000 times. In 850 runs the "
                        "portfolio lasts to age 95; in 150 it runs out "
                        "first, most of them after age 88 and only after "
                        "poor early returns. The success rate is 85 "
                        "percent and the failure rate 15 percent. In real "
                        "life this retiree would see trouble coming years "
                        "ahead and could trim discretionary spending, so "
                        "the modeled failures overstate the chance of "
                        "actually reaching zero with no warning."
                    ),
                },
                {
                    "kind": "bar",
                    "title": "1,000 modeled retirements",
                    "description": (
                        "A bar split into 850 successful runs and 150 "
                        "failing runs, with the failing portion labeled by "
                        "the age at which money ran out, mostly after 88."
                    ),
                    "alt_text": (
                        "Of 1,000 simulated retirements, 850 lasted to age "
                        "95 and 150 ran out earlier, mostly after age 88. "
                        "Success rate 85 percent, failure rate 15 percent."
                    ),
                },
                {
                    "title": "Move the success rate",
                    "instructions": (
                        "In the sandbox, change one input at a time: "
                        "spending, retirement length, allocation, expected "
                        "return, volatility, inflation. Note which changes "
                        "move the success rate most, and how much spending "
                        "flexibility buys."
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
                        "What success condition and horizon does your own "
                        "projection use, and in its failing runs, at what "
                        "age does money run out?"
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
                        "Correct: it is a share of modeled scenarios under "
                        "stated assumptions, not a guarantee about your "
                        "one real future, and not a historical statistic.",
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
                        "Correct: failing at 90 after small trims is very "
                        "different from running out at 75. The severity "
                        "and timing of failure, and your ability to adapt, "
                        "matter as much as the rate.",
                    ),
                ],
                {
                    "learned": (
                        "Monte Carlo runs many modeled futures; the success "
                        "rate is the share meeting the success condition, "
                        "and the failure rate is the rest."
                    ),
                    "why_it_matters": (
                        "Reading the rate as a scenario share, not a "
                        "guarantee, leads to sensible spending flexibility "
                        "instead of false precision."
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
                8,
                [
                    "Historical stress testing",
                    "Model assumptions",
                    "Limitations of simulations",
                ],
                "Historical stress testing replays your plan through "
                "actual past sequences, such as retiring just before the "
                "1973-74 bear market with high inflation, or before the "
                "2000-02 and 2008 declines. It answers a concrete "
                "question: would this plan have survived that? Every "
                "simulation also rests on model assumptions: expected "
                "returns, volatility, inflation, tax rules, spending "
                "patterns, lifespan, and whether returns are drawn "
                "independently each year or in realistic clusters. "
                "Limitations follow from those assumptions. Models "
                "usually assume you spend the same inflation-adjusted "
                "amount no matter what, ignore behavior, simplify taxes "
                "and healthcare, and cannot include events outside their "
                "distributions, such as a structural change in markets "
                "or policy. A simulation is a tool for comparing choices "
                "under stated assumptions, not a prediction.",
                "Knowing the assumptions tells you how much to trust a "
                "result and which choices are robust. A plan that "
                "survives historical stress tests and a range of "
                "assumptions is sturdier than one tuned to a single "
                "optimistic input set.",
                {
                    "title": "Retiring into 1973",
                    "body": (
                        "A retiree starting in 1973 faced two years of "
                        "steep stock losses while inflation, about 9 "
                        "percent in 1973, reached double digits in 1974, "
                        "so withdrawals bought less each year from a "
                        "shrinking portfolio. Plans with fixed real "
                        "spending and no flexibility often failed that "
                        "sequence even at withdrawal rates that look safe "
                        "on average. In illustrative replays, guardrail "
                        "spending cuts of about 10 percent after bad years "
                        "can be what lets such a plan survive, which is "
                        "why stress tests are paired with adjustment rules."
                    ),
                },
                {
                    "kind": "line",
                    "title": "One plan, three historical starts",
                    "description": (
                        "Three balance paths for the same plan starting in "
                        "1973, 2000, and 2008, showing the 1973 path "
                        "falling fastest because losses and high inflation "
                        "arrived together."
                    ),
                    "alt_text": (
                        "The 1973 start struggles most, combining market "
                        "losses with double-digit inflation. The 2000 and "
                        "2008 starts dip sharply, then recover as inflation "
                        "stays moderate."
                    ),
                },
                {
                    "title": "Break your own plan",
                    "instructions": (
                        "In the sandbox, lower expected returns, raise "
                        "inflation, and lengthen retirement one at a time, "
                        "then together. Find the combination that breaks "
                        "the plan and what spending adjustment repairs it."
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
                        "Which assumptions in your projection would hurt "
                        "most if wrong, and does the plan survive a 1973-"
                        "style start?"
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
                        "Correct: it replays one real past path, such as "
                        "1973, through your plan. It is evidence about "
                        "robustness, not a forecast.",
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
                        "Correct: real retirees adapt spending, and real "
                        "taxes, healthcare, and policy are messier than "
                        "models. Results compare choices under assumptions; "
                        "they do not predict your future.",
                    ),
                ],
                {
                    "learned": (
                        "Stress tests replay bad history, assumptions drive "
                        "every result, and models simplify spending, taxes, "
                        "health, and behavior."
                    ),
                    "why_it_matters": (
                        "Robustness across assumptions beats a high success "
                        "rate under one optimistic set."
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
                8,
                [
                    "Taxable versus tax-deferred versus tax-free accounts",
                    "Traditional IRA and 401(k) taxation",
                    "Roth IRA taxation",
                ],
                "Accounts differ mainly in when tax is paid. In a taxable "
                "brokerage account you invest money already taxed, then "
                "pay tax each year on interest and dividends and on gains "
                "when you sell. In tax-deferred accounts, traditional "
                "IRAs and 401(k)s, contributions often reduce taxable "
                "income going in, although traditional IRA deductibility "
                "can be limited when a workplace plan covers you or a "
                "spouse. Growth is not taxed yearly, and withdrawals "
                "are taxed as ordinary income coming out, except any "
                "after-tax basis, which is recovered pro rata across "
                "withdrawals rather than withdrawn first. Required "
                "minimum distributions apply later in life. In "
                "tax-free Roth accounts, contributions are made with "
                "after-tax money, growth is not taxed yearly, and "
                "qualified withdrawals, generally after age 59 and a half "
                "and a five-year rule, come out free of federal income "
                "tax, with no required distributions for the original "
                "owner. A dollar in each account is therefore not worth "
                "the same after tax.",
                "Where your money sits determines how much of each "
                "withdrawal you keep, how much control you have over "
                "taxable income each year, and how exposed you are to "
                "future tax-rate changes.",
                {
                    "title": "Three accounts, three different dollars",
                    "body": (
                        "You withdraw $10,000 from each account in a year "
                        "when your marginal tax rate is 22 percent, and "
                        "the traditional IRA is fully pre-tax. That "
                        "withdrawal adds $10,000 of "
                        "ordinary income and about $2,200 of tax, leaving "
                        "$7,800 to spend. A qualified Roth withdrawal "
                        "leaves the full $10,000. A brokerage sale of "
                        "$10,000 with a $6,000 cost basis realizes a $4,000 "
                        "gain; at a 15 percent capital-gains rate the tax "
                        "is about $600, leaving $9,400. Same $10,000, three "
                        "different amounts kept."
                    ),
                },
                {
                    "kind": "bar",
                    "title": "What $10,000 withdrawn leaves you",
                    "description": (
                        "Three bars showing after-tax proceeds of a "
                        "$10,000 withdrawal: traditional IRA about $7,800, "
                        "brokerage about $9,400, Roth IRA $10,000, at the "
                        "stated illustrative rates."
                    ),
                    "alt_text": (
                        "Traditional IRA: $10,000 minus about $2,200 tax "
                        "leaves $7,800. Brokerage: $4,000 gain taxed at 15 "
                        "percent leaves $9,400. Qualified Roth: $10,000 "
                        "kept in full."
                    ),
                },
                {
                    "title": "Compare the same withdrawal",
                    "instructions": (
                        "In the sandbox, withdraw the same amount from "
                        "traditional, Roth, and brokerage accounts and "
                        "change your marginal rate and the brokerage cost "
                        "basis. Watch after-tax spending money change."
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
                        "How is your own money split among taxable, "
                        "tax-deferred, and Roth accounts, and what does "
                        "that imply for control over taxable income?"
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
                        "Correct: Roth money was taxed going in, so "
                        "qualified withdrawals come out tax-free, and "
                        "original owners face no required distributions. "
                        "Traditional withdrawals are the ones taxed as "
                        "ordinary income.",
                    ),
                    _check(
                        "Why is $100,000 in a traditional IRA worth less than $100,000 in a Roth "
                        "IRA?",
                        [
                            "Traditional IRAs charge higher fees by law",
                            "Tax is still owed on traditional withdrawals",
                            "Roth IRAs earn higher returns",
                            "It is not; they are identical",
                        ],
                        1,
                        "Correct: the traditional balance is pre-tax. At a "
                        "22 percent rate, roughly $22,000 of it belongs to "
                        "future tax bills, while the Roth balance is "
                        "already after-tax.",
                    ),
                ],
                {
                    "learned": (
                        "Taxable accounts are taxed yearly and on gains, "
                        "traditional accounts on withdrawal, and qualified "
                        "Roth withdrawals not at all."
                    ),
                    "why_it_matters": (
                        "Account location decides after-tax spending power "
                        "and yearly control over taxable income."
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
                7,
                ["Capital gains", "Dividends", "Ordinary income"],
                "Ordinary income is the default category: wages, pension "
                "payments, traditional IRA withdrawals, interest, and "
                "short-term capital gains are taxed at graduated ordinary "
                "rates. A capital gain is profit from selling an asset "
                "for more than its cost basis. Gains on assets held more "
                "than a year are long-term and usually taxed at lower "
                "preferential rates, 0, 15, or 20 percent federally "
                "depending on income, while short-term gains are ordinary "
                "income. Dividends are distributions from stocks or "
                "funds; qualified dividends, generally from U.S. stocks "
                "held long enough, get the same preferential rates as "
                "long-term gains, while nonqualified dividends and most "
                "interest are ordinary income. Capital losses can offset "
                "gains, with a limited amount usable against ordinary "
                "income each year and the rest carried forward.",
                "The category of each dollar of income sets its tax "
                "rate. Retirees often can choose the category, by "
                "selling appreciated brokerage assets, harvesting losses, "
                "or withdrawing from Roth accounts, which is a lever "
                "workers rarely have.",
                {
                    "title": "Same $20,000, different tax",
                    "body": (
                        "Three retirees each receive $20,000. One takes it "
                        "from a traditional IRA: ordinary income, about "
                        "$4,400 of tax at a 22 percent marginal rate. One "
                        "sells brokerage shares held for years with a "
                        "$12,000 basis: an $8,000 long-term gain, about "
                        "$1,200 of tax at 15 percent. One receives "
                        "$20,000 of qualified dividends: about $3,000 at 15 "
                        "percent, or possibly zero if total income is low "
                        "enough for the 0 percent capital-gains bracket."
                    ),
                },
                {
                    "kind": "bar",
                    "title": "Tax on $20,000 by income type",
                    "description": (
                        "Bars for tax owed on $20,000 received as ordinary "
                        "income (about $4,400), qualified dividends (about "
                        "$3,000), and a long-term gain on part of a sale "
                        "(about $1,200), at the stated illustrative rates."
                    ),
                    "alt_text": (
                        "Ordinary income tax about $4,400. Qualified "
                        "dividends about $3,000. Long-term gain of $8,000 "
                        "within a $20,000 sale about $1,200. Rates are "
                        "illustrative."
                    ),
                },
                {
                    "title": "Change the income type",
                    "instructions": (
                        "In the sandbox, raise a fixed amount of spending "
                        "money from each source in turn and vary the cost "
                        "basis of brokerage sales. Compare tax owed for "
                        "identical spending."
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
                        "Which income types does your household receive "
                        "each year, and which of them can you time or "
                        "choose?"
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
                            "Profit on an asset held more than a year, usually taxed at "
                            "preferential rates",
                            "Any profit, taxed as ordinary income",
                            "Tax-free if you are retired",
                            "Only possible inside an IRA",
                        ],
                        0,
                        "Correct: holding period over a year makes the gain "
                        "long-term and eligible for 0, 15, or 20 percent "
                        "federal rates. Short-term gains are ordinary "
                        "income, and gains inside IRAs are not taxed "
                        "yearly at all.",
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
                        "Correct: qualified dividends get capital-gains "
                        "rates. Nonqualified dividends and most interest "
                        "are ordinary income, which is why the label on "
                        "your tax forms matters.",
                    ),
                ],
                {
                    "learned": (
                        "Ordinary income, long-term gains, and qualified "
                        "dividends face different rates, and only the gain "
                        "portion of a sale is taxed."
                    ),
                    "why_it_matters": (
                        "Choosing the type of income you realize is a "
                        "primary retirement tax lever."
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
                8,
                [
                    "Marginal tax brackets",
                    "Effective tax rates",
                    "Standard deductions",
                ],
                "Federal income tax is graduated: income is sliced into "
                "brackets, and each slice is taxed at its own rate. Your "
                "marginal rate is the rate on the next dollar, the top "
                "slice you reach. Your effective rate is total tax "
                "divided by total income, usually lower than the "
                "marginal rate when lower brackets and deductions "
                "apply, though credits or a zero marginal rate can "
                "break that pattern. The standard deduction is an "
                "amount of income taxed at zero for most filers, "
                "larger at age 65 and older. Separately, a temporary "
                "enhanced senior deduction of up to $6,000 per person "
                "age 65 or older applies for tax years 2025 through "
                "2028, phasing out at higher modified adjusted gross "
                "income; check the IRS figures for the current tax year. "
                "Crossing into a higher bracket never raises tax "
                "on income below the threshold; only the dollars above "
                "it face the higher rate. Decisions about extra income, "
                "a Roth conversion or a larger withdrawal, should be "
                "judged at the marginal rate, while overall tax burden "
                "is described by the effective rate.",
                "Confusing the two rates causes expensive mistakes: "
                "refusing income for fear of a bracket jump, or doing a "
                "large Roth conversion without noticing the top slice is "
                "taxed far above the household's average rate.",
                {
                    "title": "One household, two rates",
                    "body": (
                        "A retired couple has $100,000 of income and pays "
                        "$12,000 of federal tax after the standard "
                        "deduction and lower brackets. Their effective rate "
                        "is 12 percent. But their next dollar of ordinary "
                        "income falls in the 22 percent bracket, so an "
                        "extra $10,000 traditional withdrawal costs about "
                        "$2,200, not $1,200. Both numbers are correct; they "
                        "answer different questions."
                    ),
                },
                {
                    "kind": "stacked-bar",
                    "title": "Income sliced into brackets",
                    "description": (
                        "A stacked bar of $100,000 of income: the standard "
                        "deduction slice taxed at zero, then slices at 10, "
                        "12, and 22 percent, with total tax of $12,000 and "
                        "the top slice labeled as the marginal rate."
                    ),
                    "alt_text": (
                        "Of $100,000 income, the deduction slice is untaxed "
                        "and lower slices face 10 and 12 percent; only the "
                        "top slice faces 22 percent. Total tax $12,000 is a "
                        "12 percent effective rate."
                    ),
                },
                {
                    "title": "Add income, watch both rates",
                    "instructions": (
                        "In the sandbox, add ordinary income in steps and "
                        "watch the marginal rate jump at bracket thresholds "
                        "while the effective rate rises slowly. Find how "
                        "much room remains in the current bracket."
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
                        "What are your household's marginal and effective "
                        "rates, and how much room is left in your current "
                        "bracket this year?"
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
                        "Correct: brackets are slices. Earning one dollar "
                        "into the 22 percent bracket taxes that dollar at "
                        "22 percent and leaves lower slices untouched, so "
                        "extra income never makes you poorer through "
                        "brackets alone.",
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
                        "Correct: converted dollars stack on top of other "
                        "income, so their cost is the marginal rate they "
                        "land in, compared with the marginal rate expected "
                        "when traditional money would otherwise come out.",
                    ),
                ],
                {
                    "learned": (
                        "Marginal rate prices the next dollar, effective "
                        "rate summarizes the whole bill, and the standard "
                        "deduction taxes the first slice at zero."
                    ),
                    "why_it_matters": (
                        "Bracket room is the raw material for conversions " "and withdrawal timing."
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
                9,
                [
                    "Required minimum distributions",
                    "Social Security taxation",
                    "Net Investment Income Tax (NIIT)",
                    "Medicare IRMAA",
                ],
                "Several rules make extra income cost more than its "
                "bracket rate. Required minimum distributions force "
                "withdrawals from traditional accounts starting at age 73 "
                "for those born 1951-1959 and 75 for those born in 1960 "
                "or later, calculated from the prior year-end balance "
                "and a life-expectancy divisor; missing one carries a "
                "25 percent excise tax on the shortfall, generally "
                "reducible to 10 percent if corrected timely. Social Security "
                "taxation phases in with "
                "other income: depending on combined income, up to 85 "
                "percent of benefits become taxable, so an extra dollar "
                "can also pull 85 cents of benefits into taxable income. "
                "The Net Investment Income Tax adds 3.8 percent on "
                "investment income above modified adjusted gross income "
                "thresholds that are not inflation-indexed. Medicare "
                "IRMAA surcharges raise Part B and Part D premiums in "
                "tiers based on income from two years earlier, with "
                "cliff edges: one dollar over a threshold can raise "
                "premiums for a full year. Together these create "
                "effective marginal rates well above the bracket rate in "
                "certain income ranges.",
                "Retirement income planning is largely about steering "
                "between these thresholds: filling low brackets without "
                "tripping IRMAA tiers, NIIT, or the Social Security "
                "phase-in, and shrinking future RMDs before they force "
                "income you do not need.",
                {
                    "title": "An RMD and a cliff edge",
                    "body": (
                        "At 73, a traditional IRA of $800,000 with a "
                        "divisor of about 26.5 requires a distribution of "
                        "roughly $30,200, taxed as ordinary income whether "
                        "the money is needed or not. Separately, a couple "
                        "whose income lands one dollar above an IRMAA "
                        "threshold can pay hundreds of dollars more in "
                        "Medicare premiums for a year, two years later, "
                        "because IRMAA tiers are cliffs, not gradual "
                        "phase-ins. Small income decisions near thresholds "
                        "have outsized costs."
                    ),
                },
                {
                    "kind": "step",
                    "title": "Premiums step up at IRMAA thresholds",
                    "description": (
                        "A step chart of Medicare premiums against income, "
                        "flat within each tier and jumping at thresholds, "
                        "with a marker showing one dollar over a threshold "
                        "triggering the full step."
                    ),
                    "alt_text": (
                        "Medicare IRMAA premiums are flat inside income "
                        "tiers and jump at thresholds. One dollar over a "
                        "threshold triggers the higher premium for a full "
                        "year, based on income from two years earlier."
                    ),
                },
                {
                    "title": "Push income across thresholds",
                    "instructions": (
                        "In the sandbox, add traditional withdrawals or a "
                        "conversion on top of Social Security and watch "
                        "taxable benefits, NIIT exposure, and IRMAA tiers "
                        "change as income crosses each threshold."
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
                        "How close is your income to the next IRMAA tier, "
                        "and how large will your first RMD be at current "
                        "balances?"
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
                        "Correct: Medicare looks back two years, and tiers "
                        "are cliffs. A large conversion at 63 can raise "
                        "premiums at 65, which is why conversion timing "
                        "around Medicare age needs care.",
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
                        "Correct: depending on combined income, 0, up to "
                        "50, or up to 85 percent of benefits are taxable. "
                        "At least 15 percent is always excluded.",
                    ),
                ],
                {
                    "learned": (
                        "RMDs force income, Social Security taxation phases "
                        "in, NIIT adds 3.8 percent above thresholds, and "
                        "IRMAA tiers are cliffs based on income two years "
                        "prior."
                    ),
                    "why_it_matters": (
                        "Threshold management is where retirement tax " "planning earns its keep."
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
                9,
                [
                    "Roth conversions",
                    "Withdrawal ordering",
                    "Tax-efficient retirement income",
                ],
                "A Roth conversion moves money from a traditional "
                "account to a Roth account, paying ordinary income tax "
                "on the converted amount now in exchange for tax-free "
                "qualified withdrawals later and smaller future RMDs. "
                "Conversions are most attractive in low-income years, "
                "often between retirement and the start of Social "
                "Security and RMDs, when bracket room is cheap. "
                "Withdrawal ordering is the sequence in which accounts "
                "are tapped: a common starting point is required "
                "distributions first, then taxable brokerage, then "
                "traditional up to a bracket or IRMAA threshold, then "
                "Roth last, but the right order depends on brackets now "
                "versus later, estate goals, and thresholds. "
                "Tax-efficient retirement income means managing the "
                "whole picture yearly: filling low brackets deliberately, "
                "using capital-gains brackets and loss harvesting, "
                "watching IRMAA and NIIT thresholds, and keeping Roth "
                "money for high-expense years when extra ordinary income "
                "would be costly. RETpy's tax engine models brackets, "
                "Social Security taxation, NIIT, and IRMAA; state rules "
                "and some credits are simplified, so treat results as "
                "estimates.",
                "Over a 30-year retirement, ordering and conversion "
                "decisions can change lifetime taxes by tens of "
                "thousands of dollars without changing investments or "
                "spending at all.",
                {
                    "title": "Filling a bracket on purpose",
                    "body": (
                        "A couple retires at 62, delays Social Security, "
                        "and has little other income. Each year they "
                        "convert traditional IRA money within the 12 "
                        "percent bracket, converting about $60,000 a "
                        "year at low rates, well short of filling that "
                        "bracket once the standard deduction is counted."
                        "Over eight years roughly "
                        "$480,000 moves to Roth, future RMDs shrink "
                        "substantially, and later withdrawals for spending "
                        "can come from Roth without raising taxable income. "
                        "The same conversions after RMDs and Social "
                        "Security begin might have landed in the 22 or 24 "
                        "percent bracket instead."
                    ),
                },
                {
                    "kind": "bar",
                    "title": "Traditional balance with and without conversions",
                    "description": (
                        "Bars comparing the traditional IRA balance at age "
                        "73 with no conversions versus eight years of "
                        "bracket-filling conversions, showing a much "
                        "smaller balance and first RMD in the conversion "
                        "case."
                    ),
                    "alt_text": (
                        "Without conversions the traditional balance and "
                        "first required distribution at 73 are large. With "
                        "eight years of conversions within the 12 percent "
                        "bracket, about $480,000 has moved to Roth and the "
                        "first RMD is far smaller."
                    ),
                },
                {
                    "title": "Convert and reorder",
                    "instructions": (
                        "In the sandbox, try conversion amounts that fill "
                        "different brackets and compare lifetime tax and "
                        "RMDs. Then change withdrawal ordering and watch "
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
                        "Do you have low-income years before Social "
                        "Security and RMDs when conversions would be cheap, "
                        "and which account do you withdraw from first now?"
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
                        "Correct: converting in low-income years pays low "
                        "marginal rates now to avoid higher rates on future "
                        "RMDs, and shrinks those RMDs. Converting at peak "
                        "income does the opposite.",
                    ),
                    _check(
                        "A common tax-efficient withdrawal order is:",
                        [
                            "Roth first, then traditional, then brokerage",
                            "RMDs first, then brokerage, then traditional to a threshold, then "
                            "Roth",
                            "Traditional only, until it is empty",
                            "Whichever account is largest",
                        ],
                        1,
                        "Correct as a starting point: take forced income, "
                        "spend lightly taxed brokerage money, fill brackets "
                        "with traditional withdrawals, and preserve Roth "
                        "for flexibility. The best order still depends on "
                        "brackets now versus later.",
                    ),
                ],
                {
                    "learned": (
                        "Conversions trade tax now for tax-free income and "
                        "smaller RMDs later; ordering accounts deliberately "
                        "manages brackets and thresholds each year."
                    ),
                    "why_it_matters": (
                        "Lifetime tax is often decided by timing and "
                        "ordering, not by investments."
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
                8,
                ["How Social Security works", "Full retirement age"],
                "Social Security retirement benefits are based on your "
                "highest 35 years of earnings, indexed for wage growth "
                "and run through a progressive formula that replaces a "
                "larger share of income for lower earners. You generally "
                "need 40 quarters of covered work, about ten years, to "
                "qualify on your own record. Full retirement age is the "
                "age at which you receive your full benefit amount: 67 "
                "for those born in 1960 or later, and between 66 and 67 "
                "for earlier birth years. Benefits are not a savings "
                "account with your name on it; current payroll taxes "
                "fund current benefits, and Congress can change taxes, "
                "benefits, or ages. Long-range projections show a "
                "funding shortfall in the 2030s that, if unaddressed, "
                "would reduce payable benefits rather than eliminate "
                "them, so plans often test a haircut scenario.",
                "Social Security is inflation-adjusted lifetime income "
                "most households cannot buy privately at any price. "
                "Understanding how the amount is set, and that it "
                "rewards a full 35-year record, frames claiming and "
                "work decisions.",
                {
                    "title": "Thirty-five years count",
                    "body": (
                        "Two workers earn the same salary, but one works "
                        "35 years and the other 25, with ten zero years "
                        "averaged in. The 25-year worker's benefit is "
                        "meaningfully lower, because zeros are part of the "
                        "35-year average. A few extra years of work late in "
                        "a career can replace zero or low early years and "
                        "raise the benefit permanently, on top of delaying "
                        "claiming."
                    ),
                },
                {
                    "kind": "bar",
                    "title": "Earnings years that count",
                    "description": (
                        "Thirty-five yearly earnings bars, with the highest "
                        "35 highlighted for one worker and ten zero years "
                        "shown for a worker with only 25 years of earnings."
                    ),
                    "alt_text": (
                        "Benefits use the highest 35 years of indexed "
                        "earnings. A worker with 25 years of earnings has "
                        "ten zeros in the average and a lower benefit than "
                        "an otherwise identical 35-year worker."
                    ),
                },
                {
                    "title": "Replace the zero years",
                    "instructions": (
                        "In the sandbox, vary years of earnings and "
                        "claiming age and watch the estimated benefit. "
                        "Note how extra work years and later claiming each "
                        "raise it, through different mechanisms."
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
                        "How many years of earnings are on your record, and "
                        "what is your estimated benefit at full retirement "
                        "age?"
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
                        "Correct: the highest 35 years, indexed and run "
                        "through a progressive formula. There is no "
                        "personal account balance; current taxes fund "
                        "current benefits.",
                    ),
                    _check(
                        "Full retirement age for someone born in 1962 is:",
                        ["62", "65", "67", "70"],
                        2,
                        "Correct: 67 for those born in 1960 or later. "
                        "Claiming before it reduces the benefit; delaying "
                        "past it, to 70, increases it.",
                    ),
                ],
                {
                    "learned": (
                        "Benefits come from the highest 35 years of "
                        "earnings, full retirement age is 67 for those born "
                        "in 1960 or later, and the system is pay-as-you-go "
                        "with a projected shortfall to plan around."
                    ),
                    "why_it_matters": (
                        "It is likely your largest inflation-adjusted " "lifetime income source."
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
                9,
                [
                    "Claiming early versus late",
                    "Cost-of-living adjustments",
                ],
                "You may claim retirement benefits as early as 62, with "
                "a permanent reduction: at 62 with full retirement age "
                "67, the benefit is about 30 percent lower than the full "
                "amount. Delaying past full retirement age earns delayed "
                "retirement credits of about 8 percent a year to age 70, "
                "for a benefit about 24 percent higher than at 67. "
                "Cost-of-living adjustments, COLAs, are applied to "
                "the benefit computation starting with the year you "
                "reach 62, whether or not you have claimed, so "
                "delaying does not forfeit inflation adjustments. "
                "Delayed retirement credits are separate: they accrue "
                "only from full retirement age to 70. Claiming early gets more, smaller checks; "
                "delaying gets fewer, larger, inflation-adjusted checks "
                "for life, which also raises the survivor benefit for a "
                "spouse. Health, family longevity, cash needs, taxes, "
                "and whether you keep working all bear on the choice; "
                "there is no single right age, but delaying is often "
                "the cheapest longevity insurance available.",
                "Claiming age is one of the largest financial decisions "
                "in retirement, easily worth six figures over a long "
                "life, and it interacts with taxes, Roth conversions, "
                "and survivor income.",
                {
                    "title": "Three claiming ages",
                    "body": (
                        "With a full benefit of $2,000 a month at 67, "
                        "claiming at 62 pays about $1,400 and waiting to 70 "
                        "pays about $2,480, before COLAs. The early claimer "
                        "collects about $84,000 before the 67 claimer "
                        "starts; the $600 monthly difference repays that by "
                        "about age 79, ignoring taxes and investment "
                        "returns. The 70 claimer gives up about $72,000 "
                        "versus claiming at 67 and catches up around age "
                        "82 to 83, then stays ahead for life, with a larger "
                        "survivor benefit as well. Both breakevens ignore "
                        "taxes, investment returns, and survivor value."
                    ),
                },
                {
                    "kind": "line",
                    "title": "Cumulative benefits by claiming age",
                    "description": (
                        "Three cumulative-benefit lines for claiming at "
                        "62, 67, and 70 starting from a $2,000 full "
                        "benefit, crossing near ages 79 and 82 to 83, with "
                        "the age-70 line highest thereafter."
                    ),
                    "alt_text": (
                        "Claiming at 62 pays about $1,400 a month, at 67 "
                        "$2,000, at 70 about $2,480. Cumulative totals "
                        "cross near age 79 for 62 versus 67 and near 82 to "
                        "83 for 67 versus 70, before taxes and COLAs."
                    ),
                },
                {
                    "title": "Compare claiming ages",
                    "instructions": (
                        "In the sandbox, compare claiming at 62, 67, and "
                        "70: monthly benefit, cumulative benefits by age, "
                        "and the portfolio withdrawals each choice "
                        "requires in your 60s."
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
                        "What would claiming at 62, 67, and 70 each pay "
                        "you, and what would bridge the gap if you delay?"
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
                        "Correct: about 30 percent, permanently, plus "
                        "smaller COLA dollar amounts thereafter. Delaying "
                        "to 70 instead pays about 24 percent more than at "
                        "67.",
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
                        "Correct: COLAs enter the benefit computation "
                        "from the year you reach 62 whether or not you "
                        "have claimed. Delayed credits are separate and "
                        "add about 8 percent a year only from full "
                        "retirement age to 70.",
                    ),
                ],
                {
                    "learned": (
                        "Early claiming cuts the benefit about 30 percent "
                        "at 62, delaying to 70 raises it about 24 percent "
                        "over the full amount, and COLAs apply either way."
                    ),
                    "why_it_matters": (
                        "It sets your inflation-adjusted income floor and "
                        "your spouse's survivor benefit."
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
                8,
                ["Spousal benefits", "Survivor benefits"],
                "A spouse may claim a spousal benefit of up to 50 "
                "percent of the worker's full-retirement-age benefit, if "
                "the spouse claims at their own full retirement age; "
                "claiming earlier reduces it, and the worker generally "
                "must have claimed first. Spousal benefits do not grow "
                "with delayed credits past the spouse's full retirement "
                "age. Claiming a spousal benefit generally counts as "
                "claiming your own retirement benefit too, called "
                "deemed filing, so you receive the higher applicable "
                "amount rather than both in full. Survivor benefits "
                "are different and usually larger: a surviving spouse "
                "can receive up to 100 percent of what the deceased "
                "worker was receiving, or would have received, "
                "including delayed credits, generally from age 60 "
                "with reductions, or 50 if disabled. If the deceased "
                "claimed a reduced benefit before full retirement age, "
                "a cap generally limits the survivor benefit to 82.5 "
                "percent of the deceased worker's full benefit amount. A "
                "survivor may claim one benefit first and "
                "switch to the other later, a flexibility retirement "
                "benefits no longer offer. Divorced spouses may qualify "
                "on an ex-spouse's record after a marriage of at least "
                "ten years, but remarriage generally ends eligibility "
                "for a divorced-spouse benefit while that marriage "
                "lasts; survivor rules differ, including an exception "
                "for remarriage at age 60 or later. When one spouse dies, the household keeps "
                "the larger of the two benefits and loses the smaller, "
                "while many expenses continue, which is why the higher "
                "earner's claiming age matters so much.",
                "Couples should claim as a household, not as two "
                "individuals. The survivor rule means one benefit will "
                "disappear, and planning for that income drop is "
                "essential.",
                {
                    "title": "One check disappears",
                    "body": (
                        "A couple receives $3,000 and $1,500 a month. When "
                        "the higher earner dies, the survivor keeps $3,000 "
                        "and loses $1,500: household Social Security income "
                        "falls by a third, while housing, insurance, and "
                        "many other costs barely change, and the survivor "
                        "files taxes as a single person in narrower "
                        "brackets. Had the higher earner delayed to 70, "
                        "the survivor benefit would have been larger still."
                    ),
                },
                {
                    "kind": "bar",
                    "title": "Household benefits before and after a death",
                    "description": (
                        "Bars showing combined benefits of $4,500 a month "
                        "while both spouses live and $3,000 for the "
                        "survivor, the smaller $1,500 benefit having ended."
                    ),
                    "alt_text": (
                        "Together the couple receives $3,000 plus $1,500, "
                        "or $4,500 a month. After the higher earner dies, "
                        "the survivor keeps $3,000 and household benefit "
                        "income falls by one third."
                    ),
                },
                {
                    "title": "Model losing one benefit",
                    "instructions": (
                        "In the sandbox, enter both spouses' benefits and "
                        "spending, then remove the smaller benefit and "
                        "switch to single tax brackets. See the income gap "
                        "the survivor would face."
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
                        "If either of you died this year, what would the "
                        "survivor's income and tax filing status look like?"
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
                        "Correct: the survivor receives up to 100 percent "
                        "of the larger benefit, including delayed credits, "
                        "and the smaller benefit stops. Expenses fall by "
                        "much less.",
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
                        "Correct: up to 50 percent of the worker's full "
                        "benefit if the spouse claims at their own full "
                        "retirement age. It does not include the worker's "
                        "delayed credits; survivor benefits do.",
                    ),
                ],
                {
                    "learned": (
                        "Spousal benefits cap at 50 percent of the "
                        "worker's full benefit; survivor benefits can reach "
                        "100 percent including delayed credits, and the "
                        "smaller benefit ends at the first death."
                    ),
                    "why_it_matters": (
                        "Household claiming strategy protects the survivor, "
                        "who faces lower income and single tax brackets."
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
                8,
                [
                    "Pension income",
                    "Pension COLAs",
                    "Survivor pension options",
                    "Guaranteed income",
                ],
                "A defined-benefit pension pays a monthly amount based "
                "on salary and years of service, usually for life. Some "
                "pensions include a cost-of-living adjustment, COLA, "
                "which may match inflation, be capped, or be absent "
                "entirely; a pension without a COLA loses purchasing "
                "power every year, roughly halving in real terms over "
                "about 24 years at 3 percent inflation. At retirement "
                "you typically choose a payout form: single-life pays "
                "the most but stops at your death, while joint-and-"
                "survivor options pay less initially and continue 50, "
                "75, or 100 percent to a spouse. Married participants "
                "usually need spousal consent to waive survivor "
                "coverage. Private pensions are insured by the Pension "
                "Benefit Guaranty Corporation within limits; public "
                "pensions depend on the sponsoring government. RETpy "
                "models pension amount, start age, COLA, and taxable "
                "share; the survivor percentage is recorded but the "
                "simulation does not yet step income down at a death, "
                "so survivor pension effects are educational here, not "
                "simulated. Guaranteed income, Social Security plus "
                "pensions, forms the floor under essential spending.",
                "The payout-form choice is usually irrevocable and "
                "shapes survivor income for decades. Whether the pension "
                "has a COLA decides how much of your floor inflation "
                "will erode.",
                {
                    "title": "Single-life versus joint-and-survivor",
                    "body": (
                        "A pension offers $3,000 a month single-life, or "
                        "$2,700 with 100 percent continuing to a spouse. "
                        "The couple gives up $300 a month while both live "
                        "to insure $2,700 a month for the survivor's life. "
                        "If the pension has no COLA and inflation averages "
                        "3 percent, that $2,700 buys about what $1,500 "
                        "buys today after 20 years, so the portfolio must "
                        "cover a growing share of spending."
                    ),
                },
                {
                    "kind": "line",
                    "title": "A pension with and without a COLA",
                    "description": (
                        "Two lines over 30 years: a pension with full COLA "
                        "holding its purchasing power, and a fixed pension "
                        "declining to about half its real value in roughly "
                        "24 years at 3 percent inflation."
                    ),
                    "alt_text": (
                        "With a full cost-of-living adjustment the pension "
                        "keeps its purchasing power. Without one, at 3 "
                        "percent inflation it buys about half as much after "
                        "roughly 24 years."
                    ),
                },
                {
                    "title": "Compare pension structures",
                    "instructions": (
                        "In the sandbox, compare single-life and survivor "
                        "options with and without a COLA. Look at income "
                        "while both spouses live, survivor income, and "
                        "real value after 20 years."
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
                        "Does your pension have a COLA, what survivor "
                        "options are offered, and how much of essential "
                        "spending does guaranteed income cover?"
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
                        "Correct: you trade some current income for "
                        "survivor income, and the choice is usually "
                        "irrevocable. Spousal consent is typically required "
                        "to waive survivor coverage.",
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
                        "Correct: fixed payments erode. At 3 percent "
                        "inflation purchasing power halves in about 24 "
                        "years, so other income must fill a growing gap.",
                    ),
                ],
                {
                    "learned": (
                        "Pensions pay for life, COLAs decide whether they "
                        "keep up with inflation, and survivor options trade "
                        "current income for a spouse's security. RETpy "
                        "records survivor percentage but does not yet "
                        "simulate the step-down."
                    ),
                    "why_it_matters": (
                        "Guaranteed income is the floor under essential "
                        "spending, and its form is usually chosen once."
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
                7,
                ["Medicare Part A", "Medicare Part B"],
                "Medicare is federal health insurance mainly for people "
                "65 and older. Part A covers inpatient hospital care, "
                "skilled nursing facility care after a qualifying "
                "inpatient hospital stay of at least three days, not "
                "counting observation status, hospice, and some home "
                "health. Skilled nursing coverage is limited to 100 "
                "days per benefit period when skilled care is needed, "
                "with daily coinsurance generally applying on days 21 "
                "through 100; most "
                "people pay no Part A premium because they or a spouse "
                "paid Medicare taxes for at least ten years. Part B "
                "covers doctor visits, outpatient care, preventive "
                "services, and medical equipment, in exchange for a "
                "monthly premium, an annual deductible, and typically 20 "
                "percent coinsurance with no out-of-pocket maximum in "
                "Original Medicare. Enrollment timing matters: your "
                "initial enrollment period surrounds your 65th birthday, "
                "and delaying Part B without qualifying employer coverage "
                "can mean permanent late-enrollment premium penalties "
                "and gaps in coverage. These are educational summaries, "
                "not coverage determinations; Medicare.gov and your "
                "Social Security office decide actual eligibility.",
                "Healthcare is often the largest uncertain expense in "
                "retirement, and enrollment mistakes at 65 can raise "
                "premiums for life.",
                {
                    "title": "A hospital stay under Part A and B",
                    "body": (
                        "A retiree spends four days in the hospital, then "
                        "sees specialists for follow-up. Part A covers the "
                        "inpatient stay after a per-benefit-period "
                        "deductible. The follow-up visits and tests fall "
                        "under Part B: after the annual deductible, "
                        "Medicare generally pays 80 percent and the "
                        "retiree owes 20 percent, with no cap, unless "
                        "supplemental coverage pays that share. The same "
                        "illness generates bills under both parts."
                    ),
                },
                {
                    "kind": "diagram",
                    "title": "What each part covers",
                    "description": (
                        "Two labeled boxes: Part A for hospital and "
                        "inpatient care, usually premium-free; Part B for "
                        "doctors and outpatient care, with premium, "
                        "deductible, and 20 percent coinsurance."
                    ),
                    "alt_text": (
                        "Part A: inpatient hospital, skilled nursing after "
                        "a three-day inpatient stay, up to 100 days per "
                        "benefit period with coinsurance on days 21 to "
                        "100, and hospice; usually no premium. "
                        "Part B: doctors and outpatient care; monthly "
                        "premium, annual deductible, typically 20 percent "
                        "coinsurance, no out-of-pocket cap in Original "
                        "Medicare."
                    ),
                },
                {
                    "title": "Model a year of care",
                    "instructions": (
                        "In the sandbox, build a year with routine visits "
                        "and one hospital stay, and see how premiums, "
                        "deductibles, and 20 percent coinsurance add up "
                        "with and without supplemental coverage."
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
                        "When does each of you turn 65, and will either of "
                        "you have employer coverage that changes enrollment "
                        "timing?"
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
                        "Correct: Part A is hospital insurance. Part B "
                        "covers doctors and outpatient care, Part D drugs, "
                        "and long-term custodial care is generally not "
                        "covered by Medicare at all.",
                    ),
                    _check(
                        "In Original Medicare, Part B cost-sharing is:",
                        [
                            "Capped at a yearly out-of-pocket maximum",
                            "Premium, deductible, and typically 20 percent coinsurance with no cap",
                            "Free after age 70",
                            "The same for everyone regardless of income",
                        ],
                        1,
                        "Correct: no out-of-pocket maximum in Original "
                        "Medicare, and premiums rise with income through "
                        "IRMAA. Supplemental coverage or Medicare Advantage "
                        "addresses the uncapped share differently.",
                    ),
                ],
                {
                    "learned": (
                        "Part A covers inpatient care and is usually "
                        "premium-free; Part B covers outpatient care with "
                        "premium, deductible, and uncapped 20 percent "
                        "coinsurance. Enrollment timing has permanent "
                        "consequences."
                    ),
                    "why_it_matters": (
                        "Coverage structure decides how much healthcare " "risk stays with you."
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
                8,
                ["Medicare Part D", "Medicare Advantage", "Medigap"],
                "Part D covers prescription drugs through private plans, "
                "each with its own premium, deductible, formulary of "
                "covered drugs, and cost-sharing; delaying drug coverage "
                "without creditable coverage can add a permanent late "
                "penalty. Medicare Advantage, Part C, is an alternative "
                "way to receive Parts A and B through a private plan, "
                "often including Part D and extras like dental, usually "
                "with provider networks, copays, and a yearly "
                "out-of-pocket maximum. Medigap, Medicare Supplement "
                "insurance, works alongside Original Medicare and pays "
                "some or all of the deductibles and 20 percent "
                "coinsurance, generally letting you see any provider who "
                "accepts Medicare, in exchange for a monthly premium. "
                "You cannot have both Medicare Advantage and Medigap. "
                "Switching later can be restricted: Medigap insurers may "
                "use medical underwriting outside protected windows, "
                "although some states provide broader guaranteed-issue "
                "rights, and a first Medicare Advantage enrollment "
                "generally carries a 12-month trial right to return to "
                "Original Medicare and buy Medigap. The initial choice "
                "still deserves care. Plan availability, "
                "networks, and formularies change yearly and by county; "
                "compare current offerings at Medicare.gov.",
                "The Advantage-versus-Medigap choice trades premiums, "
                "networks, flexibility, and worst-case costs, and it "
                "interacts with where you live and travel.",
                {
                    "title": "Two ways to cover the same gap",
                    "body": (
                        "One retiree chooses Medicare Advantage with a low "
                        "premium, in-network doctors, copays per visit, and "
                        "a yearly out-of-pocket cap. Another keeps Original "
                        "Medicare, pays a Medigap premium every month, and "
                        "owes little at the point of care, with freedom to "
                        "see specialists nationwide. In a healthy year the "
                        "first pays less; in a year of major illness far "
                        "from home, the second may pay less and face fewer "
                        "network limits. Neither is universally better."
                    ),
                },
                {
                    "kind": "table",
                    "title": "Advantage versus Original plus Medigap",
                    "description": (
                        "A comparison table of premiums, provider choice, "
                        "out-of-pocket maximum, drug coverage, and "
                        "switching restrictions for Medicare Advantage "
                        "versus Original Medicare with Medigap and Part D."
                    ),
                    "alt_text": (
                        "Medicare Advantage: often lower premiums, provider "
                        "networks, copays, yearly out-of-pocket cap, drugs "
                        "usually included. Original plus Medigap: higher "
                        "premiums, any Medicare provider, little "
                        "point-of-care cost, separate Part D plan needed."
                    ),
                },
                {
                    "title": "Compare coverage paths",
                    "instructions": (
                        "In the sandbox, compare a healthy year and a "
                        "major-illness year under Advantage-style copays "
                        "versus Medigap premiums, including drug costs."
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
                        "Do your doctors and prescriptions fit local "
                        "Advantage networks and formularies, and how much "
                        "do you travel?"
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
                        "Correct: Medigap fills Original Medicare's gaps "
                        "for a premium, cannot combine with Advantage, and "
                        "does not cover drugs, so a Part D plan is still "
                        "needed.",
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
                        "Correct: Advantage plans use networks and copays "
                        "with an out-of-pocket cap, vary by county, and "
                        "you generally still pay the Part B premium.",
                    ),
                ],
                {
                    "learned": (
                        "Part D covers drugs, Advantage bundles coverage "
                        "through private network plans with an out-of-pocket "
                        "cap, and Medigap supplements Original Medicare for "
                        "a premium with broad provider choice."
                    ),
                    "why_it_matters": (
                        "The choice shapes worst-case healthcare costs and "
                        "access to care, and switching later can be "
                        "restricted."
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
                8,
                [
                    "Premiums",
                    "Deductibles",
                    "IRMAA",
                    "Out-of-pocket expenses",
                ],
                "Retirement healthcare spending has layers: premiums "
                "for Part B, Part D, and any supplement or Advantage "
                "plan; deductibles before coverage pays; copays and "
                "coinsurance when care is used; and uncovered items such "
                "as most dental, vision, and hearing care. Out-of-pocket "
                "expenses are everything you pay yourself across those "
                "layers. IRMAA, the Income-Related Monthly Adjustment "
                "Amount, raises Part B and Part D premiums for higher "
                "incomes in cliff-edged tiers based on modified adjusted "
                "gross income from two years earlier. A one-time income "
                "spike, selling a home, a large Roth conversion, or "
                "deferred compensation, can raise premiums for a year "
                "two years later. Form SSA-44 appeals are limited to "
                "listed life-changing events such as retirement or a "
                "spouse's death; a Roth conversion or home sale by "
                "itself is not a qualifying event. Budgeting healthcare as premiums plus a "
                "reserve for cost-sharing, rather than a single average, "
                "matches how the bills actually arrive.",
                "Premiums are the predictable part; deductibles, "
                "coinsurance, uncovered care, and IRMAA tiers create the "
                "variance that budgets must absorb.",
                {
                    "title": "A conversion echoes two years later",
                    "body": (
                        "At 63, a couple converts a large amount to Roth, "
                        "pushing income into a higher IRMAA tier. At 65, "
                        "their Part B and Part D premiums are higher for "
                        "that year, by hundreds of dollars each, even "
                        "though income has since fallen. The conversion may "
                        "still be worthwhile, but its true cost includes "
                        "the premium surcharge, which is why conversions "
                        "are often sized to stay under a tier or done "
                        "before age 63."
                    ),
                },
                {
                    "kind": "stacked-bar",
                    "title": "Layers of healthcare spending",
                    "description": (
                        "A stacked bar of annual healthcare spending: "
                        "premiums as the base layer, then deductibles, "
                        "copays and coinsurance, and uncovered dental and "
                        "vision costs on top."
                    ),
                    "alt_text": (
                        "Healthcare spending layers: monthly premiums first, "
                        "then deductibles, copays and coinsurance when care "
                        "is used, plus uncovered items like most dental "
                        "care. Only the premium layer is predictable."
                    ),
                },
                {
                    "title": "Build a healthcare budget",
                    "instructions": (
                        "In the sandbox, assemble premiums, expected "
                        "cost-sharing, and uncovered care, then push "
                        "income across an IRMAA threshold and watch "
                        "premiums step up two years later."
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
                        "What do you pay yearly across premiums, "
                        "cost-sharing, and uncovered care, and how close is "
                        "your income to an IRMAA tier?"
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
                        "Correct: IRMAA raises Part B and Part D premiums "
                        "in tiers using income from two years prior. "
                        "Only listed life-changing events can be appealed "
                        "on Form SSA-44; a Roth conversion alone does not "
                        "qualify.",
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
                        "Correct: everything you pay yourself across all "
                        "layers. Medicare reduces but does not eliminate "
                        "healthcare spending.",
                    ),
                ],
                {
                    "learned": (
                        "Healthcare costs layer premiums, deductibles, "
                        "cost-sharing, and uncovered care, and IRMAA raises "
                        "Part B and D premiums in cliff tiers based on income "
                        "two years earlier."
                    ),
                    "why_it_matters": (
                        "Income decisions at 63 onward carry a delayed "
                        "premium cost that belongs in the calculation."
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
                9,
                [
                    "Healthcare inflation",
                    "Long-term care",
                    "Healthcare cost uncertainty",
                ],
                "Healthcare inflation is the rate at which medical "
                "prices and premiums rise, historically often faster "
                "than general inflation, though the gap varies by "
                "period. A healthcare budget that is adequate at 65 may "
                "need to grow faster than other spending to buy the same "
                "care at 85. Long-term care is help with daily "
                "activities, at home, in assisted living, or in a "
                "nursing home, over months or years. Medicare generally "
                "does not pay for long-term custodial care; Medicaid "
                "covers it only under strict state income and asset "
                "rules. Those rules include protections for a spouse "
                "still living at home and treatment of home equity, "
                "and asset transfers are generally reviewed over a "
                "five-year look-back period. Costs vary widely by setting and "
                "region, and a multi-year nursing-home stay can exceed "
                "several hundred thousand dollars. Healthcare cost "
                "uncertainty means individual outcomes spread widely "
                "around averages: many retirees spend modestly, while a "
                "minority face very large costs, concentrated near the "
                "end of life. Planning responses include reserves, "
                "long-term care insurance or hybrid policies, home "
                "equity as a backstop, and family conversations held "
                "early. RETpy can model healthcare expense assumptions; "
                "it does not determine coverage or care needs.",
                "Healthcare and long-term care are the expenses most "
                "likely to break an otherwise sound plan, precisely "
                "because they are uncertain, inflation-sensitive, and "
                "partly uninsured.",
                {
                    "title": "Two retirements, two healthcare bills",
                    "body": (
                        "Two couples retire with identical finances. One "
                        "stays healthy, spends a few thousand a year beyond "
                        "premiums, and dies at 88. The other faces a stroke "
                        "at 82 and three years of nursing-home care at an "
                        "illustrative $110,000 a year, over $330,000 in "
                        "total, largely uncovered by Medicare. Averages "
                        "describe neither couple; the plan must survive the "
                        "second story, not just budget the first."
                    ),
                },
                {
                    "kind": "range",
                    "title": "Spread of lifetime healthcare costs",
                    "description": (
                        "A range bar of lifetime out-of-pocket healthcare "
                        "costs showing a modest typical value and a long "
                        "tail of much higher costs driven by long-term "
                        "care."
                    ),
                    "alt_text": (
                        "Typical lifetime healthcare spending beyond "
                        "premiums is manageable, but the tail is long: "
                        "multi-year long-term care can add several hundred "
                        "thousand dollars, mostly uncovered by Medicare."
                    ),
                },
                {
                    "title": "Stress the healthcare budget",
                    "instructions": (
                        "In the sandbox, raise healthcare inflation above "
                        "general inflation, then add a multi-year "
                        "long-term care event at different ages. Watch "
                        "which combination threatens the plan."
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
                        "If either of you needed years of care, what would "
                        "pay for it: savings, insurance, home equity, or "
                        "family?"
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
                        "Correct: Medicare covers skilled care in limited "
                        "circumstances, not ongoing custodial care. "
                        "Medicaid is the payer of last resort under state "
                        "asset rules.",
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
                        "Correct: averages hide the tail. Planning means "
                        "reserves, insurance, or a named backstop for the "
                        "expensive minority of outcomes.",
                    ),
                ],
                {
                    "learned": (
                        "Healthcare inflation can outpace general "
                        "inflation, Medicare does not cover long-term "
                        "custodial care, and individual costs spread widely "
                        "around averages."
                    ),
                    "why_it_matters": (
                        "The tail of healthcare costs, not the average, is " "what threatens plans."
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
                8,
                [
                    "Longevity risk",
                    "Unexpected expenses",
                    "Financial emergencies",
                ],
                "Longevity risk, outliving your money, grows with every "
                "year a plan must fund, and a healthy couple at 65 has a "
                "substantial chance that at least one partner reaches "
                "the mid-90s. Unexpected expenses are the lumpy costs "
                "averages hide: a roof, a car replacement, dental work, "
                "helping an adult child, or a major appliance, arriving "
                "on their own schedule rather than monthly. Financial "
                "emergencies are the severe version, an expense or "
                "income loss that forces selling investments at a bad "
                "time or borrowing at high rates. Defenses are boring "
                "and effective: an emergency reserve in cash separate "
                "from invested money, insurance where a loss would be "
                "catastrophic, spending flexibility, and a written list "
                "of which expenses could pause for a year. Planning to "
                "an advanced age with a cash buffer converts most "
                "emergencies into inconveniences.",
                "Plans rarely fail from the average year; they fail "
                "from a long life combined with a few expensive, badly "
                "timed surprises.",
                {
                    "title": "One expensive year",
                    "body": (
                        "In a single year a couple replaces a roof for "
                        "$18,000, a car for $12,000 more than expected, and "
                        "pays $6,000 of uncovered dental work: $36,000 "
                        "beyond the budget, in a year markets also fall. "
                        "With a cash reserve, they pay from savings and "
                        "refill it later. Without one, they sell "
                        "investments after the fall, locking in losses, or "
                        "carry credit-card balances at high interest. The "
                        "expenses were ordinary; the timing was the "
                        "emergency."
                    ),
                },
                {
                    "kind": "bar",
                    "title": "Spending is lumpy, not smooth",
                    "description": (
                        "Yearly spending bars around a smooth budget line, "
                        "with one year spiking $36,000 above budget from a "
                        "roof, car, and dental work in the same year."
                    ),
                    "alt_text": (
                        "Most years sit near budget, but one year spikes "
                        "$36,000 above it from three ordinary expenses "
                        "arriving together. A cash reserve absorbs the "
                        "spike without forced selling."
                    ),
                },
                {
                    "title": "Add a shock year",
                    "instructions": (
                        "In the sandbox, insert a large one-time expense "
                        "at different ages, with and without a cash "
                        "reserve, and extend the plan to age 95. Compare "
                        "how much each change costs the plan."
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
                        "What is your cash reserve, what lumpy expenses "
                        "are foreseeable in the next decade, and to what "
                        "age does your plan run?"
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
                            "Avoiding forced selling or high-interest borrowing when expenses "
                            "spike",
                            "Replacing insurance",
                            "Timing the market",
                        ],
                        1,
                        "Correct: reserves buy time. They keep a bad year "
                        "from becoming permanent damage through selling "
                        "after a fall or borrowing expensively.",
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
                        "Correct: a longer horizon is insurance against "
                        "longevity risk. It lowers safe spending somewhat "
                        "but protects the outcome that matters, still "
                        "having money at 95.",
                    ),
                ],
                {
                    "learned": (
                        "Long lives, lumpy expenses, and emergencies are "
                        "normal features of retirement; cash reserves, "
                        "insurance, and flexibility are the defenses."
                    ),
                    "why_it_matters": (
                        "Surviving the bad combination, not the average "
                        "year, is the test of a plan."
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
                8,
                ["Market downturns", "Housing changes"],
                "Market downturns of 20 percent or more have occurred "
                "regularly throughout history, roughly once or twice a "
                "decade for stocks, with recoveries taking from months "
                "to several years. A downturn early in retirement is "
                "the sequence-risk scenario: the defenses are cash "
                "reserves to spend from, guardrail spending cuts, "
                "rebalancing rather than panic selling, and guaranteed "
                "income covering essentials so the portfolio is not "
                "forced to fund them at low prices. Housing changes cut "
                "both ways. Downsizing can release equity and cut costs "
                "but involves transaction expenses, taxes on gains "
                "above the exclusion, and emotional costs. Staying put "
                "keeps familiarity but concentrates wealth in an "
                "illiquid asset with rising maintenance. Home equity "
                "can serve as a backstop of last resort through "
                "downsizing or, for some, a reverse mortgage, each with "
                "costs and rules to understand before they are needed.",
                "Downturns test behavior as much as arithmetic, and "
                "housing is usually the largest single asset and "
                "expense. Deciding both in advance, calmly, beats "
                "deciding under pressure.",
                {
                    "title": "Spending through a downturn",
                    "body": (
                        "A portfolio falls from $800,000 to $640,000 in a "
                        "20 percent downturn. Essential spending is "
                        "covered by Social Security and a pension, and two "
                        "years of discretionary spending sit in cash "
                        "reserves. The couple pauses a large trip, spends "
                        "from cash, and rebalances into stocks at lower "
                        "prices. When markets recover over the following "
                        "years, their share count is intact. A neighbor "
                        "funding all spending from the portfolio sold "
                        "throughout the decline and locked in the loss."
                    ),
                },
                {
                    "kind": "line",
                    "title": "Portfolio through a downturn, two behaviors",
                    "description": (
                        "Two balance lines through a 20 percent fall and "
                        "recovery: spending from cash reserves preserves "
                        "the recovery, while selling throughout leaves the "
                        "balance permanently lower."
                    ),
                    "alt_text": (
                        "Both portfolios fall 20 percent. The household "
                        "spending from cash and guaranteed income recovers "
                        "fully; the household selling investments for all "
                        "spending ends the recovery well below where it "
                        "started."
                    ),
                },
                {
                    "title": "Ride out a downturn",
                    "instructions": (
                        "In the sandbox, impose a downturn in year two "
                        "and vary cash reserves and spending cuts. Then "
                        "model downsizing at different ages and see the "
                        "equity released after costs."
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
                        "If markets fell 25 percent this year, what would "
                        "you spend from, what would you pause, and is "
                        "downsizing part of your plan or a last resort?"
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
                            "Cash reserves, guaranteed income for essentials, and flexible "
                            "discretionary spending",
                            "Borrowing to invest more",
                            "Stopping all spending immediately",
                        ],
                        1,
                        "Correct: reserves and guaranteed income avoid "
                        "forced selling, and modest discretionary cuts "
                        "preserve shares for the recovery. Selling after a "
                        "fall locks in sequence damage.",
                    ),
                    _check(
                        "Downsizing to release home equity:",
                        [
                            "Is costless",
                            "Involves transaction costs and possibly taxes on gains above the "
                            "exclusion",
                            "Is always better than staying",
                            "Has no effect on expenses",
                        ],
                        1,
                        "Correct: selling, moving, and buying cost money, "
                        "and gains above the home-sale exclusion can be "
                        "taxed. It can still be the right move; it is not "
                        "free money.",
                    ),
                ],
                {
                    "learned": (
                        "Downturns are regular events whose damage depends "
                        "on behavior and reserves; housing changes release "
                        "equity at a cost and deserve advance decisions."
                    ),
                    "why_it_matters": (
                        "A written downturn and housing plan prevents "
                        "expensive decisions under stress."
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
                9,
                ["Survivor finances", "Long-term care"],
                "When a spouse dies, finances change on several fronts "
                "at once. Income falls: the smaller Social Security "
                "benefit ends, and a pension may step down to a survivor "
                "percentage or stop. Taxes rise relative to income "
                "because the survivor files as single, with brackets and "
                "IRMAA thresholds roughly half the married levels, so the "
                "same RMD can face a higher rate. Expenses fall less "
                "than income, since housing and many bills continue. "
                "Long-term care compounds the picture: the surviving "
                "spouse may later need care without a partner to provide "
                "it informally, making paid care more likely and more "
                "expensive. RETpy does not fully model survivor "
                "scenarios: pension survivor percentages are recorded "
                "but income is not stepped down in the simulation, and "
                "estate effects are not modeled, so treat this lesson "
                "as education and run survivor estimates separately. "
                "Practical preparation includes knowing survivor income "
                "in advance, considering Roth conversions while married "
                "brackets are wider, and deciding how care would be "
                "paid for.",
                "The survivor transition is one of the most predictable "
                "financial shocks in retirement, and one of the least "
                "planned for. Seeing the numbers early allows gentler "
                "adjustments.",
                {
                    "title": "The widow's tax trap",
                    "body": (
                        "In this illustrative mix, a couple has $110,000 "
                        "of income: $54,000 of Social Security ($36,000 "
                        "plus $18,000), a $26,000 pension, and $30,000 of "
                        "RMDs, taxed as married filing jointly. After one "
                        "death, the $18,000 benefit ends and the pension "
                        "steps down to $14,000, so income falls to $80,000 "
                        "($36,000 plus $14,000 plus the same $30,000 RMD), "
                        "but the survivor files as single, where "
                        "bracket thresholds are about half as wide. The "
                        "survivor can owe nearly as much tax on $30,000 "
                        "less income, face IRMAA tiers sooner, and still "
                        "pay the same mortgage and insurance. Converting "
                        "some traditional money to Roth while both spouses "
                        "lived would have shrunk the RMDs causing the "
                        "problem."
                    ),
                },
                {
                    "kind": "bar",
                    "title": "Income and tax before and after a death",
                    "description": (
                        "Bars comparing household income of $110,000 "
                        "married versus $80,000 for the survivor, with tax "
                        "nearly unchanged because single brackets are "
                        "narrower."
                    ),
                    "alt_text": (
                        "Married income $110,000; survivor income $80,000 "
                        "after the smaller benefit ends. Tax falls little "
                        "because the survivor files as single with roughly "
                        "half-width brackets and IRMAA thresholds."
                    ),
                },
                {
                    "title": "Model the survivor year",
                    "instructions": (
                        "In the sandbox, remove the smaller benefit, step "
                        "the pension down to its survivor percentage, "
                        "switch to single brackets, and add paid care "
                        "costs. Compare income, tax, and spending."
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
                        "What would each of you live on as a survivor, "
                        "including pension step-downs, and who would "
                        "provide or pay for care?"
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
                        "Correct: income falls but brackets and IRMAA "
                        "thresholds roughly halve, so tax can stay similar "
                        "on less income. This is a reason conversions while "
                        "married can help.",
                    ),
                    _check(
                        "RETpy's handling of survivor scenarios is:",
                        [
                            "Fully modeled, including estate effects",
                            "Partial: survivor percentages are recorded but income is not stepped "
                            "down in the simulation",
                            "Modeled only for pensions",
                            "Not mentioned anywhere",
                        ],
                        1,
                        "Correct: the survivor percentage is stored, but "
                        "the simulation does not yet reduce income at a "
                        "death, and estate planning is not modeled. Run "
                        "survivor estimates separately.",
                    ),
                ],
                {
                    "learned": (
                        "Survivor income falls, single brackets raise "
                        "relative tax, expenses persist, and paid care "
                        "becomes more likely. RETpy does not yet simulate "
                        "the step-down."
                    ),
                    "why_it_matters": (
                        "Preparing for the survivor transition is "
                        "protecting the spouse most likely to face it "
                        "alone."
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
                9,
                [
                    "Beneficiaries",
                    "Estate planning fundamentals",
                    "Inherited retirement accounts",
                ],
                "Estate planning fundamentals ensure assets pass as "
                "intended and someone can act if you cannot. Beneficiary "
                "designations on retirement accounts, life insurance, "
                "and transfer-on-death accounts generally override your "
                "will for those assets, so outdated designations after "
                "marriage, divorce, or a death can send money to the "
                "wrong person. A will covers assets without designations "
                "and names guardians and executors; powers of attorney "
                "and healthcare directives name who decides during "
                "incapacity; some households use trusts for probate, "
                "privacy, or management reasons. Inherited retirement "
                "accounts have their own tax rules: most non-spouse "
                "designated beneficiaries must empty an inherited IRA "
                "within ten years, with exceptions for eligible "
                "designated beneficiaries such as a spouse, the "
                "owner's minor child until majority (age 21 under IRS "
                "rules, after which the ten-year clock runs), or a "
                "disabled beneficiary. When the owner died on or after "
                "the required beginning date for distributions, "
                "yearly distributions are generally also required in "
                "years one through nine; if the owner died before "
                "that date, no yearly amount is required before the "
                "account is emptied by year ten. A surviving spouse can "
                "generally treat the account as their own. RETpy does "
                "not model estate planning or inherited-account taxes; "
                "this lesson is orientation, and an estate attorney "
                "should review actual documents.",
                "Beneficiary forms are small documents with large "
                "consequences, and inherited-account rules decide how "
                "much tax heirs pay and how fast.",
                {
                    "title": "The form that overruled the will",
                    "body": (
                        "A retiree's will leaves everything to his children "
                        "from a second marriage, but his largest IRA still "
                        "names his first spouse as beneficiary from decades "
                        "earlier. At his death the IRA passes to the named "
                        "beneficiary, not through the will. Workplace plans "
                        "such as 401(k)s differ: federal law generally "
                        "makes the current spouse the default beneficiary "
                        "unless that spouse consents in writing to someone "
                        "else. "
                        "The children "
                        "receive the house and brokerage account, but the "
                        "IRA, the biggest asset, goes elsewhere. Reviewing "
                        "designations after every family change prevents "
                        "this outcome."
                    ),
                },
                {
                    "kind": "diagram",
                    "title": "How assets pass at death",
                    "description": (
                        "A flow diagram: accounts with beneficiary "
                        "designations pass directly to named people, "
                        "jointly owned assets to the co-owner, and "
                        "remaining assets through the will and probate."
                    ),
                    "alt_text": (
                        "Beneficiary designations control retirement "
                        "accounts and insurance regardless of the will. "
                        "Joint assets pass to the co-owner. Assets without "
                        "designations or joint owners pass through the "
                        "will, possibly through probate."
                    ),
                },
                {
                    "title": "Audit your designations",
                    "instructions": (
                        "In the sandbox, list each account, its beneficiary, "
                        "and whether that matches your current wishes. "
                        "Then model an heir emptying an inherited IRA over "
                        "ten years and the tax bunching it causes."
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
                        "When did you last review beneficiary designations, "
                        "your will, and powers of attorney, and do they "
                        "match your family today?"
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
                        "Correct: designations pass those assets directly. "
                        "Outdated forms after marriage, divorce, or death "
                        "are a common and costly estate mistake.",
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
                        "Correct: the ten-year rule applies to most "
                        "designated beneficiaries, with exceptions for "
                        "eligible categories such as spouses and disabled "
                        "beneficiaries. Distributions from inherited "
                        "traditional accounts are taxable income.",
                    ),
                ],
                {
                    "learned": (
                        "Beneficiary designations override wills for those "
                        "assets, incapacity documents name decision-makers, "
                        "and most heirs must empty inherited IRAs within "
                        "ten years. RETpy does not model estate outcomes."
                    ),
                    "why_it_matters": (
                        "Documents decide whether assets reach the intended "
                        "people and how much tax they carry."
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
