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
    "Education only. This material teaches general principles; it is not "
    "individualized financial, tax, or legal advice. Tax and benefit rules "
    "change over time and depend on your situation, so check the cited "
    "authoritative source (and its tax year) before acting."
)

TAX_YEAR_NOTE = (
    "Unless a lesson says otherwise, tax descriptions describe the structure "
    "of the rules in effect for tax year 2026. Amounts that are adjusted "
    "annually (brackets, deductions, contribution limits) are not quoted as "
    "fixed numbers here; the cited IRS pages carry the current-year figures."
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
        "tagline": "What you own, what you owe, and what can actually fund retirement.",
        "learning_outcome": (
            "You understand what you own, where your money is held, and which "
            "resources are available to fund retirement."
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
                    "Net worth is everything you own (your assets) minus "
                    "everything you owe (your liabilities), measured at one "
                    "moment. Some assets are liquid, meaning you can turn them "
                    "into spendable cash quickly at a predictable value, like a "
                    "savings account. Others are illiquid, like a house, which "
                    "takes time to sell and has selling costs. Your investable "
                    "assets are the part of your wealth held in accounts you "
                    "can draw on for spending; that is usually smaller than "
                    "total net worth because it excludes your home and "
                    "belongings."
                ),
                "why_it_matters": (
                    "Retirement spending is funded mainly by investable assets "
                    "and income, not by total net worth. Two households with the "
                    "same net worth can have very different ability to pay "
                    "monthly bills if one holds most of its wealth in a house "
                    "and the other in accounts."
                ),
                "example": {
                    "title": "One household, two different numbers",
                    "body": (
                        "A couple owns a $500,000 home, $700,000 in investment "
                        "and retirement accounts, and $50,000 in savings: "
                        "$1,250,000 of assets. They owe $200,000 on the "
                        "mortgage and $10,000 on a car loan. Net worth is "
                        "$1,250,000 minus $210,000, or $1,040,000. But their "
                        "investable assets are $750,000 (the accounts plus "
                        "savings), and that is the pool withdrawals can come "
                        "from without selling the home."
                    ),
                },
                "visualization": {
                    "kind": "bar",
                    "title": "Assets, debts, and what is left",
                    "description": (
                        "Three labeled bars: assets of $1,250,000, liabilities "
                        "of $210,000, and net worth of $1,040,000, with the "
                        "$750,000 investable portion marked inside the assets bar."
                    ),
                    "alt_text": (
                        "Assets total $1,250,000, of which $750,000 is "
                        "investable. Liabilities total $210,000. Net worth, "
                        "assets minus liabilities, is $1,040,000."
                    ),
                },
                "experiment": {
                    "title": "Categorize a household",
                    "instructions": (
                        "Sort each item of a hypothetical household (home, "
                        "savings, IRA, mortgage, car, credit-card balance) into "
                        "liquid asset, illiquid asset, or liability, then change "
                        "the amounts and watch net worth and investable assets "
                        "move separately."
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
                        "Raising the home value raises net worth but does not "
                        "raise the money available for monthly spending."
                    ),
                },
                "connect": {
                    "prompt": (
                        "Look at your own accounts the same way: which of your "
                        "assets are investable, which are illiquid, and what do "
                        "you owe against them?"
                    ),
                    "profile_concepts": [
                        "account balances by type",
                        "home value",
                        "mortgage and other debts",
                    ],
                    "fallback": "Use the hypothetical household above and categorize each item "
                    "yourself.",
                },
                "knowledge_checks": [
                    {
                        "question": "A household has $1,040,000 of net worth, including a $500,000 "
                        "home with a $200,000 mortgage. Which figure best describes the "
                        "pool retirement withdrawals can come from?",
                        "options": [
                                       "Total net worth, $1,040,000",
                                       "Home equity, $300,000",
                                       "Investable assets, about $750,000",
                                       "Total assets, $1,250,000",
                                   ],
                        "correct_index": 2,
                        "explanation": (
                            "Withdrawals come from accounts and savings, the "
                            "investable assets. Net worth includes home equity, "
                            "which cannot be spent without selling or borrowing, "
                            "and total assets ignore debts entirely."
                        ),
                    },
                    {
                        "question": "Which of these is the most liquid asset?",
                        "options": [
                                       "A savings account",
                                       "A house",
                                       "A collectible car",
                                       "Land",
                                   ],
                        "correct_index": 0,
                        "explanation": (
                            "A savings account converts to cash immediately at a "
                            "known value. Houses, land, and collectibles take "
                            "time to sell, cost money to sell, and may not fetch "
                            "the expected price."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Net worth is assets minus liabilities; investable assets are the "
                    "spendable subset.",
                    "why_it_matters": "Spending plans built on total net worth overstate what you "
                    "can actually draw on.",
                    "can_evaluate": "You can categorize any account or debt and say whether it can "
                    "fund retirement spending.",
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
                    "Net worth is a snapshot; cash flow is a movie. Cash flow is "
                    "the money coming in and going out over a period, usually a "
                    "month or a year. A savings account is where cash waits: it "
                    "is liquid and its balance does not swing with markets, but "
                    "it typically earns a modest interest rate, so it is a "
                    "parking place for near-term spending rather than a growth "
                    "engine."
                ),
                "why_it_matters": (
                    "A retiree can be wealthy on paper and still feel squeezed "
                    "if monthly outflows exceed inflows, or comfortable month "
                    "to month while slowly drawing down assets. Managing "
                    "retirement means watching both the snapshot and the flow."
                ),
                "example": {
                    "title": "Comfortable flow, shrinking snapshot",
                    "body": (
                        "A retiree receives $4,500 a month from Social Security "
                        "and a pension and spends $5,500, covering the $1,000 "
                        "gap from savings. Cash flow feels fine, but the "
                        "snapshot changes: $12,000 a year leaves savings, so a "
                        "$60,000 savings balance would be exhausted in about "
                        "five years if nothing else changed, ignoring interest."
                    ),
                },
                "visualization": {
                    "kind": "line",
                    "title": "Savings balance under a steady monthly gap",
                    "description": (
                        "A line starting at $60,000 and falling by $12,000 a "
                        "year, reaching zero after five years, with each year's "
                        "balance labeled."
                    ),
                    "alt_text": (
                        "Savings fall from $60,000 to $48,000, $36,000, "
                        "$24,000, $12,000, and $0 over five years when $1,000 a "
                        "month is withdrawn and no interest is earned."
                    ),
                },
                "experiment": {
                    "title": "How long does the cushion last?",
                    "instructions": (
                        "Set a savings balance and a monthly gap between income "
                        "and spending, then vary each and see how many months "
                        "the cushion covers."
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
                    "observe": "Doubling the monthly gap halves how long the same savings last.",
                },
                "connect": {
                    "prompt": "Compare your monthly income with your monthly spending, and note "
                    "how "
                    "many months your savings could cover any gap.",
                    "profile_concepts": [
                        "monthly income",
                        "monthly spending",
                        "cash savings balance",
                    ],
                    "fallback": "Use the $4,500 income, $5,500 spending example and change one "
                    "number at a time.",
                },
                "knowledge_checks": [
                    {
                        "question": "Which statement is true?",
                        "options": [
                                       "Net worth and cash flow measure the same thing",
                                       "A high net worth guarantees positive monthly cash flow",
                                       "Cash flow only matters before retirement",
                                       "Net worth is a snapshot; cash flow is movement over time",
                                   ],
                        "correct_index": 3,
                        "explanation": (
                            "Net worth is measured at a moment; cash flow is "
                            "inflows minus outflows over a period. Wealth held in "
                            "a home does not by itself pay monthly bills."
                        ),
                    },
                    {
                        "question": "What is the main job of a savings account in retirement?",
                        "options": [
                                       "Maximize long-term growth",
                                       "Hold liquid cash for near-term spending and surprises",
                                       "Avoid all taxes",
                                       "Replace Social Security",
                                   ],
                        "correct_index": 1,
                        "explanation": (
                            "Savings accounts offer liquidity and stability for "
                            "money needed soon. Their modest interest usually "
                            "makes them a poor long-term growth vehicle, and "
                            "interest is generally taxable."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Net worth is the snapshot; cash flow is the movement; savings is "
                    "the liquid buffer between them.",
                    "why_it_matters": "Retirement problems often show up first as a cash-flow gap, "
                    "not a net-worth problem.",
                    "can_evaluate": "You can state your monthly gap or surplus and how long your "
                    "savings cushion covers it.",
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
                    (
                    (
                    'Retirement money usually sits in three kinds of accounts, distinguished by '
                    'when tax is paid. In a traditional account (a traditional Individual '
                    'Retirement Account, or IRA, or a 401(k) workplace plan) contributions often '
                    'reduced tax when made, growth is not taxed each year, and withdrawals are '
                    'taxed as ordinary income. In a Roth account, contributions were made with '
                    'after-tax money, growth is not taxed each year, and qualified withdrawals in '
                    'retirement are tax-free. In a taxable brokerage account there is no special '
                    'retirement wrapper: dividends and interest are generally taxed in the year '
                    'received, and selling an investment for more than you paid creates a capital '
                    'gain, which may be taxed at special rates if you held it more than a year. '
                    'Qualified Roth treatment generally requires the five-year rule plus age 59 '
                    'and a half or another qualifying condition, and traditional IRA deductions '
                    'can be limited by income and workplace-plan coverage. Qualified Roth '
                    'treatment generally requires the five-year rule plus age 59 and a half or '
                    'another qualifying condition, and traditional IRA deductions can be limited '
                    'by income and workplace-plan coverage.'
                    )
                    )
                ),
                "why_it_matters": (
                    "A dollar in each account is not worth the same after tax. "
                    "Which account you withdraw from changes your tax bill, "
                    "your taxable income, and sometimes income-based costs such "
                    "as Medicare premiums, so account location is a spending "
                    "decision, not just paperwork."
                ),
                "example": {
                    "title": "The same $10,000 withdrawal, three tax results",
                    "body": (
                        "Suppose, purely for illustration, a 15 percent "
                        "marginal tax rate on ordinary income. Withdrawing "
                        "$10,000 from a traditional IRA adds $10,000 to taxable "
                        "income and about $1,500 of tax, leaving $8,500 to "
                        "spend. A qualified $10,000 Roth withdrawal adds no "
                        "taxable income. Selling $10,000 of a brokerage holding "
                        "that cost $7,000 creates a $3,000 capital gain; only "
                        "the gain is taxed, not the full $10,000. Actual rates "
                        "depend on your income and the tax year; see the IRS "
                        "sources."
                    ),
                },
                "visualization": {
                    "kind": "bar",
                    "title": "After-tax value of a $10,000 withdrawal by account",
                    "description": (
                        "Three labeled bars showing $8,500 kept from the "
                        "traditional withdrawal at the illustrative rate, "
                        "$10,000 from the qualified Roth withdrawal, and the "
                        "brokerage sale taxed only on its $3,000 gain."
                    ),
                    "alt_text": (
                        "At an illustrative 15 percent rate, a $10,000 "
                        "traditional withdrawal leaves $8,500 after tax, a "
                        "qualified Roth withdrawal leaves the full $10,000, and "
                        "a brokerage sale is taxed only on the $3,000 gain "
                        "above its $7,000 cost."
                    ),
                },
                "experiment": {
                    "title": "Compare account balances after tax",
                    "instructions": (
                        "Enter hypothetical traditional, Roth, and brokerage "
                        "balances and an illustrative tax rate, then see how "
                        "the after-tax total differs from the headline total."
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
                        "The traditional balance carries an embedded future tax "
                        "bill; the Roth balance does not, if withdrawals are qualified."
                    ),
                },
                "connect": {
                    "prompt": "List your balances by account type and estimate what share of your "
                    "investable assets is pre-tax, Roth, and taxable.",
                    "profile_concepts": [
                        "traditional account balance",
                        "Roth account balance",
                        "taxable brokerage balance",
                    ],
                    "fallback": "Use the $500,000 / $150,000 / $100,000 example household.",
                },
                "knowledge_checks": [
                    {
                        "question": "Why is $100,000 in a Roth IRA usually worth more after tax "
                        "than $100,000 in a traditional IRA?",
                        "options": [
                                       "Qualified Roth withdrawals are tax-free, while traditional withdrawals are taxed as ordinary income",
                                       "Roth accounts always earn higher returns",
                                       "Traditional accounts cannot hold investments",
                                       "Roth accounts are insured against market losses",
                                   ],
                        "correct_index": 0,
                        "explanation": (
                            "The investments inside can be identical; the "
                            "difference is tax timing. Traditional withdrawals "
                            "are taxed, so part of that balance is effectively "
                            "owed in future tax."
                        ),
                    },
                    {
                        "question": "You sell a brokerage holding for $10,000 that cost you "
                        "$7,000. "
                        "What amount is generally subject to capital-gains tax?",
                        "options": [
                                       "The full $10,000",
                                       "Nothing",
                                       "The $3,000 gain",
                                       "The $7,000 cost",
                                   ],
                        "correct_index": 2,
                        "explanation": (
                            "Capital-gains tax applies to the profit, sale price "
                            "minus cost basis, not to the return of your own "
                            "money. The rate depends on how long you held it and "
                            "on your income."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Traditional, Roth, and taxable accounts differ in when tax is "
                    "paid, "
                    "so equal balances have unequal after-tax value.",
                    "why_it_matters": "Withdrawal choices among accounts change taxes and taxable "
                    "income every year of retirement.",
                    "can_evaluate": "You can classify each of your accounts and explain the tax "
                    "consequence of withdrawing from it.",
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
                    (
                    'Some retirement income is promised rather than drawn from markets. Social '
                    'Security pays a monthly benefit based on your earnings record and claiming '
                    'age, generally adjusted for inflation through a cost-of-living adjustment '
                    '(COLA). A pension is a monthly payment from a former employer, sometimes '
                    'with its own COLA and survivor options. Income like these is often called '
                    'guaranteed income because the amount does not depend on market returns, '
                    'though rules and plan terms still matter. Variable income, such as portfolio '
                    'withdrawals, rises and falls with markets and your choices. Home equity is '
                    "your home's value minus what you owe on it; it is wealth, but it only "
                    'becomes spendable by selling or borrowing, each with costs and risks; '
                    'guaranteed also does not mean inflation-proof unless a COLA applies.'
                    )
                ),
                "why_it_matters": (
                    "The more of your essential spending that guaranteed income "
                    "covers, the less your lifestyle depends on markets. "
                    "Knowing which income is promised, which is variable, and "
                    "how much wealth is locked in home equity frames every "
                    "later decision about withdrawals and risk."
                ),
                "example": {
                    "title": "Two retirees, same spending, different security",
                    "body": (
                        "Both spend $60,000 a year. Retiree A receives $36,000 "
                        "from Social Security and $12,000 from a pension, so "
                        "only $12,000 must come from investments. Retiree B "
                        "receives $24,000 from Social Security and no pension, "
                        "so $36,000 must come from investments. A market "
                        "decline threatens B's spending three times as much, "
                        "even if their portfolios are the same size."
                    ),
                },
                "visualization": {
                    "kind": "stacked_bar",
                    "title": "Who funds $60,000 of spending?",
                    "description": (
                        "Two stacked bars, each totaling $60,000, segmented and "
                        "labeled by Social Security, pension, and investment "
                        "withdrawals for retirees A and B."
                    ),
                    "alt_text": (
                        "Retiree A's $60,000 is $36,000 Social Security, "
                        "$12,000 pension, and $12,000 withdrawals. Retiree B's "
                        "$60,000 is $24,000 Social Security and $36,000 "
                        "withdrawals, with no pension."
                    ),
                },
                "experiment": {
                    "title": "How much spending must markets fund?",
                    "instructions": (
                        "Enter annual spending, Social Security, and pension "
                        "income; the remainder is what investments must supply. "
                        "Try removing the pension."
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
                    "observe": "Every dollar of guaranteed income is a dollar the portfolio does "
                    "not have to provide in a bad market year.",
                },
                "connect": {
                    "prompt": "Add up your guaranteed income and compare it with your essential "
                    "spending; note your home equity separately from investable assets.",
                    "profile_concepts": [
                        "Social Security benefit",
                        "pension income",
                        "home value",
                        "mortgage balance",
                    ],
                    "fallback": "Use retirees A and B above and decide which one your situation "
                    "resembles.",
                },
                "knowledge_checks": [
                    {
                        "question": "What makes Social Security and most pensions 'guaranteed' "
                        "income in this lesson's sense?",
                        "options": [
                                       "They can never change under any circumstances",
                                       "The payment does not depend on market returns",
                                       "They are tax-free",
                                       "They increase with stock prices",
                                   ],
                        "correct_index": 1,
                        "explanation": (
                            "The payment follows program or plan rules rather "
                            "than market performance. That is not the same as "
                            "unchangeable or tax-free: benefits can be partly "
                            "taxable and rules can be amended."
                        ),
                    },
                    {
                        "question": "Your home is worth $500,000 and you owe $200,000 on the "
                        "mortgage. Your home equity is:",
                        "options": [
                                       "$500,000",
                                       "$200,000",
                                       "$700,000",
                                       "$300,000",
                                   ],
                        "correct_index": 3,
                        "explanation": "Home equity is value minus debt: $500,000 minus $200,000 "
                        "equals $300,000, before selling costs.",
                    },
                ],
                "summary": {
                    "learned": "Guaranteed income comes from promises (Social Security, pensions); "
                    "variable income comes from markets; home equity is illiquid wealth.",
                    "why_it_matters": "The guaranteed share of your spending determines how "
                    "exposed "
                    "your lifestyle is to market declines.",
                    "can_evaluate": "You can state how much of your spending guaranteed income "
                    "covers and how much markets must fund.",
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
        "tagline": "Where the money to live on comes from, month by month.",
        "learning_outcome": "You understand how your retirement lifestyle is funded.",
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
                    "Retirement income typically comes from four sources. "
                    "Social Security and pensions pay monthly amounts set by "
                    "program or plan rules. Investments produce interest (paid "
                    "by bonds and cash) and dividends (paid by some stocks and "
                    "funds), which you can spend or reinvest. Investment "
                    "withdrawals are different: you sell some of what you own "
                    "and spend the proceeds, so withdrawals convert assets "
                    "into cash flow rather than being earnings on assets."
                ),
                "why_it_matters": (
                    "Confusing earnings with withdrawals hides how fast a "
                    "portfolio is being spent. A retiree who spends only "
                    "dividends and interest may be too cautious or, if yields "
                    "are high because prices fell, not cautious enough. Total "
                    "spending relative to the whole portfolio is what matters, "
                    "which Module 5 develops."
                ),
                "example": {
                    "title": "A $75,000 lifestyle, four funding sources",
                    "body": (
                        "Annual expenses are $75,000. Social Security provides "
                        "$30,000, a pension $15,000, and dividends and interest "
                        "$6,000. The remaining $24,000 comes from selling "
                        "investments. Total investment withdrawals are $30,000 "
                        "if the dividends and interest are spent rather than "
                        "reinvested: $6,000 of earnings plus $24,000 of sales."
                    ),
                },
                "visualization": {
                    "kind": "stacked_bar",
                    "title": "Funding $75,000 of annual expenses",
                    "description": (
                        "One stacked bar totaling $75,000 with labeled segments: "
                        "Social Security $30,000, pension $15,000, interest and "
                        "dividends $6,000, and investment sales $24,000."
                    ),
                    "alt_text": (
                        "Of $75,000 in expenses, Social Security covers "
                        "$30,000, a pension $15,000, interest and dividends "
                        "$6,000, and selling investments $24,000."
                    ),
                },
                "experiment": {
                    "title": "Build a retirement income statement",
                    "instructions": (
                        "Enter annual expenses and each income source; the "
                        "exercise computes the investment withdrawals required "
                        "to close the gap. Change one input at a time."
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
                    "observe": "Required withdrawals fall dollar for dollar as guaranteed income "
                    "rises, and rise dollar for dollar with expenses.",
                },
                "connect": {
                    "prompt": "Build the same statement from your own income sources and spending, "
                    "and identify which source you control most directly.",
                    "profile_concepts": [
                        "annual spending",
                        "Social Security benefit",
                        "pension income",
                        "portfolio balance",
                    ],
                    "fallback": "Use the $75,000 example and reduce Social Security by $5,000 to "
                    "see the effect on required withdrawals.",
                },
                "knowledge_checks": [
                    {
                        "question": "Expenses are $75,000, Social Security is $30,000, and a "
                        "pension is $15,000. Ignoring taxes, how much must investments "
                        "provide?",
                        "options": [
                                       "$15,000",
                                       "$45,000",
                                       "$75,000",
                                       "$30,000",
                                   ],
                        "correct_index": 3,
                        "explanation": "$75,000 minus $30,000 minus $15,000 leaves a $30,000 gap "
                        "for investments, whether from earnings, sales, or both.",
                    },
                    {
                        "question": "Which statement about dividends is correct?",
                        "options": [
                                       "Spending dividends never reduces your portfolio",
                                       "Dividends are earnings paid out; spending them is part of total withdrawals",
                                       "Dividends are guaranteed by the government",
                                       "Only retirees receive dividends",
                                   ],
                        "correct_index": 1,
                        "explanation": (
                            "A dividend moves value from the investment to cash. "
                            "Spending it rather than reinvesting it is a "
                            "withdrawal in economic terms, even though nothing "
                            "was sold."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Income comes from Social Security, pensions, investment earnings, "
                    "and sales of investments; the last two together are withdrawals.",
                    "why_it_matters": "Your required withdrawal is the gap between spending and "
                    "guaranteed income, and it drives portfolio longevity.",
                    "can_evaluate": "You can build an income statement and state the withdrawal "
                    "your lifestyle requires.",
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
                    "Gross income is what arrives before taxes and other "
                    "deductions; net income is what is left to spend. A "
                    "traditional IRA withdrawal, pension, and part of Social "
                    "Security may all be taxable, so gross and net can differ "
                    "substantially. Separately, fixed income in the everyday "
                    "sense means payments that do not change with markets, "
                    "such as a pension without a cost-of-living adjustment; "
                    "variable income moves, such as dividends, interest at "
                    "changing rates, and withdrawals you choose each year. "
                    "Note that 'fixed income' is also the investment term for "
                    "bonds, covered in Module 3."
                ),
                "why_it_matters": (
                    "Budgets fail when they are built on gross income. And "
                    "fixed payments that never rise quietly lose purchasing "
                    "power to inflation (Module 4), while variable income "
                    "needs a plan for bad years."
                ),
                "example": {
                    "title": "Gross $70,000, net about $61,000",
                    "body": (
                        "A household receives $30,000 of Social Security, a "
                        "$15,000 pension, and withdraws $25,000 from a "
                        "traditional IRA: $70,000 gross. If federal and state "
                        "taxes on that mix come to an illustrative $9,000, net "
                        "spendable income is about $61,000. Planning to spend "
                        "$70,000 would create a $9,000 shortfall. The actual tax "
                        "depends on the tax year, deductions, and how much of "
                        "Social Security is taxable."
                    ),
                },
                "visualization": {
                    "kind": "bar",
                    "title": "From gross income to spendable income",
                    "description": (
                        "Two labeled bars: gross income of $70,000 and net "
                        "income of about $61,000 after an illustrative $9,000 "
                        "of tax, with the tax portion marked."
                    ),
                    "alt_text": (
                        "Gross income is $70,000. After an illustrative $9,000 "
                        "of tax, net spendable income is about $61,000."
                    ),
                },
                "experiment": {
                    "title": "Gross to net",
                    "instructions": (
                        "Enter gross income by source and an illustrative "
                        "effective tax rate, then see net income. Try shifting "
                        "$10,000 of withdrawals from a traditional account to a "
                        "Roth account, which generally does not add taxable income."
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
                    "observe": "Net income, not gross, is the number a spending plan must fit "
                    "inside.",
                },
                "connect": {
                    "prompt": "For each of your income sources, note whether it is taxable, and "
                    "whether the amount is fixed or variable.",
                    "profile_concepts": ["income by source", "taxes paid", "pension COLA terms"],
                    "fallback": "Classify the example household's three income sources by tax "
                    "treatment and fixed versus variable.",
                },
                "knowledge_checks": [
                    {
                        "question": "Why can two households with the same gross income have "
                        "different spendable income?",
                        "options": [
                                       "The mix of taxable and tax-free sources differs",
                                       "Gross income is always tax-free",
                                       "Net income only depends on age",
                                       "They cannot; gross equals net in retirement",
                                   ],
                        "correct_index": 0,
                        "explanation": (
                            "Roth withdrawals are generally tax-free, traditional "
                            "withdrawals and pensions are generally taxable, and "
                            "Social Security is partly taxable depending on "
                            "income, so the source mix sets the tax bill."
                        ),
                    },
                    {
                        "question": "A pension that pays the same $1,500 every month for life, "
                        "with "
                        "no adjustment, is best described as:",
                        "options": [
                                       "Variable income that keeps up with inflation",
                                       "Tax-free income",
                                       "Fixed income that loses purchasing power over time",
                                       "A required minimum distribution",
                                   ],
                        "correct_index": 2,
                        "explanation": (
                            "The nominal payment is fixed, so inflation erodes "
                            "what it buys. Whether it is taxable depends on how "
                            "it was funded; most pensions are at least partly taxable."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Gross is before tax, net is spendable; fixed payments do not move "
                    "with markets or, without a COLA, with prices.",
                    "why_it_matters": "Spending plans must be built on net income, and fixed "
                    "income "
                    "needs inflation to be accounted for.",
                    "can_evaluate": "You can convert each income source to an after-tax estimate "
                    "and label it fixed or variable.",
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
                    "Cash flow can be viewed monthly, which matches bills and "
                    "benefit payments, or annually, which matches taxes and "
                    "irregular costs like insurance and travel. Expenses split "
                    "into essential spending you must cover (housing, food, "
                    "insurance, healthcare, taxes) and discretionary spending "
                    "you could trim (travel, dining out, gifts). An income gap "
                    "is spending minus reliable income; a gap against essential "
                    "spending is far more serious than a gap against total "
                    "spending, because discretionary items can flex."
                ),
                "why_it_matters": (
                    "Knowing your essential floor tells you how much income "
                    "must be dependable and how much spending can adapt in a "
                    "bad market year. That flexibility is one of the strongest "
                    "tools for making savings last, as Module 5 shows."
                ),
                "example": {
                    "title": "An essential floor inside total spending",
                    "body": (
                        "A household spends $72,000 a year ($6,000 a month): "
                        "$48,000 essential and $24,000 discretionary. Social "
                        "Security and a pension provide $45,000. The total "
                        "income gap is $27,000, but the essential gap is only "
                        "$3,000. In a bad year they could trim discretionary "
                        "spending and nearly eliminate withdrawals, an option a "
                        "household whose essentials alone exceeded guaranteed "
                        "income would not have."
                    ),
                },
                "visualization": {
                    "kind": "stacked_bar",
                    "title": "Essential and discretionary spending versus guaranteed income",
                    "description": (
                        "A bar of $72,000 spending split into $48,000 essential "
                        "and $24,000 discretionary, beside a $45,000 guaranteed "
                        "income bar, with both gaps labeled."
                    ),
                    "alt_text": (
                        "Spending is $72,000: $48,000 essential plus $24,000 "
                        "discretionary. Guaranteed income is $45,000, leaving a "
                        "$27,000 total gap but only a $3,000 essential gap."
                    ),
                },
                "experiment": {
                    "title": "Find your essential gap",
                    "instructions": (
                        "Enter essential spending, discretionary spending, and "
                        "guaranteed income. Then cut discretionary spending by "
                        "a quarter and see the withdrawal need fall."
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
                    "observe": "Flexibility in discretionary spending is a shock absorber for the "
                    "portfolio.",
                },
                "connect": {
                    "prompt": "Split your own spending into essential and discretionary, monthly "
                    "and annually, and compare essentials with guaranteed income.",
                    "profile_concepts": [
                        "essential spending",
                        "discretionary spending",
                        "guaranteed income",
                    ],
                    "fallback": "Classify the example household's $72,000 and decide which items "
                    "you would trim first.",
                },
                "knowledge_checks": [
                    {
                        "question": "Essential spending is $48,000, total spending is $72,000, and "
                        "guaranteed income is $45,000. The essential income gap is:",
                        "options": [
                                       "$27,000",
                                       "$3,000",
                                       "$24,000",
                                       "$0",
                                   ],
                        "correct_index": 1,
                        "explanation": "$48,000 minus $45,000 is $3,000. The $27,000 figure is the "
                        "gap against total spending, most of which is flexible.",
                    },
                    {
                        "question": "Why view cash flow both monthly and annually?",
                        "options": [
                                       "Monthly figures are always larger",
                                       "Annual cash flow excludes spending",
                                       "It is required by the IRS",
                                       "Bills and benefits are monthly, while taxes and irregular costs are easier to see annually",
                                   ],
                        "correct_index": 3,
                        "explanation": (
                            "Monthly views catch timing problems; annual views "
                            "catch irregular expenses that monthly budgets miss, "
                            "such as property tax, insurance, and travel."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Spending has an essential floor and a discretionary layer; gaps "
                    "against each mean different things.",
                    "why_it_matters": "The essential gap sets your need for dependable income; the "
                    "discretionary layer is your flexibility.",
                    "can_evaluate": "You can state your essential floor, your total gap, and what "
                    "you could trim in a bad year.",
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
                    (
                    'A required minimum distribution, or RMD, is the smallest amount the tax '
                    'rules require you to withdraw each year from most traditional retirement '
                    'accounts once you reach a specified age. Under current law that age is 73 if '
                    'you were born from 1951 through 1959, and 75 if you were born in 1960 or '
                    'later. The amount is based on your prior year-end balance and an IRS life- '
                    'expectancy table, and it is generally taxed as ordinary income. Roth IRAs '
                    'and designated Roth workplace accounts (such as a Roth 401(k)) have no RMDs '
                    "during the owner's lifetime, though beneficiaries face distribution rules. "
                    'The first RMD may be delayed until April 1 of the following year, but then '
                    'two RMDs fall in that year; a shortfall can draw a 25 percent excise tax, '
                    'reduced to 10 percent if timely corrected. An RMD is a tax rule, not a '
                    'spending instruction: you may reinvest what you do not need in a taxable '
                    'account, but the tax is still due.'
                    )
                ),
                "why_it_matters": (
                    "RMDs can force taxable income you did not choose, raising "
                    "taxes and sometimes Medicare premiums, and missing one "
                    "carries a penalty tax. Planning withdrawals and possible "
                    "Roth conversions before RMD age is partly about smoothing "
                    "this forced income; the detailed tax module comes later "
                    "in the curriculum."
                ),
                "example": {
                    "title": "A first RMD, roughly",
                    "body": (
                        "A retiree with a $600,000 traditional IRA at the prior "
                        "year-end, taking a first RMD at age 73, divides by an "
                        "IRS table factor of roughly 26 to 27, giving an RMD of "
                        "about $22,000 to $23,000. That amount is added to "
                        "taxable income whether or not it is spent. The exact "
                        "factor depends on age and which IRS table applies, so "
                        "use the IRS worksheet or your custodian's calculation "
                        "for a real figure."
                    ),
                },
                "visualization": {
                    "kind": "line",
                    "title": "RMDs as a share of the account over time",
                    "description": (
                        "A line showing the required percentage of the prior "
                        "year-end balance rising with age, from under 4 percent "
                        "in the early seventies to higher percentages later, "
                        "with ages labeled."
                    ),
                    "alt_text": (
                        "The required percentage rises with age because the IRS "
                        "life-expectancy divisor shrinks: roughly 3.8 percent "
                        "at 73 and a larger share each year after."
                    ),
                },
                "experiment": {
                    "title": "Estimate an RMD",
                    "instructions": (
                        "Enter a traditional account balance and an age; the "
                        "exercise applies an approximate IRS divisor to estimate "
                        "the required amount and its share of the balance. "
                        "Treat the result as an estimate, not a tax calculation."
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
                    "observe": "The required share grows with age even if the balance does not.",
                },
                "connect": {
                    "prompt": "Note your birth year, your RMD start age under current law, and "
                    "roughly how large your traditional balances may be by then.",
                    "profile_concepts": [
                        "birth year",
                        "traditional account balance",
                        "Roth account balance",
                    ],
                    "fallback": "Use the $600,000 example and estimate the RMD at ages 73 and 85.",
                },
                "knowledge_checks": [
                    {
                        "question": "What is an RMD?",
                        "options": [
                                       "A suggestion for how much to spend",
                                       "A tax-free withdrawal from a Roth IRA",
                                       "The minimum the tax rules require you to withdraw from most traditional accounts after a specified age",
                                       "A Social Security claiming rule",
                                   ],
                        "correct_index": 2,
                        "explanation": (
                            "RMDs are a tax requirement on traditional accounts. "
                            "You need not spend the money, but you must withdraw "
                            "it and generally pay tax on it."
                        ),
                    },
                    {
                        "question": "Under current law, someone born in 1962 generally starts RMDs "
                        "at age:",
                        "options": [
                                       "75",
                                       "59 and a half",
                                       "65",
                                       "73",
                                   ],
                        "correct_index": 0,
                        "explanation": (
                            "The start age is 73 for those born 1951-1959 and 75 "
                            "for those born in 1960 or later. Check the IRS page "
                            "for your birth year, as Congress can change the rule."
                        ),
                    },
                ],
                "summary": {
                    "learned": "RMDs force minimum taxable withdrawals from traditional accounts "
                    "starting at 73 or 75 depending on birth year.",
                    "why_it_matters": "Forced income affects taxes and Medicare premiums and "
                    "rewards planning before it begins.",
                    "can_evaluate": "You can state your RMD start age and roughly estimate your "
                    "first required amount.",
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
        "tagline": "What stocks, bonds, cash, and funds actually are, and why you might hold each.",
        "learning_outcome": (
            "You understand what your investments actually represent and why "
            "you may hold different types of assets."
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
                    "A stock is a share of ownership in a company; its value "
                    "rises and falls with the company's prospects and investor "
                    "sentiment, and some stocks pay dividends. A bond is a "
                    "loan: you lend money to a government or company, receive "
                    "interest, and expect principal back at maturity, though "
                    "bond prices move before then and issuers can default. "
                    "Cash and cash-like holdings (savings accounts, money "
                    "market funds, Treasury bills) aim to preserve nominal "
                    "value and be available immediately, at the cost of low "
                    "returns that may trail inflation."
                ),
                "why_it_matters": (
                    (
                    'Almost every retirement portfolio is a mixture of these three. Stocks have '
                    'historically provided growth above inflation over long periods with large '
                    'swings; bonds and cash generally swing less and grow less. The mixture, not '
                    'any single holding, determines how your savings behave. Money market funds '
                    'are investments, not FDIC-insured deposits, even though they aim for '
                    'stability.'
                    )
                ),
                "example": {
                    "title": "One bad year, three behaviors",
                    "body": (
                        "In a hypothetical bad year, $100,000 in stocks falls "
                        "20 percent to $80,000, $100,000 in bonds falls 3 "
                        "percent to $97,000, and $100,000 in cash stays near "
                        "$100,000 plus a little interest. In a strong year the "
                        "order usually reverses, with stocks gaining most. "
                        "These are illustrations, not historical claims: in "
                        "some years bonds fall more, and cash loses purchasing "
                        "power whenever inflation exceeds its interest rate."
                    ),
                },
                "visualization": {
                    "kind": "bar",
                    "title": "A hypothetical bad year by asset type",
                    "description": (
                        "Three labeled bars starting at $100,000: stocks at "
                        "$80,000, bonds at $97,000, and cash at about $100,000 "
                        "after the hypothetical year."
                    ),
                    "alt_text": (
                        "After the hypothetical bad year, $100,000 becomes "
                        "$80,000 in stocks, $97,000 in bonds, and about "
                        "$100,000 in cash."
                    ),
                },
                "experiment": {
                    "title": "Mix the building blocks",
                    "instructions": (
                        "Set the share in stocks, bonds, and cash for a "
                        "hypothetical portfolio and apply the bad-year and a "
                        "good-year scenario to see the combined result."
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
                    "observe": "The portfolio's swing is a weighted average of its parts; more "
                    "cash "
                    "and bonds dampen both falls and gains.",
                },
                "connect": {
                    "prompt": "Estimate your own mix across stocks, bonds, and cash, including "
                    "what "
                    "is inside your funds.",
                    "profile_concepts": ["stock allocation", "bond allocation", "cash balance"],
                    "fallback": "Classify the example holdings and try a 40/40/20 mix against the "
                    "same bad year.",
                },
                "knowledge_checks": [
                    {
                        "question": "Owning a stock means:",
                        "options": [
                                       "Lending money to a company",
                                       "Holding a government guarantee",
                                       "Owning a share of a company",
                                       "Earning a fixed interest rate",
                                   ],
                        "correct_index": 2,
                        "explanation": "Stocks are ownership; bonds are loans. Neither stock "
                        "returns nor dividends are guaranteed.",
                    },
                    {
                        "question": "What is the main risk of holding large amounts of cash for "
                        "decades?",
                        "options": [
                                       "It can be taxed twice",
                                       "It fluctuates more than stocks",
                                       "It cannot be spent",
                                       "Inflation can outpace its interest, shrinking purchasing power",
                                   ],
                        "correct_index": 3,
                        "explanation": (
                            "Cash is stable in nominal terms but can lose real "
                            "value steadily when inflation exceeds the interest "
                            "it earns."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Stocks are ownership, bonds are loans, cash is stability; each "
                    "trades growth against steadiness.",
                    "why_it_matters": "Your mixture of the three drives both your returns and your "
                    "swings.",
                    "can_evaluate": "You can describe what each holding in your portfolio is and "
                    "what job it does.",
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
                    "A mutual fund pools many investors' money to hold a "
                    "basket of stocks, bonds, or both, priced once a day. An "
                    "exchange-traded fund (ETF) is a similar basket that trades "
                    "on an exchange throughout the day. An index fund, which "
                    "can be either structure, aims to track a market index "
                    "such as a broad stock-market index rather than pick "
                    "winners. Every fund charges an expense ratio, an annual "
                    "percentage of assets deducted from returns; other costs "
                    "can include advisory fees and trading spreads."
                ),
                "why_it_matters": (
                    "Funds are how most retirees own diversified portfolios, "
                    "and fees compound just as returns do. A fee that looks "
                    "small each year can consume a large share of lifetime "
                    "growth, and it is one of the few investment variables "
                    "you directly control."
                ),
                "example": {
                    "title": "What a 1 percent fee does over 25 years",
                    "body": (
                        "Take $500,000 growing at a hypothetical 6 percent a "
                        "year before fees for 25 years, with no withdrawals. At "
                        "a 0.05 percent expense ratio the balance reaches about "
                        "$2.12 million; at a 1 percent expense ratio, about "
                        "$1.69 million. The roughly $430,000 difference is the "
                        "compounded cost of the higher fee. Returns are "
                        "illustrative, not a forecast."
                    ),
                },
                "visualization": {
                    "kind": "line",
                    "title": "Growth with low versus high fund fees",
                    "description": (
                        "Two labeled lines from $500,000 over 25 years at a "
                        "hypothetical 6 percent gross return: the 0.05 percent "
                        "fee line ends near $2.12 million, the 1 percent fee "
                        "line near $1.69 million."
                    ),
                    "alt_text": (
                        "After 25 years at a hypothetical 6 percent gross "
                        "return, $500,000 grows to about $2.12 million with a "
                        "0.05 percent annual fee and about $1.69 million with "
                        "a 1 percent fee."
                    ),
                },
                "experiment": {
                    "title": "Fee drag explorer",
                    "instructions": (
                        "Vary the balance, years, hypothetical return, and "
                        "expense ratio, and compare ending balances at two fee "
                        "levels."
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
                    "observe": "Fees are charged in bad years too, and their cost grows with time "
                    "and balance.",
                },
                "connect": {
                    "prompt": "Find the expense ratio of each fund you own and estimate your "
                    "portfolio's weighted-average fee.",
                    "profile_concepts": ["fund holdings", "expense ratios", "advisory fees"],
                    "fallback": "Compare the two fee levels in the example on your approximate "
                    "balance.",
                },
                "knowledge_checks": [
                    {
                        "question": "An index fund's goal is to:",
                        "options": [
                                       "Track a market index's return, minus small costs",
                                       "Beat the market every year",
                                       "Guarantee a fixed return",
                                       "Hold only cash",
                                   ],
                        "correct_index": 0,
                        "explanation": "Index funds replicate an index rather than select "
                        "securities, which usually keeps their expense ratios low.",
                    },
                    {
                        "question": "A 1 percent expense ratio on a $500,000 fund costs about how "
                        "much in the first year?",
                        "options": [
                                       "$50",
                                       "$5,000",
                                       "$500",
                                       "$50,000",
                                   ],
                        "correct_index": 1,
                        "explanation": "One percent of $500,000 is $5,000, deducted gradually from "
                        "the fund's assets rather than billed separately.",
                    },
                ],
                "summary": {
                    "learned": "Mutual funds and ETFs are baskets; index funds track an index; "
                    "expense ratios are an annual percentage drag.",
                    "why_it_matters": "Fees compound against you for decades and are largely under "
                    "your control.",
                    "can_evaluate": "You can identify each fund's type and cost and judge whether "
                    "the cost is justified.",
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
                    "Diversification means spreading money across many "
                    "investments so no single company's or sector's failure "
                    "can ruin the plan. Asset allocation is the target mixture "
                    "among stocks, bonds, and cash, and it is the main driver "
                    "of a portfolio's risk and return. Rebalancing is "
                    "periodically trimming what has grown above target and "
                    "adding to what has fallen below, restoring the chosen "
                    "mixture; it enforces discipline but does not guarantee "
                    "higher returns."
                ),
                "why_it_matters": (
                    "Without rebalancing, a rising stock market quietly makes "
                    "a portfolio riskier than intended, just as retirement "
                    "spending makes stability more valuable. Allocation should "
                    "be a decision, not an accident of recent returns."
                ),
                "example": {
                    "title": "Drift away from a 60/40 target",
                    "body": (
                        "A $1,000,000 portfolio targeted at 60 percent stocks "
                        "and 40 percent bonds sees stocks rise 25 percent while "
                        "bonds are flat. Stocks become $750,000 and bonds "
                        "$400,000, a total of $1,150,000 that is now about 65 "
                        "percent stocks. Rebalancing to target means moving "
                        "about $60,000 from stocks to bonds. In a taxable "
                        "account, selling can create capital gains, so where "
                        "you rebalance matters for taxes."
                    ),
                },
                "visualization": {
                    "kind": "stacked_bar",
                    "title": "Allocation drift and rebalancing",
                    "description": (
                        "Three labeled stacked bars: the 60/40 target on "
                        "$1,000,000, the drifted roughly 65/35 mix on "
                        "$1,150,000, and the rebalanced 60/40 mix on $1,150,000."
                    ),
                    "alt_text": (
                        "The portfolio drifts from 60 percent stocks to about "
                        "65 percent after stocks rise 25 percent. Moving about "
                        "$60,000 from stocks to bonds restores the 60/40 target."
                    ),
                },
                "experiment": {
                    "title": "Construct a hypothetical portfolio",
                    "instructions": (
                        "Build an allocation, apply a strong stock year and a "
                        "weak stock year, and see the drift and the rebalancing "
                        "trade each scenario implies."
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
                    "observe": "Good years for stocks increase portfolio risk unless you rebalance "
                    "or spend from stocks.",
                },
                "connect": {
                    "prompt": "Compare your current allocation with the target you intend, and "
                    "note "
                    "in which accounts rebalancing would create taxes.",
                    "profile_concepts": [
                        "current allocation",
                        "target allocation",
                        "taxable holdings",
                    ],
                    "fallback": "Use the 60/40 example and compute the drift after a 20 percent "
                    "stock decline instead.",
                },
                "knowledge_checks": [
                    {
                        "question": "Diversification primarily protects against:",
                        "options": [
                                       "All market declines",
                                       "Inflation",
                                       "Taxes",
                                       "The failure of any single investment dominating your outcome",
                                   ],
                        "correct_index": 3,
                        "explanation": (
                            "Diversification reduces single-company and sector "
                            "risk. It cannot prevent broad market declines, "
                            "inflation, or taxes."
                        ),
                    },
                    {
                        "question": "After stocks surge, a 60/40 portfolio drifts to 65/35. "
                        "Rebalancing means:",
                        "options": [
                                       "Buying more stocks",
                                       "Moving everything to cash",
                                       "Selling some stocks and buying bonds to restore 60/40",
                                       "Doing nothing ever again",
                                   ],
                        "correct_index": 2,
                        "explanation": "Rebalancing restores the chosen target mixture, trimming "
                        "what outgrew it.",
                    },
                ],
                "summary": {
                    "learned": "Diversification spreads single-investment risk; allocation sets "
                    "overall risk; rebalancing maintains the choice.",
                    "why_it_matters": "Unrebalanced portfolios drift riskier after good markets, "
                    "often unnoticed.",
                    "can_evaluate": "You can state your target allocation, measure drift, and plan "
                    "rebalancing with taxes in mind.",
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
                    (
                    'Return is what an investment earns; one common measure of risk is '
                    'volatility, how widely returns swing around their average, but retirees also '
                    'face inflation, longevity, and sequence risk, which volatility alone does '
                    'not capture. Compound growth means earnings themselves earn returns, so '
                    'growth accelerates over long periods. An inflation-adjusted, or real, return '
                    'subtracts inflation: 7 percent nominal with 3 percent inflation is about 3.9 '
                    'percent real. Investing in retirement differs from investing while working '
                    'because you are withdrawing rather than contributing, so early losses '
                    'combined with withdrawals do lasting damage. A retired portfolio must '
                    'balance four needs: enough growth to outpace inflation over a long life, '
                    'liquidity for near-term spending, capital preservation for money needed '
                    'soon, and risk management so a bad sequence cannot force ruinous sales.'
                    )
                ),
                "why_it_matters": (
                    "Retirement can last 30 years, so abandoning growth "
                    "entirely invites inflation to erode the plan, while "
                    "maximizing growth invites a crash at the wrong moment. "
                    "The allocation decision is how those competing needs are "
                    "balanced."
                ),
                "example": {
                    "title": "Compounding and the real return",
                    "body": (
                        "$100,000 growing at a steady hypothetical 6 percent a "
                        "year becomes about $179,000 in 10 years and about "
                        "$321,000 in 20 years; the second decade adds more "
                        "than the first because earnings compound. If inflation "
                        "averaged 3 percent over those 20 years, the $321,000 "
                        "buys roughly what $178,000 buys today, so the real "
                        "gain is much smaller than the nominal one. Real "
                        "markets do not grow steadily; the smooth path is an "
                        "illustration."
                    ),
                },
                "visualization": {
                    "kind": "line",
                    "title": "Nominal growth versus purchasing power",
                    "description": (
                        "Two labeled lines over 20 years from $100,000: nominal "
                        "value at a hypothetical 6 percent reaching about "
                        "$321,000, and its purchasing power in today's dollars "
                        "at 3 percent inflation reaching about $178,000."
                    ),
                    "alt_text": (
                        "At a hypothetical steady 6 percent, $100,000 becomes "
                        "about $321,000 in 20 years, which at 3 percent "
                        "inflation has the purchasing power of about $178,000 "
                        "today."
                    ),
                },
                "experiment": {
                    "title": "Allocations under different markets",
                    "instructions": (
                        "Choose an allocation and run it through a strong "
                        "decade, a flat decade, and an early-crash scenario "
                        "while withdrawing a fixed amount, then compare ending "
                        "balances and the worst year experienced."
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
                    "observe": "Higher stock shares end higher in strong scenarios and lower, "
                    "sometimes much lower, when crashes come early.",
                },
                "connect": {
                    "prompt": "Weigh your growth need (years to fund, inflation) against your "
                    "liquidity need (spending in the next few years) and your tolerance "
                    "for swings.",
                    "profile_concepts": [
                        "allocation",
                        "annual withdrawal need",
                        "planning horizon",
                        "cash reserves",
                    ],
                    "fallback": "Use the $1,000,000 and $40,000 withdrawal example at 40, 60, and "
                    "80 percent stocks.",
                },
                "knowledge_checks": [
                    {
                        "question": "An investment returns 7 percent in a year when inflation is 3 "
                        "percent. Its approximate real return is:",
                        "options": [
                                       "10 percent",
                                       "About 3.9 percent",
                                       "7 percent",
                                       "Exactly 0 percent",
                                   ],
                        "correct_index": 1,
                        "explanation": (
                            "Real return is roughly nominal minus inflation, "
                            "more precisely 1.07 divided by 1.03 minus 1, about "
                            "3.9 percent."
                        ),
                    },
                    {
                        "question": "Why is an early-retirement market crash more dangerous than "
                        "the same crash while working?",
                        "options": [
                                       "Withdrawals during the decline sell more shares at low prices, leaving fewer to recover",
                                       "Taxes are higher in retirement",
                                       "Stocks cannot recover after retirement",
                                       "It is not more dangerous",
                                   ],
                        "correct_index": 0,
                        "explanation": (
                            "Contributions while working buy cheap shares; "
                            "withdrawals while retired sell them. This is "
                            "sequence-of-returns risk, developed in Module 5."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Volatility is the price of growth; compounding rewards time; real "
                    "returns are what buy groceries.",
                    "why_it_matters": "A retired portfolio must fund decades of inflation while "
                    "surviving early crashes.",
                    "can_evaluate": "You can judge an allocation against growth, liquidity, "
                    "preservation, and risk needs together.",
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
        "tagline": "Why a dollar decades from now will not buy what it buys today.",
        "learning_outcome": "You understand why your future cost of living may be significantly "
        "higher than today's.",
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
                    "Inflation is a general rise in prices over time, measured "
                    "in the United States by indexes such as the Bureau of "
                    "Labor Statistics Consumer Price Index (CPI), which tracks "
                    "prices of a basket of goods and services. A nominal "
                    "amount is the number of dollars; a real amount expresses "
                    "purchasing power, what those dollars buy, usually in "
                    "today's dollars. Your personal inflation rate can differ "
                    "from the CPI because your basket, heavy on housing and "
                    "healthcare, differs from the average."
                ),
                "why_it_matters": (
                    "Retirement plans succeed or fail in real terms. A "
                    "portfolio that grows 4 percent while prices rise 4 "
                    "percent has stood still, and a fixed pension check buys "
                    "less every year even though the number never changes."
                ),
                "example": {
                    "title": "The shrinking $1,000",
                    "body": (
                        "At 3 percent annual inflation, something costing "
                        "$1,000 today costs about $1,344 in 10 years. "
                        "Equivalently, $1,000 received in 10 years buys about "
                        "what $744 buys today. The nominal amount is unchanged; "
                        "the purchasing power fell by about a quarter."
                    ),
                },
                "visualization": {
                    "kind": "bar",
                    "title": "Purchasing power of $1,000 over time at 3 percent inflation",
                    "description": (
                        "Labeled bars showing $1,000 today, about $744 of "
                        "today's purchasing power in 10 years, and about $554 "
                        "in 20 years, at 3 percent inflation."
                    ),
                    "alt_text": (
                        "At 3 percent inflation, $1,000 has the purchasing "
                        "power of about $744 in today's dollars after 10 years "
                        "and about $554 after 20 years."
                    ),
                },
                "experiment": {
                    "title": "Purchasing-power converter",
                    "instructions": (
                        "Enter an amount, an inflation rate, and a number of "
                        "years; see both the future cost of today's basket and "
                        "the today's-dollars value of that future amount."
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
                    "observe": "Even moderate inflation removes a large share of purchasing power "
                    "over retirement-length periods.",
                },
                "connect": {
                    "prompt": "Think about which of your own costs have risen fastest, and whether "
                    "your personal inflation rate is above or below the CPI.",
                    "profile_concepts": ["annual spending", "housing costs", "healthcare spending"],
                    "fallback": "Apply the converter to a $60,000 annual budget over 20 years.",
                },
                "knowledge_checks": [
                    {
                        "question": "Prices rise 3 percent and your income rises 3 percent. Your "
                        "purchasing power:",
                        "options": [
                                       "Stayed about the same",
                                       "Rose 6 percent",
                                       "Fell 3 percent",
                                       "Doubled",
                                   ],
                        "correct_index": 0,
                        "explanation": "Nominal income kept pace with prices, so real purchasing "
                        "power is roughly unchanged.",
                    },
                    {
                        "question": "The Consumer Price Index measures:",
                        "options": [
                                       "Stock market returns",
                                       "Your personal spending",
                                       "Interest rates",
                                       "Price changes for a basket of goods and services",
                                   ],
                        "correct_index": 3,
                        "explanation": (
                            "The CPI tracks a representative basket. Your own "
                            "inflation differs with your spending mix."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Inflation raises prices generally; nominal dollars must be "
                    "translated into purchasing power.",
                    "why_it_matters": "Plans judged in nominal dollars flatter themselves; real "
                    "dollars pay the bills.",
                    "can_evaluate": "You can convert a future amount into today's dollars at an "
                    "assumed inflation rate.",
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
                    "Inflation compounds because each year's price rise "
                    "applies to prices already raised by earlier years. Three "
                    "percent inflation does not mean prices rise 30 percent in "
                    "10 years; it means they are multiplied by 1.03 ten times, "
                    "a rise of about 34 percent. Small differences in the "
                    "annual rate become large differences over a retirement "
                    "that may last 30 years."
                ),
                "why_it_matters": (
                    "The spending a plan must fund in year 25 is set by "
                    "compounded inflation, not today's prices. Underestimating "
                    "inflation by one percentage point can understate later "
                    "spending needs by a quarter or more."
                ),
                "example": {
                    "title": "$70,000 of spending, three inflation paths",
                    "body": (
                        "Spending of $70,000 today, rising with inflation, "
                        "becomes in 20 years about $104,000 at 2 percent, about "
                        "$126,000 at 3 percent, and about $186,000 at 5 "
                        "percent. The 5 percent path requires roughly $82,000 a "
                        "year more than the 2 percent path for the same "
                        "lifestyle. These are scenarios, not forecasts."
                    ),
                },
                "visualization": {
                    "kind": "line",
                    "title": "Future cost of today's $70,000 lifestyle",
                    "description": (
                        "Three labeled lines over 30 years from $70,000, at 2, "
                        "3, and 5 percent inflation, with the 10-, 20-, and "
                        "30-year values marked on each line."
                    ),
                    "alt_text": (
                        "In 20 years, today's $70,000 lifestyle costs about "
                        "$104,000 at 2 percent inflation, $126,000 at 3 "
                        "percent, and $186,000 at 5 percent."
                    ),
                },
                "experiment": {
                    "title": "Your spending under three inflation rates",
                    "instructions": (
                        "Enter current annual spending and compare its cost in "
                        "10, 20, and 30 years at 2, 3, and 5 percent inflation."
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
                    "observe": "The gap between inflation scenarios widens every year; long "
                    "retirements amplify small rate differences.",
                },
                "connect": {
                    "prompt": "Run the comparison on your own spending and note what your income "
                    "sources would need to grow to match.",
                    "profile_concepts": ["annual spending", "planning horizon"],
                    "fallback": "Use the $70,000 example and extend it to 30 years.",
                },
                "knowledge_checks": [
                    {
                        "question": "At 3 percent inflation, prices after 10 years are higher by "
                        "about:",
                        "options": [
                                       "3 percent",
                                       "30 percent",
                                       "34 percent",
                                       "300 percent",
                                   ],
                        "correct_index": 2,
                        "explanation": "Compounding: 1.03 raised to the 10th power is about 1.34, "
                        "a"
                        "34 percent rise, more than 10 times 3 percent.",
                    },
                    {
                        "question": "Why does a 1-point inflation difference matter so much in "
                        "retirement?",
                        "options": [
                                       "It does not",
                                       "It compounds over decades, changing later spending needs by a large share",
                                       "Taxes rise 1 percent",
                                       "Social Security stops adjusting",
                                   ],
                        "correct_index": 1,
                        "explanation": "Over 20-30 years, compounding turns a small annual "
                        "difference into a large difference in required income.",
                    },
                ],
                "summary": {
                    "learned": "Inflation multiplies; scenarios at 2, 3, and 5 percent diverge "
                    "dramatically over decades.",
                    "why_it_matters": "Later-retirement spending needs are set by compounded "
                    "prices.",
                    "can_evaluate": "You can project today's spending forward under several "
                    "inflation scenarios.",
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
                    "A fixed payment, such as a pension with no cost-of-living "
                    "adjustment or a fixed annuity payment, loses purchasing "
                    "power every year prices rise; at 3 percent inflation its "
                    "real value halves in about 24 years. Prices also rise "
                    "unevenly: healthcare costs have often risen faster than "
                    "general inflation over long periods, though the gap "
                    "varies by era and service, and retirees spend a larger "
                    "share on healthcare than younger households. Social "
                    "Security's COLA is tied to a general price index, not to "
                    "healthcare costs specifically."
                ),
                "why_it_matters": (
                    "A plan that assumes all spending rises at general "
                    "inflation can understate late-retirement healthcare "
                    "costs, while fixed income that looks adequate at 65 may "
                    "cover far less at 85. The composition of income and "
                    "spending matters, not just the totals."
                ),
                "example": {
                    "title": "A fixed $2,000 pension at 85",
                    "body": (
                        "A pension paying $2,000 a month with no adjustment, at "
                        "3 percent inflation, buys after 20 years what about "
                        "$1,107 buys today, a loss of about 45 percent of its "
                        "purchasing power. Meanwhile, if a $10,000 annual "
                        "healthcare budget rose at 5 percent instead of 3 "
                        "percent for 20 years, it would reach about $26,500 "
                        "rather than about $18,100. Both rates are scenarios, "
                        "not predictions."
                    ),
                },
                "visualization": {
                    "kind": "line",
                    "title": "Real value of a fixed pension; healthcare cost paths",
                    "description": (
                        "A declining labeled line for the purchasing power of a "
                        "fixed $2,000 monthly pension over 20 years at 3 percent "
                        "inflation, beside rising lines for a $10,000 healthcare "
                        "budget at 3 and 5 percent."
                    ),
                    "alt_text": (
                        "After 20 years at 3 percent inflation, a fixed $2,000 "
                        "pension buys what about $1,107 buys today. A $10,000 "
                        "healthcare budget reaches about $18,100 at 3 percent "
                        "annual growth and about $26,500 at 5 percent."
                    ),
                },
                "experiment": {
                    "title": "Erosion of fixed income",
                    "instructions": (
                        "Enter a fixed monthly payment, inflation rate, and "
                        "years to see its purchasing power in today's dollars; "
                        "then compare healthcare spending growth at two rates."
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
                    "observe": "Fixed nominal income is a declining real income; the decline is "
                    "slow each year and large over decades.",
                },
                "connect": {
                    "prompt": "Identify which of your income sources have a COLA, which are fixed, "
                    "and what share of spending is healthcare.",
                    "profile_concepts": [
                        "pension COLA terms",
                        "Social Security benefit",
                        "healthcare spending",
                    ],
                    "fallback": "Classify the example pension and a Social Security benefit by "
                    "inflation protection.",
                },
                "knowledge_checks": [
                    {
                        "question": "A pension with no COLA pays $2,000 a month for life. Over "
                        "time, its purchasing power:",
                        "options": [
                                       "Stays constant",
                                       "Falls whenever inflation is positive",
                                       "Rises with prices",
                                       "Depends on stock returns",
                                   ],
                        "correct_index": 1,
                        "explanation": "The nominal payment is fixed, so rising prices steadily "
                        "reduce what it buys.",
                    },
                    {
                        "question": "Why can healthcare spending outgrow a general-inflation plan?",
                        "options": [
                                       "Healthcare costs have often risen faster than general prices, and retirees use more healthcare",
                                       "Healthcare prices always rise exactly 5 percent",
                                       "Medicare covers everything",
                                       "It cannot",
                                   ],
                        "correct_index": 0,
                        "explanation": (
                            "The healthcare share of spending rises with age and "
                            "its prices have often, though not always, outpaced "
                            "general inflation."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Fixed payments erode in real terms, and healthcare costs can rise "
                    "faster than general inflation.",
                    "why_it_matters": "Late-retirement budgets are squeezed from both sides: fixed "
                    "income shrinks while healthcare grows.",
                    "can_evaluate": "You can separate COLA-protected from fixed income and "
                    "stress-test healthcare growth.",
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
                    "Every projection embeds an inflation assumption, whether "
                    "it shows one or not. Some tools project in nominal "
                    "dollars, growing spending and balances with inflation; "
                    "others work in today's dollars, using real returns so "
                    "amounts stay comparable to current prices. Either is "
                    "valid if applied consistently. What matters is the gap "
                    "between investment returns and inflation, and whether "
                    "income sources such as pensions are assumed to keep pace "
                    "when in fact they do not."
                ),
                "why_it_matters": (
                    "An optimistic inflation assumption quietly flatters every "
                    "result: spending needs shrink, fixed income looks "
                    "adequate, and real returns look higher. Checking the "
                    "assumption is part of judging any projection, including "
                    "RETpy's."
                ),
                "example": {
                    "title": "Same returns, different inflation, different plan",
                    "body": (
                        "A portfolio earning a hypothetical 6 percent nominal "
                        "return has a real return of about 3.9 percent at 2 "
                        "percent inflation but only about 1 percent at 5 "
                        "percent inflation. Over 25 years, $500,000 with no "
                        "withdrawals grows in today's dollars to roughly "
                        "$1.31 million in the first case and roughly $635,000 "
                        "in the second. The market return never changed; the "
                        "inflation assumption halved the real outcome."
                    ),
                },
                "visualization": {
                    "kind": "line",
                    "title": "Real growth under two inflation assumptions",
                    "description": (
                        "Two labeled lines in today's dollars from $500,000 "
                        "over 25 years at a hypothetical 6 percent nominal "
                        "return: about $1.31 million at 2 percent inflation and "
                        "about $635,000 at 5 percent."
                    ),
                    "alt_text": (
                        "At a hypothetical 6 percent nominal return, $500,000 "
                        "becomes about $1.31 million in today's dollars after "
                        "25 years if inflation is 2 percent, and about $635,000 "
                        "if inflation is 5 percent."
                    ),
                },
                "experiment": {
                    "title": "Assumption sensitivity",
                    "instructions": (
                        "Hold the nominal return fixed and vary inflation; "
                        "then hold inflation fixed and vary the return. Notice "
                        "that only the gap between them drives real growth."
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
                    "observe": "Raising inflation by a point has about the same real effect as "
                    "cutting returns by a point.",
                },
                "connect": {
                    "prompt": "Find the inflation assumption in your own projection settings and "
                    "rerun mentally at one point higher and lower.",
                    "profile_concepts": [
                        "inflation assumption",
                        "expected returns",
                        "planning horizon",
                    ],
                    "fallback": "Use the example and ask what inflation rate would make the real "
                    "return zero.",
                },
                "knowledge_checks": [
                    {
                        "question": "A projection in today's dollars uses:",
                        "options": [
                                       "Nominal returns with no inflation anywhere",
                                       "Only cash",
                                       "Guaranteed returns",
                                       "Real returns, so amounts stay comparable to current prices",
                                   ],
                        "correct_index": 3,
                        "explanation": "Today's-dollars projections remove inflation from both "
                        "spending and returns, using real returns.",
                    },
                    {
                        "question": "If returns are 6 percent and inflation rises from 2 to 5 "
                        "percent, the real return:",
                        "options": [
                                       "Rises",
                                       "Stays 6 percent",
                                       "Falls from about 3.9 to about 1 percent",
                                       "Becomes negative 5 percent",
                                   ],
                        "correct_index": 2,
                        "explanation": "Real return is roughly nominal minus inflation, so higher "
                        "inflation directly reduces real growth.",
                    },
                ],
                "summary": {
                    "learned": "Projections embed inflation assumptions; real outcomes depend on "
                    "returns minus inflation.",
                    "why_it_matters": "A flattering inflation assumption can make a fragile plan "
                    "look sound.",
                    "can_evaluate": "You can locate and challenge the inflation assumption behind "
                    "any projection.",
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
        "tagline": "How much to take out, from where, and how to adapt when markets misbehave.",
        "learning_outcome": (
            "You understand how portfolio withdrawals work and the tradeoffs "
            "involved in choosing a spending strategy."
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
                    (
                    "Your initial withdrawal rate is your first year's portfolio withdrawal "
                    'divided by your portfolio value at retirement. The 4% rule comes from '
                    'research by William Bengen in the 1990s and the Trinity study: in historical '
                    'U.S. data, withdrawing 4 percent of the starting portfolio in year one, then '
                    'adjusting that dollar amount for inflation each year, usually lasted 30 '
                    'years for a balanced stock-bond portfolio. It is a historical observation '
                    'about past U.S. markets, generally before taxes and investment fees, not a '
                    "law of nature or a guarantee; Bengen's original work centered on 50 to 75 "
                    'percent stocks over 30 years.'
                    )
                ),
                "why_it_matters": (
                    "The withdrawal rate is the single number linking your "
                    "savings to your spending. Small rate differences imply "
                    "large spending differences, and treating a rule of thumb "
                    "as a promise hides the risks: longer lives, higher "
                    "inflation, lower future returns, fees, and taxes can all "
                    "make 4 percent too much, while flexibility can make it "
                    "conservative."
                ),
                "example": {
                    "title": "3, 4, and 5 percent on $1,000,000",
                    "body": (
                        "On a $1,000,000 portfolio, initial rates of 3, 4, and "
                        "5 percent mean first-year withdrawals of $30,000, "
                        "$40,000, and $50,000. Under the classic rule, the "
                        "$40,000 would then rise with inflation each year "
                        "regardless of markets: at 3 percent inflation it is "
                        "about $53,800 in year 11. Whether the portfolio "
                        "survives depends on the returns that actually arrive "
                        "and in what order."
                    ),
                },
                "visualization": {
                    "kind": "bar",
                    "title": "First-year withdrawals at 3, 4, and 5 percent",
                    "description": (
                        "Three labeled bars for a $1,000,000 portfolio: "
                        "$30,000 at 3 percent, $40,000 at 4 percent, and "
                        "$50,000 at 5 percent."
                    ),
                    "alt_text": (
                        "On $1,000,000, initial withdrawal rates of 3, 4, and "
                        "5 percent produce first-year withdrawals of $30,000, "
                        "$40,000, and $50,000."
                    ),
                },
                "experiment": {
                    "title": "Calculate and compare withdrawal rates",
                    "instructions": (
                        "Enter a portfolio value and a needed withdrawal to get "
                        "the initial rate, then compare 3, 4, and 5 percent "
                        "starting rates over a 30-year horizon in the sandbox "
                        "scenarios."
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
                    "observe": "The same spending is a low rate on a large portfolio and a "
                    "dangerous rate on a small one; horizon length matters as much as "
                    "the rate.",
                },
                "connect": {
                    "prompt": "Divide the withdrawal your income statement requires (Module 2) by "
                    "your investable assets to find your own initial rate.",
                    "profile_concepts": [
                        "investable assets",
                        "required annual withdrawal",
                        "planning horizon",
                    ],
                    "fallback": "Use the $1,000,000 example and find the rate for a $35,000 "
                    "withdrawal.",
                },
                "knowledge_checks": [
                    {
                        "question": "A retiree withdraws $40,000 in year one from a $1,000,000 "
                        "portfolio. The initial withdrawal rate is:",
                        "options": [
                                       "40 percent",
                                       "0.4 percent",
                                       "4 percent",
                                       "It cannot be determined",
                                   ],
                        "correct_index": 2,
                        "explanation": "Divide the first-year withdrawal by the starting balance: "
                        "$40,000 divided by $1,000,000 is 0.04, or 4 percent.",
                    },
                    {
                        "question": "The 4% rule is best described as:",
                        "options": [
                                       "A government guarantee",
                                       "A historical finding that such withdrawals usually lasted 30 years in past U.S. markets",
                                       "A rule that works for any horizon and any portfolio",
                                       "A tax rule",
                                   ],
                        "correct_index": 1,
                        "explanation": (
                            "It summarizes historical experience under specific "
                            "assumptions. Future returns, inflation, longevity, "
                            "fees, and taxes can produce different outcomes."
                        ),
                    },
                ],
                "summary": {
                    "learned": "The initial withdrawal rate links savings to spending; the 4% rule "
                    "is a historical rule of thumb, not a guarantee.",
                    "why_it_matters": "Choosing a rate is choosing a risk level for running out "
                    "versus underspending.",
                    "can_evaluate": "You can compute your rate and explain what the 4% rule does "
                    "and does not promise.",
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
                    "Three basic methods turn a portfolio into spending. "
                    "Fixed-dollar withdrawals take the same nominal amount "
                    "each year, so purchasing power shrinks with inflation. "
                    "Percentage-based withdrawals take a fixed share of the "
                    "current balance each year, so spending rises and falls "
                    "with markets and the portfolio is never mathematically "
                    "exhausted, though spending can fall uncomfortably. "
                    "Inflation-adjusted withdrawals, the classic 4% rule "
                    "method, start from an initial amount and raise it with "
                    "inflation regardless of markets, giving stable real "
                    "spending but real depletion risk after poor returns."
                ),
                "why_it_matters": (
                    "Each method chooses which risk you bear: shrinking "
                    "purchasing power, fluctuating spending, or possible "
                    "depletion. Most practical strategies blend them, which "
                    "the next lesson covers."
                ),
                "example": {
                    "title": "Three methods after a 20 percent market fall",
                    "body": (
                        "Start with $1,000,000 and a $40,000 first withdrawal. "
                        "The portfolio then falls so the balance is $800,000 "
                        "before the next withdrawal. Fixed-dollar still takes "
                        "$40,000, now 5 percent of the balance. Percentage-"
                        "based at 4 percent takes $32,000, an $8,000 spending "
                        "cut. Inflation-adjusted at 3 percent inflation takes "
                        "$41,200, about 5.2 percent of the reduced balance. "
                        "Same market, three different spending and risk paths."
                    ),
                },
                "visualization": {
                    "kind": "bar",
                    "title": "Year-two withdrawal by method after a decline",
                    "description": (
                        "Three labeled bars on an $800,000 balance: fixed-dollar "
                        "$40,000, percentage-based $32,000, and "
                        "inflation-adjusted $41,200."
                    ),
                    "alt_text": (
                        "After the balance falls to $800,000, fixed-dollar "
                        "withdraws $40,000, 4-percent-of-balance withdraws "
                        "$32,000, and inflation-adjusted withdraws $41,200."
                    ),
                },
                "experiment": {
                    "title": "Compare the three methods",
                    "instructions": (
                        "Run the same starting balance and spending need "
                        "through all three methods under a decline-then-recovery "
                        "scenario and a flat scenario, and compare spending "
                        "stability and ending balance."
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
                    "observe": "Percentage-based spending absorbs market shocks immediately; "
                    "inflation-adjusted spending ignores them and lets the balance "
                    "absorb them.",
                },
                "connect": {
                    "prompt": "Decide which risk you would rather bear: spending that fluctuates, "
                    "or a balance that might deplete.",
                    "profile_concepts": [
                        "essential spending",
                        "discretionary spending",
                        "portfolio balance",
                    ],
                    "fallback": "Use the three-method example and pick the year-two spending you "
                    "could live with.",
                },
                "knowledge_checks": [
                    {
                        "question": "Percentage-based withdrawals (a fixed share of the current "
                        "balance) have which property?",
                        "options": [
                                       "The portfolio is never fully exhausted mathematically, but spending fluctuates",
                                       "Spending is perfectly stable",
                                       "They ignore market declines",
                                       "They guarantee inflation protection",
                                   ],
                        "correct_index": 0,
                        "explanation": (
                            "Taking a percentage of what remains always leaves "
                            "something, but after declines the dollar amount can "
                            "fall sharply."
                        ),
                    },
                    {
                        "question": "Fixed-dollar withdrawals of $40,000 a year with 3 percent "
                        "inflation mean:",
                        "options": [
                                       "Purchasing power stays constant",
                                       "The withdrawal rate falls",
                                       "Taxes disappear",
                                       "Purchasing power falls about 2.9 percent a year",
                                   ],
                        "correct_index": 3,
                        "explanation": (
                                       'The nominal amount is fixed, so each year it buys about 2.9 percent less '
                                       'than the year before (1 divided by 1.03).'
                                       ),
                    },
                ],
                "summary": {
                    "learned": "Withdrawal methods allocate risk among purchasing power, spending "
                    "stability, and depletion.",
                    "why_it_matters": "The method matters as much as the starting rate.",
                    "can_evaluate": "You can compare methods under the same market scenario and "
                    "name the risk each one carries.",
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
                    "Dynamic spending adjusts withdrawals in response to "
                    "portfolio performance instead of following a rigid rule. "
                    "Guardrails are a concrete version: set an initial "
                    "withdrawal rate and upper and lower bounds around it. If "
                    "poor returns push your current withdrawal rate above the "
                    "upper guardrail, you trim spending by a preset amount; if "
                    "strong returns push it below the lower guardrail, you may "
                    "raise spending. Rules associated with Jonathan Guyton and "
                    "William Klinger, and later research, use variations of "
                    "this idea. Adjustments are typically modest and "
                    "infrequent, which is the point: small early corrections "
                    "prevent large late ones."
                ),
                "why_it_matters": (
                    "Real retirees do adapt, and planned adaptation is far "
                    "less painful than forced adaptation. Guardrails convert "
                    "'spend less if things go badly' from a vague intention "
                    "into a pre-committed, measurable rule."
                ),
                "example": {
                    "title": "A guardrail triggers a trim",
                    "body": (
                        "A retiree starts at 4 percent: $40,000 from "
                        "$1,000,000, with guardrails 20 percent either side, "
                        "that is, act if the current rate exceeds 4.8 percent "
                        "or falls below 3.2 percent. After poor returns the "
                        "balance is $750,000 and inflation-adjusted spending "
                        "would be $41,200, a rate of about 5.5 percent, above "
                        "the upper guardrail. The rule trims spending by 10 "
                        "percent, to about $37,100, instead of waiting and "
                        "risking a much larger cut later. The percentages here "
                        "illustrate one common design, not a prescription."
                    ),
                },
                "visualization": {
                    "kind": "gauge",
                    "title": "Current withdrawal rate against guardrails",
                    "description": (
                        "A horizontal scale from 2 to 7 percent with labeled "
                        "markers: lower guardrail 3.2 percent, starting rate 4 "
                        "percent, upper guardrail 4.8 percent, and the current "
                        "rate of about 5.5 percent beyond the upper guardrail. "
                        "Zones are labeled in words, not color alone."
                    ),
                    "alt_text": (
                        "The current withdrawal rate of about 5.5 percent sits "
                        "above the 4.8 percent upper guardrail, triggering a "
                        "spending trim under the example rule."
                    ),
                },
                "experiment": {
                    "title": "Flexible versus fixed spending",
                    "instructions": (
                        "Compare rigid inflation-adjusted spending with a "
                        "guardrail rule under an early-decline scenario: track "
                        "how many trims occur, their size, and the ending "
                        "balance."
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
                    "observe": "Occasional small trims can materially raise the chance the "
                    "portfolio lasts, at the cost of some spending variability.",
                },
                "connect": {
                    "prompt": "Identify the discretionary spending you could trim by 10 percent "
                    "for "
                    "a year or two, and what you would restore first.",
                    "profile_concepts": [
                        "discretionary spending",
                        "essential spending",
                        "current withdrawal rate",
                    ],
                    "fallback": "Use the guardrail example and list three trims that total about "
                    "$4,000.",
                },
                "knowledge_checks": [
                    {
                        "question": "Guardrails trigger a spending change when:",
                        "options": [
                                       "Every January, regardless of markets",
                                       "Inflation is exactly 3 percent",
                                       "A neighbor retires",
                                       "The current withdrawal rate moves beyond preset upper or lower bounds",
                                   ],
                        "correct_index": 3,
                        "explanation": "The rule responds to the relationship between spending and "
                        "the remaining balance, not to the calendar alone.",
                    },
                    {
                        "question": "Why make small early trims instead of waiting?",
                        "options": [
                                       "Small corrections early can prevent much larger forced cuts or depletion later",
                                       "Taxes require it",
                                       "Spending cuts raise market returns",
                                       "Guardrails guarantee success",
                                   ],
                        "correct_index": 0,
                        "explanation": (
                            "Preserving capital early leaves more invested for a "
                            "recovery. Guardrails manage risk; they do not "
                            "eliminate it."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Dynamic spending adapts to markets; guardrails make adaptation a "
                    "preset rule based on the current withdrawal rate.",
                    "why_it_matters": "Planned flexibility is one of the strongest defenses "
                    "against "
                    "running out.",
                    "can_evaluate": "You can set guardrails, compute your current rate, and say "
                    "what adjustment a breach would trigger.",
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
                    "Sequence-of-returns risk is the danger that poor returns "
                    "arrive early in retirement, when the balance is largest "
                    "and withdrawals force selling at low prices, leaving fewer "
                    "shares to participate in any recovery. The same average "
                    "return in a different order can produce very different "
                    "outcomes once withdrawals are involved. Portfolio "
                    "depletion is the end state: the balance reaches zero "
                    "while spending needs remain, after which only guaranteed "
                    "income is left."
                ),
                "why_it_matters": (
                    "Average returns do not pay bills; the actual sequence "
                    "does. This is why retirement risk cannot be judged from "
                    "average return alone, and why early-retirement flexibility "
                    "and reserves matter disproportionately."
                ),
                "example": {
                    "title": "Same returns, different order",
                    "body": (
                        "Two retirees start with $1,000,000 and withdraw "
                        "$60,000 at each year-end for three years. Returns are "
                        "minus 20 percent, plus 10 percent, and plus 30 "
                        "percent, in different orders. Bad-first: the balance "
                        "goes $740,000, then $754,000, then about $920,000. "
                        "Good-first (plus 30, plus 10, minus 20): $1,240,000, "
                        "then $1,304,000, then about $983,000. Identical "
                        "returns, a roughly $63,000 difference after only three "
                        "years, which then compounds. Without withdrawals, both "
                        "orders would end at the same balance."
                    ),
                },
                "visualization": {
                    "kind": "line",
                    "title": "Bad-first versus good-first return sequences",
                    "description": (
                        "Two labeled lines over three years from $1,000,000 "
                        "with $60,000 annual withdrawals: bad-first ends near "
                        "$920,000, good-first near $983,000, with each year's "
                        "balance marked."
                    ),
                    "alt_text": (
                        "With identical returns in different orders and $60,000 "
                        "yearly withdrawals, the bad-first sequence ends near "
                        "$920,000 and the good-first sequence near $983,000 "
                        "after three years."
                    ),
                },
                "experiment": {
                    "title": "An early crash, then recovery",
                    "instructions": (
                        "Introduce a major decline in year one or two, then "
                        "compare fixed spending, a temporary trim, and a lower "
                        "starting rate on the ending balance and depletion age."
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
                    "observe": "The earlier the decline, the more damage the same withdrawal does; "
                    "flexibility early is worth more than flexibility late.",
                },
                "connect": {
                    "prompt": "Ask what a 30 percent decline in your first retirement years would "
                    "force you to change, and what you would change first.",
                    "profile_concepts": [
                        "portfolio balance",
                        "annual withdrawal",
                        "essential spending",
                        "cash reserves",
                    ],
                    "fallback": "Recompute the two sequences with $40,000 withdrawals and compare "
                    "the gap.",
                },
                "knowledge_checks": [
                    {
                        "question": "Sequence-of-returns risk exists mainly because:",
                        "options": [
                                       "Averages are always wrong",
                                       "Withdrawals after early losses sell more shares at low prices",
                                       "Markets always fall first",
                                       "Inflation is constant",
                                   ],
                        "correct_index": 1,
                        "explanation": (
                            "Without withdrawals, order does not change the end "
                            "balance. Withdrawals make early losses permanently "
                            "remove shares before a recovery."
                        ),
                    },
                    {
                        "question": "Portfolio depletion means:",
                        "options": [
                                       "A down year",
                                       "Rebalancing",
                                       "The balance reaches zero while spending needs remain",
                                       "Taking an RMD",
                                   ],
                        "correct_index": 2,
                        "explanation": "Depletion is exhaustion of the portfolio, leaving only "
                        "guaranteed income.",
                    },
                ],
                "summary": {
                    "learned": "The order of returns matters once you withdraw; early losses do "
                    "disproportionate damage.",
                    "why_it_matters": "Plans must survive bad sequences, not just achieve good "
                    "averages.",
                    "can_evaluate": "You can stress-test a plan against an early crash and judge "
                    "the response options.",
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
                    (
                    'A cash reserve is money set aside in savings or cash-like holdings to fund '
                    'near-term spending, often one to two years of withdrawals, so a market '
                    'decline does not force selling investments at low prices. Its cost is lower '
                    'expected return and inflation erosion, so bigger is not automatically '
                    'better, and a reserve is part of your overall allocation: spending it first '
                    'leaves the remainder more stock-heavy unless you rebalance. Withdrawal '
                    'ordering is the choice of which account to draw from each year: taxable, '
                    'traditional, or Roth. A common starting heuristic is to spend taxable money '
                    'first, then traditional, preserving tax-free Roth growth longest, but the '
                    'right order depends on tax brackets, RMDs, and other income; sometimes '
                    'drawing traditional money earlier, in low-income years, reduces later forced '
                    'RMD income. Detailed tax ordering is a later module; here the point is that '
                    'ordering is a decision with tax consequences, not an afterthought.'
                    )
                ),
                "why_it_matters": (
                    "Reserves buy time during declines, which is exactly when "
                    "sequence risk bites. Ordering determines each year's "
                    "taxable income, which affects tax brackets and "
                    "income-based Medicare premiums, so two retirees spending "
                    "the same amount can pay very different tax."
                ),
                "example": {
                    "title": "Two years of withdrawals in reserve",
                    "body": (
                        "A retiree needing $40,000 a year from investments "
                        "holds $80,000 in cash reserves and $920,000 invested. "
                        "If markets fall 25 percent, spending for two years can "
                        "come from reserves while investments recover, instead "
                        "of selling about $40,000 a year at depressed prices. "
                        "The trade-off: if cash earns 2 percent while inflation "
                        "is 3 percent, the reserve loses about 1 percent of "
                        "purchasing power a year, roughly $800 on $80,000, the "
                        "price of the insurance."
                    ),
                },
                "visualization": {
                    "kind": "stacked_bar",
                    "title": "Reserve plus invested portfolio",
                    "description": (
                        "A stacked bar of $1,000,000 split into an $80,000 cash "
                        "reserve labeled as two years of withdrawals and "
                        "$920,000 invested."
                    ),
                    "alt_text": (
                        "Of $1,000,000, $80,000 is held as a cash reserve "
                        "covering two years of $40,000 withdrawals, and $920,000 "
                        "remains invested."
                    ),
                },
                "experiment": {
                    "title": "Reserve size versus drag",
                    "instructions": (
                        "Vary reserve years from zero to five and compare "
                        "behavior in an early-crash scenario against the "
                        "long-run cost of holding cash in a normal scenario."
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
                    "observe": "Reserves help most in early declines and cost most in long calm "
                    "periods; the right size is a risk decision.",
                },
                "connect": {
                    "prompt": "Count how many years of investment withdrawals your cash could "
                    "cover, and list your accounts in the order you currently draw from "
                    "them.",
                    "profile_concepts": [
                        "cash reserves",
                        "annual withdrawal",
                        "balances by account type",
                    ],
                    "fallback": "Use the $80,000 reserve example and decide whether one, two, or "
                    "three years fits your comfort.",
                },
                "knowledge_checks": [
                    {
                        "question": "The main purpose of a cash reserve in retirement is to:",
                        "options": [
                                       "Fund spending during market declines without forced selling",
                                       "Earn the highest return",
                                       "Avoid all taxes",
                                       "Replace guaranteed income",
                                   ],
                        "correct_index": 0,
                        "explanation": "Reserves buy time. Their cost is lower expected return and "
                        "inflation erosion.",
                    },
                    {
                        "question": "Withdrawal ordering matters mainly because:",
                        "options": [
                                       "Accounts must be emptied alphabetically",
                                       "Roth withdrawals are always taxable",
                                       "The source account determines taxable income and future flexibility",
                                       "It has no effect",
                                   ],
                        "correct_index": 2,
                        "explanation": (
                            "Taxable, traditional, and Roth withdrawals are taxed "
                            "differently and affect later RMDs, so ordering "
                            "changes lifetime tax."
                        ),
                    },
                ],
                "summary": {
                    "learned": "Cash reserves buffer sequence risk at a measurable cost; "
                    "withdrawal "
                    "ordering shapes taxes year by year.",
                    "why_it_matters": "Both choices convert market and tax uncertainty into "
                    "manageable decisions.",
                    "can_evaluate": "You can size a reserve deliberately and explain the tax "
                    "effect "
                    "of drawing from each account.",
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
        "definition": "Something you own that has value, such as a home, savings, or investments.",
        "module_numbers": [1],
    },
    {
        "term": "Asset allocation",
        "definition": "The target mixture of a portfolio among stocks, bonds, and cash.",
        "module_numbers": [3],
    },
    {
        "term": "Bond",
        "definition": "A loan to a government or company that pays interest and returns principal "
        "at maturity, subject to the issuer's ability to pay.",
        "module_numbers": [3],
    },
    {
        "term": "Capital gain",
        "definition": "Profit from selling an asset for more than its cost basis; generally taxed, "
        "with special rates for assets held more than a year.",
        "module_numbers": [1, 3],
    },
    {
        "term": "Cash flow",
        "definition": "Money coming in minus money going out over a period, such as a month or a "
        "year.",
        "module_numbers": [1, 2],
    },
    {
        "term": "Cash reserve",
        "definition": "Cash or cash-like holdings set aside to fund near-term spending without "
        "selling investments.",
        "module_numbers": [5],
    },
    {
        "term": "Compound growth",
        "definition": "Growth in which earnings themselves earn returns, so growth accelerates "
        "over "
        "time; inflation compounds the same way.",
        "module_numbers": [3, 4],
    },
    {
        "term": "Consumer Price Index (CPI)",
        "definition": "A Bureau of Labor Statistics index tracking price changes for a basket of "
        "goods and services.",
        "module_numbers": [4],
    },
    {
        "term": "Cost-of-living adjustment (COLA)",
        "definition": "A periodic increase in a benefit, such as Social Security, intended to "
        "offset inflation.",
        "module_numbers": [1, 2, 4],
    },
    {
        "term": "Discretionary expenses",
        "definition": "Spending you could reduce or postpone, such as travel and dining out.",
        "module_numbers": [2, 5],
    },
    {
        "term": "Diversification",
        "definition": "Spreading investments across many holdings so no single failure dominates "
        "the outcome.",
        "module_numbers": [3],
    },
    {
        "term": "Dividend",
        "definition": "A payment a company or fund makes to shareholders from earnings; not "
        "guaranteed.",
        "module_numbers": [2, 3],
    },
    {
        "term": "Essential expenses",
        "definition": "Spending that must be covered, such as housing, food, insurance, "
        "healthcare, "
        "and taxes.",
        "module_numbers": [2],
    },
    {
        "term": "Exchange-traded fund (ETF)",
        "definition": "A basket of investments that trades on an exchange throughout the day.",
        "module_numbers": [3],
    },
    {
        "term": "Expense ratio",
        "definition": "A fund's annual operating cost expressed as a percentage of its assets, "
        "deducted from returns.",
        "module_numbers": [3],
    },
    {
        "term": "Gross income",
        "definition": "Income before taxes and other deductions.",
        "module_numbers": [2],
    },
    {
        "term": "Guaranteed income",
        "definition": "Income set by program or plan rules rather than market returns, such as "
        "Social Security or a pension.",
        "module_numbers": [1, 2],
    },
    {
        "term": "Guardrails",
        "definition": "Preset upper and lower bounds on the current withdrawal rate that trigger "
        "modest spending adjustments.",
        "module_numbers": [5],
    },
    {
        "term": "Home equity",
        "definition": "A home's value minus the debt owed against it, before selling costs.",
        "module_numbers": [1],
    },
    {
        "term": "Income gap",
        "definition": "Spending minus reliable income; the amount investments or other sources "
        "must "
        "supply.",
        "module_numbers": [2],
    },
    {
        "term": "Index fund",
        "definition": "A fund that aims to track a market index rather than select individual "
        "securities.",
        "module_numbers": [3],
    },
    {
        "term": "Inflation",
        "definition": "A general rise in prices over time, reducing the purchasing power of a "
        "dollar.",
        "module_numbers": [4],
    },
    {
        "term": "Interest",
        "definition": "Payment for lending money, received by bondholders and savers.",
        "module_numbers": [2, 3],
    },
    {
        "term": "Investable assets",
        "definition": "Assets held in accounts that can fund spending, excluding a home and "
        "belongings.",
        "module_numbers": [1],
    },
    {
        "term": "Liability",
        "definition": "Something you owe, such as a mortgage, car loan, or credit-card balance.",
        "module_numbers": [1],
    },
    {
        "term": "Liquid asset",
        "definition": "An asset convertible to cash quickly at a predictable value, such as a "
        "savings account.",
        "module_numbers": [1],
    },
    {
        "term": "Mutual fund",
        "definition": "A pooled basket of investments priced once a day, bought and sold through "
        "the fund.",
        "module_numbers": [3],
    },
    {
        "term": "Net income",
        "definition": "Income after taxes and deductions; the amount available to spend.",
        "module_numbers": [2],
    },
    {
        "term": "Net worth",
        "definition": "Total assets minus total liabilities at a point in time.",
        "module_numbers": [1],
    },
    {
        "term": "Ordinary income",
        "definition": "Income taxed at regular income-tax rates, including most traditional "
        "retirement withdrawals and pensions.",
        "module_numbers": [1, 2],
    },
    {
        "term": "Pension",
        "definition": "A monthly retirement payment from a former employer's plan, under that "
        "plan's terms.",
        "module_numbers": [1, 4],
    },
    {
        "term": "Portfolio depletion",
        "definition": "Exhaustion of a portfolio, leaving only guaranteed income.",
        "module_numbers": [5],
    },
    {
        "term": "Purchasing power",
        "definition": "What an amount of money can actually buy; real value after inflation.",
        "module_numbers": [4],
    },
    {
        "term": "Real return",
        "definition": "Investment return after inflation; approximately nominal return minus "
        "inflation.",
        "module_numbers": [3, 4],
    },
    {
        "term": "Rebalancing",
        "definition": "Restoring a portfolio to its target allocation by trimming what grew and "
        "adding to what lagged.",
        "module_numbers": [3],
    },
    {
        "term": "Required minimum distribution (RMD)",
        "definition": "The minimum amount tax rules require be withdrawn each year from most "
        "traditional retirement accounts after a specified age (73 or 75 depending on "
        "birth year under current law).",
        "module_numbers": [2, 5],
    },
    {
        "term": "Roth IRA",
        "definition": "An Individual Retirement Account funded with after-tax money; qualified "
        "withdrawals in retirement are tax-free and owners face no lifetime RMDs.",
        "module_numbers": [1, 2],
    },
    {
        "term": "Sequence-of-returns risk",
        "definition": "The risk that poor returns early in retirement, combined with withdrawals, "
        "permanently impair a portfolio.",
        "module_numbers": [3, 5],
    },
    {"term": "Stock", "definition": "A share of ownership in a company.", "module_numbers": [3]},
    {
        "term": "Taxable brokerage account",
        "definition": "An investment account without a retirement tax wrapper; earnings are "
        "generally taxed as received and gains when sold.",
        "module_numbers": [1],
    },
    {
        "term": "Traditional IRA",
        "definition": "An Individual Retirement Account that may give a tax deduction for "
        "contributions, grows tax-deferred, and is taxed as ordinary income on "
        "withdrawal.",
        "module_numbers": [1, 2],
    },
    {
        "term": "Variable income",
        "definition": "Income that moves with markets or choices, such as dividends and portfolio "
        "withdrawals.",
        "module_numbers": [1],
    },
    {
        "term": "Volatility",
        "definition": "How widely returns swing around their average; a common measure of "
        "investment risk.",
        "module_numbers": [3, 5],
    },
    {
        "term": "Withdrawal",
        "definition": "Money taken from investments to spend, whether from earnings, sales, or "
        "both.",
        "module_numbers": [2, 5],
    },
    {
        "term": "Withdrawal ordering",
        "definition": "The choice of which account type to draw from each year, with tax "
        "consequences.",
        "module_numbers": [5],
    },
    {
        "term": "Withdrawal rate",
        "definition": "A withdrawal divided by portfolio value; the initial rate uses the first "
        "year and starting balance.",
        "module_numbers": [5],
    },
]

SOURCES = [
    {
        "id": "irs-traditional-roth-iras",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Traditional and Roth IRAs",
        "url": "https://www.irs.gov/retirement-plans/traditional-and-roth-iras",
        "applies": "Tax year 2026 structure; contribution and income limits are adjusted "
        "periodically, see the IRS page for current figures.",
    },
    {
        "id": "irs-rmd",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Required minimum distributions",
        "url": "https://www.irs.gov/retirement-plans/required-minimum-distributions",
        "applies": "Current law as of tax year 2026: RMD age 73 for those born 1951-1959 and 75 "
        "for "
        "those born in 1960 or later.",
    },
    {
        "id": "irs-capital-gains",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Topic No. 409, Capital gains and losses",
        "url": "https://www.irs.gov/taxtopics/tc409",
        "applies": "Tax year 2026; rates and thresholds depend on income and filing status.",
    },
    {
        "id": "irs-social-security-taxation",
        "publisher": "Internal Revenue Service (IRS)",
        "title": "Topic No. 423, Social Security and equivalent railroad retirement benefits",
        "url": "https://www.irs.gov/taxtopics/tc423",
        "applies": "Tax year 2026; up to 85 percent of benefits may be taxable depending on "
        "combined income.",
    },
    {
        "id": "ssa-retirement-benefits",
        "publisher": "Social Security Administration (SSA)",
        "title": "Retirement benefits",
        "url": "https://www.ssa.gov/benefits/retirement/",
        "applies": "Program rules current as of 2026; benefit amounts depend on earnings record "
        "and "
        "claiming age.",
    },
    {
        "id": "ssa-cola",
        "publisher": "Social Security Administration (SSA)",
        "title": "Cost-of-living adjustment (COLA)",
        "url": "https://www.ssa.gov/news/cola/",
        "applies": "Annual COLA determined from Consumer Price Index data; see the SSA page for "
        "the "
        "current year.",
    },
    {
        "id": "pbgc-pension-basics",
        "publisher": "Pension Benefit Guaranty Corporation (PBGC)",
        "title": "Pension basics and PBGC guarantees",
        "url": "https://www.pbgc.gov/workers-retirees/learn",
        "applies": "Defined-benefit pension guarantees current as of 2026, subject to statutory "
        "limits.",
    },
    {
        "id": "sec-investor-basics",
        "publisher": "U.S. Securities and Exchange Commission (SEC), Investor.gov",
        "title": "Introduction to investing",
        "url": "https://www.investor.gov/introduction-investing",
        "applies": "General investor education, current as of 2026.",
    },
    {
        "id": "sec-funds-etfs",
        "publisher": "U.S. Securities and Exchange Commission (SEC), Investor.gov",
        "title": "Mutual funds and exchange-traded funds (ETFs)",
        "url": "https://www.investor.gov/introduction-investing/"
        "investing-basics/investment-products/"
        "mutual-funds-and-exchange-traded-funds-etfs",
        "applies": "General investor education, current as of 2026.",
    },
    {
        "id": "sec-diversification-allocation",
        "publisher": "U.S. Securities and Exchange Commission (SEC), Investor.gov",
        "title": "Asset allocation and diversification",
        "url": "https://www.investor.gov/introduction-investing/getting-started/asset-allocation",
        "applies": "General investor education, current as of 2026.",
    },
    {
        "id": "finra-bonds",
        "publisher": "Financial Industry Regulatory Authority (FINRA)",
        "title": "Bonds",
        "url": "https://www.finra.org/investors/investing/investment-products/bonds",
        "applies": "General investor education, current as of 2026.",
    },
    {
        "id": "finra-fund-fees",
        "publisher": "Financial Industry Regulatory Authority (FINRA)",
        "title": "Mutual fund fees and expenses",
        "url": "https://www.finra.org/investors/investing/investment-products/mutual-funds/fees",
        "applies": "General investor education, current as of 2026.",
    },
    {
        "id": "bls-cpi",
        "publisher": "U.S. Bureau of Labor Statistics (BLS)",
        "title": "Consumer Price Index",
        "url": "https://www.bls.gov/cpi/",
        "applies": "Monthly price-index data; see the BLS page for the latest release and "
        "methodology.",
    },
    {
        "id": "federal-reserve-inflation",
        "publisher": "Board of Governors of the Federal Reserve System",
        "title": "What is inflation and how does the Federal Reserve evaluate changes in the rate "
        "of inflation?",
        "url": "https://www.federalreserve.gov/faqs/economy_14400.htm",
        "applies": "General explanation current as of 2026, including the 2 percent longer-run "
        "inflation goal.",
    },
    {
        "id": "cms-healthcare-spending",
        "publisher": "Centers for Medicare & Medicaid Services (CMS)",
        "title": "National health expenditure data",
        "url": "https://www.cms.gov/data-research/"
        "statistics-trends-and-reports/national-health-expenditure-data",
        "applies": "Historical healthcare spending data through the latest CMS release; not a "
        "forecast for any household.",
    },
    {
        "id": "fdic-deposit-insurance",
        "publisher": "Federal Deposit Insurance Corporation (FDIC)",
        "title": "Deposit insurance",
        "url": "https://www.fdic.gov/resources/deposit-insurance",
        "applies": "Deposit insurance rules current as of 2026, generally $250,000 per depositor, "
        "per insured bank, per ownership category.",
    },
    {
        "id": "cfpb-net-worth",
        "publisher": "Consumer Financial Protection Bureau (CFPB)",
        "title": "Tools and resources for managing money and debt",
        "url": "https://www.consumerfinance.gov/consumer-tools/",
        "applies": "General consumer education current as of 2026.",
    },
    {
        "id": "bengen-1994",
        "publisher": "Journal of Financial Planning (William P. Bengen)",
        "title": "Determining withdrawal rates using historical data (1994)",
        "url": "https://www.financialplanningassociation.org/learning/publications/journal",
        "applies": "Historical U.S. market data study; the origin of the 4 percent rule of thumb, "
        "not a guarantee.",
    },
    {
        "id": "trinity-study",
        "publisher": "AAII Journal (Cooley, Hubbard, and Walz)",
        "title": "Retirement savings: choosing a withdrawal rate that is sustainable (1998, "
        "updated "
        "later)",
        "url": "https://www.aaii.com/journal",
        "applies": "Historical U.S. market data study of portfolio success rates; past performance "
        "does not guarantee future results.",
    },
    {
        "id": "guyton-klinger-2006",
        "publisher": "Journal of Financial Planning (Guyton and Klinger)",
        "title": "Decision rules and maximum initial withdrawal rates (2006)",
        "url": "https://www.financialplanningassociation.org/sites/default/files/2020-05/5%20Decision%20Rules%20and%20Maximum%20Initial%20Withdrawal%20Rates.pdf",
        "applies": (
                   'Monte Carlo research on dynamic withdrawal decision rules; the capital- '
                   'preservation and prosperity guardrails trigger 10 percent adjustments when '
                   'the current rate moves more than 20 percent from the initial rate.'
                   ),
    },
    {
        "id": "morningstar-safe-withdrawal",
        "publisher": "Morningstar",
        "title": "State of retirement income: safe withdrawal rate research",
        "url": "https://assets.contentstack.io/v3/assets/blt9415ea4cc4157833/bltb73b87c5d0c70ead/The_State_of_Retirement_Income_2025.pdf",
        "applies": (
                   '2025 edition (data as of September 30, 2025): 3.9 percent base-case starting '
                   'rate for 30 years at a 90 percent modeled success target, using forward- '
                   'looking assumptions; estimates vary by year, not a guarantee.'
                   ),
    },
]
