"""Retirement Education Mode MVP curriculum content (Modules 1-5).

Data only: plain dicts and lists, no classes, no Streamlit, and no financial
calculations. Other education groups (UX, exercises/sandbox, integration)
import ``MODULES``, ``GLOSSARY``, ``SOURCES`` and ``STEP_ORDER`` and render or
compute from them; any arithmetic an exercise needs belongs to the existing
RETpy engines, not to this file. Worked-example figures in the text are
illustrative, rounded, and stated with their assumptions.

Schema
------
MODULES: list of module dicts, in curriculum order (numbers 1-5 only; there
are deliberately no placeholder modules for the later curriculum):
    id, number, title, tagline, learning_outcome,
    topics   -- every topic the module must teach (brief wording, shortened)
    lessons  -- lesson dicts; the union of lesson ``covers`` equals ``topics``

Each lesson dict follows the eight-step teaching methodology, in STEP_ORDER:
    id, title, minutes (5-10), covers (subset of the module topics),
    concept               step 1: plain-English introduction
    why_it_matters        step 2: the retirement decision it affects
    example               step 3: {title, body} with simple realistic numbers
    visualization         step 4: {kind, title, description, alt_text};
                          alt_text is a text equivalent that never relies on
                          color alone (accessibility requirement)
    experiment            step 5: {title, instructions, inputs, observe};
                          inputs are {name, label, unit, default, minimum,
                          maximum} sandbox fields, hypothetical by default
    connect               step 6: {prompt, profile_concepts, fallback};
                          profile_concepts names ideas (not profile keys) for
                          the integration layer to map onto the user's own
                          RETpy profile; fallback is used when no profile
                          value is available. Exercises never modify the
                          real profile.
    knowledge_checks      step 7: [{question, options, correct_index,
                          explanation}] -- explanation says why the correct
                          answer is right and the tempting ones are not
    summary               step 8: {learned, why_it_matters, can_evaluate}
    glossary_terms        terms defined in GLOSSARY
    source_ids            ids defined in SOURCES

GLOSSARY: [{term, definition, module_numbers}] -- acronyms are spelled out
in the term or definition on first use.
SOURCES: [{id, publisher, title, url, applies}] -- authoritative sources;
``applies`` states the tax year or scope the citation covers. Dollar limits
that change annually are deliberately not hard-coded in lesson text; where a
rule is structural (for example required minimum distribution ages) the
applicable years are stated and the reader is pointed at the source.
"""

from __future__ import annotations

CONTENT_VERSION = "1.0.0"

DISCLAIMER = (
    "Education only: general principles, not individualized financial, tax, or legal advice. "
    "Rules change and vary by situation; check cited source and tax year before acting."
)

TAX_YEAR_NOTE = (
    "Unless stated otherwise, tax descriptions reflect tax year 2026 rule structure. Annually "
    "adjusted amounts (brackets, deductions, contribution limits) are not quoted fixed; cited "
    "IRS pages give current figures."
)

# The eight teaching steps, in order, mapped to lesson-dict keys.
STEP_ORDER = [
    ("concept", "Introduce the concept"),
    ("why_it_matters", "Why it matters"),
    ("example", "A practical example"),
    ("visualization", "See it"),
    ("experiment", "Try it yourself"),
    ("connect", "Connect it to your finances"),
    ("knowledge_checks", "Check your understanding"),
    ("summary", "Summary"),
]

