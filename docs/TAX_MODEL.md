# Tax Model

This document describes every tax rule encoded in the simulator, with bracket tables and formulas sufficient to audit the engine line-by-line against a spreadsheet or against IRS / FTB source documents.

---

## 1. Scope

- **Jurisdictions modeled:** US federal income tax, federal long-term capital gains tax, the Net Investment Income Tax (NIIT), Medicare IRMAA surcharges, payroll taxes on wages (FICA, plus California SDI), and **state income tax for all 50 states + DC** (`retirement_sim/state_tax_data.py`).
- **Tax year baseline:** **2026** for every federal figure (brackets, standard deduction and its 65+ add-on, the OBBBA senior deduction, LTCG thresholds, contribution limits, the Social Security wage base and earnings test, the Roth IRA and student-loan phase-outs, the child tax credit), for Medicare IRMAA (2026 CMS tiers), for ACA credits (Rev. Proc. 2025-25; with a ZIP code or state set under Assumptions, the 2027 plan year's Rev. Proc. 2026-26 table and the 2026 poverty guidelines instead, as one bundle, see `METHODOLOGY.md` §11) and for **every state table** (all 50 states and DC). Sources and the rows that differ from them on purpose are in [`DATA_SOURCES.md`](DATA_SOURCES.md). The federal, Medicare, ACA and California 2026 figures were checked against primary sources in November 2026; the state tables come from BiggerPockets Money's compilation and were not re-fetched from the state agencies. The report, with quotes and links, is [`docs/data_sources/2026_verification.md`](data_sources/2026_verification.md).
- **Real frame:** the engine runs in an **all-real (today's-dollars) frame**: statutory items that are CPI-indexed in reality (federal ordinary/LTCG brackets, standard deduction and its 65+ add-on, contribution limits, the Social Security wage base, IRMAA tiers, ACA percentages, state tables) are held **flat at their real values**. Amounts that are *not* indexed in reality — **NIIT** ($250k/$200k), the **Additional Medicare Tax** ($250k/$200k), the **Social Security taxation** thresholds, the child-tax-credit phase-out, the $2,500 student-loan cap and the **senior deduction** ($6,000 and its $75k/$150k phase-out start) — decay in real terms over the horizon (`real_frozen_threshold`; a conservative, realistic bias). See `METHODOLOGY.md` §4.
- **Granularity:** working-year pay is taxed once per year by `working_year_taxes` (§2.4); retirement-year taxes are computed incrementally as income is recognized (withdrawals, RMDs, conversions, Social Security), each priced as the change in the whole year's federal tax on the income already on the return (§3.3).
- **Filing status:** `FILING_STATUS` — **Married filing jointly**, **Single** or **Head of household** — selects every status-dependent table below, for the whole plan. An **unmarried couple** (a partner in the plan with a status other than MFJ) files **two returns**: you on `FILING_STATUS`, your partner as Single, each person's wages, withdrawals, RMDs, conversions, gains and Social Security on their own return (`files_two_returns()`, `return_status()`). Married filing separately (MFS) and qualifying widow(er) are not modeled:
there are no MFS brackets, IRMAA tiers, ACA, NIIT, Roth or senior-deduction
rules anywhere in the engine. An MFS value from a saved, imported or API
config is **rejected** (`config.normalize_filing_status` raises) rather
than silently becoming MFJ, because in law MFS filers are generally
ineligible for the ACA premium tax credit, apart from narrow
domestic-abuse / spousal-abandonment exceptions, and face their own IRMAA
tiers and thresholds.
- **Out of scope by design:** AMT, self-employment tax, tax credits other than the child tax credit (last subsection of section 11) and California's exemption credits (§4.1; the earned-income credit and other state credits are out), itemized deductions, city/county income taxes, estate and gift tax, foreign-tax credits.

---

## 2. Federal income tax (2026)

### 2.1 Ordinary-income brackets

Rev. Proc. 2025-32 §4.01. Head of household is its own schedule: its 24% and 32% bands end below the single ones.

| Rate | Married filing jointly | Single | Head of household |
|------|------------------------|--------|-------------------|
| 10%  | $0 – $24,800           | $0 – $12,400 | $0 – $17,700 |
| 12%  | – $100,800             | – $50,400 | – $67,450 |
| 22%  | – $211,400             | – $105,700 | – $105,700 |
| 24%  | – $403,550             | – $201,775 | – $201,750 |
| 32%  | – $512,450             | – $256,225 | – $256,200 |
| 35%  | – $768,700             | – $640,600 | – $640,600 |
| 37%  | above                  | above | above |

### 2.2 Standard deduction (2026)

| Filing status | Standard deduction | Per person 65+ |
|---------------|--------------------|----------------|
| MFJ           | $32,200            | +$1,650 per spouse |
| Single        | $16,100            | +$2,050 |
| HOH           | $24,150            | +$2,050 |

Rev. Proc. 2025-32 §4.14 (the OBBBA 2025 base, indexed). The 65+ add-on figures come from the same Rev. Proc.; they are not in the verification report. The engine never itemizes: the standard deduction is always taken. (`STANDARD_DEDUCTION_*_2024` remain as aliases of the 2026 values.)

### 2.2a Senior deduction (OBBBA, tax years 2025–2028)

`senior_deduction()` adds **$6,000 for each person on the return who is 65 or older by year end**, on top of the 65+ add-on. Each person's $6,000 is reduced by **6% of MAGI above $75,000** (single / head of household) or **$150,000** (joint), so it is gone at $175,000 / $250,000; a couple 65+ loses 12 cents per dollar above $150,000. A married couple must file jointly to claim it; an unmarried couple's two Single returns each qualify on their own. 26 U.S.C. §151(d)(5)(C).

- **Years:** plan year 0 is `CURRENT_YEAR` (2026), so the deduction applies while `CURRENT_YEAR + years_from_start ≤ 2028` and stops after (`SENIOR_DEDUCTION_LAST_YEAR`).
- **Not indexed:** the $6,000 and the phase-out starts are fixed dollars, so they shrink in real terms (`real_frozen_threshold`).
- **MAGI** is the return's income recognized so far (ordinary income plus realized gains). In retirement years the deduction is taken at the MAGI before and after each piece of income (ordinary income or a gain), so the phase-out's extra marginal rate shows up whatever order the income arrives in (§3.3).
- Switch: `MODEL_SENIOR_DEDUCTION`.

Example (MFJ, both 66, 2026, MAGI $200,000): 2 × ($6,000 − 6% × $50,000) = **$6,000**, on top of $32,200 + 2 × $1,650.

### 2.3 Income types flowing into ordinary income

- Wages, salary, bonuses, RSUs (in the year of vest), less pre-tax 401(k) and HSA deferrals
- Other income (`YOUR_OTHER_INCOME` / `PARTNER_OTHER_INCOME`)
- The taxable share of a pension (`YOUR_PENSION_*` / `PARTNER_PENSION_*`): ordinary income on the recipient's return from its start age, working or retired, with the state's retirement-income exclusion (shared with that person's 401(k)/IRA distributions) and no FICA. The untaxed share is not income. It counts in provisional income (§5), ACA MAGI and the IRMAA lookback (§7). The survivor share is not applied (no mortality model).
- Traditional 401(k) and Traditional IRA withdrawals, RMDs, 72(t) distributions
- Roth **conversions** (in the year of conversion)
- Taxable portion of Social Security (§5)
- HSA non-qualified distributions (plus the 20% penalty; see §8)

### 2.4 Working-year taxes and take-home

`config.working_year_taxes()` is the single source of the tax on a year's pay; `account_simulation.working_year_cashflow()` feeds it the year's pay and deferrals and the engine, the sidebar's Taxes panel (`ui/utils/derived.compute_taxes`) and the tax chart all read the result:

```
federal  = brackets(status)[ wages + other − pre-tax 401(k) − HSA − student loan interest
                              − standard deduction (incl. 65+ add-on and senior deduction) ]
                                                                                    (per return)
state    = state brackets(status)[ state income − student loan interest − state deduction ]
           − state exemption credits + state surtax + state payroll tax
FICA     = 6.2% × min(wages − HSA, $184,500)          per earner (2026 wage base)
         + 1.45% × (wages − HSA)                       per earner
         + 0.9% × max(0, return's wages − $250k/$200k) per return (Additional Medicare Tax)
take-home = wages + other − 401(k) (pre-tax and Roth) − HSA − federal − state − FICA
```

**Roth catch-up (SECURE 2.0, from 2026).** If a person's FICA wages in the prior year passed **$150,000** (`ROTH_CATCHUP_WAGE_THRESHOLD`; $145,000 indexed, the IRS figure for 2026), their 401(k) catch-up (the part of the deferral above the $24,500 regular limit: $8,000 at 50+, $11,250 at 60-63) is Roth: it doesn't lower taxable pay and lands in the Roth account (`your_roth_ira` / `partner_roth_ira`; the engine has no separate Roth 401(k), and the tax treatment is the same). Prior-year wages are the comp table's row for the year before (the partner's salary a year earlier); the sidebar's Taxes panel uses this year's pay. Switch: `MODEL_ROTH_CATCHUP_RULE`.

**Student loan interest deduction.** Interest paid on `DEBTS` of kind `student_loan` (`config.student_loan_interest_for_age`, from the payoff math) is deducted above the line, up to **$2,500** a year, phased out linearly over modified AGI (AGI before this deduction) of **$85,000-$100,000** (single, head of household) or **$175,000-$205,000** (joint). The cap has never been indexed, so it decays in real terms like NIIT; the ranges are indexed and stay flat. States are assumed to follow the federal deduction. It goes on your return (on an unmarried couple's two returns, yours). Working years only. Switch: `STUDENT_LOAN_INTEREST_DEDUCTION_MAX = 0`.

401(k) deferrals remain FICA wages; HSA contributions made through payroll do not. An employer HSA deposit (`YOUR_HSA_MATCH`) is neither federal income nor FICA wages; California and New Jersey add it to state taxable income, as they do your own HSA contributions. On a joint return each spouse's share of the income tax is pro-rata to their taxable income (used to attribute savings to each person's accounts). A comp-table row that sets `after_tax` overrides the primary's computed take-home.

The employer 401(k) match is `min(deferral, match % × base)`, per person, on the whole deferral (a Roth catch-up included). The partner's Roth IRA contribution is limited by the IRA limit and earned income, with no income phase-out: above the direct-Roth range it is a backdoor Roth, as the primary's `YOUR_BACKDOOR_ROTH` is. The direct part (what the phase-out allows at the return's MAGI, approximated by its AGI) is booked as contribution basis and the backdoor part as a nontaxable conversion layer, for each person alike, so withdrawability follows the same ordering rules for both.

---

## 3. Federal long-term capital gains (2026)

### 3.1 LTCG brackets

Rev. Proc. 2025-32 §4.03.

| Rate | Married filing jointly | Single | Head of household |
|------|------------------------|--------|-------------------|
| 0%   | $0 – $98,900           | $0 – $49,450 | $0 – $66,200 |
| 15%  | – $613,700             | – $545,500 | – $579,600 |
| 20%  | above                  | above | above |

LTCG stacks **on top of** taxable ordinary income on the same return: ordinary brackets fill first, then the LTCG brackets begin at that level (IRS Qualified Dividends and Capital Gain Tax Worksheet). Gains realized earlier in the year are part of the stacking base. The deduction reduces ordinary income first; any part left over (ordinary income below the deduction) reduces the gains.

### 3.2 Application to taxable-brokerage withdrawals

Each taxable brokerage carries its own adjusted cost basis. Enter it per owner (`YOUR_BROKERAGE_COST_BASIS` / `PARTNER_BROKERAGE_COST_BASIS`, or **I know the brokerage cost basis** under Accounts): what was paid for the holdings plus reinvested distributions, from the brokerage statement. `None` means unknown and keeps the historical assumption (`DEFAULT_COST_BASIS_RATIO = 0.5`) that half the starting balance is basis and half is unrealized gain, so a profile that does not state a basis projects as before. That assumption is not conservative for a low-basis account. An explicit basis may be 0 (every dollar sold is gain) or more than the balance (an underwater position). A basis stated with a zero balance is ignored for that run: there are no holdings for it to attach to, keeping it would invent a loss on the first contribution's sale, and it is not converted into an opening loss carryforward (still not an input, below).

On a withdrawal of size `W` from a brokerage with balance `B` and basis `C`, the realized gain is `W − C × W/B` (average-cost, pro-rata): only the gain portion is taxed, the basis falls by `C × W/B`, and contributions and reinvested surplus add to basis dollar for dollar while market returns change the balance only. The result is signed: basis above balance realizes a loss. Losses net against the same return's gains for the year (a partner's loss does not shelter the primary's gain on two separate returns; it does on a joint return), a remaining net loss deducts up to $3,000 against other income, and the excess carries forward to later years on that return, sheltering future gains including a home-sale gain (IRS Topic No. 409; the $1,500 married-filing-separately limit does not arise, as that status is not modeled). Only the part of the $3,000 deduction the year's taxable income absorbs is consumed: in a year whose ordinary income does not clear the deduction, the unused part carries forward too instead of being wasted (the Capital Loss Carryover Worksheet, IRS Pub. 550), so a saved loss survives low-income gap years whole. MAGI, NIIT, Social Security taxability and health-premium income all use the effective capital income after netting, the carryforward and the $3,000 limit, never the raw loss. State tax applies the same effective figure at the state's gain share (its exclusion applied symmetrically to a deductible loss); states' own loss and carryforward rules are not modeled state by state.

Basis is carried in today's dollars, like the rest of the engine. In law, securities basis is nominal and is not inflation-indexed (unlike the home-sale basis, which the engine does deflate), so this approximation effectively indexes brokerage basis and understates the taxable gain on long-held positions. It is kept for now so that stating a basis does not also silently change every existing projection; switching to nominal brokerage basis is a separate modeling change that would raise projected gains and taxes. Short-term capital gains, tax-lot selection, wash sales, dividends/interest/distribution tax drag, and basis step-up at death are not modeled, and an opening capital-loss carryforward from before the plan starts is not an input yet.

### 3.3 Order of income inside a year

The engine taxes income as it happens: a pension or IRA draw, a sale of shares, a Roth conversion, and Social Security at year end. The IRS return is one calculation on the whole year, so the engine books each event as the **change in one whole-year figure** (`AccountPortfolio._federal_year_tax`, `_marginal_federal`). For a return with ordinary income `O` (taxable Social Security included) and gains `G`:

Here `G` is the return's raw net realized gain/loss for the year (signed). The loss carryforward entering the year nets against it first, giving effective capital income `E`: a net gain in full, or a net loss limited to −$3,000 (the excess carries forward).

1. MAGI = `O + E`. The deduction (standard, 65+ add-on, senior deduction at that MAGI) is `D`.
2. Ordinary taxable income = `max(0, O + min(0, E) − D)`: a net loss deducts against ordinary income before the deduction. Ordinary tax comes from the ordinary brackets.
3. Gains taxed = `max(0, E) − max(0, D − O)`. They stack on top of ordinary taxable income for the 0 / 15 / 20% limits. The total (ordinary tax plus gains tax) is never more than the ordinary tax on all taxable income, the last line of the IRS worksheet (it saves at most $28.50 Single, $57 joint, for gains in the top of the 12% band).
4. NIIT = 3.8% × the lesser of `max(0, E)` and MAGI above the threshold. Return of basis and gains sheltered by a carryforward pay none.

An event's tax is this total after the event minus the total before it. The booked taxes therefore add up to the whole-year figure in any order. Income that arrives after a sale (a later pension draw, a Roth conversion, taxable Social Security) pushes the gains already sold up the 0 / 15 / 20% stack, takes back deduction that was sheltering them, shrinks the senior deduction and can bring NIIT, and that extra tax is charged to the later income. With no gains in the year this is the plain ordinary-tax schedule. State tax follows the same rule. A state taxes gains as ordinary income (less its capital-gains exclusion, for example Arkansas 50%), with no separate stack. Each event's state tax is the change in the state's tax on the whole year's base: ordinary income not exempted by the state, plus gains sold so far after the exclusion, less the state's deduction. So a pension draw or Roth conversion after a sale starts above the gains in the state's brackets, and the state tax booked is the same in either order.

On every fixture in `tools/tax_crosscheck/` the federal result equals BiggerPockets Money's engine to the cent. (BPM leaves out the worksheet's last line; no fixture falls in that range.)

---

## 4. State income tax (all states + DC; 2026 tables)

`STATE_CHOICE` is a two-letter code (or `"DC"`). `config.state_tax_rules(code, status)` reads the state's row in `state_tax_data.py`:

**Which state applies when.** Working years always use `STATE_CHOICE`.
Retirement-phase income (withdrawals, Roth conversions, RMDs, SEPP draws)
uses `RETIREMENT_STATE_CHOICE` when it is set, and `STATE_CHOICE` otherwise
(`_select_state_tax_brackets`; default `None`, so existing plans are
unchanged). The retirement choice applies to the **whole** retirement phase
at once — it is a "what if I retired in another state" switch (the Freedom
milestones check uses it that way), not a move model. There is no move-year
or part-year allocation, no domicile or source-income rule, and no credit
for taxes paid to another state. `HOME_EVENTS` house moves change housing
costs only; they do **not** change tax residency. A plan that moves late in
retirement will therefore overstate the saving from the new state in the
years before the move.

- **Brackets** by filing status (or a flat rate), applied to state income minus the state's **standard deduction** (`"federal"` = the federal amount) and **personal exemptions** (per person, two on a joint return).
- **Social Security**: `exempt` (most states), `taxed` (Montana, Utah: the federally taxable part), or exempt below an income limit (Minnesota, New Mexico, Rhode Island, Vermont).
- **Retirement-income exclusion**: per-person yearly amounts of traditional 401(k)/IRA distributions the state exempts from an age (e.g. Illinois and Mississippi all, Pennsylvania all after 59½, Iowa all at 55+, Georgia $35k at 62 / $65k at 65, New York $20k at 59½, South Carolina $3k / $10k at 65). Roth conversions never qualify.
- **Capital gains**: taxed as ordinary income, less a state exclusion where one exists (Arkansas 50%, South Carolina 44%, North Dakota 40%, Wisconsin 30%).
- **Wage quirks**: Pennsylvania taxes 401(k) deferrals; California and New Jersey tax HSA contributions; California State Disability Insurance (1.3% of all wages, the 2026 rate) is counted with state tax.
- **Exemption credits and surtax** (rows with `exemption_credits` / `surtax`; today only California): `config.state_income_tax` takes the nonrefundable credits off the bracket tax and adds the surtax on top.

Each row carries its **tax year** and a **confidence**: `high` (complete within rounding for a typical household), `medium` (rates and brackets right; a credit, phase-out or local tax left out — see the row's note), or `approx` (simplified or uncertain; the app labels the state approximate). As of this version: approximate: Alabama, Arkansas, Hawaii, Nebraska, South Carolina, Wisconsin. City and county income taxes (Maryland counties, NYC, Ohio/Pennsylvania/Michigan cities, Indiana counties…) are **not** included. `docs/state_tax_research_prompt.md` lists exactly what to verify.

Legacy values: `"No state tax"` (zero) and `"Other"` (flat `YOUR_MARGINAL_TAX_RATE` above the federal standard deduction, Social Security exempt). Unknown values fall back to `"CA"`. `MODEL_CA_EXEMPTS_SOCIAL_SECURITY = False` (historical name) turns every state's Social Security exemption off.

### 4.1 California (2026)

FTB Tax News, October 2026 (3.4% indexing). Brackets apply to taxable income after the standard deduction. Head of household is its own schedule.

| Rate  | Married filing jointly | Single | Head of household |
|-------|------------------------|--------|-------------------|
| 1.0%  | $0 – $22,912           | $0 – $11,456 | $0 – $22,927 |
| 2.0%  | – $54,314              | – $27,157 | – $54,316 |
| 4.0%  | – $85,722              | – $42,861 | – $70,018 |
| 6.0%  | – $118,996             | – $59,498 | – $86,654 |
| 8.0%  | – $150,394             | – $75,197 | – $102,356 |
| 9.3%  | – $768,218             | – $384,109 | – $522,385 |
| 10.3% | – $921,854             | – $460,927 | – $626,864 |
| 11.3% | – $1,536,426           | – $768,213 | – $1,044,771 |
| 12.3% | above                  | above | above |

- **Standard deduction:** $5,900 single, $11,800 joint and head of household.
- **Exemption credits** (nonrefundable, off the tax): personal $158 per person on the return ($316 joint), senior $158 per person 65+, dependent $491 per child under 17 (the child-tax-credit count; older dependents are left out). The senior figure is inferred from the 2025 Form 540, where personal, blind and senior are equal. Blind credits are not modeled.
- **Credit phase-out:** each credit falls by $6 for every $2,500 (or part) of AGI above **$260,778 single / $521,561 joint / $391,173 head of household**. These 2026 thresholds are **estimates** (2025 × 1.034): the FTB had not published them. The engine takes AGI as taxable income plus the deduction (in working years, the federal AGI of the return).
- **Behavioral Health Services Tax:** 1% of taxable income above **$1,000,000**, every filing status, added after the credits. It is a separate tax, not a tenth bracket.
- Capital gains are ordinary income; Social Security is exempt.

Example (single, $80,000 wages, under 65, no children): taxable $80,000 − $5,900 = $74,100 → bracket tax $3,223.12 − $158 credit = **$3,065.12**, plus SDI.

---

## 5. Social Security taxation

### 5.1 Provisional income

```
provisional_income = AGI_excluding_SS + 0.5 × SS_benefits
```

### 5.2 Thresholds

| Provisional income | MFJ | Single / HOH | Includable |
|---|---|---|---|
| below the first | $32,000 | $25,000 | 0% |
| between | $32,000 – $44,000 | $25,000 – $34,000 | up to 50% |
| above the second | > $44,000 | > $34,000 | up to 85% |

```
taxable_SS = 0                                              if PI ≤ t1
           = min(0.5 × (PI − t1), 0.5 × SS)                 if t1 < PI ≤ t2
           = min(0.85 × SS, 0.85 × (PI − t2) + min(0.5 × (t2 − t1), 0.5 × SS))   otherwise
```

The thresholds were set in 1983/1993 and are never indexed, so they decay in real terms. On two returns each person's own benefit and income are used, in working years as in retirement. State treatment follows §4 in both: taxable Social Security is its own income type in `working_year_taxes`, state-taxed only where the state's rule taxes it. Tax-exempt interest (an add-back in the IRS worksheet, and in ACA/IRMAA MAGI) is not an input anywhere, so it is $0 in every formula.

### 5.3 Earnings test

Benefits claimed before full retirement age while still working are reduced before any of this: $1 for every $2 of wages above $24,480, $1 for every $3 above $65,160 in the year of full retirement age (2026 limits, flat in today's dollars). Withheld benefits are not income. From full retirement age each component (own benefit, spousal top-up) is raised as if it had started later by the months withheld from that component. Full retirement age follows each person's birth year. See `METHODOLOGY.md` §12.4.

### 5.4 Example (MFJ)

SS $40,000; other AGI $60,000; provisional income $80,000 → 0.85 × 36,000 + 6,000 = $36,600, capped at 0.85 × 40,000 = **$34,000** taxable.

---

## 6. Net Investment Income Tax (NIIT)

- **Rate:** 3.8%
- **MAGI threshold:** $250,000 (MFJ), $200,000 (Single / HOH) — per return, never indexed (decays in real terms)

The tax applies to the **lesser** of net investment income (here: realized brokerage gains) and MAGI − threshold. It does not apply to Traditional 401(k)/IRA or Roth distributions, but those (and taxable Social Security) raise MAGI, so income that arrives after a sale can bring gains already sold into NIIT (§3.3).

---

## 7. Medicare premiums and IRMAA

Per person enrolled in Medicare (65+), `calculate_medicare_irmaa` charges the Part B premium of the MAGI tier, the Part D surcharge of that tier, and `MEDICARE_SUPPLEMENTAL_MONTHLY_PER_PERSON` ($200 a month: an **estimate** of a Part D plan, about $40, plus a Medigap Plan G, about $160; not a CMS figure). The 'medicare_*' healthcare bands then act as an all-in floor (`METHODOLOGY.md`). `MEDICARE_MONTHLY_PREMIUM` ($805.80, a couple at the standard tier) is a reference figure the engine does not read.

The tier is set by MAGI from **two years earlier** (2024 income sets 2026 premiums; SSA MAGI is AGI plus tax-exempt interest, usually from two-year-old IRS data). The engine records each return's MAGI every working and retirement year — wages, withdrawals, Roth conversions, realized and home-sale gains, taxable Social Security — and prices each enrollee from their own return's figure two years before, so a conversion or home sale at 63–64 sets premiums at 65–66 and a spike at 66 is charged at 68. Tax-exempt interest is not an input, so recorded MAGI is AGI as recognized. Plans starting at 64/65+ can seed the two pre-plan years (`IRMAA_PRIOR_MAGI_*`); unset, the first premium years fall back to current-year MAGI, stated as an assumption in `config.py`. SSA-44 relief after a qualifying life-changing event (work stoppage/reduction and the other listed events) is modeled only when explicitly switched on with the event age (`IRMAA_SSA44_RELIEF` / `IRMAA_SSA44_EVENT_AGE`); a Roth conversion or capital gain is not a qualifying event and relief is never assumed.

Enrollment is effectively at 65 for each adult. Not modeled: Medicare
before 65 (disability, ESRD/ALS), Part A premiums for those without
premium-free Part A, Medicare Advantage versus Medigap-plus-Part-D as a
choice (every enrollee is charged the flat $200/month Part D + Medigap
estimate, with no age, state or plan variation in supplemental premiums),
late-enrollment penalties, employer-size and creditable-coverage rules for
delaying Part B/D, and separate Part A/B/D deductibles and cost sharing
beyond the age-band all-in floors in `METHODOLOGY.md` §11.

### 7.1 2026 tiers (monthly, per person)

CMS fact sheet, November 14, 2025. Standard Part B premium $202.90; Part B deductible $283 (not modeled).

| MAGI (MFJ) | MAGI (individual) | Part B | Part D surcharge |
|------------|-------------------|--------|------------------|
| ≤ $218,000 | ≤ $109,000 | $202.90 | $0.00 |
| > $218,000 | > $109,000 | $284.10 | $14.50 |
| > $274,000 | > $137,000 | $405.80 | $37.50 |
| > $342,000 | > $171,000 | $527.50 | $60.40 |
| > $410,000 | > $205,000 | $649.20 | $83.30 |
| ≥ $750,000 | ≥ $500,000 | $689.90 | $91.00 |

An unmarried couple is priced per return: each person is tested on their own return's two-year-old MAGI against the individual tiers (halving the household total misstates both tiers when incomes are uneven). IRMAA tiers are indexed, so they are held flat in the real frame. Married filing separately — its own IRMAA tiers, and generally no premium tax credit — is not modeled and is rejected instead of being treated as MFJ. Remaining approximations: Medicare starts for the whole year at integer age 65 (no birthday-month proration), every enrollee is assumed to buy Part D plus Medigap (so Part D IRMAA always applies in a surcharge tier), and there is no premium Part A, late-enrollment penalty, disability Medicare, or delayed Part B under employer coverage.

### 7.2 ACA premium tax credit (2026)

Before Medicare, marketplace members pay `min(MAGI × applicable %, full benchmark price)` (`aca_applicable_pct`, `ACA_APPLICABLE_PCT_BANDS`, Rev. Proc. 2025-25). The percentage rises linearly inside each band:

| FPL | Applicable % |
|-----|--------------|
| below 133% | 2.10% |
| 133% – 150% | 3.14% → 4.19% |
| 150% – 200% | 4.19% → 6.60% |
| 200% – 250% | 6.60% → 8.44% |
| 250% – 300% | 8.44% → 9.96% |
| 300% – 400% | 9.96% |
| above 400% | no credit (full price) |

The enhanced credits expired December 31, 2025, so the 400% cliff is back: the IRS rule is household income "at least 100 percent but not more than 400 percent" of FPL, so exactly 400% keeps the credit and one dollar above loses it. **Legislative watch:** the House passed a 3-year extension in January 2026; the Senate had not acted as of November 2026, so current law is modeled. FPL is the 2025 HHS guideline ($15,650 + $5,500 per extra person), which sets 2026 coverage. The benchmark premium for a 40-year-old is $625 a month (KFF, a secondary source). ACA MAGI is AGI plus **nontaxable** Social Security (all benefits count; taxable SS is already in AGI) — claiming SS at 62 while on the marketplace therefore raises the premium share. An unmarried couple is two tax households, each priced on its own MAGI and household size, children on the primary's return. Below 100% FPL the law generally gives no credit (Medicaid in expansion states, a coverage gap elsewhere); Medicaid/CHIP and cost-sharing reductions are not modeled by state, and `ACA_BELOW_100_FPL_POLICY` states the convention: `"subsidized"` (default; the 2.10% band runs down, a Medicaid-like reading) or `"full_price"` (the coverage-gap reading). Employer coverage remains a binary assumption: a working partner's plan covers the pre-Medicare household, with no affordability/minimum-value test.

**ACA MAGI.** Premium-tax-credit household income is MAGI: AGI plus
**nontaxable Social Security** (all benefits count; the taxable part is
already in AGI), priced per tax household — an unmarried couple is two
households on their own MAGIs, children on the primary's return. Tax-exempt
interest and excluded foreign income are not modeled inputs, so they cannot
add to MAGI here. (IRMAA MAGI, by contrast, counts only taxable Social
Security, because it starts from AGI.)

Other ACA simplifications: no dependent-income inclusion or dependent
claiming rules; employer offers, COBRA and affordability/minimum-value
rules are represented only by the working-partner flag that switches
marketplace cost off; MFS premium-credit ineligibility (with its narrow
exceptions) does not arise because MFS is rejected (§1); and Medicaid/CHIP,
cost-sharing reductions and state premium credits are not modeled
(`METHODOLOGY.md` §11).
---

## 8. Early-withdrawal penalties and exceptions

The 10% additional tax on early distributions (IRC §72(t)) is modeled with
three opt-in exceptions, **all default off** (`retirement_sim/config.py`):
`RULE_OF_55_ENABLED`, `SEPP_72T_ENABLED` and `ROTH_LADDER_ENABLED`. With all
three off the baseline is the plain 59½ rule plus the Roth simplification
described below. Turning one on changes only that strategy; none of them is
assumed for you.

| Account / draw | Before 59½ | Exceptions and switches |
|---|---|---|
| Traditional 401(k) | Ordinary income + 10% | Rule of 55 (`RULE_OF_55_ENABLED`): penalty-free if separation age ≥ 55. SEPP draw (`SEPP_72T_ENABLED`): penalty-free, see below. |
| Traditional IRA | Ordinary income + 10% | SEPP draw only. The Rule of 55 never applies to an IRA. |
| Roth IRA / Roth 401(k), ladder off (default) | No tax, no penalty, any amount | Optimistic simplification: the whole Roth balance is treated as reachable contribution basis. Earnings and unseasoned conversions drawn early are **not** taxed or penalized. |
| Roth, ladder on (`ROTH_LADDER_ENABLED`) | Per-owner IRS ordering: Roth IRA contributions, then conversion cohorts oldest-first (10% recapture on the taxable part inside five taxable years), then earnings (taxable until qualified); Roth 401(k) pro-rata basis/earnings under its own clock | See §10.2. |
| HSA, qualified medical | Tax-free at any age | Drawn second, right after cash, when the need is medical (`METHODOLOGY.md` §7). |
| HSA, non-medical | Ordinary income + 20% before 65 | At/after 65: ordinary income only, no penalty. Medical stays tax-free. |

Penalties are added to the federal tax bill for that year. They are not
deductible against state tax. The owner's own age decides the penalty, so a
younger partner's traditional account is penalized even in a year the
primary is past 59½.

**Rule of 55 — what is modeled, and what is assumed.** In law (§72(t)(2)(A)(v))
the exception covers distributions from the qualified plan of the employer
you separated from, when the separation was during or after the calendar
year you reached 55 (age 50, or 25 years of service if earlier, for
qualified public-safety employees). It never covers an IRA, and rolling the
plan to an IRA forfeits it. The model implements only this much:
`calculate_early_withdrawal_penalty` waives the 10% on `traditional_401k`
draws when the switch is on, a separation age is known, that age is at
least 55, and the draw is at/after separation. Separation age is simply the
modeled retirement age (the partner's own retirement age for the partner).
The waiver also covers a designated Roth 401(k) distribution from that
plan: its earnings stay taxable until qualified, but no 10% additional
tax applies to them (or to in-plan-rollover recapture). With the switch
on, Roth conversions draw IRA money before the employer 401(k), so the
conversion strategy does not roll away the penalty-free access.
Assumed, not represented: the whole modeled 401(k) is the current
employer's plan and stays there (no rollover to an IRA, no prior-employer
balances mixed in), the plan permits the partial withdrawals the engine
takes, and separation happened at or after the 55th birthday — separating
earlier in the calendar year you turn 55 qualifies in law but is **not**
credited here, because ages are whole years. The public-safety age-50 rule
is not modeled. Income tax still applies; only the 10% is waived.

**SEPP / 72(t) — what is modeled, and what is assumed.** With
`SEPP_72T_ENABLED`, `_collect_sepp` takes a fixed annual payment from
traditional accounts in retirement years, taxed as ordinary income and
penalty-free, starting at `SEPP_72T_START_AGE` and stopping once both five
years have run and age 59½ is reached (the statutory lock-in: the longer of
five years or until 59½). The payment is locked in the first year it is
collected, from the then-current balance, using the **fixed-amortization**
method only (`sepp_72t_annual_amount`): balance amortized over an
interpolated anchor-point single-life table (`single_life_expectancy`) at
`SEPP_72T_RATE`. The other IRS methods (required-minimum-distribution,
fixed annuitization) and annual recalculation are not modeled, and the rate
is **not validated** against the IRS cap (the greater of 5% or 120% of the
federal mid-term rate) — entering a higher rate produces a payment the IRS
would not permit. `SEPP_72T_CARVEOUT` designates part of the traditional
balance as the notional sub-account the schedule acts on (0 = the whole
balance); the payment is computed on that amount and capped by what remains
in the notional ledger, which grows with returns. Limits to know:

- The schedule is the **primary's only**: the start age and life
  expectancy are theirs, payments are drawn pro-rata across the primary's
  traditional 401(k)/IRA accounts, and a partner's own SEPP is not an
  input. After-tax basis in those accounts is recovered pro-rata
  tax-free, as for any traditional distribution (likewise for RMDs).
- The carve-out is a **ledger, not a segregated account**. Roth
  conversions are not funded from the designated amount, and a
  discretionary draw or RMD that invades it shrinks the ledger to the
  traditional money that remains, so later payments cannot draw the
  same dollars twice. In law, modifying the series — extra draws from,
  or additions to, the designated account — busts it and retroactively
  penalizes every distribution taken, with interest. No bust or
  retroactive penalty is modeled, so the bridge income can be
  overstated after an invasion.
- A start age before retirement consumes lock-in years before the first
  modeled payment, because collection happens only in retirement years but
  the five-year clock is measured from `SEPP_72T_START_AGE`.
- Discretionary traditional draws on top of the scheduled payment are
  penalized normally; the schedule does not waive the 10% on anything else.
- RMDs are collected before the SEPP payment each year, and both before
  Roth conversions (`METHODOLOGY.md` §14).

**Other §72(t) exceptions are not modeled:** disability, death,
unreimbursed medical expenses, health-insurance premiums while unemployed,
first-home purchase (IRA, $10,000 lifetime), higher-education expenses
(IRA), IRS levy, qualified domestic relations orders, emergency personal
expenses, domestic-abuse distributions, terminal illness, long-term-care
premiums, and the governmental 457(b) exclusion. A plan that would rely on
one of these is shown paying a penalty it would not owe.

---

## 9. Required Minimum Distributions

### 9.1 Start age (SECURE 2.0)

| Birth year      | RMD start age |
|-----------------|---------------|
| 1951 – 1959     | 73            |
| 1960 or later   | 75            |

### 9.2 Calculation

```
RMD_t = Balance_{t-1, Dec 31} / UniformLifetimeDivisor(age_t)
```

Applied separately to Traditional 401(k) and Traditional IRA balances. Roth IRAs have no RMD during the original owner's lifetime. HSAs have no RMD.

### 9.3 Uniform Lifetime Table (2024 version)

| Age | Divisor | Age | Divisor | Age | Divisor |
|-----|---------|-----|---------|-----|---------|
| 72  | 27.4    | 89  | 12.9    | 106 | 3.6     |
| 73  | 26.5    | 90  | 12.2    | 107 | 3.4     |
| 74  | 25.5    | 91  | 11.5    | 108 | 3.3     |
| 75  | 24.6    | 92  | 10.8    | 109 | 3.1     |
| 76  | 23.7    | 93  | 10.1    | 110 | 3.0     |
| 77  | 22.9    | 94  | 9.5     | 111 | 2.9     |
| 78  | 22.0    | 95  | 8.9     | 112 | 2.8     |
| 79  | 21.1    | 96  | 8.4     | 113 | 2.7     |
| 80  | 20.2    | 97  | 7.8     | 114 | 2.5     |
| 81  | 19.4    | 98  | 7.3     | 115 | 2.3     |
| 82  | 18.5    | 99  | 6.8     | 116 | 2.1     |
| 83  | 17.7    | 100 | 6.4     | 117 | 2.1     |
| 84  | 16.8    | 101 | 6.0     | 118 | 2.0     |
| 85  | 16.0    | 102 | 5.6     | 119 | 2.0     |
| 86  | 15.2    | 103 | 5.2     | 120+| 2.0     |
| 87  | 14.4    | 104 | 4.9     |     |         |
| 88  | 13.7    | 105 | 4.6     |     |         |

The engine linearly interpolates only at table boundaries; ages not in the table above 120 use divisor 2.0 per IRS rules.

---

## 10. Roth conversions

### 10.1 Tax treatment

The converted amount is included in **ordinary income** for the conversion year. It flows into the federal and state ordinary-income calculations as if it were a Traditional withdrawal, but with **no 10% early-withdrawal penalty** and **no withholding** assumed.

### 10.2 The two five-year rules, Roth basis and cohorts

Basis, cohorts and clocks are **per owner**, with separate ledgers for each
owner's Roth IRA and designated Roth 401(k). Conversions land in the
converting owner's own Roth IRA (created if that owner has none; a Roth
401(k) is not an IRA conversion destination and converted dollars never
cross owners). Roth catch-ups and mega-backdoor in-plan rollovers go to the
designated Roth 401(k). Traditional IRA after-tax basis
(`YOUR_TRADITIONAL_IRA_BASIS` / `PARTNER_...`) is recovered pro-rata on
withdrawals and conversions.

**Conversion recapture clock — enforced only when the ladder is on.** Each
conversion is recorded as a dated cohort (taxable and nontaxable parts,
FIFO) in the converting owner's Roth IRA ledger. With
`ROTH_LADDER_ENABLED` on, a pre-59½ Roth IRA draw follows IRS ordering —
contributions first, then conversions oldest-first with the taxable portion
first, then earnings — and the taxable portion of converted principal drawn
inside its five-taxable-year period owes the 10% additional tax. Earnings
drawn before a qualified distribution are taxable. With the ladder off (the
default), none of this is enforced: the entire Roth balance can be drawn
before 59½ with no tax and no penalty, including earnings and
just-converted principal. That default is optimistic for an early retiree
who would in fact tap earnings or unseasoned conversions, and it is the
single largest early-access simplification in the model.

**Qualified-distribution clock — tracked per owner when the ladder is on.**
Roth IRA earnings come out tax-free only for a qualified distribution: five
taxable years from January 1 of the first tax year that owner's Roth IRA
was funded (`YOUR_FIRST_ROTH_IRA_TAX_YEAR` / `PARTNER_...`), **and** 59½
(or death, disability, or a first-home distribution up to $10,000). The
designated Roth 401(k) runs on its own clock
(`YOUR_FIRST_ROTH_401K_TAX_YEAR` / `PARTNER_...`) and its withdrawals are
pro-rata basis/earnings, unlike Roth IRA ordering.

**Unknown opening history is explicit.** Opening basis inputs
(`YOUR_ROTH_IRA_CONTRIBUTION_BASIS`, `YOUR_ROTH_401K_BASIS`, and the partner
equivalents) and first-tax-year inputs default to `None` = unknown: the
whole opening balance counts as basis and the clock counts as seasoned —
the legacy assumption, now stated rather than hidden, so saved profiles
project as before. Set a basis (0 allowed: all earnings) and/or a first tax
year to model earnings taxation, recapture and the qualified clock
accurately. The ladder section asks for the Roth IRA and Roth 401(k)
history separately for each person, and entered Roth 401(k) history is
kept even at a $0 balance, so its clock survives until the first catch-up
or mega-backdoor dollar lands there.

**Past conversions can be recorded.** `YOUR_PAST_ROTH_CONVERSIONS` /
`PARTNER_PAST_ROTH_CONVERSIONS` list conversions still in the opening
Roth IRA balance as dated layers (`tax_year`, the `taxable` part included
in income that year, and any `nontaxable` part), oldest first; the ladder
section records one per person. Contribution basis excludes them. A
recorded conversion dates the qualified clock to its year unless an
earlier first year is set, and with basis unknown its amount comes out of
the whole-balance-is-basis figure so the same dollars are not counted
twice. Empty (the default) records none, and projections are unchanged.
The bridge-to-59½ penalty-free Roth figure follows the same ordering:
basis, then conversion layers oldest-first — a nontaxable (backdoor)
layer is reachable, an unseasoned taxable layer blocks everything behind
it.

### 10.3 Strategic use

See `METHODOLOGY.md` §14 for the conversion policy (fill ordinary income up to the top of the 12% bracket for the filing status — $100,800 / $50,400 / $67,450 (2026) — unless `ROTH_CONVERSION_TARGET_BRACKET` is set; $100k annual cap; conversions stop once the primary reaches `ROTH_CONVERSION_STOP_AGE`, default 67 — an independent setting, not the Social Security claim age). An unmarried couple fills each person's own return. Room is the target minus ordinary income already recognized that year and minus the taxable Social Security the year will recognize, including the extra benefits the conversion itself makes taxable under the provisional-income formula, so conversions in a Social Security year are smaller than the bare bracket room and ordinary income lands on the target. Capital gains already realized are not reserved for, so total MAGI can still exceed the nominal fill target (§14).

---

## 11. Contribution limits (2026 base)

IRS limits are CPI-indexed in reality, so in the all-real frame they are **held flat at their 2026 values** (`LIMITS_BASE_YEAR`, `CONTRIBUTION_LIMIT_INFLATION_RATE = 0.0`) — no per-year growth is applied.

| Account              | Base limit (2026) | Catch-up (age threshold)         |
|----------------------|-------------------|-----------------------------------|
| 401(k) elective      | $24,500           | +$8,000 at 50+; +$11,250 instead at 60-63 |
| 401(k) total (EE+ER) | $72,000           | same catch-up as above            |
| IRA                  | $7,500            | +$1,100 at 50+                    |
| HSA — self-only      | $4,400            | +$1,000 at 55+                    |
| HSA — family         | $8,750            | +$1,000 at 55+ (per eligible spouse) |
| SS wage base         | $184,500 (2026)   | N/A                               |
| Roth IRA phase-out (MAGI) | $153,000-$168,000 single / HOH; $242,000-$252,000 joint | N/A |

Sources: IRS Notice 2025-67 (401(k), IRA, 415(c), Roth IRA phase-out, the $150,000 Roth catch-up wage threshold), Rev. Proc. 2025-19 (HSA), SSA's 2026 COLA fact sheet (wage base, earnings-test limits). High earners' catch-up is Roth (§2.4). The Roth IRA phase-out table (`ROTH_IRA_PHASEOUT_BY_STATUS`) is the one the Money check-up uses; the planner treats a Roth IRA above it as a backdoor Roth. The HSA uses the **family** limit when the plan has a partner or any child, else the self-only limit (`cfg.hsa_is_family`).

The backdoor Roth pathway uses the IRA limit; no separate cap is enforced for the conversion step itself.

---

### Child tax credit

$2,200 per child under 17 (One Big Beautiful Bill Act, 2025; indexed later, so flat in the real frame), off the federal tax of the return that claims the child. It phases out by $50 per $1,000 (or part thereof) of MAGI over $200,000 (single / head of household) or $400,000 (joint); those thresholds are not indexed and decay in real terms. If the credit is more than the tax, the refundable part pays out the rest, up to $1,700 a child and 15% of earned income over $2,500, so federal tax can be negative. Earned income is Box-1 wages (pay minus pre-tax 401(k) and payroll HSA); pensions, Social Security, withdrawals and gains do not count. An unmarried couple's children are assigned to the return(s) where the credit (plus the state dependent credit) is worth most, splitting siblings between returns when that helps; a head-of-household return keeps at least one child, and filing statuses are not re-optimized. Married filing separately is not modeled and is rejected rather than treated as joint. Retiring does not end the credit while a child is still under 17: the nonrefundable part offsets tax on withdrawals, Roth conversions and gains on whichever return it is worth most (NIIT is not offset). In a year where someone still works, the wage tax claims the credit first and portfolio income then books only the incremental credit it unlocks past the refundable cap, at the whole-year MAGI (so portfolio income also phases the credit out) — never claimed twice, and the remainder is not discarded. Not modeled: the $500 credit for other dependents, the three-or-more-children payroll-tax alternative to the refundable formula (it is reduced by the earned income credit, which is also not modeled), and any SSN/eligibility tests beyond age. Switch: `MODEL_CHILD_TAX_CREDIT`. The 2026 amounts ($2,200 / $1,700) are confirmed by Rev. Proc. 2025-32 §4.05 and the 2026 Schedule 8812.

## 12. Source references

- **IRS Publication 590-A** — Contributions to IRAs
- **IRS Publication 590-B** — Distributions from IRAs (Uniform Lifetime Table, RMD rules)
- **IRS Publication 915** — Social Security and Equivalent Railroad Retirement Benefits (provisional-income worksheet)
- **2026 verification report** — [`docs/data_sources/2026_verification.md`](data_sources/2026_verification.md): every 2026 figure below with its primary source, quote and status (changed / confirmed)
- **IRS Revenue Procedure 2025-32** — 2026 brackets, standard deduction (and 65+ add-on), LTCG thresholds, child tax credit, student-loan phase-out
- **26 U.S.C. §151(d)(5)(C)** (OBBBA §70103) — the 2025–2028 senior deduction
- **IRS Revenue Procedure 2025-25** — 2026 ACA applicable percentage table
- **IRS Notice 2025-67** — 2026 retirement plan contribution limits
- **IRC §1411** — Net Investment Income Tax
- **SSA POMS RS 00605 and RS 00615** — PIA computation and actuarial adjustments for early/delayed claiming
- **CMS 2026 Medicare Parts B premiums and deductibles fact sheet** — standard premium and IRMAA tiers
- **California Franchise Tax Board, Tax News October 2026** — 2026 brackets, standard deduction, exemption credits; Behavioral Health Services Tax
- **BiggerPockets Money Income Tax Projection Calculator (v1.11.2, captured 2026-11-25) and the state agencies it cites** — the 2026 brackets and standard deductions of the other state rows in `state_tax_data.py` ([`DATA_SOURCES.md`](DATA_SOURCES.md); each row's `confidence` and `note` say how complete it is)
- **IRS Publication 15 / Topic 560** — FICA rates, the Additional Medicare Tax; **SSA 2026 COLA fact sheet** — the $184,500 wage base and the $24,480 / $65,160 earnings-test limits
- **IRS Publication 970** — student loan interest deduction (2026 phase-out from Rev. Proc. 2025-32)
- **SECURE Act 2.0 (2022)** — RMD start-age increases
- **IRC §72(t) and the IRS early-distribution exceptions chart** (Publication 5036) — separation-from-service at 55 is qualified-plan only, never an IRA; SEPP as a §72(t) exception
- **IRS Notice 2022-6** — SEPP calculation methods and the interest-rate cap (greater of 5% or 120% of the federal mid-term rate)
- **IRS Form 5329 and Form 8606 instructions; Publication 590-B** — Roth ordering (contributions, then conversions oldest-first with the taxable portion first, then earnings), conversion recapture inside five taxable years, and the qualified-distribution five-year clock from the first Roth year
- **CMS / SSA IRMAA determination** — tiers set by MAGI (AGI plus tax-exempt interest) from the return of two years earlier; SSA-44 life-changing-event redetermination
- **IRS premium-tax-credit guidance (FS-2025-10) and Form 8962 instructions** — ACA household income adds back nontaxable Social Security, tax-exempt interest and excluded foreign income; married filing separately generally ineligible apart from the domestic-abuse / spousal-abandonment exceptions
