# Configuration Reference

This document describes every parameter you can edit in the retirement simulator. Parameters live in `retirement_sim/config.py` and are grouped by concern below.

---

## 1. How to customize

The recommended workflow is to leave `retirement_sim/config.py` alone and override it from your own file:

1. Copy `examples/example_config.py` to the package root as `my_config.py`.
2. Edit the values in `my_config.py` for your own situation.
3. Import from your file instead of the default config:

   ```python
   import my_config as cfg
   from retirement_sim import run_monte_carlo_detailed
   result = run_monte_carlo_detailed(retirement_age=50, n_simulations=5000, config=cfg)
   ```

If you just want to experiment quickly, you can also edit `retirement_sim/config.py` directly — but your changes will be overwritten on package upgrades.

All dollar values in the config are in **today's dollars** unless otherwise noted. Returns and inflation rates are **real** (already inflation-adjusted) unless otherwise noted.

---

## 2. Personal info

| Parameter | Default | Description |
|---|---|---|
| `YOUR_AGE` | `25` | Your current age. Drives every age-dependent calculation. |
| `PARTNER_AGE` | `25` | Spouse/partner current age. `0` = a single household: the engine then has no partner accounts, pay, contributions or Social Security (`has_partner()`), whatever partner numbers the profile still carries. |
| `CURRENT_YEAR` | this year | Read from the clock (`datetime.date.today().year`). A `CURRENT_YEAR` saved in an older profile is ignored. |
| `YOUR_BIRTH_YEAR` | derived | `CURRENT_YEAR − YOUR_AGE` (likewise `PARTNER_BIRTH_YEAR`). Sets the SECURE 2.0 RMD start age (73 if born 1951–1959, else 75). Not an input. |
| `PARTNER_BIRTH_YEAR` | `2001` | Same purpose for partner. |
| `PLAN_UNTIL_AGE` | `95` | Your plan-until age. Run longer if longevity is a concern — for a couple, about 30–40% have one spouse living past 90. |
| `PARTNER_PLAN_UNTIL_AGE` | `None` | Your partner's plan-until age, in their own age (`None` = same as yours). The plan runs until the **later** of the two (`plan_end_age()`), so a younger partner is covered to their own age. |
| `FILING_STATUS` | `"Married filing jointly"` | Married couples file jointly; a single person or an unmarried couple files `"Single"` or `"Head of household"`. Marriage is read from this (there is no separate wedding year). |

---

## 3. Current assets

All balances are in today's dollars. Enter zero for accounts you don't have.

### Your accounts

| Parameter | Example default | Notes |
|---|---|---|
| `YOUR_401K` | `$250,000` | Traditional (pre-tax) 401(k) balance. |
| `YOUR_ROTH_IRA` | `$75,000` | Roth IRA balance. Tax-free in retirement. |
| `YOUR_TRADITIONAL_IRA` | `$15,000` | Pre-tax IRA balance. Subject to RMDs. |
| `YOUR_HSA` | `$25,000` | Health savings account. Triple-tax-advantaged. |
| `YOUR_BROKERAGE` | `$200,000` | Taxable brokerage. Withdrawals pay LTCG on the gain portion. |
| `YOUR_BROKERAGE_COST_BASIS` | `None` | Adjusted basis of `YOUR_BROKERAGE`. `None` = unknown, assume half the balance is basis and half is unrealized gain. `0` is a real value; more than the balance is an underwater position. |
| `YOUR_CASH` | `$35,000` | Savings + checking. Assumed to earn ~inflation. |

### Partner accounts

| Parameter | Example default | Notes |
|---|---|---|
| `PARTNER_401K` | `$50,000` | |
| `PARTNER_ROTH_IRA` | `$25,000` | |
| `PARTNER_BROKERAGE` | `$10,000` | |
| `PARTNER_BROKERAGE_COST_BASIS` | `None` | Partner's brokerage basis; `None` = unknown (half assumed gain). |
| `PARTNER_CASH` | `$25,000` | |

Add fields for partner Traditional IRA or HSA if relevant by copying the pattern above.

### Home

| Parameter | Example default | Notes |
|---|---|---|
| `HOME_VALUE` | `$700,000` | Current market value. Held flat in real terms (housing real-excess rate is 0%). |
| `MORTGAGE_BALANCE` | `$500,000` | Outstanding principal. |
| `MORTGAGE_RATE_FOR_PAYOFF` | `0.065` | The current loan's fixed rate (the app's *Mortgage interest rate*). The balance is amortized at it, so it sets how fast equity builds and what is left to repay at a sale. |
| `HOME_COST_BASIS` | `None` | What you paid for today's home (plus improvements), in the dollars you paid, for tax on its sale. `None` = its value, i.e. no taxable gain. Like the exclusion it is not indexed, so it shrinks in today's dollars. |
| `HOME_EQUITY_ACCESSIBLE_PCT` | `0.85` | Fraction of equity recoverable after selling costs (agent fees, transfer taxes). Only used if `USE_HOME_AS_BACKUP = True`. |

`HOME_EQUITY` is auto-computed as `HOME_VALUE - MORTGAGE_BALANCE`. A renter sets
`HOME_VALUE = 0`, `MORTGAGE_MONTHLY = 0` and `SPEND_RENT_MONTHLY`.

### Housing timeline: buy, move, downsize

`HOME_EVENTS` lists what changes later, each at an age of yours (the app's
*House → Home moves*). Empty = stay put. One home at a time.

```python
HOME_EVENTS = [
    {"age": 30, "action": "buy", "price": 450_000, "down_pct": 0.20,
     "rate": 0.065, "years": 30, "costs": 10_000},          # renter buys
    {"age": 45, "action": "sell_buy", "price": 800_000, "down_pct": 0.25,
     "rate": 0.055, "years": 15, "selling_cost_pct": 0.06},  # move / upgrade / downsize
    {"age": 72, "action": "sell_rent", "rent": 2_500, "costs": 5_000},  # sell, then rent
]
```