MODULES = [
    {
        "id": "understanding-your-money",
        "number": 1,
        "title": "Understanding Your Money",
        "tagline": "What you own, owe, and can spend.",
        "learning_outcome": (
            "Identify assets, debts, and funds available for retirement."
        ),
        "topics": [
            "Net worth",
            "Assets versus liabilities",
            "Liquid versus illiquid assets",
            "Investable assets versus total net worth",
            "Cash flow versus net worth",
            "Retirement account types",
            "Traditional versus Roth accounts",
            "Taxable brokerage accounts",
            "Savings accounts",
            "Pensions",
            "Social Security",
            "Home equity",
            "Guaranteed versus variable income",
        ],
        "lessons": [
            {
                "id": "net-worth-balance-sheet",
                "title": "Net worth: your financial snapshot",
                "minutes": 7,
                "covers": [
                    "Net worth",
                    "Assets versus liabilities",
                    "Liquid versus illiquid assets",
                    "Investable assets versus total net worth",
                ],
                "concept": (
                    "Net worth is assets minus liabilities at a point in time. Liquid assets, "
                    "such as savings, convert quickly to cash at a predictable value; illiquid "
                    "assets, such as a house, take time and selling costs. Investable "
                    "assets—accounts and savings available for spending—are usually below net "
                    "worth, which includes home and belongings."
                ),
                "why_it_matters": (
                    "Spending comes mainly from investable assets and income. Equal net worth "
                    "supports different monthly spending if wealth is held in a house rather "
                    "than accounts."
                ),
                "example": {
                    "title": "One household, two numbers",
                    "body": (
                        "Home $500,000; accounts $700,000; savings $50,000: assets $1,250,000. "
                        "Mortgage $200,000; car loan $10,000. Net worth: $1,250,000 − $210,000 = "
                        "$1,040,000. Investable assets: $750,000, drawable without selling the "
                        "home."
                    ),
                },
                "visualization": {
                    "kind": "bar",
                    "title": "Assets, debts, and what is left",
                    "description": (
                        "Assets, liabilities, and net worth bars; investable portion marked."
                    ),
                    "alt_text": (
                        "Assets $1,250,000, including $750,000 investable. Liabilities $210,000. "
                        "Net worth $1,040,000."
                    ),
                },
                "experiment": {
                    "title": "Categorize a household",
                    "instructions": (
                        "Classify home, savings, IRA, mortgage, car, and card balance; then "
                        "change amounts."
                    ),
                    "inputs": [
                        {
                            "name": "home_value",
                            "label": "Home value",
                            "unit": "USD",
                            "default": 500000,
                            "minimum": 0,
                            "maximum": 3000000,
                        },
                        {
                            "name": "investable_assets",
                            "label": "Investment and retirement accounts",
                            "unit": "USD",
                            "default": 700000,
                            "minimum": 0,
                            "maximum": 5000000,
                        },
                        {
                            "name": "cash_savings",
                            "label": "Cash savings",
                            "unit": "USD",
                            "default": 50000,
                            "minimum": 0,
                            "maximum": 1000000,
                        },
                        {
                            "name": "total_debts",
                            "label": "Mortgage and other debts",
                            "unit": "USD",
                            "default": 210000,
                            "minimum": 0,
                            "maximum": 3000000,
                        },
                    ],
                    "observe": (
                        "Higher home value raises net worth, not spendable cash."
                    ),
                },
                "connect": {
                    "prompt": (
                        "Which assets are investable or illiquid? What do you owe?"
                    ),
                    "profile_concepts": [
                        "account balances by type",
                        "home value",
                        "mortgage and other debts",
                    ],
                    "fallback": "Categorize the hypothetical household above.",
                },
                "knowledge_checks": [
                    {
                        "question": (
                            "Net worth is $1,040,000, including a $500,000 home with a $200,000 "
                            "mortgage. What pool can fund withdrawals?"
                        ),
                        "options": [
                            "Total net worth, $1,040,000",
                            "Home equity, $300,000",
                            "Investable assets, about $750,000",
                            "Total assets, $1,250,000",
                        ],
                        "correct_index": 2,
                        "explanation": (
                            "Withdrawals come from accounts/savings. Home equity requires "
                            "selling or borrowing; total assets ignore debts."
                        ),
                    },
                    {
                        "question": "Which asset is most liquid?",
                        "options": [
                            "A savings account",
                            "A house",
                            "A collectible car",
                            "Land",
                        ],
                        "correct_index": 0,
                        "explanation": (
                            "Savings convert immediately at a known value; the others take time, "
                            "cost, and price uncertainty."
                        ),
                    },
                ],
                "summary": {
                    "learned": (
                        "Net worth: assets minus liabilities. Investable assets: spendable "
                        "subset."
                    ),
                    "why_it_matters": "Net worth overstates drawable funds.",
                    "can_evaluate": "Classify assets/debts by ability to fund spending.",
                },
                "glossary_terms": [
                    "Net worth",
                    "Asset",
                    "Liability",
                    "Liquid asset",
                    "Investable assets",
                ],
                "source_ids": ["cfpb-net-worth"],
            },
            {
                "id": "cash-flow-vs-net-worth",
                "title": "Cash flow versus net worth, and the role of savings",
                "minutes": 6,
                "covers": ["Cash flow versus net worth", "Savings accounts"],
                "concept": (
                    "Net worth is a snapshot; cash flow is money in and out over a month or "
                    "year. Savings hold liquid cash, stable against market swings, at typically "
                    "modest interest—suited to near-term spending, not growth. It separates cash "
                    "available now from wealth held for later."
                ),
                "why_it_matters": (
                    "Paper wealth can coexist with monthly shortfalls; comfortable cash flow can "
                    "mask falling assets. Watch both. Both determine whether spending is "
                    "sustainable."
                ),
                "example": {
                    "title": "Comfortable flow, shrinking savings",
                    "body": (
                        "Social Security and pension: $4,500/month. Spending: $5,500. Savings "
                        "cover the $1,000 gap ($12,000/year); ignoring interest, $60,000 lasts "
                        "about five years if nothing changes."
                    ),
                },
                "visualization": {
                    "kind": "line",
                    "title": "Savings balance under a steady monthly gap",
                    "description": (
                        "Savings declining to zero over five years."
                    ),
                    "alt_text": (
                        "Savings: $60,000, $48,000, $36,000, $24,000, $12,000, then $0 over five "
                        "years, withdrawing $1,000 monthly and earning no interest."
                    ),
                },
                "experiment": {
                    "title": "How long does savings last?",
                    "instructions": (
                        "Set savings and monthly gap; vary each."
                    ),
                    "inputs": [
                        {
                            "name": "savings_balance",
                            "label": "Savings balance",
                            "unit": "USD",
                            "default": 60000,
                            "minimum": 0,
                            "maximum": 500000,
                        },
                        {
                            "name": "monthly_gap",
                            "label": "Monthly spending above income",
                            "unit": "USD/month",
                            "default": 1000,
                            "minimum": 0,
                            "maximum": 10000,
                        },
                    ],
                    "observe": "Doubling the gap halves savings' duration.",
                },
                "connect": {
                    "prompt": "How many months could savings cover your gap?",
                    "profile_concepts": [
                        "monthly income",
                        "monthly spending",
                        "cash savings balance",
                    ],
                    "fallback": "Change one figure in the $4,500/$5,500 example.",
                },
                "knowledge_checks": [
                    {
                        "question": "Which statement is true?",
                        "options": [
                            "Net worth and cash flow measure the same thing",
                            "High net worth guarantees positive monthly cash flow",
                            "Cash flow matters only before retirement",
                            "Net worth is a snapshot; cash flow is movement over time",
                        ],
                        "correct_index": 3,
                        "explanation": (
                            "Net worth is at a moment; cash flow covers a period. Home wealth "
                            "alone does not pay bills."
                        ),
                    },
                    {
                        "question": "What is savings' main role in retirement?",
                        "options": [
                            "Maximize long-term growth",
                            "Hold liquid cash for near-term spending and surprises",
                            "Avoid all taxes",
                            "Replace Social Security",
                        ],
                        "correct_index": 1,
                        "explanation": (
                            "Savings give liquidity/stability; modest, generally taxable "
                            "interest limits growth."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Snapshot, movement, and liquid buffer.",
                    "why_it_matters": "Problems often start as cash-flow gaps.",
                    "can_evaluate": "State monthly gap/surplus and savings coverage.",
                },
                "glossary_terms": ["Cash flow", "Net worth", "Liquid asset"],
                "source_ids": ["cfpb-net-worth", "fdic-deposit-insurance"],
            },
            {
                "id": "account-types-and-taxes",
                "title": "Account types: traditional, Roth, and taxable",
                "minutes": 9,
                "covers": [
                    "Retirement account types",
                    "Traditional versus Roth accounts",
                    "Taxable brokerage accounts",
                ],
                "concept": (
                    "Tax timing distinguishes accounts. Traditional (traditional Individual "
                    "Retirement Account/IRA, 401(k) workplace plan): contributions often "
                    "tax-reducing, growth untaxed annually, withdrawals ordinary income. Roth: "
                    "after-tax contributions, growth untaxed annually, qualified retirement "
                    "withdrawals tax-free. Taxable brokerage: no wrapper; dividends/interest "
                    "generally taxed on receipt; gains above cost taxed, potentially at special "
                    "rates if held over a year. Qualified Roth generally needs the five-year "
                    "rule plus age 59 and a half or another qualifying condition. Traditional "
                    "IRA deductions may be limited by income/workplace-plan coverage."
                ),
                "why_it_matters": (
                    "Equal balances differ after tax. Withdrawal source affects tax, taxable "
                    "income, and sometimes Medicare premiums. Account location is therefore a "
                    "spending decision, not paperwork."
                ),
                "example": {
                    "title": "A $10,000 withdrawal, three tax results",
                    "body": (
                        "At an illustrative 15 percent marginal rate, withdrawing $10,000 from a "
                        "traditional IRA adds $10,000 taxable income and ~$1,500 tax, leaving "
                        "$8,500. Qualified Roth: $10,000, no taxable income. Brokerage sale at "
                        "$10,000 with $7,000 cost taxes only the $3,000 gain. Actual rates "
                        "depend on income/tax year; see IRS sources."
                    ),
                },
                "visualization": {
                    "kind": "bar",
                    "title": "After-tax value of a $10,000 withdrawal by account",
                    "description": (
                        "After-tax bars by account type."
                    ),
                    "alt_text": (
                        "At an illustrative 15 percent rate: $10,000 traditional leaves $8,500; "
                        "qualified Roth leaves $10,000; brokerage sale is taxed only on the "
                        "$3,000 gain over $7,000 cost."
                    ),
                },
                "experiment": {
                    "title": "Compare after-tax balances",
                    "instructions": (
                        "Enter balances by type and an illustrative tax rate; compare totals."
                    ),
                    "inputs": [
                        {
                            "name": "traditional_balance",
                            "label": "Traditional IRA / 401(k)",
                            "unit": "USD",
                            "default": 500000,
                            "minimum": 0,
                            "maximum": 5000000,
                        },
                        {
                            "name": "roth_balance",
                            "label": "Roth IRA / Roth 401(k)",
                            "unit": "USD",
                            "default": 150000,
                            "minimum": 0,
                            "maximum": 5000000,
                        },
                        {
                            "name": "brokerage_balance",
                            "label": "Taxable brokerage",
                            "unit": "USD",
                            "default": 100000,
                            "minimum": 0,
                            "maximum": 5000000,
                        },
                        {
                            "name": "illustrative_tax_rate",
                            "label": "Illustrative tax rate on traditional withdrawals",
                            "unit": "percent",
                            "default": 15,
                            "minimum": 0,
                            "maximum": 40,
                        },
                    ],
                    "observe": (
                        "Traditional balances carry future tax; qualified Roth withdrawals do not."
                    ),
                },
                "connect": {
                    "prompt": "What share is pre-tax, Roth, and taxable?",
                    "profile_concepts": [
                        "traditional account balance",
                        "Roth account balance",
                        "taxable brokerage balance",
                    ],
                    "fallback": "Use the $500,000 / $150,000 / $100,000 example household.",
                },
                "knowledge_checks": [
                    {
                        "question": (
                            "Why is $100,000 Roth usually worth more after tax than $100,000 "
                            "traditional?"
                        ),
                        "options": [
                            (
                            "Qualified Roth withdrawals are tax-free; traditional withdrawals "
                            "are ordinary income"
                        ),
                            "Roth always earns more",
                            "Traditional accounts cannot hold investments",
                            "Roth is insured against losses",
                        ],
                        "correct_index": 0,
                        "explanation": (
                            "Investments can match; tax timing differs. Part of the traditional "
                            "balance is future tax."
                        ),
                    },
                    {
                        "question": (
                            "A holding sold for $10,000 cost $7,000. Capital-gains tax generally "
                            "applies to:"
                        ),
                        "options": [
                            "The full $10,000",
                            "Nothing",
                            "The $3,000 gain",
                            "The $7,000 cost",
                        ],
                        "correct_index": 2,
                        "explanation": (
                            "Sale price minus cost basis, not returned capital. Rate depends on "
                            "holding period/income."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Tax timing differs by account type.",
                    "why_it_matters": "Source affects tax and taxable income yearly.",
                    "can_evaluate": "Classify accounts and withdrawal tax effects.",
                },
                "glossary_terms": [
                    "Traditional IRA",
                    "Roth IRA",
                    "Taxable brokerage account",
                    "Capital gain",
                    "Ordinary income",
                ],
                "source_ids": ["irs-traditional-roth-iras", "irs-capital-gains"],
            },
            {
                "id": "guaranteed-income-and-home-equity",
                "title": "Pensions, Social Security, home equity, and guaranteed income",
                "minutes": 8,
                "covers": [
                    "Pensions",
                    "Social Security",
                    "Home equity",
                    "Guaranteed versus variable income",
                ],
                "concept": (
                    "Social Security pays monthly benefits based on earnings record and claiming "
                    "age, generally with a cost-of-living adjustment (COLA). Pensions are "
                    "former-employer monthly payments, sometimes with COLA/survivor options. "
                    "Both are 'guaranteed': independent of market returns, subject to "
                    "program/plan terms, and not inflation-proof without a COLA. Portfolio "
                    "withdrawals vary. Home equity—value minus mortgage debt—is spendable only "
                    "by selling or borrowing, with costs/risks."
                ),
                "why_it_matters": (
                    "More essential spending covered by guaranteed income means less dependence "
                    "on markets. Separate promised, variable, and home-equity resources first. "
                    "That split frames withdrawal and risk decisions."
                ),
                "example": {
                    "title": "Same spending, different security",
                    "body": (
                        "Both spend $60,000/year. A: $36,000 Social Security + $12,000 pension, "
                        "so $12,000 from investments. B: $24,000 Social Security, no pension, so "
                        "$36,000 from investments. Market declines threaten B three times as "
                        "much, even with equal portfolios."
                    ),
                },
                "visualization": {
                    "kind": "stacked_bar",
                    "title": "Who funds $60,000 of spending?",
                    "description": (
                        "Two $60,000 bars by funding source."
                    ),
                    "alt_text": (
                        "A: $36,000 Social Security, $12,000 pension, $12,000 withdrawals. B: "
                        "$24,000 Social Security, $36,000 withdrawals, no pension. Each totals "
                        "$60,000."
                    ),
                },
                "experiment": {
                    "title": "What must markets fund?",
                    "instructions": (
                        "Enter spending, Social Security, pension; try removing the pension."
                    ),
                    "inputs": [
                        {
                            "name": "annual_spending",
                            "label": "Annual spending",
                            "unit": "USD/year",
                            "default": 60000,
                            "minimum": 0,
                            "maximum": 300000,
                        },
                        {
                            "name": "social_security",
                            "label": "Social Security",
                            "unit": "USD/year",
                            "default": 36000,
                            "minimum": 0,
                            "maximum": 150000,
                        },
                        {
                            "name": "pension",
                            "label": "Pension",
                            "unit": "USD/year",
                            "default": 12000,
                            "minimum": 0,
                            "maximum": 150000,
                        },
                    ],
                    "observe": "Each guaranteed dollar spares the portfolio in bad years.",
                },
                "connect": {
                    "prompt": (
                        "Compare guaranteed income with essentials; list home equity separately."
                    ),
                    "profile_concepts": [
                        "Social Security benefit",
                        "pension income",
                        "home value",
                        "mortgage balance",
                    ],
                    "fallback": "Decide whether A or B resembles your situation.",
                },
                "knowledge_checks": [
                    {
                        "question": (
                            "What makes Social Security and most pensions 'guaranteed' here?"
                        ),
                        "options": [
                            "They can never change",
                            "Payment does not depend on market returns",
                            "They are tax-free",
                            "They rise with stock prices",
                        ],
                        "correct_index": 1,
                        "explanation": (
                            "Payments follow program/plan rules, not markets; benefits may be "
                            "partly taxable and rules can change."
                        ),
                    },
                    {
                        "question": "Home $500,000; mortgage $200,000. Equity is:",
                        "options": [
                            "$500,000",
                            "$200,000",
                            "$700,000",
                            "$300,000",
                        ],
                        "correct_index": 3,
                        "explanation": (
                            "$500,000 minus $200,000 equals $300,000, before selling costs."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Promised income, variable income, illiquid equity.",
                    "why_it_matters": "Guaranteed coverage sets market exposure.",
                    "can_evaluate": "Split spending: guaranteed versus market-funded.",
                },
                "glossary_terms": [
                    "Guaranteed income",
                    "Variable income",
                    "Home equity",
                    "Cost-of-living adjustment (COLA)",
                    "Pension",
                ],
                "source_ids": ["ssa-retirement-benefits", "ssa-cola", "pbgc-pension-basics"],
            },
        ],
    },
    {
        "id": "how-retirement-income-works",
        "number": 2,
        "title": "How Retirement Income Works",
        "tagline": "How retirement spending is funded.",
        "learning_outcome": "Understand how retirement spending is funded.",
        "topics": [
            "Social Security income",
            "Pension income",
            "Investment withdrawals",
            "Interest and dividends",
            "Required minimum distributions",
            "Gross versus net income",
            "Fixed versus variable income",
            "Monthly and annual cash flow",
            "Essential versus discretionary expenses",
            "Income gaps",
        ],
        "lessons": [
            {
                "id": "sources-of-retirement-income",
                "title": "The sources of retirement income",
                "minutes": 8,
                "covers": [
                    "Social Security income",
                    "Pension income",
                    "Investment withdrawals",
                    "Interest and dividends",
                ],
                "concept": (
                    "Sources: Social Security and pensions (amounts set by program/plan rules), "
                    "investment earnings, and investment sales. Interest comes from bonds/cash, "
                    "dividends from some stocks/funds; either can be spent or reinvested. "
                    "Withdrawals sell assets, converting them to cash flow—they are not "
                    "earnings. Sources differ in reliability, tax treatment, and your control "
                    "over timing."
                ),
                "why_it_matters": (
                    "Confusing earnings with withdrawals hides portfolio depletion. Spending "
                    "only dividends/interest can be too cautious—or not enough if high yields "
                    "reflect fallen prices. Total spending versus portfolio size matters (Module "
                    "5)."
                ),
                "example": {
                    "title": "Funding $75,000",
                    "body": (
                        "Expenses $75,000: Social Security $30,000, pension $15,000, "
                        "dividends/interest $6,000, sales $24,000. Spending the earnings makes "
                        "total withdrawals $30,000 ($6,000 + $24,000)."
                    ),
                },
                "visualization": {
                    "kind": "stacked_bar",
                    "title": "Funding $75,000 of annual expenses",
                    "description": (
                        "Stacked bar: $75,000 of spending by source."
                    ),
                    "alt_text": (
                        "Of $75,000 expenses: Social Security $30,000, pension $15,000, interest "
                        "and dividends $6,000, investment sales $24,000."
                    ),
                },
                "experiment": {
                    "title": "Build an income statement",
                    "instructions": (
                        "Enter expenses and income sources; vary one input."
                    ),
                    "inputs": [
                        {
                            "name": "annual_expenses",
                            "label": "Annual expenses",
                            "unit": "USD/year",
                            "default": 75000,
                            "minimum": 0,
                            "maximum": 400000,
                        },
                        {
                            "name": "social_security",
                            "label": "Social Security",
                            "unit": "USD/year",
                            "default": 30000,
                            "minimum": 0,
                            "maximum": 150000,
                        },
                        {
                            "name": "pension",
                            "label": "Pension",
                            "unit": "USD/year",
                            "default": 15000,
                            "minimum": 0,
                            "maximum": 150000,
                        },
                        {
                            "name": "interest_dividends",
                            "label": "Interest and dividends spent",
                            "unit": "USD/year",
                            "default": 6000,
                            "minimum": 0,
                            "maximum": 100000,
                        },
                    ],
                    "observe": "Withdrawals move dollar-for-dollar with income/expenses.",
                },
                "connect": {
                    "prompt": "Build your statement; which source do you control most?",
                    "profile_concepts": [
                        "annual spending",
                        "Social Security benefit",
                        "pension income",
                        "portfolio balance",
                    ],
                    "fallback": "Reduce Social Security by $5,000 in the $75,000 example.",
                },
                "knowledge_checks": [
                    {
                        "question": (
                            "Expenses $75,000; Social Security $30,000; pension $15,000. "
                            "Ignoring taxes, investments provide:"
                        ),
                        "options": [
                            "$15,000",
                            "$45,000",
                            "$75,000",
                            "$30,000",
                        ],
                        "correct_index": 3,
                        "explanation": (
                            "$75,000 − $30,000 − $15,000 = $30,000, from earnings, sales, or "
                            "both."
                        ),
                    },
                    {
                        "question": "Which statement about dividends is correct?",
                        "options": [
                            "Spending dividends never reduces the portfolio",
                            "Dividends are earnings; spending them counts in withdrawals",
                            "Dividends are government-guaranteed",
                            "Only retirees receive dividends",
                        ],
                        "correct_index": 1,
                        "explanation": (
                            "Dividends move value to cash; spending rather than reinvesting is "
                            "economically a withdrawal."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Earnings plus sales equal withdrawals.",
                    "why_it_matters": "Required withdrawals drive longevity.",
                    "can_evaluate": "Build an income statement; state required withdrawals.",
                },
                "glossary_terms": ["Dividend", "Interest", "Withdrawal", "Guaranteed income"],
                "source_ids": ["ssa-retirement-benefits", "sec-investor-basics"],
            },
            {
                "id": "gross-net-fixed-variable",
                "title": "Gross versus net, fixed versus variable income",
                "minutes": 7,
                "covers": ["Gross versus net income", "Fixed versus variable income"],
                "concept": (
                    "Gross income is pre-tax/pre-deduction; net is spendable. Traditional IRA "
                    "withdrawals, pensions, and part of Social Security may be taxable, so the "
                    "gap can be large. Fixed income (everyday sense) does not move with "
                    "markets—e.g., a pension without a cost-of-living adjustment. Variable "
                    "income moves: dividends, changing interest rates, chosen withdrawals. "
                    "'Fixed income' also means bonds (Module 3)."
                ),
                "why_it_matters": (
                    "Gross-based budgets fail. Fixed payments without a COLA lose purchasing "
                    "power (Module 4); variable income needs a bad-year plan. Both effects "
                    "compound over a long retirement."
                ),
                "example": {
                    "title": "Gross $70,000, net about $61,000",
                    "body": (
                        "Social Security $30,000 + pension $15,000 + traditional IRA withdrawal "
                        "$25,000 = $70,000 gross. Illustrative federal/state tax $9,000 leaves "
                        "~$61,000 net; spending $70,000 shortfalls $9,000. Actual tax depends on "
                        "year, deductions, and taxable Social Security."
                    ),
                },
                "visualization": {
                    "kind": "bar",
                    "title": "From gross income to spendable income",
                    "description": (
                        "Gross versus net bars; tax marked."
                    ),
                    "alt_text": (
                        "Gross income $70,000; illustrative tax $9,000; net spendable income "
                        "about $61,000."
                    ),
                },
                "experiment": {
                    "title": "Gross to net",
                    "instructions": (
                        "Enter gross by source and an illustrative effective rate; try shifting "
                        "$10,000 traditional-to-Roth (generally no added taxable income)."
                    ),
                    "inputs": [
                        {
                            "name": "gross_income",
                            "label": "Gross annual income",
                            "unit": "USD/year",
                            "default": 70000,
                            "minimum": 0,
                            "maximum": 400000,
                        },
                        {
                            "name": "effective_tax_rate",
                            "label": "Illustrative effective tax rate",
                            "unit": "percent",
                            "default": 13,
                            "minimum": 0,
                            "maximum": 40,
                        },
                    ],
                    "observe": "Spending must fit net income.",
                },
                "connect": {
                    "prompt": "Label each source: taxable? fixed or variable?",
                    "profile_concepts": ["income by source", "taxes paid", "pension COLA terms"],
                    "fallback": "Classify the example household's three sources.",
                },
                "knowledge_checks": [
                    {
                        "question": "Why can equal gross incomes yield different spendable income?",
                        "options": [
                            "The mix of taxable and tax-free sources differs",
                            "Gross income is always tax-free",
                            "Net income depends only on age",
                            "Gross equals net in retirement",
                        ],
                        "correct_index": 0,
                        "explanation": (
                            "Roth generally tax-free; traditional/pensions generally taxable; "
                            "Social Security partly taxable by income."
                        ),
                    },
                    {
                        "question": "A $1,500/month lifetime pension, unadjusted, is:",
                        "options": [
                            "Variable, inflation-matching",
                            "Tax-free",
                            "Fixed; loses purchasing power",
                            "A required minimum distribution",
                        ],
                        "correct_index": 2,
                        "explanation": (
                            "Nominal payment fixed; inflation erodes it. Taxability depends on "
                            "funding; most pensions are at least partly taxable."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Gross pre-tax; net spendable; fixed versus variable.",
                    "why_it_matters": "Plan on net; allow for inflation.",
                    "can_evaluate": "Estimate after-tax income by source.",
                },
                "glossary_terms": [
                    "Gross income",
                    "Net income",
                    "Cost-of-living adjustment (COLA)",
                ],
                "source_ids": ["irs-social-security-taxation", "ssa-cola"],
            },
            {
                "id": "cash-flow-and-income-gaps",
                "title": "Monthly cash flow, essential spending, and income gaps",
                "minutes": 8,
                "covers": [
                    "Monthly and annual cash flow",
                    "Essential versus discretionary expenses",
                    "Income gaps",
                ],
                "concept": (
                    "Monthly cash flow matches bills/benefits; annual captures taxes and "
                    "irregular costs (insurance, travel). Essential spending—housing, food, "
                    "insurance, healthcare, taxes—must be covered. Discretionary spending "
                    "(travel, dining out, gifts) can be trimmed. An income gap is spending minus "
                    "reliable income; an essential gap is more serious because discretionary "
                    "spending can flex."
                ),
                "why_it_matters": (
                    "The essential floor sets dependable-income needs; discretionary flexibility "
                    "helps savings last in bad years (Module 5). It also shows where cuts would "
                    "hurt least."
                ),
                "example": {
                    "title": "Essential floor within total spending",
                    "body": (
                        "Spending $72,000/year ($6,000/month): $48,000 essential, $24,000 "
                        "discretionary. Social Security/pension: $45,000. Total gap $27,000; "
                        "essential gap $3,000. Trimming discretionary spending could nearly "
                        "eliminate withdrawals in a bad year."
                    ),
                },
                "visualization": {
                    "kind": "stacked_bar",
                    "title": "Essential and discretionary spending versus guaranteed income",
                    "description": (
                        "Spending split versus guaranteed income; gaps labeled."
                    ),
                    "alt_text": (
                        "Spending $72,000: $48,000 essential, $24,000 discretionary. Guaranteed "
                        "income $45,000. Total gap $27,000; essential gap $3,000."
                    ),
                },
                "experiment": {
                    "title": "Find your essential gap",
                    "instructions": (
                        "Enter essential/discretionary spending and guaranteed income; cut "
                        "discretionary by a quarter."
                    ),
                    "inputs": [
                        {
                            "name": "essential_spending",
                            "label": "Essential spending",
                            "unit": "USD/year",
                            "default": 48000,
                            "minimum": 0,
                            "maximum": 300000,
                        },
                        {
                            "name": "discretionary_spending",
                            "label": "Discretionary spending",
                            "unit": "USD/year",
                            "default": 24000,
                            "minimum": 0,
                            "maximum": 300000,
                        },
                        {
                            "name": "guaranteed_income",
                            "label": "Guaranteed income",
                            "unit": "USD/year",
                            "default": 45000,
                            "minimum": 0,
                            "maximum": 300000,
                        },
                    ],
                    "observe": "Discretionary flexibility absorbs shocks.",
                },
                "connect": {
                    "prompt": (
                        "Split spending monthly/annually; compare essentials with guaranteed "
                        "income."
                    ),
                    "profile_concepts": [
                        "essential spending",
                        "discretionary spending",
                        "guaranteed income",
                    ],
                    "fallback": "Classify the $72,000 example; choose what to trim first.",
                },
                "knowledge_checks": [
                    {
                        "question": (
                            "Essentials $48,000; total $72,000; guaranteed income $45,000. "
                            "Essential gap:"
                        ),
                        "options": [
                            "$27,000",
                            "$3,000",
                            "$24,000",
                            "$0",
                        ],
                        "correct_index": 1,
                        "explanation": (
                            "$48,000 − $45,000 = $3,000; $27,000 is the mostly flexible total "
                            "gap."
                        ),
                    },
                    {
                        "question": "Why view cash flow monthly and annually?",
                        "options": [
                            "Monthly figures are larger",
                            "Annual excludes spending",
                            "IRS requires it",
                            "Bills/benefits monthly; taxes/irregular costs clearer annually",
                        ],
                        "correct_index": 3,
                        "explanation": (
                            "Monthly catches timing; annual catches property tax, insurance, "
                            "travel."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Essential floor; discretionary layer; distinct gaps.",
                    "why_it_matters": "Essential gap sets dependable-income needs.",
                    "can_evaluate": "State floor, total gap, possible trims.",
                },
                "glossary_terms": [
                    "Cash flow",
                    "Essential expenses",
                    "Discretionary expenses",
                    "Income gap",
                ],
                "source_ids": ["cfpb-net-worth"],
            },
            {
                "id": "required-minimum-distributions",
                "title": "Required minimum distributions (RMDs)",
                "minutes": 8,
                "covers": ["Required minimum distributions"],
                "concept": (
                    "A required minimum distribution (RMD) is the yearly minimum required from "
                    "most traditional accounts after a specified age: currently 73 (born "
                    "1951–1959) or 75 (born 1960 or later). Based on prior year-end balance and "
                    "an IRS life-expectancy table; generally ordinary income. Roth IRAs and "
                    "designated Roth workplace accounts (e.g., Roth 401(k)) have no "
                    "owner-lifetime RMDs; beneficiaries face distribution rules. Delaying the "
                    "first RMD to April 1 of the next year causes two that year. Shortfalls can "
                    "incur 25 percent excise tax, 10 percent if timely corrected. Spending is "
                    "optional; reinvesting in a taxable account does not avoid tax."
                ),
                "why_it_matters": (
                    "RMDs force taxable income, potentially raising taxes/Medicare premiums; "
                    "missing one is penalized. Earlier withdrawals/Roth conversions can smooth "
                    "income; detail comes later. Advance planning has more effect than reacting "
                    "later."
                ),
                "example": {
                    "title": "A first RMD, roughly",
                    "body": (
                        "Prior year-end traditional IRA $600,000; first RMD at 73. Dividing by "
                        "an IRS factor of roughly 26–27 gives ~$22,000–$23,000 taxable income, "
                        "spent or not. Exact factor depends on age/applicable IRS table; use the "
                        "IRS worksheet or custodian calculation."
                    ),
                },
                "visualization": {
                    "kind": "line",
                    "title": "RMDs as a share of the account over time",
                    "description": (
                        "Required percentage rising with age."
                    ),
                    "alt_text": (
                        "Required percentage rises as the IRS divisor shrinks: roughly 3.8 "
                        "percent at 73, then a larger share yearly."
                    ),
                },
                "experiment": {
                    "title": "Estimate an RMD",
                    "instructions": (
                        "Enter balance/age for an approximate-divisor estimate—not a tax "
                        "calculation."
                    ),
                    "inputs": [
                        {
                            "name": "traditional_balance",
                            "label": "Prior year-end traditional balance",
                            "unit": "USD",
                            "default": 600000,
                            "minimum": 0,
                            "maximum": 10000000,
                        },
                        {
                            "name": "age",
                            "label": "Age this year",
                            "unit": "years",
                            "default": 73,
                            "minimum": 60,
                            "maximum": 100,
                        },
                    ],
                    "observe": "Required share rises with age regardless of balance.",
                },
                "connect": {
                    "prompt": "Note birth year, start age, likely traditional balance then.",
                    "profile_concepts": [
                        "birth year",
                        "traditional account balance",
                        "Roth account balance",
                    ],
                    "fallback": "Estimate RMDs at 73 and 85 for the $600,000 example.",
                },
                "knowledge_checks": [
                    {
                        "question": "What is an RMD?",
                        "options": [
                            "A spending suggestion",
                            "A tax-free Roth withdrawal",
                            (
                            "Minimum tax rules require withdrawn from most traditional accounts "
                            "after a specified age"
                        ),
                            "A Social Security claiming rule",
                        ],
                        "correct_index": 2,
                        "explanation": (
                            "A tax requirement: withdraw and generally pay tax; spending is "
                            "optional."
                        ),
                    },
                    {
                        "question": (
                            "Under current law, someone born in 1962 generally starts RMDs at:"
                        ),
                        "options": [
                            "75",
                            "59 and a half",
                            "65",
                            "73",
                        ],
                        "correct_index": 0,
                        "explanation": (
                            "73 for 1951–1959 births; 75 for 1960 or later. Check IRS guidance; "
                            "Congress can change it."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Forced taxable withdrawals from 73/75 by birth year.",
                    "why_it_matters": "Affects taxes/Medicare premiums; plan early.",
                    "can_evaluate": "State start age; estimate first RMD.",
                },
                "glossary_terms": [
                    "Required minimum distribution (RMD)",
                    "Traditional IRA",
                    "Roth IRA",
                    "Ordinary income",
                ],
                "source_ids": ["irs-rmd"],
            },
        ],
    },
    {
        "id": "understanding-investments",
        "number": 3,
        "title": "Understanding Investments",
        "tagline": "Stocks, bonds, cash, funds: what they are, why hold each.",
        "learning_outcome": (
            "Understand what you own and why hold different assets."
        ),
        "topics": [
            "Stocks",
            "Bonds",
            "Cash",
            "Mutual funds",
            "ETFs",
            "Index funds",
            "Diversification",
            "Asset allocation",
            "Risk and return",
            "Volatility",
            "Compound growth",
            "Investment fees",
            "Rebalancing",
            "Inflation-adjusted returns",
            "Investing in retirement versus while working",
            "Growth requirements",
            "Liquidity requirements",
            "Capital preservation",
            "Risk management",
        ],
        "lessons": [
            {
                "id": "stocks-bonds-cash",
                "title": "Stocks, bonds, and cash: the three building blocks",
                "minutes": 8,
                "covers": ["Stocks", "Bonds", "Cash"],
                "concept": (
                    "Stocks are company ownership; value moves with prospects and sentiment, and "
                    "some pay dividends. Bonds are loans to governments or companies: interest "
                    "is paid, principal expected at maturity, but prices move beforehand and "
                    "issuers can default. Cash—savings, money market funds, Treasury "
                    "bills—offers nominal stability and immediate access, with low returns that "
                    "may trail inflation."
                ),
                "why_it_matters": (
                    "Mix determines behavior: stocks have historically beaten inflation "
                    "long-term, with large swings; bonds/cash generally swing and grow less. "
                    "Money market funds are investments, not FDIC-insured deposits."
                ),
                "example": {
                    "title": "One bad year, three behaviors",
                    "body": (
                        "Bad year (hypothetical): stocks $100,000 to $80,000 (down 20 percent); "
                        "bonds $100,000 to $97,000 (down 3 percent); cash near $100,000 plus "
                        "slight interest. Strong years usually reverse the order. Illustrative: "
                        "some years bonds fall more; cash loses purchasing power when inflation "
                        "exceeds interest."
                    ),
                },
                "visualization": {
                    "kind": "bar",
                    "title": "A hypothetical bad year by asset type",
                    "description": (
                        "$100,000 bars: stocks $80,000; bonds $97,000; cash about $100,000."
                    ),
                    "alt_text": (
                        "Hypothetical bad year: $100,000 becomes $80,000 in stocks, $97,000 in "
                        "bonds, about $100,000 in cash."
                    ),
                },
                "experiment": {
                    "title": "Mix the building blocks",
                    "instructions": (
                        "Set stock/bond/cash shares; apply bad/good years."
                    ),
                    "inputs": [
                        {
                            "name": "stock_share",
                            "label": "Stocks",
                            "unit": "percent",
                            "default": 60,
                            "minimum": 0,
                            "maximum": 100,
                        },
                        {
                            "name": "bond_share",
                            "label": "Bonds",
                            "unit": "percent",
                            "default": 30,
                            "minimum": 0,
                            "maximum": 100,
                        },
                        {
                            "name": "cash_share",
                            "label": "Cash",
                            "unit": "percent",
                            "default": 10,
                            "minimum": 0,
                            "maximum": 100,
                        },
                    ],
                    "observe": "More bonds/cash dampen falls and gains.",
                },
                "connect": {
                    "prompt": "Estimate your mix, including inside funds.",
                    "profile_concepts": ["stock allocation", "bond allocation", "cash balance"],
                    "fallback": "Classify examples; test 40/40/20 in the same bad year.",
                },
                "knowledge_checks": [
                    {
                        "question": "Owning a stock means:",
                        "options": [
                            "Lending to a company",
                            "A government guarantee",
                            "Owning part of a company",
                            "Fixed interest",
                        ],
                        "correct_index": 2,
                        "explanation": (
                            "Stocks: ownership. Bonds: loans. Returns/dividends: not guaranteed."
                        ),
                    },
                    {
                        "question": "Main risk of much cash for decades?",
                        "options": [
                            "Double taxation",
                            "More volatility than stocks",
                            "Cannot be spent",
                            "Inflation outpaces interest, shrinking purchasing power",
                        ],
                        "correct_index": 3,
                        "explanation": (
                            "Nominally stable; loses real value when inflation exceeds interest."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Stocks own; bonds lend; cash stabilizes.",
                    "why_it_matters": "Mix drives returns and swings.",
                    "can_evaluate": "Describe each holding and its role.",
                },
                "glossary_terms": ["Stock", "Bond", "Dividend", "Interest"],
                "source_ids": ["sec-investor-basics", "finra-bonds"],
            },
            {
                "id": "funds-etfs-index-fees",
                "title": "Mutual funds, ETFs, index funds, and fees",
                "minutes": 9,
                "covers": ["Mutual funds", "ETFs", "Index funds", "Investment fees"],
                "concept": (
                    "Mutual funds pool money into stock, bond, or mixed baskets, priced once "
                    "daily. ETFs are similar baskets traded on exchanges throughout the day. "
                    "Index funds, either structure, track a market index—such as broad "
                    "stocks—rather than pick winners. All charge expense ratios: annual asset "
                    "percentages deducted from returns. Advisory fees/spreads may add cost."
                ),
                "why_it_matters": (
                    "Most retirees diversify via funds. Fees compound like returns, can consume "
                    "much lifetime growth over decades, and are among the few variables you "
                    "directly control."
                ),
                "example": {
                    "title": "A 1 percent fee over 25 years",
                    "body": (
                        "$500,000 at hypothetical 6 percent before fees, 25 years, no "
                        "withdrawals: about $2.12 million at 0.05 percent expense ratio; about "
                        "$1.69 million at 1 percent. Compounded difference: roughly $430,000. "
                        "Illustrative, not a forecast."
                    ),
                },
                "visualization": {
                    "kind": "line",
                    "title": "Growth with low versus high fund fees",
                    "description": (
                        "$500,000, 25 years, 6 percent gross: 0.05 percent fee, about $2.12 "
                        "million; 1 percent, about $1.69 million."
                    ),
                    "alt_text": (
                        "25 years, hypothetical 6 percent gross: $500,000 to about $2.12 million "
                        "(0.05 percent fee), about $1.69 million (1 percent)."
                    ),
                },
                "experiment": {
                    "title": "Fee drag explorer",
                    "instructions": (
                        "Vary balance, years, return, expense ratio; compare two fees."
                    ),
                    "inputs": [
                        {
                            "name": "balance",
                            "label": "Starting balance",
                            "unit": "USD",
                            "default": 500000,
                            "minimum": 0,
                            "maximum": 5000000,
                        },
                        {
                            "name": "years",
                            "label": "Years",
                            "unit": "years",
                            "default": 25,
                            "minimum": 1,
                            "maximum": 40,
                        },
                        {
                            "name": "gross_return",
                            "label": "Hypothetical return before fees",
                            "unit": "percent/year",
                            "default": 6,
                            "minimum": -5,
                            "maximum": 15,
                        },
                        {
                            "name": "expense_ratio",
                            "label": "Expense ratio",
                            "unit": "percent/year",
                            "default": 1,
                            "minimum": 0,
                            "maximum": 3,
                        },
                    ],
                    "observe": "Fees apply in down years; cost grows with time/balance.",
                },
                "connect": {
                    "prompt": "Find your funds' expense ratios; estimate the weighted average.",
                    "profile_concepts": ["fund holdings", "expense ratios", "advisory fees"],
                    "fallback": "Apply both example fees to your approximate balance.",
                },
                "knowledge_checks": [
                    {
                        "question": "An index fund aims to:",
                        "options": [
                            "Track an index, minus small costs",
                            "Beat the market yearly",
                            "Guarantee fixed returns",
                            "Hold only cash",
                        ],
                        "correct_index": 0,
                        "explanation": "It replicates an index, usually at low expense ratios.",
                    },
                    {
                        "question": "1 percent expense ratio on $500,000: first-year cost?",
                        "options": [
                            "$50",
                            "$5,000",
                            "$500",
                            "$50,000",
                        ],
                        "correct_index": 1,
                        "explanation": (
                            "1 percent of $500,000 is $5,000, deducted gradually, not billed "
                            "separately."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Funds are baskets; index funds track indexes; fees drag annually.",
                    "why_it_matters": "Fees compound for decades; largely controllable.",
                    "can_evaluate": "Identify fund type/cost; judge justification.",
                },
                "glossary_terms": [
                    "Mutual fund",
                    "Exchange-traded fund (ETF)",
                    "Index fund",
                    "Expense ratio",
                ],
                "source_ids": ["sec-funds-etfs", "finra-fund-fees"],
            },
            {
                "id": "diversification-allocation-rebalancing",
                "title": "Diversification, asset allocation, and rebalancing",
                "minutes": 9,
                "covers": ["Diversification", "Asset allocation", "Rebalancing"],
                "concept": (
                    "Diversification spreads money across many different investments so one "
                    "company or sector cannot ruin the plan. Asset allocation—the target "
                    "stock/bond/cash mix—is the main driver of portfolio risk and return. "
                    "Rebalancing trims above-target holdings, adds below-target, restoring the "
                    "chosen mix. It enforces discipline; it does not guarantee higher returns."
                ),
                "why_it_matters": (
                    "Without rebalancing, rising stocks quietly increase portfolio risk, just as "
                    "retirement spending raises stability's value. Allocation should be "
                    "deliberately chosen, not set by recent returns."
                ),
                "example": {
                    "title": "Drift from 60/40",
                    "body": (
                        "$1,000,000 at 60 percent stocks/40 percent bonds. Stocks rise 25 "
                        "percent; bonds flat: $750,000/$400,000, total $1,150,000, about 65 "
                        "percent stocks. Rebalancing moves about $60,000 from stocks to bonds. "
                        "Taxable sales can create capital gains; location matters."
                    ),
                },
                "visualization": {
                    "kind": "stacked_bar",
                    "title": "Allocation drift and rebalancing",
                    "description": (
                        "60/40 on $1,000,000; drifted about 65/35 on $1,150,000; rebalanced "
                        "60/40 on $1,150,000."
                    ),
                    "alt_text": (
                        "60 percent stocks to about 65 percent after stocks rise 25 percent; "
                        "move about $60,000 to bonds, restoring 60/40."
                    ),
                },
                "experiment": {
                    "title": "Build a hypothetical portfolio",
                    "instructions": (
                        "Set allocation; apply strong/weak stock years; note drift/trades."
                    ),
                    "inputs": [
                        {
                            "name": "stock_target",
                            "label": "Target stocks",
                            "unit": "percent",
                            "default": 60,
                            "minimum": 0,
                            "maximum": 100,
                        },
                        {
                            "name": "stock_return",
                            "label": "Hypothetical stock return",
                            "unit": "percent",
                            "default": 25,
                            "minimum": -50,
                            "maximum": 50,
                        },
                        {
                            "name": "bond_return",
                            "label": "Hypothetical bond return",
                            "unit": "percent",
                            "default": 0,
                            "minimum": -20,
                            "maximum": 20,
                        },
                    ],
                    "observe": (
                        "Strong stock years raise risk unless you rebalance or spend from "
                        "stocks."
                    ),
                },
                "connect": {
                    "prompt": (
                        "Compare allocation with target; note where rebalancing creates taxes."
                    ),
                    "profile_concepts": [
                        "current allocation",
                        "target allocation",
                        "taxable holdings",
                    ],
                    "fallback": (
                        "With the 60/40 example, compute drift after a 20 percent stock decline."
                    ),
                },
                "knowledge_checks": [
                    {
                        "question": "Diversification mainly protects against:",
                        "options": [
                            "All market declines",
                            "Inflation",
                            "Taxes",
                            "One failure dominating your outcome",
                        ],
                        "correct_index": 3,
                        "explanation": (
                            "It cuts single-company/sector risk, not broad declines, inflation, "
                            "or taxes."
                        ),
                    },
                    {
                        "question": "60/40 drifts to 65/35. Rebalancing means:",
                        "options": [
                            "Buy more stocks",
                            "Move all to cash",
                            "Sell stocks, buy bonds, restore 60/40",
                            "Never act again",
                        ],
                        "correct_index": 2,
                        "explanation": "Restore the target; trim what outgrew it.",
                    },
                ],
                "summary": {
                    "learned": (
                        "Diversification spreads single-investment risk; allocation sets risk; "
                        "rebalancing maintains it."
                    ),
                    "why_it_matters": "Unrebalanced portfolios drift riskier after good markets.",
                    "can_evaluate": "State target, measure drift, rebalance tax-aware.",
                },
                "glossary_terms": [
                    "Diversification",
                    "Asset allocation",
                    "Rebalancing",
                    "Capital gain",
                ],
                "source_ids": ["sec-diversification-allocation"],
            },
            {
                "id": "risk-return-compounding-in-retirement",
                "title": "Risk, return, compounding, and investing while retired",
                "minutes": 10,
                "covers": [
                    "Risk and return",
                    "Volatility",
                    "Compound growth",
                    "Inflation-adjusted returns",
                    "Investing in retirement versus while working",
                    "Growth requirements",
                    "Liquidity requirements",
                    "Capital preservation",
                    "Risk management",
                ],
                "concept": (
                    "Return is earnings. Volatility—swing around the average—is one risk "
                    "measure; inflation, longevity, and sequence risk also matter. Compounding "
                    "lets earnings earn returns, accelerating growth. Real return adjusts for "
                    "inflation: 7 percent nominal at 3 percent inflation is about 3.9 percent "
                    "real. Retirees withdraw, not contribute, so early losses plus withdrawals "
                    "do lasting damage. Balance growth, liquidity, preservation for imminent "
                    "spending, and protection against forced sales after bad sequences."
                ),
                "why_it_matters": (
                    "Retirement can last 30 years. No growth lets inflation erode the plan; "
                    "maximum growth risks a crash at the wrong time. Allocation balances these "
                    "needs."
                ),
                "example": {
                    "title": "Compounding and real return",
                    "body": (
                        "$100,000 at steady hypothetical 6 percent yearly: about $179,000 in 10 "
                        "years, about $321,000 in 20; decade two adds more as earnings compound. "
                        "At 3 percent average inflation, $321,000 buys roughly what $178,000 "
                        "buys today. Markets are not steady; illustrative only."
                    ),
                },
                "visualization": {
                    "kind": "line",
                    "title": "Nominal growth versus purchasing power",
                    "description": (
                        "$100,000 over 20 years: nominal, hypothetical 6 percent, about "
                        "$321,000; purchasing power at 3 percent inflation, about $178,000 "
                        "today."
                    ),
                    "alt_text": (
                        "Hypothetical steady 6 percent: $100,000 to about $321,000 in 20 years; "
                        "at 3 percent inflation, purchasing power about $178,000 today."
                    ),
                },
                "experiment": {
                    "title": "Allocations, different markets",
                    "instructions": (
                        "Choose allocation; run strong/flat/early-crash decades, fixed "
                        "withdrawals; compare endings/worst years."
                    ),
                    "inputs": [
                        {
                            "name": "stock_share",
                            "label": "Stocks",
                            "unit": "percent",
                            "default": 60,
                            "minimum": 0,
                            "maximum": 100,
                        },
                        {
                            "name": "annual_withdrawal",
                            "label": "Annual withdrawal",
                            "unit": "USD/year",
                            "default": 40000,
                            "minimum": 0,
                            "maximum": 200000,
                        },
                        {
                            "name": "starting_balance",
                            "label": "Starting balance",
                            "unit": "USD",
                            "default": 1000000,
                            "minimum": 0,
                            "maximum": 10000000,
                        },
                    ],
                    "observe": (
                        "More stocks: higher endings in strong markets, lower—sometimes much "
                        "lower—after early crashes."
                    ),
                },
                "connect": {
                    "prompt": (
                        "Weigh growth need (years, inflation) against near-term spending/swing "
                        "tolerance."
                    ),
                    "profile_concepts": [
                        "allocation",
                        "annual withdrawal need",
                        "planning horizon",
                        "cash reserves",
                    ],
                    "fallback": "Test $1,000,000, $40,000 withdrawals, at 40/60/80 percent stocks.",
                },
                "knowledge_checks": [
                    {
                        "question": "7 percent return, 3 percent inflation: real return?",
                        "options": [
                            "10 percent",
                            "About 3.9 percent",
                            "7 percent",
                            "Exactly 0 percent",
                        ],
                        "correct_index": 1,
                        "explanation": (
                            "About nominal minus inflation; precisely 1.07/1.03 minus 1: 3.9 "
                            "percent."
                        ),
                    },
                    {
                        "question": "Why are early-retirement crashes especially dangerous?",
                        "options": [
                            "Withdrawals sell more shares cheaply, leaving fewer to recover",
                            "Retirement taxes are higher",
                            "Stocks cannot recover",
                            "They are not",
                        ],
                        "correct_index": 0,
                        "explanation": (
                            "Contributions buy cheap shares; withdrawals sell them. Sequence "
                            "risk: Module 5."
                        ),
                    },
                ],
                "summary": {
                    "learned": (
                        "Volatility is growth's price; compounding rewards time; real returns "
                        "buy goods."
                    ),
                    "why_it_matters": "Fund decades of inflation; survive early crashes.",
                    "can_evaluate": (
                        "Judge allocation: growth, liquidity, preservation, risk—together."
                    ),
                },
                "glossary_terms": [
                    "Volatility",
                    "Compound growth",
                    "Real return",
                    "Sequence-of-returns risk",
                    "Asset allocation",
                ],
                "source_ids": ["sec-diversification-allocation", "bls-cpi"],
            },
        ],
    },
    {
        "id": "inflation-and-purchasing-power",
        "number": 4,
        "title": "Inflation and Purchasing Power",
        "tagline": "Why future dollars buy less than today's.",
        "learning_outcome": "Why future living costs may far exceed today's.",
        "topics": [
            "What inflation means",
            "Why inflation compounds",
            "Nominal versus real dollars",
            "Purchasing power",
            "General inflation versus healthcare inflation",
            "Why fixed income loses purchasing power",
            "Why inflation assumptions matter in retirement projections",
        ],
        "lessons": [
            {
                "id": "what-inflation-is",
                "title": "What inflation is: nominal versus real dollars",
                "minutes": 7,
                "covers": [
                    "What inflation means",
                    "Nominal versus real dollars",
                    "Purchasing power",
                ],
                "concept": (
                    "Inflation is a general rise in prices. In the U.S., the Bureau of Labor "
                    "Statistics Consumer Price Index (CPI) tracks a basket of goods and "
                    "services. Nominal amounts are dollar counts; real amounts measure "
                    "purchasing power, usually in today's dollars. Personal inflation differs "
                    "from CPI when your spending—especially housing and "
                    "healthcare—differs from the average basket."
                ),
                "why_it_matters": (
                    "Plans succeed or fail in real terms. A 4% portfolio gain with 4% inflation "
                    "is no gain; a fixed pension buys less each year despite an unchanged "
                    "payment."
                ),
                "example": {
                    "title": "The shrinking $1,000",
                    "body": (
                        "At 3% inflation, $1,000 today costs about $1,344 in 10 years. "
                        "Conversely, $1,000 then buys about $744 worth today—roughly one-quarter "
                        "less purchasing power."
                    ),
                },
                "visualization": {
                    "kind": "bar",
                    "title": "Purchasing power of $1,000 over time at 3 percent inflation",
                    "description": (
                        "Bars: $1,000 today; $744 purchasing power at 10 years, $554 at 20 (3% "
                        "inflation)."
                    ),
                    "alt_text": (
                        "$1,000 at 3% inflation: about $744 in today's dollars after 10 years, "
                        "$554 after 20."
                    ),
                },
                "experiment": {
                    "title": "Purchasing-power converter",
                    "instructions": (
                        "Enter amount, inflation, years; see future cost and today's-dollar value."
                    ),
                    "inputs": [
                        {
                            "name": "amount",
                            "label": "Amount today",
                            "unit": "USD",
                            "default": 1000,
                            "minimum": 0,
                            "maximum": 1000000,
                        },
                        {
                            "name": "inflation_rate",
                            "label": "Inflation rate",
                            "unit": "percent/year",
                            "default": 3,
                            "minimum": 0,
                            "maximum": 15,
                        },
                        {
                            "name": "years",
                            "label": "Years",
                            "unit": "years",
                            "default": 10,
                            "minimum": 0,
                            "maximum": 40,
                        },
                    ],
                    "observe": "Moderate inflation erodes much purchasing power over decades.",
                },
                "connect": {
                    "prompt": "Which costs rise fastest for you—above or below CPI?",
                    "profile_concepts": ["annual spending", "housing costs", "healthcare spending"],
                    "fallback": "Try a $60,000 budget over 20 years.",
                },
                "knowledge_checks": [
                    {
                        "question": "Prices and income both rise 3%. Purchasing power:",
                        "options": [
                            "About unchanged",
                            "Rose 6%",
                            "Fell 3%",
                            "Doubled",
                        ],
                        "correct_index": 0,
                        "explanation": "Income kept pace with prices.",
                    },
                    {
                        "question": "CPI measures:",
                        "options": [
                            "Stock returns",
                            "Your spending",
                            "Interest rates",
                            "Basket price changes",
                        ],
                        "correct_index": 3,
                        "explanation": (
                            "A representative basket; personal inflation varies."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Convert nominal dollars to purchasing power.",
                    "why_it_matters": "Real dollars, not nominal, pay bills.",
                    "can_evaluate": "Convert future amounts to today's dollars.",
                },
                "glossary_terms": [
                    "Inflation",
                    "Purchasing power",
                    "Real return",
                    "Consumer Price Index (CPI)",
                ],
                "source_ids": ["bls-cpi", "federal-reserve-inflation"],
            },
            {
                "id": "inflation-compounds",
                "title": "Inflation compounds: 2, 3, and 5 percent over decades",
                "minutes": 8,
                "covers": ["Why inflation compounds"],
                "concept": (
                    "Each year's inflation applies to already-inflated prices, so it compounds. "
                    "At 3%, prices do not rise 30% in 10 years; multiplying by 1.03 ten times "
                    "raises them about 34%. Over a retirement lasting perhaps 30 years, small "
                    "differences in the annual rate produce very different spending needs."
                ),
                "why_it_matters": (
                    "Year-25 spending reflects compounded inflation, not today's prices. "
                    "Underestimating inflation by one percentage point can understate later "
                    "spending needs by a quarter or more."
                ),
                "example": {
                    "title": "$70,000 spending: three paths",
                    "body": (
                        "$70,000 today becomes in 20 years about $104,000 at 2%, $126,000 at 3%, "
                        "$186,000 at 5%—about $82,000 more yearly at 5% than 2% for the same "
                        "lifestyle. Scenarios, not forecasts."
                    ),
                },
                "visualization": {
                    "kind": "line",
                    "title": "Future cost of today's $70,000 lifestyle",
                    "description": (
                        "Lines from $70,000 over 30 years at 2%, 3%, 5%; 10/20/30-year values "
                        "marked."
                    ),
                    "alt_text": (
                        "$70,000 lifestyle in 20 years: about $104,000 at 2%, $126,000 at 3%, "
                        "$186,000 at 5%."
                    ),
                },
                "experiment": {
                    "title": "Spending at three inflation rates",
                    "instructions": (
                        "Enter spending; compare costs at 10, 20, 30 years (2%, 3%, 5%)."
                    ),
                    "inputs": [
                        {
                            "name": "annual_spending",
                            "label": "Current annual spending",
                            "unit": "USD/year",
                            "default": 70000,
                            "minimum": 0,
                            "maximum": 400000,
                        },
                        {
                            "name": "years",
                            "label": "Years ahead",
                            "unit": "years",
                            "default": 20,
                            "minimum": 0,
                            "maximum": 40,
                        },
                    ],
                    "observe": "Gaps widen yearly; long retirements amplify small differences.",
                },
                "connect": {
                    "prompt": "Run your spending; what income growth matches it?",
                    "profile_concepts": ["annual spending", "planning horizon"],
                    "fallback": "Extend $70,000 to 30 years.",
                },
                "knowledge_checks": [
                    {
                        "question": "At 3% inflation, prices in 10 years rise about:",
                        "options": [
                            "3%",
                            "30%",
                            "34%",
                            "300%",
                        ],
                        "correct_index": 2,
                        "explanation": "Compounding: 1.03^10 is about 1.34, a 34% rise.",
                    },
                    {
                        "question": "Why does a 1-point inflation gap matter?",
                        "options": [
                            "It does not",
                            "It compounds, greatly changing later needs",
                            "Taxes rise 1%",
                            "COLAs stop",
                        ],
                        "correct_index": 1,
                        "explanation": "Decades of compounding magnify small gaps.",
                    },
                ],
                "summary": {
                    "learned": "Inflation multiplies; rate paths diverge over decades.",
                    "why_it_matters": "Later needs reflect compounded prices.",
                    "can_evaluate": "Project spending under several inflation scenarios.",
                },
                "glossary_terms": ["Inflation", "Compound growth", "Purchasing power"],
                "source_ids": ["bls-cpi", "federal-reserve-inflation"],
            },
            {
                "id": "fixed-income-and-healthcare-inflation",
                "title": "Fixed income, healthcare inflation, and uneven price rises",
                "minutes": 8,
                "covers": [
                    "General inflation versus healthcare inflation",
                    "Why fixed income loses purchasing power",
                ],
                "concept": (
                    "Fixed payments—a pension without a cost-of-living adjustment, or a fixed "
                    "annuity—lose purchasing power as prices rise; at 3% inflation, real value "
                    "halves in about 24 years. Healthcare costs have often risen faster than "
                    "general inflation, though the gap varies by era and service, and retirees "
                    "devote more spending to healthcare. Social Security's COLA follows a "
                    "general price index, not healthcare costs."
                ),
                "why_it_matters": (
                    "Assuming all spending rises at general inflation can understate late-life "
                    "healthcare costs. Fixed income adequate at 65 may cover far less at 85; "
                    "composition matters, not just totals."
                ),
                "example": {
                    "title": "Fixed $2,000 pension at 85",
                    "body": (
                        "At 3% inflation, fixed $2,000 monthly buys after 20 years about $1,107 "
                        "today—45% less purchasing power. $10,000 healthcare growing 20 years "
                        "reaches about $26,500 at 5%, versus $18,100 at 3%. Scenarios, not "
                        "predictions."
                    ),
                },
                "visualization": {
                    "kind": "line",
                    "title": "Real value of a fixed pension; healthcare cost paths",
                    "description": (
                        "Fixed $2,000 pension's purchasing power over 20 years (3%); $10,000 "
                        "healthcare at 3% vs. 5%."
                    ),
                    "alt_text": (
                        "Fixed $2,000 pension after 20 years at 3%: about $1,107 today. $10,000 "
                        "healthcare: $18,100 at 3%, $26,500 at 5%."
                    ),
                },
                "experiment": {
                    "title": "Fixed-income erosion",
                    "instructions": (
                        "Enter fixed payment, inflation, years; compare healthcare growth rates."
                    ),
                    "inputs": [
                        {
                            "name": "fixed_monthly_payment",
                            "label": "Fixed monthly payment",
                            "unit": "USD/month",
                            "default": 2000,
                            "minimum": 0,
                            "maximum": 20000,
                        },
                        {
                            "name": "inflation_rate",
                            "label": "Inflation rate",
                            "unit": "percent/year",
                            "default": 3,
                            "minimum": 0,
                            "maximum": 15,
                        },
                        {
                            "name": "years",
                            "label": "Years",
                            "unit": "years",
                            "default": 20,
                            "minimum": 0,
                            "maximum": 40,
                        },
                    ],
                    "observe": "Fixed income declines slowly yearly, substantially over decades.",
                },
                "connect": {
                    "prompt": "Which income has a COLA? What share of spending is healthcare?",
                    "profile_concepts": [
                        "pension COLA terms",
                        "Social Security benefit",
                        "healthcare spending",
                    ],
                    "fallback": "Classify the pension and Social Security by protection.",
                },
                "knowledge_checks": [
                    {
                        "question": "No-COLA pension, $2,000 monthly for life. Purchasing power:",
                        "options": [
                            "Constant",
                            "Falls if inflation is positive",
                            "Rises with prices",
                            "Follows stocks",
                        ],
                        "correct_index": 1,
                        "explanation": "Fixed payments buy less as prices rise.",
                    },
                    {
                        "question": "Why can healthcare outgrow general-inflation plans?",
                        "options": [
                            "It has often risen faster; retirees use more",
                            "It always rises 5%",
                            "Medicare covers all",
                            "It cannot",
                        ],
                        "correct_index": 0,
                        "explanation": (
                            "Share rises with age; prices have often, not always, outpaced "
                            "inflation."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Fixed payments erode; healthcare may outpace inflation.",
                    "why_it_matters": "Shrinking fixed income meets growing healthcare costs.",
                    "can_evaluate": "Separate COLA from fixed income; stress-test healthcare.",
                },
                "glossary_terms": [
                    "Cost-of-living adjustment (COLA)",
                    "Inflation",
                    "Purchasing power",
                    "Pension",
                ],
                "source_ids": ["ssa-cola", "bls-cpi", "cms-healthcare-spending"],
            },
            {
                "id": "inflation-assumptions-in-projections",
                "title": "Inflation assumptions inside retirement projections",
                "minutes": 7,
                "covers": ["Why inflation assumptions matter in retirement projections"],
                "concept": (
                    "Every projection embeds an inflation assumption, stated or not. "
                    "Nominal-dollar tools grow spending and balances with inflation; "
                    "today's-dollar tools use real returns, keeping amounts comparable to "
                    "current prices. Either works if consistent. What matters is returns minus "
                    "inflation—and whether pensions assumed to keep pace actually do."
                ),
                "why_it_matters": (
                    "Optimistic inflation flatters results: lower spending needs, "
                    "adequate-looking fixed income, higher real returns. Check this assumption "
                    "in any projection, including RETpy's, before trusting its output."
                ),
                "example": {
                    "title": "Same return, different inflation",
                    "body": (
                        "Hypothetical 6% nominal return: about 3.9% real at 2% inflation, about "
                        "1% at 5%. Over 25 years, no withdrawals, $500,000 becomes roughly $1.31 "
                        "million in today's dollars versus $635,000."
                    ),
                },
                "visualization": {
                    "kind": "line",
                    "title": "Real growth under two inflation assumptions",
                    "description": (
                        "$500,000 over 25 years at 6% nominal: $1.31 million (2% inflation) vs. "
                        "$635,000 (5%), today's dollars."
                    ),
                    "alt_text": (
                        "$500,000 at 6% nominal, 25 years: about $1.31 million today-dollars at "
                        "2% inflation; $635,000 at 5%."
                    ),
                },
                "experiment": {
                    "title": "Assumption sensitivity",
                    "instructions": (
                        "Vary inflation, then returns, holding the other fixed."
                    ),
                    "inputs": [
                        {
                            "name": "nominal_return",
                            "label": "Hypothetical nominal return",
                            "unit": "percent/year",
                            "default": 6,
                            "minimum": -5,
                            "maximum": 15,
                        },
                        {
                            "name": "inflation_rate",
                            "label": "Inflation assumption",
                            "unit": "percent/year",
                            "default": 3,
                            "minimum": 0,
                            "maximum": 15,
                        },
                        {
                            "name": "years",
                            "label": "Years",
                            "unit": "years",
                            "default": 25,
                            "minimum": 1,
                            "maximum": 40,
                        },
                    ],
                    "observe": "One point more inflation ≈ one point less return, really.",
                },
                "connect": {
                    "prompt": "Find your inflation assumption; test ±1 point.",
                    "profile_concepts": [
                        "inflation assumption",
                        "expected returns",
                        "planning horizon",
                    ],
                    "fallback": "What inflation makes real return zero here?",
                },
                "knowledge_checks": [
                    {
                        "question": "Today's-dollar projections use:",
                        "options": [
                            "Nominal returns only",
                            "Only cash",
                            "Guaranteed returns",
                            "Real returns",
                        ],
                        "correct_index": 3,
                        "explanation": "Inflation is removed from spending and returns.",
                    },
                    {
                        "question": "Returns 6%, inflation 2%→5%. Real return:",
                        "options": [
                            "Rises",
                            "Stays 6%",
                            "Falls ~3.9% to ~1%",
                            "-5%",
                        ],
                        "correct_index": 2,
                        "explanation": "Roughly nominal minus inflation.",
                    },
                ],
                "summary": {
                    "learned": "Real outcomes depend on returns minus inflation.",
                    "why_it_matters": "Flattering assumptions mask fragile plans.",
                    "can_evaluate": "Locate and challenge inflation assumptions.",
                },
                "glossary_terms": ["Inflation", "Real return", "Purchasing power"],
                "source_ids": ["federal-reserve-inflation", "bls-cpi"],
            },
        ],
    },
    {
        "id": "withdrawing-money-in-retirement",
        "number": 5,
        "title": "Withdrawing Money in Retirement",
        "tagline": "Withdrawal amount, source, and adaptation to markets.",
        "learning_outcome": (
            "How withdrawals work and the trade-offs among spending strategies."
        ),
        "topics": [
            "What a withdrawal rate is",
            "The 4% rule",
            "Why the 4% rule is not a guarantee",
            "Fixed-dollar withdrawals",
            "Percentage-based withdrawals",
            "Inflation-adjusted withdrawals",
            "Dynamic spending",
            "Guardrails",
            "Sequence-of-returns risk",
            "Portfolio depletion",
            "Cash reserves",
            "Withdrawal ordering",
        ],
        "lessons": [
            {
                "id": "withdrawal-rate-and-4-percent-rule",
                "title": "Withdrawal rates and the 4% rule",
                "minutes": 9,
                "covers": [
                    "What a withdrawal rate is",
                    "The 4% rule",
                    "Why the 4% rule is not a guarantee",
                ],
                "concept": (
                    "Initial withdrawal rate is first-year withdrawals divided by portfolio "
                    "value at retirement. The 4% rule—from William Bengen's 1990s research and "
                    "the Trinity study—found that withdrawing 4% initially, then adjusting that "
                    "amount for inflation, usually lasted 30 years in historical U.S. data for "
                    "balanced portfolios. It is not a guarantee: generally before taxes and "
                    "fees, with Bengen centered on 50–75% stocks over 30 years."
                ),
                "why_it_matters": (
                    "The rate links savings to spending; small differences mean large spending "
                    "differences. Longer lives, higher inflation, lower returns, fees, or taxes "
                    "can make 4% excessive; flexibility can make it conservative."
                ),
                "example": {
                    "title": "3%, 4%, and 5% on $1,000,000",
                    "body": (
                        "On $1,000,000, 3%, 4%, 5% withdraw $30,000, $40,000, $50,000. Classic "
                        "rule: $40,000 rises with inflation regardless of markets—about $53,800 "
                        "in year 11 at 3%. Survival depends on returns and order."
                    ),
                },
                "visualization": {
                    "kind": "bar",
                    "title": "First-year withdrawals at 3, 4, and 5 percent",
                    "description": (
                        "Bars on $1,000,000: $30,000 (3%), $40,000 (4%), $50,000 (5%)."
                    ),
                    "alt_text": (
                        "$1,000,000 at 3%, 4%, 5%: withdraw $30,000, $40,000, $50,000."
                    ),
                },
                "experiment": {
                    "title": "Compare withdrawal rates",
                    "instructions": (
                        "Enter portfolio and withdrawal; compare 3%, 4%, 5% over 30 years."
                    ),
                    "inputs": [
                        {
                            "name": "portfolio_value",
                            "label": "Portfolio value at retirement",
                            "unit": "USD",
                            "default": 1000000,
                            "minimum": 0,
                            "maximum": 10000000,
                        },
                        {
                            "name": "first_year_withdrawal",
                            "label": "First-year withdrawal",
                            "unit": "USD/year",
                            "default": 40000,
                            "minimum": 0,
                            "maximum": 400000,
                        },
                        {
                            "name": "horizon_years",
                            "label": "Years to fund",
                            "unit": "years",
                            "default": 30,
                            "minimum": 5,
                            "maximum": 50,
                        },
                    ],
                    "observe": (
                        "Same spending, different portfolio: safe or dangerous. Horizon matters."
                    ),
                },
                "connect": {
                    "prompt": "Divide required withdrawals (Module 2) by investable assets.",
                    "profile_concepts": [
                        "investable assets",
                        "required annual withdrawal",
                        "planning horizon",
                    ],
                    "fallback": "Rate for $35,000 from $1,000,000?",
                },
                "knowledge_checks": [
                    {
                        "question": "$40,000 from $1,000,000 in year one: initial rate?",
                        "options": [
                            "40%",
                            "0.4%",
                            "4%",
                            "Unknown",
                        ],
                        "correct_index": 2,
                        "explanation": "$40,000 ÷ $1,000,000 = 4%.",
                    },
                    {
                        "question": "The 4% rule is:",
                        "options": [
                            "Government-guaranteed",
                            "Historical: usually lasted 30 years, past U.S. markets",
                            "Valid any horizon/portfolio",
                            "A tax rule",
                        ],
                        "correct_index": 1,
                        "explanation": (
                            "Future returns, inflation, longevity, fees, taxes may differ."
                        ),
                    },
                ],
                "summary": {
                    "learned": "4% rule: historical rule of thumb, not guarantee.",
                    "why_it_matters": "Rate balances depletion against underspending.",
                    "can_evaluate": "Compute your rate; state the limits.",
                },
                "glossary_terms": ["Withdrawal rate", "Withdrawal", "Sequence-of-returns risk"],
                "source_ids": ["bengen-1994", "trinity-study", "morningstar-safe-withdrawal"],
            },
            {
                "id": "withdrawal-methods-compared",
                "title": "Fixed-dollar, percentage-based, and inflation-adjusted withdrawals",
                "minutes": 9,
                "covers": [
                    "Fixed-dollar withdrawals",
                    "Percentage-based withdrawals",
                    "Inflation-adjusted withdrawals",
                ],
                "concept": (
                    "Fixed-dollar withdrawals keep the nominal amount constant, so purchasing "
                    "power shrinks. Percentage withdrawals take a fixed share of the current "
                    "balance: spending follows markets, and the portfolio is never "
                    "mathematically exhausted, though spending may fall sharply. "
                    "Inflation-adjusted withdrawals—the classic 4% method—raise the initial "
                    "amount with inflation regardless of markets: stable real spending, but "
                    "depletion risk after poor returns."
                ),
                "why_it_matters": (
                    "Each method assigns risk differently: shrinking purchasing power, "
                    "fluctuating spending, or possible portfolio depletion. Most practical "
                    "strategies blend these approaches, as the next lesson shows."
                ),
                "example": {
                    "title": "Three methods after a 20% fall",
                    "body": (
                        "Start $1,000,000, withdraw $40,000; balance falls to $800,000. "
                        "Fixed-dollar: $40,000 (5%). 4%-of-balance: $32,000, an $8,000 cut. "
                        "Inflation-adjusted at 3%: $41,200 (about 5.2%)."
                    ),
                },
                "visualization": {
                    "kind": "bar",
                    "title": "Year-two withdrawal by method after a decline",
                    "description": (
                        "Bars on $800,000: $40,000 fixed, $32,000 percentage, $41,200 "
                        "inflation-adjusted."
                    ),
                    "alt_text": (
                        "$800,000 balance: fixed $40,000; 4%-of-balance $32,000; "
                        "inflation-adjusted $41,200."
                    ),
                },
                "experiment": {
                    "title": "Compare three methods",
                    "instructions": (
                        "Run each method under decline-recovery and flat scenarios."
                    ),
                    "inputs": [
                        {
                            "name": "starting_balance",
                            "label": "Starting balance",
                            "unit": "USD",
                            "default": 1000000,
                            "minimum": 0,
                            "maximum": 10000000,
                        },
                        {
                            "name": "initial_withdrawal",
                            "label": "Initial withdrawal",
                            "unit": "USD/year",
                            "default": 40000,
                            "minimum": 0,
                            "maximum": 400000,
                        },
                        {
                            "name": "inflation_rate",
                            "label": "Inflation rate",
                            "unit": "percent/year",
                            "default": 3,
                            "minimum": 0,
                            "maximum": 15,
                        },
                    ],
                    "observe": (
                        "Percentage spending absorbs shocks; inflation-adjusted leaves them to "
                        "balance."
                    ),
                },
                "connect": {
                    "prompt": "Prefer fluctuating spending, or possible depletion?",
                    "profile_concepts": [
                        "essential spending",
                        "discretionary spending",
                        "portfolio balance",
                    ],
                    "fallback": "Pick acceptable example year-two spending.",
                },
                "knowledge_checks": [
                    {
                        "question": "Percentage-of-balance withdrawals:",
                        "options": [
                            "Never mathematically exhaust portfolio; spending fluctuates",
                            "Stabilize spending perfectly",
                            "Ignore declines",
                            "Guarantee inflation protection",
                        ],
                        "correct_index": 0,
                        "explanation": (
                            "Always leaves something; dollars can fall sharply."
                        ),
                    },
                    {
                        "question": "Fixed $40,000 yearly, 3% inflation:",
                        "options": [
                            "Purchasing power constant",
                            "Rate falls",
                            "Taxes vanish",
                            "Purchasing power falls ~2.9% yearly",
                        ],
                        "correct_index": 3,
                        "explanation": (
                            "Each year buys 1/1.03 as much—about 2.9 percent less."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Methods allocate purchasing-power, stability, depletion risk.",
                    "why_it_matters": "Method matters as much as rate.",
                    "can_evaluate": "Compare methods; name each risk.",
                },
                "glossary_terms": ["Withdrawal rate", "Guardrails", "Portfolio depletion"],
                "source_ids": ["bengen-1994", "morningstar-safe-withdrawal"],
            },
            {
                "id": "dynamic-spending-guardrails",
                "title": "Dynamic spending and guardrails",
                "minutes": 9,
                "covers": ["Dynamic spending", "Guardrails"],
                "concept": (
                    "Dynamic spending adjusts withdrawals to portfolio performance. Guardrails "
                    "preset bounds around the initial rate: above the upper bound, trim spending "
                    "by a preset amount; below the lower bound, spending may rise. Jonathan "
                    "Guyton, William Klinger, and later research use variants. Adjustments are "
                    "typically modest and infrequent—small early corrections prevent large late "
                    "ones."
                ),
                "why_it_matters": (
                    "Real retirees adapt; planned adaptation is far less painful than forced "
                    "adaptation. Guardrails turn 'spend less if needed' into a pre-committed, "
                    "measurable rule you can actually follow."
                ),
                "example": {
                    "title": "Guardrail triggers a trim",
                    "body": (
                        "Start 4% ($40,000/$1,000,000); guardrails ±20%: act above 4.8%, below "
                        "3.2%. Balance $750,000, spending $41,200: about 5.5%, breaching upper "
                        "guardrail. Trim 10% to about $37,100. One common design, not a "
                        "prescription."
                    ),
                },
                "visualization": {
                    "kind": "gauge",
                    "title": "Current withdrawal rate against guardrails",
                    "description": (
                        "Scale 2–7%: 3.2% lower, 4% start, 4.8% upper, ~5.5% current. "
                        "Word-labeled zones."
                    ),
                    "alt_text": (
                        "Current ~5.5% exceeds 4.8% upper guardrail: trim triggered."
                    ),
                },
                "experiment": {
                    "title": "Flexible vs. fixed spending",
                    "instructions": (
                        "Compare rigid spending vs. guardrails after early decline."
                    ),
                    "inputs": [
                        {
                            "name": "starting_balance",
                            "label": "Starting balance",
                            "unit": "USD",
                            "default": 1000000,
                            "minimum": 0,
                            "maximum": 10000000,
                        },
                        {
                            "name": "initial_rate",
                            "label": "Initial withdrawal rate",
                            "unit": "percent",
                            "default": 4,
                            "minimum": 1,
                            "maximum": 10,
                        },
                        {
                            "name": "guardrail_width",
                            "label": "Guardrail width either side",
                            "unit": "percent",
                            "default": 20,
                            "minimum": 5,
                            "maximum": 50,
                        },
                        {
                            "name": "adjustment_size",
                            "label": "Spending adjustment when triggered",
                            "unit": "percent",
                            "default": 10,
                            "minimum": 1,
                            "maximum": 30,
                        },
                    ],
                    "observe": "Small trims can improve longevity odds; spending varies.",
                },
                "connect": {
                    "prompt": "What could you trim 10% for a year or two?",
                    "profile_concepts": [
                        "discretionary spending",
                        "essential spending",
                        "current withdrawal rate",
                    ],
                    "fallback": "Three trims totaling about $4,000?",
                },
                "knowledge_checks": [
                    {
                        "question": "Guardrails trigger when:",
                        "options": [
                            "Every January",
                            "Inflation is 3%",
                            "Neighbor retires",
                            "Current rate crosses preset bounds",
                        ],
                        "correct_index": 3,
                        "explanation": "Spending relative to remaining balance.",
                    },
                    {
                        "question": "Why trim small and early?",
                        "options": [
                            "Prevents larger cuts or depletion",
                            "Taxes require it",
                            "Raises returns",
                            "Guarantees success",
                        ],
                        "correct_index": 0,
                        "explanation": (
                            "Preserves capital for recovery; risk managed, not eliminated."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Guardrails preset adjustments by current rate.",
                    "why_it_matters": "Planned flexibility defends against depletion.",
                    "can_evaluate": "Set guardrails; state breach adjustments.",
                },
                "glossary_terms": ["Guardrails", "Withdrawal rate", "Discretionary expenses"],
                "source_ids": ["guyton-klinger-2006", "morningstar-safe-withdrawal"],
            },
            {
                "id": "sequence-risk-and-depletion",
                "title": "Sequence-of-returns risk and portfolio depletion",
                "minutes": 10,
                "covers": ["Sequence-of-returns risk", "Portfolio depletion"],
                "concept": (
                    "Sequence risk is poor returns early in retirement, when balances are "
                    "largest and withdrawals force selling at low prices, leaving fewer shares "
                    "for recovery. Identical average returns in different orders can yield very "
                    "different outcomes once withdrawals begin. Depletion is a zero balance "
                    "while spending needs remain, leaving only guaranteed income."
                ),
                "why_it_matters": (
                    "Averages do not pay bills; the actual sequence does. Early flexibility and "
                    "reserves therefore matter disproportionately, and average return alone "
                    "cannot judge retirement risk or spending safety."
                ),
                "example": {
                    "title": "Same returns, different order",
                    "body": (
                        "Start $1,000,000, withdraw $60,000 yearly for three years; returns "
                        "-20%, +10%, +30% in different orders. Bad-first: $740,000, $754,000, "
                        "about $920,000. Good-first (+30%, +10%, -20%): $1,240,000, $1,304,000, "
                        "about $983,000—roughly $63,000 apart, then compounding. Without "
                        "withdrawals, orders end identically."
                    ),
                },
                "visualization": {
                    "kind": "line",
                    "title": "Bad-first versus good-first return sequences",
                    "description": (
                        "Three years from $1,000,000, $60,000 withdrawals: bad-first ~$920,000, "
                        "good-first ~$983,000."
                    ),
                    "alt_text": (
                        "Same returns, different order, $60,000 yearly: bad-first ~$920,000, "
                        "good-first ~$983,000."
                    ),
                },
                "experiment": {
                    "title": "Early crash, then recovery",
                    "instructions": (
                        "Early major decline: compare fixed spending, trim, lower rate."
                    ),
                    "inputs": [
                        {
                            "name": "starting_balance",
                            "label": "Starting balance",
                            "unit": "USD",
                            "default": 1000000,
                            "minimum": 0,
                            "maximum": 10000000,
                        },
                        {
                            "name": "annual_withdrawal",
                            "label": "Annual withdrawal",
                            "unit": "USD/year",
                            "default": 50000,
                            "minimum": 0,
                            "maximum": 300000,
                        },
                        {
                            "name": "early_decline",
                            "label": "Early market decline",
                            "unit": "percent",
                            "default": 30,
                            "minimum": 0,
                            "maximum": 60,
                        },
                    ],
                    "observe": "Earlier declines damage identical withdrawals more.",
                },
                "connect": {
                    "prompt": "What would a 30% early decline force you to change?",
                    "profile_concepts": [
                        "portfolio balance",
                        "annual withdrawal",
                        "essential spending",
                        "cash reserves",
                    ],
                    "fallback": "Recompute with $40,000 withdrawals.",
                },
                "knowledge_checks": [
                    {
                        "question": "Sequence risk arises because:",
                        "options": [
                            "Averages are always wrong",
                            "Early-loss withdrawals sell more shares cheaply",
                            "Markets fall first",
                            "Inflation is constant",
                        ],
                        "correct_index": 1,
                        "explanation": (
                            "Withdrawals remove shares before recovery; without them, order is "
                            "irrelevant."
                        ),
                    },
                    {
                        "question": "Depletion means:",
                        "options": [
                            "Down year",
                            "Rebalancing",
                            "Zero balance, needs remain",
                            "Taking an RMD",
                        ],
                        "correct_index": 2,
                        "explanation": "Only guaranteed income remains.",
                    },
                ],
                "summary": {
                    "learned": "Order matters once withdrawing; early losses damage most.",
                    "why_it_matters": "Survive bad sequences, not just average well.",
                    "can_evaluate": "Stress-test early crashes; judge responses.",
                },
                "glossary_terms": ["Sequence-of-returns risk", "Portfolio depletion", "Volatility"],
                "source_ids": ["bengen-1994", "morningstar-safe-withdrawal"],
            },
            {
                "id": "cash-reserves-and-withdrawal-ordering",
                "title": "Cash reserves and withdrawal ordering",
                "minutes": 9,
                "covers": ["Cash reserves", "Withdrawal ordering"],
                "concept": (
                    "Cash reserves—often one to two years of withdrawals in cash-like "
                    "holdings—fund spending without forced selling in declines. Cost: lower "
                    "expected return, inflation erosion; larger is not automatically better. "
                    "Reserves are part of allocation: spending them first leaves the rest more "
                    "stock-heavy unless rebalanced. Withdrawal ordering selects taxable, "
                    "traditional, or Roth funds yearly. Taxable-first, then traditional, "
                    "preserving tax-free Roth longest, is a common heuristic; brackets, RMDs, "
                    "and other income can favor earlier traditional withdrawals in low-income "
                    "years, reducing later forced RMD income. Details come later."
                ),
                "why_it_matters": (
                    "Reserves buy time when sequence risk bites. Ordering sets taxable income, "
                    "affecting brackets and income-based Medicare premiums; equal spending can "
                    "incur very different tax bills overall."
                ),
                "example": {
                    "title": "Two years in reserve",
                    "body": (
                        "Withdraw $40,000 yearly: $80,000 cash, $920,000 invested. After a 25% "
                        "fall, reserves fund two years, avoiding selling about $40,000 yearly at "
                        "depressed prices. Cash at 2% with 3% inflation loses about 1% "
                        "purchasing power yearly—roughly $800. The insurance cost."
                    ),
                },
                "visualization": {
                    "kind": "stacked_bar",
                    "title": "Reserve plus invested portfolio",
                    "description": (
                        "Stacked $1,000,000: $80,000 reserve (two years), $920,000 invested."
                    ),
                    "alt_text": (
                        "$80,000 of $1,000,000 covers two $40,000 years; $920,000 invested."
                    ),
                },
                "experiment": {
                    "title": "Reserve size vs. drag",
                    "instructions": (
                        "Vary reserves, zero to five years; compare crash benefit, cash drag."
                    ),
                    "inputs": [
                        {
                            "name": "annual_withdrawal",
                            "label": "Annual withdrawal from investments",
                            "unit": "USD/year",
                            "default": 40000,
                            "minimum": 0,
                            "maximum": 300000,
                        },
                        {
                            "name": "reserve_years",
                            "label": "Years of withdrawals in reserve",
                            "unit": "years",
                            "default": 2,
                            "minimum": 0,
                            "maximum": 5,
                        },
                        {
                            "name": "cash_return",
                            "label": "Cash return",
                            "unit": "percent/year",
                            "default": 2,
                            "minimum": 0,
                            "maximum": 10,
                        },
                    ],
                    "observe": "Reserves help early declines; cost most in calm periods.",
                },
                "connect": {
                    "prompt": "How many withdrawal years does your cash cover? Account order?",
                    "profile_concepts": [
                        "cash reserves",
                        "annual withdrawal",
                        "balances by account type",
                    ],
                    "fallback": "One, two, or three years, using $80,000?",
                },
                "knowledge_checks": [
                    {
                        "question": "Cash reserves mainly:",
                        "options": [
                            "Fund decline spending without forced selling",
                            "Maximize return",
                            "Avoid all taxes",
                            "Replace guaranteed income",
                        ],
                        "correct_index": 0,
                        "explanation": "Buy time; cost is return and inflation erosion.",
                    },
                    {
                        "question": "Ordering matters because:",
                        "options": [
                            "Alphabetical emptying required",
                            "Roth is always taxable",
                            "Source sets taxable income, flexibility",
                            "No effect",
                        ],
                        "correct_index": 2,
                        "explanation": (
                            "Tax treatment differs; affects RMDs, lifetime tax."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Reserves buffer sequence risk; ordering shapes taxes.",
                    "why_it_matters": "Both make uncertainty manageable.",
                    "can_evaluate": "Size reserves; explain account tax effects.",
                },
                "glossary_terms": [
                    "Cash reserve",
                    "Withdrawal ordering",
                    "Sequence-of-returns risk",
                    "Required minimum distribution (RMD)",
                ],
                "source_ids": [
                    "irs-traditional-roth-iras",
                    "irs-rmd",
                    "morningstar-safe-withdrawal",
                ],
            },
        ],
    },
]

GLOSSARY = [
    {
        "term": "Asset",
        "definition": "Something owned with value: home, savings, investments.",
        "module_numbers": [1],
    },
    {
        "term": "Asset allocation",
        "definition": "Target mix of stocks, bonds, cash.",
        "module_numbers": [3],
    },
    {
        "term": "Bond",
        "definition": (
            "Government/company loan paying interest, principal at maturity if issuer can pay."
        ),
        "module_numbers": [3],
    },
    {
        "term": "Capital gain",
        "definition": (
            "Profit above cost basis on sale; generally taxed, preferential rates if held over a "
            "year."
        ),
        "module_numbers": [1, 3],
    },
    {
        "term": "Cash flow",
        "definition": "Inflows minus outflows over a period.",
        "module_numbers": [1, 2],
    },
    {
        "term": "Cash reserve",
        "definition": "Cash for near-term spending, avoiding investment sales.",
        "module_numbers": [5],
    },
    {
        "term": "Compound growth",
        "definition": (
            "Earnings earning returns, accelerating growth; inflation compounds similarly."
        ),
        "module_numbers": [3, 4],
    },
    {
        "term": "Consumer Price Index (CPI)",
        "definition": "Bureau of Labor Statistics index of goods/services basket price changes.",
        "module_numbers": [4],
    },
    {
        "term": "Cost-of-living adjustment (COLA)",
        "definition": "Periodic benefit increase, e.g. Social Security, offsetting inflation.",
        "module_numbers": [1, 2, 4],
    },
    {
        "term": "Discretionary expenses",
        "definition": "Reducible/postponable spending: travel, dining out.",
        "module_numbers": [2, 5],
    },
    {
        "term": "Diversification",
        "definition": "Spreading holdings so no single failure dominates.",
        "module_numbers": [3],
    },
    {
        "term": "Dividend",
        "definition": "Shareholder payment from earnings; not guaranteed.",
        "module_numbers": [2, 3],
    },
    {
        "term": "Essential expenses",
        "definition": "Must-cover spending: housing, food, insurance, healthcare, taxes.",
        "module_numbers": [2],
    },
    {
        "term": "Exchange-traded fund (ETF)",
        "definition": "Investment basket traded on an exchange intraday.",
        "module_numbers": [3],
    },
    {
        "term": "Expense ratio",
        "definition": "Fund annual operating cost, percentage of assets, deducted from returns.",
        "module_numbers": [3],
    },
    {
        "term": "Gross income",
        "definition": "Income before taxes/deductions.",
        "module_numbers": [2],
    },
    {
        "term": "Guaranteed income",
        "definition": "Rule-set, non-market income: Social Security, pensions.",
        "module_numbers": [1, 2],
    },
    {
        "term": "Guardrails",
        "definition": "Preset withdrawal-rate bounds triggering modest spending adjustments.",
        "module_numbers": [5],
    },
    {
        "term": "Home equity",
        "definition": "Home value minus debt against it, before selling costs.",
        "module_numbers": [1],
    },
    {
        "term": "Income gap",
        "definition": "Spending minus reliable income; remainder investments must supply.",
        "module_numbers": [2],
    },
    {
        "term": "Index fund",
        "definition": "Fund tracking a market index, not selecting securities.",
        "module_numbers": [3],
    },
    {
        "term": "Inflation",
        "definition": "General price rise reducing purchasing power.",
        "module_numbers": [4],
    },
    {
        "term": "Interest",
        "definition": "Payment for lending, to bondholders/savers.",
        "module_numbers": [2, 3],
    },
    {
        "term": "Investable assets",
        "definition": "Spendable account assets, excluding home/belongings.",
        "module_numbers": [1],
    },
    {
        "term": "Liability",
        "definition": "Amount owed: mortgage, car loan, card balance.",
        "module_numbers": [1],
    },
    {
        "term": "Liquid asset",
        "definition": "Quickly convertible to cash at predictable value, e.g. savings.",
        "module_numbers": [1],
    },
    {
        "term": "Mutual fund",
        "definition": "Pooled investments, priced daily, bought/sold through fund.",
        "module_numbers": [3],
    },
    {
        "term": "Net income",
        "definition": "After-tax/deduction income available to spend.",
        "module_numbers": [2],
    },
    {
        "term": "Net worth",
        "definition": "Assets minus liabilities at a point in time.",
        "module_numbers": [1],
    },
    {
        "term": "Ordinary income",
        "definition": "Income at regular tax rates, incl. most traditional withdrawals/pensions.",
        "module_numbers": [1, 2],
    },
    {
        "term": "Pension",
        "definition": "Monthly former-employer payment, under plan terms.",
        "module_numbers": [1, 4],
    },
    {
        "term": "Portfolio depletion",
        "definition": "Portfolio exhausted; only guaranteed income remains.",
        "module_numbers": [5],
    },
    {
        "term": "Purchasing power",
        "definition": "What money buys; real value after inflation.",
        "module_numbers": [4],
    },
    {
        "term": "Real return",
        "definition": "After-inflation return; approx. nominal minus inflation.",
        "module_numbers": [3, 4],
    },
    {
        "term": "Rebalancing",
        "definition": "Restoring target allocation: trim gains, add to laggards.",
        "module_numbers": [3],
    },
    {
        "term": "Required minimum distribution (RMD)",
        "definition": (
            "Minimum annual withdrawal from most traditional accounts after specified age (73/75 "
            "by birth year, current law)."
        ),
        "module_numbers": [2, 5],
    },
    {
        "term": "Roth IRA",
        "definition": (
            "Individual Retirement Account, after-tax funded; qualified retirement withdrawals "
            "tax-free, no lifetime owner RMDs."
        ),
        "module_numbers": [1, 2],
    },
    {
        "term": "Sequence-of-returns risk",
        "definition": (
            "Poor early-retirement returns plus withdrawals permanently impairing portfolio."
        ),
        "module_numbers": [3, 5],
    },
    {"term": "Stock", "definition": "Ownership share in a company.", "module_numbers": [3]},
    {
        "term": "Taxable brokerage account",
        "definition": (
            "Account without retirement tax wrapper; earnings generally taxed as received, gains "
            "on sale."
        ),
        "module_numbers": [1],
    },
    {
        "term": "Traditional IRA",
        "definition": (
            "Individual Retirement Account; possibly deductible contributions, tax-deferred "
            "growth, withdrawals taxed as ordinary income."
        ),
        "module_numbers": [1, 2],
    },
    {
        "term": "Variable income",
        "definition": "Market/choice-dependent income: dividends, portfolio withdrawals.",
        "module_numbers": [1],
    },
    {
        "term": "Volatility",
        "definition": "Width of return swings around average; common risk measure.",
        "module_numbers": [3, 5],
    },
    {
        "term": "Withdrawal",
        "definition": "Investments taken to spend, from earnings/sales/both.",
        "module_numbers": [2, 5],
    },
    {
        "term": "Withdrawal ordering",
        "definition": "Annual choice of account type to draw from; tax consequences follow.",
        "module_numbers": [5],
    },
    {
        "term": "Withdrawal rate",
        "definition": (
            "Withdrawal divided by portfolio value; initial: first-year withdrawal/starting "
            "balance."
        ),
        "module_numbers": [5],
    },
]

SOURCES = [
    {
        "id": "irs-traditional-roth-iras",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Traditional and Roth IRAs",
        "url": "https://www.irs.gov/retirement-plans/traditional-and-roth-iras",
        "applies": "Tax year 2026 structure; periodically adjusted limits: see IRS.",
    },
    {
        "id": "irs-rmd",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Required minimum distributions",
        "url": "https://www.irs.gov/retirement-plans/required-minimum-distributions",
        "applies": "Tax year 2026 law: age 73 if born 1951-1959, 75 if born 1960+.",
    },
    {
        "id": "irs-capital-gains",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Topic No. 409, Capital gains and losses",
        "url": "https://www.irs.gov/taxtopics/tc409",
        "applies": "Tax year 2026; rates/thresholds vary by income/filing status.",
    },
    {
        "id": "irs-social-security-taxation",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Topic No. 423, Social Security and equivalent railroad retirement benefits",
        "url": "https://www.irs.gov/taxtopics/tc423",
        "applies": "Tax year 2026; up to 85% taxable, by combined income.",
    },
    {
        "id": "ssa-retirement-benefits",
        "publisher": "Social Security Administration (SSA)",
        "title": "Retirement benefits",
        "url": "https://www.ssa.gov/benefits/retirement/",
        "applies": "2026 rules; amounts vary by earnings record/claiming age.",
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
        "id": "sec-investor-basics",
        "publisher": "U.S. Securities and Exchange Commission (SEC), Investor.gov",
        "title": "Introduction to investing",
        "url": "https://www.investor.gov/introduction-investing",
        "applies": "General investor education (2026).",
    },
    {
        "id": "sec-funds-etfs",
        "publisher": "U.S. Securities and Exchange Commission (SEC), Investor.gov",
        "title": "Mutual funds and exchange-traded funds (ETFs)",
        "url": "https://www.investor.gov/introduction-investing/"
        "investing-basics/investment-products/"
        "mutual-funds-and-exchange-traded-funds-etfs",
        "applies": "General investor education (2026).",
    },
    {
        "id": "sec-diversification-allocation",
        "publisher": "U.S. Securities and Exchange Commission (SEC), Investor.gov",
        "title": "Asset allocation and diversification",
        "url": "https://www.investor.gov/introduction-investing/getting-started/asset-allocation",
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
        "id": "federal-reserve-inflation",
        "publisher": "Board of Governors of the Federal Reserve System",
        "title": "What is inflation and how does the Federal Reserve evaluate changes in the rate "
        "of inflation?",
        "url": "https://www.federalreserve.gov/faqs/economy_14400.htm",
        "applies": "2026 explanation, incl. 2% longer-run inflation goal.",
    },
    {
        "id": "cms-healthcare-spending",
        "publisher": "Centers for Medicare & Medicaid Services (CMS)",
        "title": "National health expenditure data",
        "url": "https://www.cms.gov/data-research/"
        "statistics-trends-and-reports/national-health-expenditure-data",
        "applies": "Historical spending through latest CMS release; not household forecast.",
    },
    {
        "id": "fdic-deposit-insurance",
        "publisher": "Federal Deposit Insurance Corporation (FDIC)",
        "title": "Deposit insurance",
        "url": "https://www.fdic.gov/resources/deposit-insurance",
        "applies": "2026: generally $250,000 per depositor, insured bank, ownership category.",
    },
    {
        "id": "cfpb-net-worth",
        "publisher": "Consumer Financial Protection Bureau (CFPB)",
        "title": "Tools and resources for managing money and debt",
        "url": "https://www.consumerfinance.gov/consumer-tools/",
        "applies": "General consumer education (2026).",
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
        "updated "
        "later)",
        "url": "https://www.aaii.com/journal",
        "applies": (
            "Historical U.S. portfolio success-rate study; past performance ≠ future results."
        ),
    },
    {
        "id": "guyton-klinger-2006",
        "publisher": "Journal of Financial Planning (Guyton and Klinger)",
        "title": "Decision rules and maximum initial withdrawal rates (2006)",
        "url": "https://www.financialplanningassociation.org/sites/default/files/2020-05/5%20Decision%20Rules%20and%20Maximum%20Initial%20Withdrawal%20Rates.pdf",
        "applies": (
                   "Monte Carlo dynamic-withdrawal research; capital-preservation/prosperity "
                   "guardrails trigger 10% adjustments if current rate deviates >20% from "
                   "initial."
                   ),
    },
    {
        "id": "morningstar-safe-withdrawal",
        "publisher": "Morningstar",
        "title": "State of retirement income: safe withdrawal rate research",
        "url": "https://assets.contentstack.io/v3/assets/blt9415ea4cc4157833/bltb73b87c5d0c70ead/The_State_of_Retirement_Income_2025.pdf",
        "applies": (
                   "2025 edition (Sep 30, 2025 data): 3.9% base-case starting rate, 30 years, "
                   "90% modeled success, forward-looking assumptions; varies yearly, not "
                   "guarantee."
                   ),
    },
]