| Field | Default | Meaning |
|---|---|---|
| `age`, `action` | required | `buy`, `sell_buy` or `sell_rent`. Any purchase sells the home you own first. |
| `price`, `down_pct` | —, `0.20` | Purchase price and down payment. `loan` may be given instead of `down_pct`. |
| `rate`, `years` | `MORTGAGE_RATE_FOR_PAYOFF`, `30` | The new loan. |
| `carrying_pct` | `HOME_CARRYING_COST_PCT` | That home's property tax + insurance a year, as a share of its price (e.g. a home in another state). Used for its escrow and for its cost after payoff. |
| `monthly` | derived | All-in payment: level P&I + `price × carrying rate / 12`. |
| `costs` | `HOUSE_MOVING_COSTS` | Buying and moving costs, paid from savings. |
| `selling_cost_pct` | `HOME_SELLING_COST_PCT` | Agent fees and closing costs on a sale. |
| `rent` | `0` | `sell_rent` only: monthly rent from then on (today's dollars). |

At a sale, proceeds (value − loan left − selling costs − tax) go into cash. The
gain above `HOME_SALE_EXCLUSION_SINGLE` ($250,000 per owner) or
`HOME_SALE_EXCLUSION_MFJ` ($500,000 married filing jointly) is taxed as a
long-term gain; unmarried partners are taken to own the home together ($250,000
each). Rent stops once you buy; owner costs stop once you sell to rent.

The single house move of older plans (`HOUSE_MOVE_ENABLED`, `HOUSE_MOVE_AGE`,
`NEW_HOME_VALUE`, `NEW_MORTGAGE_BALANCE`, `NEW_MORTGAGE_MONTHLY`,
`NEW_MORTGAGE_YEARS`, `NEW_MORTGAGE_RATE`) still works: `cfg.housing_events()`
turns it into one more event with exactly those numbers. The app shows it in the
moves list the first time the plan is opened.

---

## 4. Income

### Your compensation

Income is specified age-by-age through some cutoff (default: age 40), then projected forward with growth rates.

```python
YOUR_COMPENSATION_BY_AGE = {
    31: {"base": 200_000, "bonus": 20_000, "rsu_gross": 150_000,
         "total_comp": 370_000, "saved": 130_000},
    32: {...},
    # ... continue through the last age you want to hard-code
}
```

Keys per age: `base`, `bonus`, `rsu_gross`, `total_comp` (the wages that are taxed) and `saved` (the brokerage contribution in *Manual* savings mode only; *Auto* modes invest whatever is left after spending).

`EXTRA_ANNUAL_SAVINGS` (default `0`, today's dollars): each year you work, spending drops by this amount (capped at the year's spending) and the money goes to your taxable brokerage, in either savings mode. Retirement spending is unchanged. The What-if tile's *Extra annual savings* lever sets it.

Take-home is **computed**, not entered: `working_year_taxes()` applies the 2026 federal brackets and standard deduction for your filing status, your state's table, FICA per earner (6.2% up to the $184,500 wage base, 1.45% Medicare, 0.9% above $200k/$250k), after your pre-tax 401(k) and HSA contributions. A row may still carry an `after_tax` value to force a known take-home (pay after taxes **and** after 401(k)/HSA deferrals); older profiles whose rows hold the app's old automatic 70% figure have it removed on load so the computed value is used.

| Parameter | Default | Description |
|---|---|---|
| `YOUR_OTHER_INCOME` | `$0` | Taxable income that isn't pay (rent, interest, side work). Taxed as ordinary income, no FICA, flat in today's dollars, received only while you work. |
| `YOUR_SALARY_GROWTH_RATE` | `0.04` | 4%/yr growth used beyond the last age in the table. |
| `YOUR_BONUS_PCT` | `0.16` | Bonus as a fraction of salary beyond the table. |
| `YOUR_RSU_PCT` | `0.85` | RSU grant as a fraction of salary beyond the table. Set to `0` if you don't get RSUs. |

Make sure the table covers every age from `YOUR_AGE` through the year you plan to retire; anything beyond is projected from the last entry.

### Partner compensation

| Parameter | Default | Description |
|---|---|---|
| `PARTNER_SALARY` | `$42,000` | Current base salary. |
| `PARTNER_BONUS_AMOUNT`, `PARTNER_RSU_AMOUNT` | `$0` | Added to base as wages (FICA applies), grown with the salary. |
| `PARTNER_OTHER_INCOME` | `$0` | Non-wage income, as `YOUR_OTHER_INCOME`. |
| `PARTNER_SALARY_GROWTH_RATE` | `0.04` | Annual real salary growth. |

### Your contributions

| Parameter | Default | Description |
|---|---|---|
| `YOUR_401K_CONTRIBUTION` | `$24,500` | Your annual 401(k) deferral, in today's dollars. Capped by `get_401k_limit()` for your age that year and by your pay. An amount at or above today's limit means "the max" (Auto-allocate and Max out set it) and follows the limit as you age, so the 50+ and 60-63 catch-ups apply when they start. A smaller amount stays flat. The HSA, IRA and partner amounts work the same way. |
| `YOUR_401K_MATCH_PCT` | `0.06` | Employer match: dollar for dollar on your deferral, up to this fraction of base salary. The match is `min(your 401(k) contribution, pct × base)`, so contributing less than the match % earns less match. Set in the Savings section. |
| `YOUR_HSA_CONTRIBUTION` | `$7,550` | Your own HSA contribution, from take-home pay. It is capped at the IRS limit **less** `YOUR_HSA_MATCH` (the limit covers your amount and your employer's together) and at your pay. An amount at or above today's room (limit less employer) means "the max" and follows the limit as you age. |
| `YOUR_HSA_MATCH` | `$750` | Your employer's HSA deposit each working year, in today's dollars. It goes into the HSA on top of your pay. It is not paid from take-home and is not federal income or FICA wages. A state that taxes HSA contributions (California, New Jersey) taxes it too. It is held to the IRS limit and is 0 in a year you do not work. The Investments section has an input for it. |
| `YOUR_BACKDOOR_ROTH` | `$7,500` | Annual backdoor Roth IRA conversion. |
| `YOUR_ESPP_PCT` | `0.10` | Fraction of base salary routed through ESPP. |
| `YOUR_ESPP_DISCOUNT` | `0.15` | ESPP purchase discount (15% is typical). |

### Partner contributions and spending

| Parameter | Default | Description |
|---|---|---|
| `PARTNER_401K_CONTRIBUTION` | `$24,500` | Partner 401(k) contribution. |
| `PARTNER_401K_MATCH_PCT` | `0.0` | Partner's employer match, same rule as `YOUR_401K_MATCH_PCT`. (Replaces the never-used `PARTNER_401K_MATCH`.) |
| `PARTNER_ROTH_CONTRIBUTION` | `$7,500` | Partner Roth IRA contribution, limited to the IRA limit and earned income. No income phase-out: above the direct-Roth range it is a backdoor Roth, like `YOUR_BACKDOOR_ROTH`. |
| `PARTNER_ANNUAL_SPENDING` | `$24,000` | Partner's personal spending — kept separate from household expenses. |

---

## 5. Expenses

### Housing and recurring expenses

The app sets the housing rows in its *House* section and the monthly spending rows in *Expenses*.

| Parameter | Default | Description |
|---|---|---|
| `MORTGAGE_MONTHLY` | `$0` | Principal + interest + escrow, today. The escrow part (home value × `HOME_CARRYING_COST_PCT`) stays flat in today's dollars; the fixed principal + interest shrinks with `EXPECTED_INFLATION` ([METHODOLOGY.md](METHODOLOGY.md) §4). |
| `MORTGAGE_YEARS_REMAINING` | `0` | Years until payoff. When reached, mortgage drops from expenses. |
| `UTILITIES_MONTHLY` | `$150` | Water, gas, electric, internet, etc. |
| `YOUR_OTHER_MONTHLY` | `$2,000` | Your personal non-housing spending (food, transportation, hobbies). |
| `PARTNER_OTHER_MONTHLY` | `$1,500` | Partner's own spending, added to household expenses every year. The app's *Partner spending* input sets it and `PARTNER_MONTHLY_SPENDING` (the partner-savings math) together, and sets both to $0 for a single household (partner age 0). |

### Children

The app's *Family* section sets these.

| Parameter | Default | Description |
|---|---|---|
| `CHILDREN` | two children (below) | One entry per child, born or planned; `[]` = child-free. Each entry's fields are below; a field left out takes its `CHILD_DEFAULTS` value. |
| `years_until_birth` | `3`, `6` | Years from now until the child is born; negative = already born (`-5` is a 5-year-old today). |
| `monthly_cost` | `$2,100`, `$1,400` | What the child costs each month while living at home (today's dollars, grows with the childcare factor). |
| `childcare_monthly` | `0` | Paid childcare each month while the child is under `CHILDCARE_END_AGE` (5), on top of `monthly_cost` (today's dollars, grows with the childcare factor). The Family section can suggest a figure for your area ([METHODOLOGY.md](METHODOLOGY.md) §15.4). |
| `leaves_home_age` | `18` | The child's age when those costs stop. Each child has their own. |
| `college_funding_pct` | `0.0` | Share of college you pay (`0` = none, `1` = all). Saved in that child's own 529 from birth to `COLLEGE_START_AGE` (18), then college is paid from it, during working years or retirement; the budget covers anything the 529 can't. |
| `college_annual_cost` | `$40,000` | One year of college (today's dollars). |
| `college_years` | `4` | Years of college, from age 18. |

The engine opens one 529 per child (`child1_529`, `child2_529`, …).

**Older profiles** described at most two children with `YEARS_UNTIL_FIRST_CHILD`, `YEARS_BETWEEN_CHILDREN`, `FIRST_CHILD_MONTHLY_COST`, `BOTH_CHILDREN_MONTHLY_COST`, `CHILD_LEAVES_HOME_AGE` and `COLLEGE_*`. They still load: `migrate_legacy_overrides()` turns them into the equivalent `CHILDREN` list (the second child costs what "both children" added over the first; `YEARS_UNTIL_FIRST_CHILD` ≥ 99 means none), so they give the same results. It runs when a profile is loaded and wherever overrides reach the config.

### Debts

The app's *Debts* section sets these (the mortgage is not one of them: it stays under *Home*).

| Parameter | Default | Description |
|---|---|---|
| `DEBTS` | `[]` | One entry per debt; `[]` = no debts (the simulation is exactly as without the feature). Fields below. Plain data, so it reaches browser workers. |
| `name` | — | A label, up to 40 characters. |
| `kind` | guessed from the name | `credit_card`, `student_loan`, `car`, `personal`, `medical` or `other`. `student_loan` interest is tax-deductible in working years (see `STUDENT_LOAN_INTEREST_DEDUCTION_MAX`); otherwise display only. |
| `balance` | — | What you owe now, in dollars of the day (as on the statement). |
| `apr` | — | Yearly rate as a fraction (`0.24` = 24%), charged monthly at `apr / 12` on the nominal balance. |
| `min_payment` | — | The minimum due each month, in dollars of the day. Held fixed. |
| `DEBT_EXTRA_MONTHLY` | `0` | Paid every month on top of the minimums, until the debts are gone. |
| `DEBT_STRATEGY` | `"avalanche"` | Where the extra (and each paid-off debt's freed minimum) goes: `"avalanche"` = highest APR first, `"snowball"` = smallest balance first. |

Each month the plan pays every minimum plus the extra; the total stays the same until the last debt is paid off, then stops. `debt_payment_for_age(age)` gives a plan year's payments in today's dollars (see [METHODOLOGY.md](METHODOLOGY.md) §6.3). Payments are spending: in working years they reduce what is saved (in the *Auto* savings modes; *Manual amounts* invests fixed amounts, so as with any spending they only matter when spending passes take-home), and in retirement they are withdrawn. The math is in `retirement_sim/debts.py`.

---

## 6. Retirement expenses

| Parameter | Default | Description |
|---|---|---|
| `BASE_RETIREMENT_EXPENSES_NO_MORTGAGE` | auto-computed | Sum of `YOUR_OTHER_ANNUAL + UTILITIES_ANNUAL + PARTNER_ANNUAL_SPENDING`. Don't edit directly — change the inputs. |
| `EARLY_RETIREMENT_LEISURE_INCREASE` | `None` | Extra $/yr for travel and hobbies early in retirement. `None` = $10,000 for two adults, two-thirds of that for one. |
| `EARLY_RETIREMENT_LEISURE_UNTIL_AGE` | `70` | The extra runs from retirement until this age... |
| `RETIREMENT_LEISURE_MIN_YEARS` | `5` | ...and for at least this many years after a late retirement. |
| `LATE_RETIREMENT_LEISURE_DECREASE` | `0.15` | Later-years reduction of living spending. Housing (payment, rent, tax + insurance) is not reduced. |
| `LATE_RETIREMENT_START_AGE` | `75` | The reduction starts at this age... |
| `LATE_RETIREMENT_MIN_YEARS` | `10` | ...or this many years after retiring, whichever is later. |

All six are inputs in the app's *Retirement* section. Retiring at 65 or
earlier gives the old fixed ages (extra until 70, reduction from 75).

`SPEND_LIFECYCLE_PRESET` moves food/discretionary spending by age: the travel
boom (+50% discretionary) runs over the same early-retirement years and its
"quieter later" (−20%) and the conservative preset (−30%) start with the
later-years reduction; empty-nest is +30% while any child is at home and −25%
once the last has left (`SPEND_EMPTY_NEST_AGE`, derived from the children).

### Healthcare by age

`HEALTHCARE_COSTS_BY_AGE` maps life stage to annual healthcare cost (today's
dollars, for a couple: `HEALTHCARE_BAND_ADULTS = 2`). Each covered adult is
charged half a band for their own age, so one person pays one share. A partner
is covered whenever there is one (`PARTNER_AGE > 0`), married or not.

| Key | Default | Covers |
|---|---|---|
| `pre_retirement` | `$6,000` | Ages pre-retirement — employer-subsidized premiums + OOP. |
| `early_retirement` | `$24,000` | From retirement until age 65 — ACA marketplace. Used only when `MODEL_ACA_AGE_RATED = False`; otherwise the age-rated model below prices these years. |
| `medicare_base` | `$8,000` | Ages 65–74 — Medicare Part B/D + Medigap + OOP. An all-in floor: 2026 premiums alone ($4,835 a person, see Medicare below) now exceed its per-person half. |
| `medicare_mid` | `$12,000` | Ages 75–84 — higher utilization. |
| `medicare_late` | `$18,000` | Ages 85+ — significant medical needs (LTC handled separately). |

These are today's-dollar amounts and grow at the healthcare **real-excess** rate of 1.75%/yr (`healthcare` 4.5% − `general` 2.75%) in the all-real frame.

---

## 7. Investment assumptions

### Return scenarios

| Parameter | Default | Description |
|---|---|---|
| `ACTIVE_RETURN_SCENARIO` | `'historical'` | One of `'conservative'`, `'historical'`, `'pessimistic'`, `'forward'`. Switches `RETURN_SCENARIOS` entry used. |

`RETURN_SCENARIOS` bundles stock/bond return and volatility assumptions:

| Scenario | Stock return | Bond return | Stock vol | Bond vol | When to use |
|---|---|---|---|---|---|
| `conservative` | 7.0% | 2.0% | 19% | 8% | Prudent planning below historical averages. |
| `historical` | 8.7% | 3.1% | 20% | 8.7% | 1926–2025 real arithmetic mean. |
| `pessimistic` | 5.0% | 1.0% | 22% | 10% | Stress test for low-return futures. |
| `forward` | 5.1% | 2.4% | 15.5% | 6% | Investment firms' 2026 10-15 year forecasts (base case); stock-bond correlation +0.10. |

All returns are **real** (inflation-adjusted) **arithmetic** means. The simulation compounds yearly draws around them, so its median growth is lower: about mean minus half the portfolio variance (`config.geometric_portfolio_return`; about 6.3% for 80/20 `historical`).

### Volatility and correlation

| Parameter | Default | Description |
|---|---|---|
| `STOCK_VOLATILITY` | `0.20` | Stock std dev. Matches the default `historical` scenario; the planner overwrites it from the active scenario. |
| `BOND_VOLATILITY` | `0.087` | Bond std dev. Matches the default `historical` scenario; the planner overwrites it from the active scenario. |
| `STOCK_BOND_CORRELATION` | `-0.20` | Stock/bond correlation. Negative reflects post-2000 behavior (bonds rally on stock crashes). |
| `INVESTMENT_FEE_RATE` | `0.0` | No fee by default (set it in Assumptions). 0.15% = `0.0015` blended. Set to `0.0003` for pure index funds, `0.01`+ for actively managed portfolios. |
| `APPLY_VOLATILITY_DRAG` | `True` | **Deprecated, no effect.** Kept so saved profiles that carry it still load. The Monte Carlo draws arithmetic returns and compounding supplies the drag; deterministic projections use `geometric_portfolio_return`. |

### Inflation

| Parameter | Default | Description |
|---|---|---|
| `EXPECTED_INFLATION` | `0.0275` | General inflation, per year. |
| `INFLATION_VOLATILITY` | `0.015` | Std dev of annual inflation draws. |

`INFLATION_RATES` provides category-specific rates. **The model runs in an all-real (today's-dollars) frame:** because investment returns are drawn real, general CPI does not grow any liability. The `general` rate is used only to define the *baseline* that other categories are measured against — the general factor itself stays flat at 1.0. Each other category grows only by its **real-excess** rate = (category rate − `general` rate). So `housing` (equal to `general`) is flat in real terms, `healthcare` grows at 1.75%/yr real, and `childcare` at 1.25%/yr real. Those premiums are fixed at import (`INFLATION_REAL_EXCESS`), so the *Expected inflation* slider does not change them.

| Key | Default | Real-excess (rate − general) | Used for |
|---|---|---|---|
| `general` | `0.0275` | 0.00% (flat, defines baseline) | Most expenses, leisure, college/529, SS. |
| `healthcare` | `0.045` | 1.75% | ACA/Medicare premiums, OOP, LTC. |
| `housing` | `0.0275` | 0.00% (flat) | Utilities, home value growth. |
| `childcare` | `0.04` | 1.25% | Child expenses while kids are home. |

> **Frozen-nominal thresholds (limitation).** Statutory amounts specified in nominal dollars that are not CPI-indexed in reality decay in this real frame, so they tighten over time: **NIIT** and the **Additional Medicare Tax** ($250k MFJ), the **Social Security taxation** provisional-income thresholds ($32k–$44k MFJ), the child-tax-credit phase-out, the $2,500 student-loan cap and the 2025–2028 **senior deduction**. IRMAA tiers are indexed and held flat. This is a conservative, realistic bias. See [METHODOLOGY.md](METHODOLOGY.md) §4.

---

## 8. Social Security

Get personal estimates from [ssa.gov](https://www.ssa.gov) — log in and download the latest statement.

| Parameter | Default | Description |
|---|---|---|
| `INCLUDE_SOCIAL_SECURITY` | `True` | Toggle SS entirely. Turn off for a conservative "what if SS is cut" scenario. |
| `SS_CLAIM_AGE` | `67` | Age you claim. 62–70. |
| `PARTNER_SS_CLAIM_AGE` | `None` | Age your partner claims, in their own age (`None` = same as `SS_CLAIM_AGE`). |
| `MODEL_SPOUSAL_SS_BENEFIT` | `True` | Married couples: a spouse whose own benefit is under half of the other's is topped up to half once both have claimed (reduced from the age the top-up starts if before that spouse's FRA, no delayed credit). Not for unmarried partners. `False` = each person's own benefit only. |
| `SS_PAYABLE_FRACTION` | `1.0` | Share of scheduled benefits paid from `SS_PAYABLE_FROM_YEAR` on (both people, spousal top-up included). About 0.78 models no fix to the trust fund shortfall. |
| `SS_PAYABLE_FROM_YEAR` | `2033` | First calendar year of the cut. |
| `YOUR_SS_MONTHLY_FRA` | `$2,000` | Your monthly benefit at your full retirement age (67 if born 1960 or later, 66 to 66y10m if born 1943–1959; `cfg.ss_fra_for_birth_year`). |
| `PARTNER_SS_MONTHLY_FRA` | `$1,800` | Partner's monthly benefit at FRA. |
| `EARLY_SS_AGE` | `62` | Earliest SS claim. ~30% benefit reduction vs FRA. |
| `DELAYED_SS_AGE` | `70` | Latest SS claim. ~24% benefit increase vs FRA. |
| `SS_EARNINGS_TEST_ENABLED` | `True` | Earnings test for a claimant under full retirement age who still earns wages: benefits withheld, credited back as a higher benefit from full retirement age ([METHODOLOGY.md](METHODOLOGY.md) §12.4). `False` = full benefit while working. |
| `SS_EARNINGS_TEST_LIMIT` | `$24,480` | 2026 limit: $1 withheld per $2 of wages above it, in the years before the year of full retirement age. |
| `SS_EARNINGS_TEST_LIMIT_FRA_YEAR` | `$65,160` | 2026 limit for the year of full retirement age (the last whole age before FRA): $1 per $3 above it. |

Social Security benefits are entered in today's dollars. Because SS is COLA-indexed, in the all-real frame they are held **flat in real terms** (no growth beyond general CPI) — no nominal inflation is applied.

### Pensions

| Parameter | Default | Description |
|---|---|---|
| `YOUR_PENSION_MONTHLY` / `PARTNER_PENSION_MONTHLY` | `$0` | Monthly pension at its start age, in today's dollars. $0 = no pension; plans without one project exactly as before. |
| `YOUR_PENSION_START_AGE` / `PARTNER_PENSION_START_AGE` | `65` | That person's own age when payments start. Pays whether or not they still work. |
| `YOUR_PENSION_COLA_PCT` / `PARTNER_PENSION_COLA_PCT` | `0.0` | Yearly COLA as a fraction. In today's dollars the payment grows at (1 + COLA) / (1 + general inflation) − 1, so 0 shrinks in real terms and a COLA matching inflation stays flat. |
| `YOUR_PENSION_TAXABLE_PCT` / `PARTNER_PENSION_TAXABLE_PCT` | `1.0` | Share taxed as ordinary income. The rest is tax-free cash outside AGI/MAGI. |
| `YOUR_PENSION_SURVIVOR_PCT` / `PARTNER_PENSION_SURVIVOR_PCT` | `0.5` | Share that would continue to a surviving partner. Saved, but not yet applied: the model assumes both people live to the plan's end (same limitation as Social Security survivor benefits). Enter the amount payable while both are alive. |

The taxable part is ordinary income on the recipient's return: federal and state tax (with the state's retirement-income exclusion, shared with that person's 401(k)/IRA distributions), no FICA, and it counts in the Social Security provisional-income formula, ACA MAGI and the IRMAA two-year lookback.

---

## 9. Tax configuration

Federal tables, IRMAA, ACA and every state table (all 50 states and DC) are 2026 figures; see [`DATA_SOURCES.md`](DATA_SOURCES.md). All are held flat in today's dollars (statutory amounts that are never indexed decay; see [METHODOLOGY.md](METHODOLOGY.md) §4). Sources: [`data_sources/2026_verification.md`](data_sources/2026_verification.md). Every filing-status-dependent table follows `FILING_STATUS` ("Married filing jointly" / "Single" / "Head of household").

| Parameter | Default | Description |
|---|---|---|
| `FILING_STATUS` | MFJ | Selects the federal and state brackets, standard deductions, LTCG brackets, Social Security taxability thresholds, NIIT and Additional Medicare thresholds, IRMAA tiers, the Roth IRA phase-out and the Roth conversion target. |
| `FEDERAL_BRACKETS_BY_STATUS` | 2026 (Rev. Proc. 2025-32) | 10% to $24,800 / $12,400 / $17,700 (joint / single / HOH) ... 37% above $768,700 / $640,600 / $640,600. See [TAX_MODEL.md](TAX_MODEL.md) §2.1. |
| `STANDARD_DEDUCTION_BY_STATUS` | $32,200 / $16,100 / $24,150 | Federal standard deduction (2026). Age 65+ adds $1,650 per spouse (joint) or $2,050 (single/HOH). |
| `MODEL_SENIOR_DEDUCTION` | `True` | OBBBA senior deduction: `SENIOR_DEDUCTION_PER_PERSON` $6,000 per person 65+, cut by 6% of MAGI above `SENIOR_DEDUCTION_PHASEOUT_START` ($150k joint / $75k others), tax years 2025 to `SENIOR_DEDUCTION_LAST_YEAR` (2028). Not indexed, so it shrinks in today's dollars. |
| `LTCG_BRACKETS_BY_STATUS` | 0% to $98,900 / $49,450 / $66,200 | 15% to $613,700 / $545,500 / $579,600, then 20% (2026). |
| `SS_WAGE_BASE` | `$184,500` | Social Security wage base (2026), per earner. With `SOCIAL_SECURITY_TAX_RATE` 6.2%, `MEDICARE_TAX_RATE` 1.45%, `ADDITIONAL_MEDICARE_TAX_RATE` 0.9% above `ADDITIONAL_MEDICARE_THRESHOLD_BY_STATUS` ($250k joint / $200k otherwise, per return). |
| `ROTH_IRA_PHASEOUT_BY_STATUS` | $242k–$252k joint, $153k–$168k others (2026) | Direct Roth IRA phase-out (used by `roth_ira_allowed` and the Money check-up's Roth card; the engine's partner Roth ignores it, see `PARTNER_ROTH_CONTRIBUTION`). |
| `MODEL_ROTH_CATCHUP_RULE` | `True` | SECURE 2.0: a 401(k) catch-up by someone whose prior-year FICA wages passed `ROTH_CATCHUP_WAGE_THRESHOLD` is Roth (after tax, into the Roth account). `False` = pre-tax for everyone. |
| `ROTH_CATCHUP_WAGE_THRESHOLD` | `$150,000` | Prior-year wages above which the catch-up must be Roth (2026 figure). |
| `STUDENT_LOAN_INTEREST_DEDUCTION_MAX` | `$2,500` | Yearly cap on the above-the-line deduction for interest on `student_loan` debts (working years; not indexed, so it shrinks in today's dollars). `0` = off. |
| `STUDENT_LOAN_INTEREST_PHASEOUT_BY_STATUS` | $175k–$205k joint, $85k–$100k others | MAGI range over which the deduction phases out (2026). |
| `YOUR_MARGINAL_TAX_RATE` | `0.05` | Flat **state** rate for `STATE_CHOICE = "Other"` (the app's *Another state (flat rate)*), applied above the federal standard deduction, Social Security exempt. |
| `RETIREMENT_STATE_CHOICE` | `None` | State whose income tax applies to retirement-year withdrawals, Roth conversions and RMDs. `None` means the same as `STATE_CHOICE`, so plans are unchanged. Working years always use `STATE_CHOICE`. Same value forms as `STATE_CHOICE`. The UI's Freedom milestones check sets it to test retiring in another place. |

**Unmarried couples.** With a partner in the plan (`PARTNER_AGE > 0`) and a status other than MFJ, the household files **two returns**: you on `FILING_STATUS` (Single or Head of household), your partner as Single. Wages, withdrawals, RMDs, Roth conversions, capital gains and Social Security are each taxed on their owner's return (`files_two_returns()`, `return_status()`).

### State tax

`STATE_CHOICE` is a two-letter code for any state or `"DC"`, read from `retirement_sim/state_tax_data.py`: brackets by filing status, standard deduction, personal exemptions, whether Social Security is taxed (exempt, taxed, or exempt below an income limit), retirement-income exclusions by age, state capital-gains exclusions, and quirks (Pennsylvania taxes 401(k) deferrals; California and New Jersey tax HSA contributions; California SDI 1.3% of wages). Optional `exemption_credits` and `surtax` fields add nonrefundable credits and a surtax (California 2026: personal $158, senior $158, dependent $491, phased out above estimated AGI thresholds; 1% Behavioral Health Services Tax above $1M). Each row carries its tax year (2026) and a confidence level (`high`, `medium`, or `approx`, which the app labels as approximate). City/county income taxes, credits and itemized deductions are not modeled. To verify or refresh the table, see [`state_tax_research_prompt.md`](state_tax_research_prompt.md).

Legacy values still work: `"CA"`, `"No state tax"` (zero) and `"Other"` (flat rate). Unknown values fall back to CA. `MODEL_CA_EXEMPTS_SOCIAL_SECURITY` (historical name) switches every state's Social Security exemption off when set `False`.

### NIIT

| Parameter | Default | Description |
|---|---|---|
| `NIIT_THRESHOLD_MFJ` / `NIIT_THRESHOLD_SINGLE` | `$250,000` / `$200,000` | MAGI threshold of the return. |
| `NIIT_RATE` | `0.038` | 3.8% surtax on investment income above the threshold. |

### Medicare premiums and IRMAA

`MEDICARE_IRMAA_BRACKETS_MFJ` and `MEDICARE_IRMAA_BRACKETS_SINGLE` (2026 CMS tiers: standard Part B $202.90; first surcharge above $218k joint / $109k individual). Each enrollee also pays `MEDICARE_SUPPLEMENTAL_MONTHLY_PER_PERSON` ($200, an estimate of a Part D plan plus Medigap). The tier uses each return's MAGI from **two years earlier**, as in law: the engine records MAGI per return every working and retirement year, so income at 63–64 prices Medicare at 65–66. An unmarried couple is priced per return on their own MAGI, never on a halved household total. A plan starting at 64 or 65+ can seed the pre-plan years with `IRMAA_PRIOR_MAGI_2Y_AGO` / `IRMAA_PRIOR_MAGI_1Y_AGO` (and the `PARTNER_` pair on two returns); unset, those first premium years fall back to the current year's MAGI as an explicit assumption. SSA-44 life-changing-event relief is never assumed: `IRMAA_SSA44_RELIEF = True` plus `IRMAA_SSA44_EVENT_AGE` (primary's age in the event year) prices premium years whose lookback year is the event year or earlier (that return still holds pre-event income) from the current year's MAGI. `MEDICARE_MONTHLY_PREMIUM` ($805.80, a couple at the standard tier) is a reference figure only. Married filing separately is not modeled and is rejected rather than treated as MFJ.

### Roth conversion target

`ROTH_CONVERSION_TARGET_BRACKET` defaults to `None`: fill ordinary income up to the top of the 12% bracket for the filing status ($100,800 joint, $50,400 single, $67,450 head of household in 2026; `ROTH_CONVERSION_TARGET_BY_STATUS`, read from the bracket table). A number applies to every return. A saved 2024 default ($94,300, $47,150 or $63,100) is treated as the old default and follows the status.

### Early withdrawal

| Parameter | Default | Description |
|---|---|---|
| `EARLY_WITHDRAWAL_AGE_401K_IRA` | `59.5` | Age for penalty-free traditional 401(k)/IRA access. |
| `EARLY_WITHDRAWAL_PENALTY_401K_IRA` | `0.10` | 10% penalty before that age. |
| `EARLY_WITHDRAWAL_AGE_HSA` | `65` | Age for penalty-free HSA non-medical withdrawals. |
| `EARLY_WITHDRAWAL_PENALTY_HSA` | `0.20` | 20% penalty for HSA non-medical before 65. |

---

## 10. Retirement strategy toggles

### Dynamic spending (guardrails)

Reduce spending when the portfolio underperforms, mimicking real behavior.

| Parameter | Default | Description |
|---|---|---|
| `DYNAMIC_SPENDING_ENABLED` | `True` | Master toggle. |
| `DISCRETIONARY_EXPENSE_RATIO` | `0.30` | Share of expenses considered cuttable (travel, dining, hobbies). With `MODEL_GUARDRAILS_EXCLUDE_HOUSING = True` (default) it applies to non-housing spending only; housing is never cut. |
| `GUARDRAIL_MIN_DISCRETIONARY_FACTOR` / `GUARDRAIL_MAX_DISCRETIONARY_FACTOR` | `0.60` / `1.40` | Clamp on the combined (guardrail × return-based) multiplier applied to the cuttable share. `0.0` allows the whole cuttable share to be cut. |

`SPENDING_GUARDRAILS` dict:

| Key | Default | Meaning |
|---|---|---|
| `floor_trigger` | `0.70` | Cut if portfolio < 70% of inflation-adjusted target. |
| `floor_reduction` | `0.15` | Cut discretionary by 15% when triggered. |
| `ceiling_trigger` | `1.30` | Optional spend-up threshold. |
| `ceiling_increase` | `0.00` | Default: no increase (conservative). Set to `0.10` for symmetric guardrails. |

### Return-based spending

Applied in addition to guardrails.

| Parameter | Default | Description |
|---|---|---|
| `RETURN_BASED_SPENDING_ENABLED` | `True` | Toggle year-over-year adjustments based on that year's return. |

`RETURN_BASED_SPENDING_RULES`:

| Key | Default | Meaning |
|---|---|---|
| `excellent_return_threshold` / `excellent_spending_boost` | `0.15` / `0.00` | Returns ≥15% → no boost (conservative). |
| `good_return_threshold` / `good_spending_boost` | `0.08` / `0.00` | Returns ≥8% → no boost. |
| `poor_return_threshold` / `poor_spending_cut` | `0.00` / `0.10` | Negative returns → cut 10%. |
| `bad_return_threshold` / `bad_spending_cut` | `-0.10` / `0.20` | Returns ≤-10% → cut 20%. |

### Roth conversion ladder

| Parameter | Default | Description |
|---|---|---|
| `ENABLE_ROTH_CONVERSION` | `True` | Convert traditional → Roth during low-income retirement years. |
| `ROTH_CONVERSION_TARGET_BRACKET` | `None` | Convert enough to fill up to this income; `None` = the top of the 12% bracket for the filing status. Taxable Social Security counts toward the fill, including benefits the conversion itself makes taxable. |
| `ROTH_CONVERSION_MAX_ANNUAL` | `$100,000` | Hard cap per year. |
| `ROTH_CONVERSION_STOP_AGE` | `67` | Stop once SS starts pushing up ordinary income. |
| `ROTH_LADDER_ENABLED` | `False` | `False` keeps the optimistic simplification that Roth withdrawals are always tax- and penalty-free. `True` applies IRS rules per owner: Roth IRA contributions first, conversion cohorts FIFO (10% recapture on the taxable part inside five taxable years and before 59.5), then earnings (taxable until qualified: five taxable years from the first Roth year and 59.5); Roth 401(k) withdrawals are pro-rata basis/earnings under their own clock. |
| `YOUR_ROTH_IRA_CONTRIBUTION_BASIS` / `PARTNER_...` | `None` | Opening Roth IRA contribution basis. `None` = unknown, so the whole opening balance counts as basis and the five-year clock as seasoned (the legacy assumption, now explicit). Set a number (0 allowed) to model earnings. |
| `YOUR_FIRST_ROTH_IRA_TAX_YEAR` / `PARTNER_...` | `None` | First Roth IRA tax year for the qualified-distribution clock. `None` = unknown/seasoned. |
| `YOUR_PAST_ROTH_CONVERSIONS` / `PARTNER_...` | `[]` | Past Roth IRA conversions still in the opening balance: `[{"tax_year": 2024, "taxable": 40000, "nontaxable": 0}]`, oldest first. Contribution basis excludes them; a recorded conversion dates the qualified clock. Empty = none recorded. |
| `YOUR_ROTH_401K` / `PARTNER_ROTH_401K` | `0` | Opening designated Roth 401(k) balance, with matching `..._BASIS` (`None` = all basis) and `YOUR_FIRST_ROTH_401K_TAX_YEAR` / `PARTNER_...` clock fields, entered in the ladder section. History is kept even at a $0 balance. |
| `YOUR_TRADITIONAL_IRA_BASIS` / `PARTNER_...` | `0` | After-tax traditional IRA basis (Form 8606), recovered pro-rata on withdrawals and conversions. |

Conversions always land in the converting owner's own Roth IRA, which is
created if that owner has none; a Roth 401(k) is not an IRA conversion
destination, and converted dollars never cross owners. Conversion tax is
paid from cash/taxable first; only if outside money cannot cover it does the
draw fall back to the normal withdrawal order, and an unpaid remainder makes
the year insolvent. Roth catch-ups and mega-backdoor in-plan rollovers go to
the designated Roth 401(k), not the Roth IRA. Backdoor Roth contributions
are recorded as nontaxable conversion cohorts, which assumes no pre-tax
traditional IRA pro-rata tax; mega-backdoor converted earnings are assumed
to be zero (converted before they accrue).

### ACA health insurance

| Parameter | Default | Description |
|---|---|---|
| `ACA_ENABLED` | `True` | Model pre-65 ACA marketplace costs. |
| `MODEL_ACA_AGE_RATED` | `True` | Price each marketplace member by age (federal 3:1 curve) plus children at home; subsidy from household-size FPL with the cliff above 400% (exactly 400% keeps the credit) and the 2026 applicable percentages (`ACA_APPLICABLE_PCT_BANDS`: 2.10% below 133% FPL, rising linearly to 9.96% at 300–400%). ACA MAGI adds back nontaxable Social Security; an unmarried couple is two tax households priced on their own MAGIs. The enhanced credits expired at the end of 2025 (an extension had passed the House, not the Senate, as of November 2026). `False` = legacy flat household premium (one combined household, family-of-four FPL). |
| `ACA_BELOW_100_FPL_POLICY` | `"subsidized"` | Below 100% FPL there is generally no premium tax credit (Medicaid, or a coverage gap). `"subsidized"` runs the 2.10% band down to zero MAGI (a Medicaid-like reading, the historical behavior); `"full_price"` charges the full benchmark (the coverage-gap reading). Medicaid/CHIP and cost-sharing reductions are not modeled by state. |
| `ACA_BENCHMARK_MONTHLY_AT_40` | `$625` | Benchmark (second-lowest) Silver premium for a 40-year-old, before subsidy (2026 US average, KFF; San Diego is about $650). An input in the app's Assumptions panel: look yours up by ZIP code at healthcare.gov. |
| `ACA_CHILD_MONTHLY` | `$390` | Benchmark premium per child at home (also an input). |
| `ACA_OOP_PER_PERSON_ANNUAL` | `$1,500` | Out-of-pocket per marketplace member, net of `SPEND_HEALTH_MONTHLY` so it isn't counted twice. |
| `PARTNER_EMPLOYER_HEALTH_COVERAGE` | `True` | While a partner keeps working after you retire, their employer plan covers the household: no marketplace cost. Put the payroll premium in the living-expense base. |
| `ACA_BASE_MONTHLY_PREMIUM` | `$2,000` | Legacy path only: unsubsidized household premium. |
| `ACA_AREA_SILVER_MONTHLY` | `None` | Healthcare by area (2027 plan year). Benchmark Silver price a month at each age 0-64. Set by the app from a ZIP code or state (`HEALTH_AREA`, a UI-only key like `AL:3`; the ZIP is never stored). `None` = the two price inputs above and the 3:1 curve, as before. |
| `ACA_AREA_TIERS` | `None` | New York and Vermont: `{"single", "spk", "fam"}`, one community rate and its family-tier multiples, in place of the age table. |
| `ACA_AREA_PLAN_RATIO` | `1.0` | Plan bought / Silver price: 1.0 for Benchmark Silver, the area's Bronze-to-Silver ratio for lowest-cost Bronze (`HEALTH_PLAN`). The credit always follows Silver. |
| `ACA_AREA_OOP_ANNUAL` | `None` | Out-of-pocket a year at each age 0-64 (Bronze ×1.30 included). `None` = `ACA_OOP_PER_PERSON_ANNUAL` per member. |
| `ACA_PREMIUM_GROWTH_NOMINAL` | `0.06` | Pre-65 marketplace premium growth, nominal, with or without an area (3.25%/yr above inflation, [METHODOLOGY.md](METHODOLOGY.md) §11). The full price grows before the credit. `None` = premiums grow with healthcare (1.75%/yr above inflation). Medicare, care and out-of-pocket are not affected. |
| (with an area) | | The app also sets `ACA_APPLICABLE_PCT_BANDS` (Rev. Proc. 2026-26) and `ACA_FPL_FIRST_PERSON` / `ACA_FPL_PER_ADDITIONAL_PERSON` (2026 HHS guidelines; Alaska and Hawaii differ), so the credit table and poverty line move to the 2027 plan year with the prices. |

### Long-term care

| Parameter | Default | Description |
|---|---|---|
| `LTC_ENABLED` | `False` | Off by default. Enable if you don't have LTC insurance and want to stress test. |
| `LTC_START_AGE` | `85` | Age LTC risk becomes material. |
| `LTC_PROBABILITY` | `0.50` | 50% lifetime chance at advanced ages. |
| `LTC_DURATION_YEARS` | `3` | Average care duration. |
| `LTC_ANNUAL_COST` | `$100,000` | Facility + care (today's dollars). Grows at the healthcare real-excess rate (1.75%/yr) in the all-real frame. |

### Glide path

Shift from stocks to bonds over retirement.

| Parameter | Default | Description |
|---|---|---|
| `GLIDE_PATH_ENABLED` | `True` | Toggle glide path (otherwise uses fixed `STOCK_ALLOCATION`/`BOND_ALLOCATION`). |
| `GLIDE_PATH_START_STOCK_PCT` | `0.80` | Stock allocation at retirement. Equal to `STOCK_ALLOCATION`, so the stock share never steps up when you retire. The side panel starts from the same value. |
| `GLIDE_PATH_START_BOND_PCT` | `0.20` | Bond allocation at retirement. |
| `GLIDE_PATH_END_AGE` | `75` | Target age for end allocation. |
| `GLIDE_PATH_END_STOCK_PCT` | `0.60` | Stock allocation at `GLIDE_PATH_END_AGE`. |
| `GLIDE_PATH_END_BOND_PCT` | `0.40` | Bond allocation at `GLIDE_PATH_END_AGE`. |
| `GLIDE_PATH_HOLD_AFTER` | `True` | Hold end allocation steady past the target age. |
| `GLIDE_PATH_SHAPE` | `"down"` | `"down"`: ease into bonds (the rows above). `"tent"`: bond tent, stocks dip around retirement and climb back. |
| `GLIDE_PATH_TENT_RAMP_YEARS` | `5` | Tent only: years before retirement over which stocks move from `STOCK_ALLOCATION` to `GLIDE_PATH_START_STOCK_PCT`. |
| `GLIDE_PATH_TENT_RISE_YEARS` | `10` | Tent only: years after retirement to climb to `GLIDE_PATH_END_STOCK_PCT` (replaces `GLIDE_PATH_END_AGE`). |

---

## 11. Simulation settings

| Parameter | Default | Description |
|---|---|---|
| `NUM_SIMULATIONS` | `10_000` | Monte Carlo path count. Lower (1,000–2,000) for fast iteration, keep at 10k for final numbers. |
| `EARLIEST_RETIREMENT_AGE` | `40` | Sweep lower bound when solving for earliest retirement age. |
| `LATEST_RETIREMENT_AGE` | `65` | Sweep upper bound. |
| `TARGET_SUCCESS_RATE` | `0.80` | Probability of not running out of money. 80% is the common planning target; 90–95% for very conservative. |
| `USE_HOME_AS_BACKUP` | `True` | If `True`, the simulation can tap `HOME_EQUITY * HOME_EQUITY_ACCESSIBLE_PCT` as a last-resort buffer (e.g., reverse mortgage or downsizing). |

---

## Further reading

- [`retirement_sim/config.py`](../retirement_sim/config.py) — authoritative source with helper functions (`get_401k_limit`, `calculate_social_security`, `calculate_aca_premium`, etc.).
- [`examples/example_config.py`](../examples/example_config.py) — sanitized template to copy.
- [`README.md`](../README.md) — getting started and run commands.
