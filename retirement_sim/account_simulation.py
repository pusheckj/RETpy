# =============================================================================
# ACCOUNT-BASED RETIREMENT SIMULATION
# =============================================================================
# License: MIT (see LICENSE at project root)
#
# Tracks individual account balances and implements tax-efficient withdrawals
# with support for:
# - Roth conversion strategies
# - ACA health insurance costs
# - Asset allocation glide path
# - Sequence of returns risk analysis
# =============================================================================

# Standard library imports
import math
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Tuple, Optional

# Third-party imports
import numpy as np

# Local application imports
from . import config as cfg
from . import historical_returns as _hist


# =============================================================================
# CONSTANTS - Named values for magic numbers used throughout simulation
# =============================================================================

# Withdrawal tolerance: allow 1% shortfall before declaring failure
WITHDRAWAL_SHORTFALL_TOLERANCE = 0.99

# Gross-up solver: withdrawals must cover the NET need PLUS the income tax and
# early-withdrawal penalties they incur. Because the tax on the gross-up amount
# is itself taxable, the required gross is a fixed point that we reach by
# iteratively funding the residual net shortfall. Iterate until the remaining
# net shortfall is within GROSSUP_TOLERANCE dollars (or a pass withdraws nothing,
# i.e. the portfolio is depleted), capped at GROSSUP_MAX_ITERATIONS.
GROSSUP_TOLERANCE = 1.0          # dollars of remaining net shortfall
GROSSUP_MAX_ITERATIONS = 12


def _fell_short(net_delivered: float, need: float) -> bool:
    """Did a withdrawal leave a real shortfall? More than the 1% tolerance AND
    more than the gross-up solver's own stopping slack (GROSSUP_TOLERANCE).

    The solver stops once less than $1 of net need is left. Judged by 1% alone,
    a need under $100 could fail on that leftover cent-level slack: a working
    year $52.51 short drew $51.96 net and failed a $2.25M household, at one
    spending level and not the next, flipping a quarter of all paths at once.
    For needs of $100 or more this is exactly ``net < need * 0.99``.
    """
    return net_delivered < min(need * WITHDRAWAL_SHORTFALL_TOLERANCE, need - GROSSUP_TOLERANCE)

# Medical expense portion of total expenses (before/after Medicare)
MEDICAL_EXPENSE_PORTION_PRE_MEDICARE = 0.15
MEDICAL_EXPENSE_PORTION_POST_MEDICARE = 0.10

# Default cost basis assumption for a taxable account whose basis is unknown
# (cost_basis=None): 50% of the starting balance is basis, so the other 50% is
# unrealized gain. This is the historical assumption, kept so profiles that do
# not state a basis project exactly as before; it is NOT conservative for a
# low-basis account. Enter the account's adjusted basis (config
# YOUR_BROKERAGE_COST_BASIS / PARTNER_BROKERAGE_COST_BASIS, or the Accounts
# inputs) to replace it. Basis is carried in today's (real) dollars like the
# rest of the engine -- see docs/TAX_MODEL.md for that approximation.
DEFAULT_COST_BASIS_RATIO = 0.5

# Net capital loss deductible against other income in one year (IRS Topic
# No. 409); the excess carries forward. $1,500 for married filing separately,
# a status this model does not offer, so one limit covers every return here.
# The limit is nominal in law; like the home-sale exclusion it is applied in
# today's dollars without decay, a small simplification next to the $3,000 size.
CAPITAL_LOSS_DEDUCTION_LIMIT = 3_000.0

# Retirement lifestyle ages (go-go years, later-years reduction) live in config:
# cfg.retirement_leisure_end_age / cfg.late_retirement_start_age.

# Minimum portfolio value to continue simulation (avoid floating point issues)
MINIMUM_PORTFOLIO_VALUE = 100.0

# Maximum/minimum reasonable annual returns (based on historical extremes)
# Historical (1926-2025): Worst stock year -38.5% (1931), Best +57.6% (1933)
# We use slightly wider bounds to allow for tail events, but not impossible scenarios
MAX_ANNUAL_RETURN = 0.60   # 60% max gain (historical max was 57.6%)
MIN_ANNUAL_RETURN = -0.45  # 45% max loss (historical max was -38.5%)

# For blended portfolios, bounds are tighter due to diversification
MAX_BLENDED_RETURN = 0.50  # 50% max for 80/20 portfolio
MIN_BLENDED_RETURN = -0.35 # 35% max loss for 80/20 portfolio


def clamp_return(annual_return: float) -> float:
    """
    Clamp annual return to reasonable bounds based on historical extremes.

    Args:
        annual_return: Raw annual return to be clamped

    Returns:
        Clamped return between MIN_BLENDED_RETURN and MAX_BLENDED_RETURN
    """
    return max(MIN_BLENDED_RETURN, min(MAX_BLENDED_RETURN, annual_return))


# Seeds are the legacy numpy/random seed domain. A batch's path seeds wrap
# modulo 2**32 (see path_seed) so a valid base seed near the top of the range
# does not make the last paths crash and shrink the success denominator.
SEED_MAX = 2 ** 32 - 1
# Base seed for the library comparison helpers, matching mc_jobs.PATH_SEED so
# they replay the planner's common random numbers. (mc_jobs imports this
# module, so the value is mirrored here rather than imported.)
DEFAULT_MC_SEED = 1000


def _validate_seed(seed: Optional[int], name: str = "random_seed") -> Optional[int]:
    """Return ``seed`` as an int, or raise before any path runs.

    ``None`` (unseeded) is allowed. Anything else must be an integer in
    ``[0, 2**32 - 1]`` -- the domain both ``np.random.seed`` and
    ``random.seed`` accept here. Validating at the boundary keeps an invalid
    seed from being swallowed as per-path errors inside a batch, which would
    silently shrink the success-rate denominator.
    """
    if seed is None:
        return None
    if isinstance(seed, bool) or not isinstance(seed, (int, np.integer)):
        raise ValueError(f"{name} must be an integer in [0, {SEED_MAX}], got {seed!r}")
    seed = int(seed)
    if not 0 <= seed <= SEED_MAX:
        raise ValueError(f"{name} must be in [0, {SEED_MAX}], got {seed}")
    return seed


def _validate_n_simulations(n_simulations: int, name: str = "n_simulations") -> int:
    if isinstance(n_simulations, bool) or not isinstance(n_simulations, (int, np.integer)):
        raise ValueError(f"{name} must be a positive integer, got {n_simulations!r}")
    n = int(n_simulations)
    if n < 1:
        raise ValueError(f"{name} must be at least 1, got {n}")
    return n


def _finite(name: str, value: float) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a finite number, got {value!r}") from None
    if not math.isfinite(v):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return v


def _validate_return_parameters(stock_mean: float, bond_mean: float,
                                stock_vol: float, bond_vol: float,
                                rho: float, fee: float = 0.0) -> None:
    """Reject return assumptions that would draw NaNs, before drawing.

    A correlation outside [-1, 1] makes ``sqrt(1 - rho**2)`` NaN, and NaN
    balances can pass shortfall comparisons as if solvent; a negative or
    non-finite volatility is likewise meaningless. Checking first also means
    a rejected call consumes no random numbers.
    """
    _finite("expected stock return", stock_mean)
    _finite("expected bond return", bond_mean)
    _finite("investment fee rate", fee)
    if _finite("stock volatility", stock_vol) < 0:
        raise ValueError(f"stock volatility must be >= 0, got {stock_vol!r}")
    if _finite("bond volatility", bond_vol) < 0:
        raise ValueError(f"bond volatility must be >= 0, got {bond_vol!r}")
    if not -1.0 <= _finite("stock-bond correlation", rho) <= 1.0:
        raise ValueError(f"stock-bond correlation must be in [-1, 1], got {rho!r}")


def _validate_allocation(stock_alloc: float, bond_alloc: float) -> None:
    """Allocations are fractions of one portfolio: each in [0, 1], summing
    to 1. Anything else silently invests more (or less) than 100%."""
    stock = _finite("stock allocation", stock_alloc)
    bond = _finite("bond allocation", bond_alloc)
    if not 0.0 <= stock <= 1.0 or not 0.0 <= bond <= 1.0:
        raise ValueError(
            f"allocations must each be in [0, 1], got stock={stock_alloc!r}, bond={bond_alloc!r}")
    if abs(stock + bond - 1.0) > 1e-9:
        raise ValueError(
            f"stock + bond allocations must sum to 1, got {stock} + {bond} = {stock + bond}")


def validate_monte_carlo_config(retirement_age: Optional[int] = None) -> None:
    """Fail fast on Monte Carlo assumptions that would corrupt every path.

    Batch runners call this before the first path so a bad config raises once
    instead of being counted as per-path errors over a shrunken denominator.
    """
    _validate_return_parameters(cfg.EXPECTED_STOCK_RETURN, cfg.EXPECTED_BOND_RETURN,
                                cfg.STOCK_VOLATILITY, cfg.BOND_VOLATILITY,
                                cfg.STOCK_BOND_CORRELATION, cfg.INVESTMENT_FEE_RATE)
    if _finite("inflation volatility", cfg.INFLATION_VOLATILITY) < 0:
        raise ValueError(f"inflation volatility must be >= 0, got {cfg.INFLATION_VOLATILITY!r}")
    for category, rate in cfg.INFLATION_RATES.items():
        _finite(f"inflation rate[{category!r}]", rate)
    if retirement_age is not None:
        for age in range(int(cfg.YOUR_AGE), int(cfg.plan_end_age()) + 1):
            _validate_allocation(*cfg.calculate_asset_allocation(age, int(retirement_age)))


def _wilson_ci95(successes: int, n: int) -> Tuple[float, float]:
    """Wilson score interval for a success proportion (z = 1.96).

    Unlike the Wald interval (p +/- 1.96*SE) it stays inside [0, 1] and is
    not degenerate at p = 0 or p = 1. Same formula as mc_jobs._wilson.
    """
    z = 1.96
    p = successes / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, mid - half), min(1.0, mid + half))


def _success_stats(successes: int, n: int) -> Dict:
    rate = successes / n
    return {
        'successes': int(successes),
        'n_simulations': int(n),
        'success_rate': rate,
        'success_rate_se': float(np.sqrt(rate * (1 - rate) / n)),
        'success_rate_ci95': _wilson_ci95(successes, n),
    }


def update_inflation_factors(inflation_factors: Dict[str, float]) -> None:
    """
    Advance the inflation factors by one year, in an ALL-REAL (today's-dollars) frame.

    The engine draws investment returns in REAL terms (cfg.EXPECTED_STOCK_RETURN etc.
    are real, after-inflation), so every liability must also live in real dollars for
    the comparison to be apples-to-apples. General CPI therefore does NOT grow any
    liability: the ``general`` factor stays constant at 1.0 forever. Only categories
    that genuinely outpace general CPI (healthcare, childcare) grow, and they
    grow at their REAL-EXCESS rate = (category_rate - general_rate) -- i.e. the portion
    of their nominal inflation that is left over after deflating by general CPI.

    Example: healthcare 4.5% - general 2.75% = 1.75% real-excess per year. A category
    whose nominal rate equals general has a 0% real-excess rate and stays flat in real
    terms, correctly (such categories are simply left out of INFLATION_RATES).

    The real-excess is a FIXED premium over CPI (cfg.INFLATION_REAL_EXCESS), not
    "nominal literal minus the current general rate": otherwise raising the
    Expected inflation slider would shrink healthcare/childcare growth and, above
    ~4.5%, turn them into real deflation, so more assumed inflation made plans
    look better.

    Args:
        inflation_factors: Dictionary of inflation factors by category (modified in-place)
    """
    general_rate = _finite("general inflation rate", cfg.INFLATION_RATES['general'])
    if _finite("inflation volatility", cfg.INFLATION_VOLATILITY) < 0:
        raise ValueError(f"inflation volatility must be >= 0, got {cfg.INFLATION_VOLATILITY!r}")
    # Resolve (and validate) every category before drawing, so a bad rate
    # cannot leave half the factors advanced. Draw order is unchanged.
    pending = []
    for category, base_rate in cfg.INFLATION_RATES.items():
        if category not in inflation_factors or category == 'general':
            continue
        # Real-excess = how much faster this category runs than general CPI: a fixed
        # premium (categories added to INFLATION_RATES later fall back to their gap).
        real_excess_rate = cfg.INFLATION_REAL_EXCESS.get(
            category, _finite(f"inflation rate[{category!r}]", base_rate) - general_rate)
        pending.append((category, _finite(f"real-excess inflation[{category!r}]",
                                          real_excess_rate)))
    for category, real_excess_rate in pending:
        # Preserve category-specific volatility, but center on the real-excess mean.
        actual_rate = np.random.normal(real_excess_rate, cfg.INFLATION_VOLATILITY)
        # Real-excess growth is small; clamp to a sane band around it.
        actual_rate = max(-0.05, min(0.10, actual_rate))
        inflation_factors[category] *= (1 + actual_rate)


# ---------------------------------------------------------------------------
# Moment-matched clamped-normal portfolio draw
# ---------------------------------------------------------------------------
# Clamping a normal draw to [MIN_BLENDED_RETURN, MAX_BLENDED_RETURN] moves its
# mean and shrinks its variance, so the returns actually simulated did not
# have the configured mean/volatility the labels promise (at 100% stocks,
# mean 8.6%/vol 20% became about 8.4%/18.9%). Instead the underlying normal's
# (m, s) are solved so the CLAMPED draw has exactly the configured portfolio
# mean and variance. The same two standard normals are consumed, in the same
# order, and combined into the portfolio shock the same way, so common random
# numbers across allocations/scenarios are preserved; only the mapping from
# shock to return changes, slightly widening the pre-clamp draw.

def _phi(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def _clamped_moments(m: float, s: float) -> Tuple[float, float]:
    """(mean, variance) of clamp(N(m, s), lo, hi)."""
    lo, hi = MIN_BLENDED_RETURN, MAX_BLENDED_RETURN
    if s <= 0:
        v = clamp_return(m)
        return v, 0.0
    a, b = (lo - m) / s, (hi - m) / s
    pa, pb = _phi(a), _phi(b)
    mean = lo * pa + hi * (1.0 - pb) + m * (pb - pa) + s * (_pdf(a) - _pdf(b))
    # E[X^2] for the clamped variable, piece by piece.
    ex2 = (lo * lo * pa + hi * hi * (1.0 - pb)
           + (m * m + s * s) * (pb - pa)
           + s * ((m + lo) * _pdf(a) - (m + hi) * _pdf(b)))
    return mean, max(0.0, ex2 - mean * mean)


_CLAMP_SOLVE_CACHE: Dict[Tuple[float, float], Tuple[float, float]] = {}


def _moment_matched_clamp_params(mu: float, sigma: float) -> Tuple[float, float]:
    """Underlying (m, s) so clamp(N(m, s)) has mean ``mu``, sd ``sigma``.

    Falls back to (mu, sigma) when the target is unreachable inside the clamp
    (mean outside the bounds, or variance above the two-point maximum), which
    is the old behavior for those pathological configs.
    """
    lo, hi = MIN_BLENDED_RETURN, MAX_BLENDED_RETURN
    if sigma <= 0 or not lo < mu < hi or sigma * sigma >= (mu - lo) * (hi - mu):
        return mu, sigma
    # Exact key, not rounded: a rounded key lets a warm cache (this process
    # ran another plan first, or a pool worker did) answer a slightly
    # different (mu, sigma) with the earlier solve, so serial and pooled
    # runs of the same seeded plan differed in the last bits.
    key = (mu, sigma)
    hit = _CLAMP_SOLVE_CACHE.get(key)
    if hit is not None:
        return hit

    def mean_for(s: float) -> Tuple[float, float]:
        # Mean is strictly increasing in m; bisect m for this s.
        m_lo, m_hi = lo - 4 * s - 1.0, hi + 4 * s + 1.0
        for _ in range(80):
            m_mid = 0.5 * (m_lo + m_hi)
            if _clamped_moments(m_mid, s)[0] < mu:
                m_lo = m_mid
            else:
                m_hi = m_mid
        m = 0.5 * (m_lo + m_hi)
        return m, _clamped_moments(m, s)[1]

    # Variance at the mean-matched m increases with s; bisect s.
    s_lo, s_hi = sigma, sigma * 4 + 0.5
    if mean_for(s_hi)[1] < sigma * sigma:
        return mu, sigma
    for _ in range(60):
        s_mid = 0.5 * (s_lo + s_hi)
        if mean_for(s_mid)[1] < sigma * sigma:
            s_lo = s_mid
        else:
            s_hi = s_mid
    s = 0.5 * (s_lo + s_hi)
    m, _ = mean_for(s)
    if len(_CLAMP_SOLVE_CACHE) > 512:
        _CLAMP_SOLVE_CACHE.clear()
    _CLAMP_SOLVE_CACHE[key] = (m, s)
    return m, s


def _draw_blended_return(stock_alloc: float, bond_alloc: float,
                         stock_mean: float, bond_mean: float,
                         stock_vol: float, bond_vol: float,
                         rho: float) -> float:
    """One clamped portfolio return whose mean/sd match the configuration.

    Consumes exactly the two standard normals ``generate_correlated_returns``
    would, combined into the portfolio shock with the same weights.
    """
    z1 = np.random.standard_normal()
    z2 = np.random.standard_normal()
    mu = stock_alloc * stock_mean + bond_alloc * bond_mean
    var = (stock_alloc ** 2 * stock_vol ** 2 + bond_alloc ** 2 * bond_vol ** 2
           + 2 * stock_alloc * bond_alloc * rho * stock_vol * bond_vol)
    sigma = math.sqrt(max(0.0, var))
    if sigma <= 0:
        return clamp_return(mu)
    shock = (stock_alloc * stock_vol * z1
             + bond_alloc * bond_vol * (rho * z1 + math.sqrt(max(0.0, 1 - rho ** 2)) * z2))
    m, s = _moment_matched_clamp_params(mu, sigma)
    return clamp_return(m + s * (shock / sigma))


def generate_correlated_returns() -> Tuple[float, float]:
    """
    Generate correlated stock and bond returns using Cholesky decomposition.

    This properly models the historical relationship between stocks and bonds,
    where bonds often perform well when stocks perform poorly (flight to safety).

    Order of operations (mathematically correct):
    1. Deduct investment fees from expected returns (fees reduce the mean)
    2. Add stochastic variation (volatility * random normal)

    These are ARITHMETIC (after-fee) returns, drawn around the arithmetic
    means in config. No volatility-drag term is subtracted: compounding the
    draws already produces it (median growth ~= mean - variance/2). See
    cfg.geometric_portfolio_return for the matching single expected rate.

    Returns:
        Tuple of (stock_return, bond_return) for the year (arithmetic)
    """
    _validate_return_parameters(cfg.EXPECTED_STOCK_RETURN, cfg.EXPECTED_BOND_RETURN,
                                cfg.STOCK_VOLATILITY, cfg.BOND_VOLATILITY,
                                cfg.STOCK_BOND_CORRELATION, cfg.INVESTMENT_FEE_RATE)
    # Generate independent standard normal random variables
    z1 = np.random.standard_normal()
    z2 = np.random.standard_normal()

    # Apply Cholesky decomposition for correlation
    # For correlation rho: z2_correlated = rho * z1 + sqrt(1 - rho^2) * z2
    rho = cfg.STOCK_BOND_CORRELATION
    z2_correlated = rho * z1 + np.sqrt(1 - rho**2) * z2

    # Step 1: Deduct investment fees from expected returns
    # Fees reduce the mean return, not individual realizations
    stock_mean = cfg.EXPECTED_STOCK_RETURN - cfg.INVESTMENT_FEE_RATE
    bond_mean = cfg.EXPECTED_BOND_RETURN - cfg.INVESTMENT_FEE_RATE

    # Step 2: Generate returns with stochastic variation
    # Return = mean + volatility * random_normal
    stock_return = stock_mean + cfg.STOCK_VOLATILITY * z1
    bond_return = bond_mean + cfg.BOND_VOLATILITY * z2_correlated

    return stock_return, bond_return


def generate_correlated_bond_for_stock(stock_return: float) -> float:
    """
    Draw a stochastic bond return correlated to a KNOWN (e.g. historical) stock
    return, reusing the same Cholesky machinery as generate_correlated_returns.

    The known stock realization is standardized into its shock z1 relative to
    the stock distribution (after-fee mean, STOCK_VOLATILITY). The bond shock is
    then z2_correlated = rho*z1 + sqrt(1-rho^2)*z2 with z2 an independent draw,
    so bonds are correlated to the fixed stock shock yet still vary across runs.
    Returns an ARITHMETIC (after-fee) bond return, matching
    generate_correlated_returns.
    """
    _validate_return_parameters(cfg.EXPECTED_STOCK_RETURN, cfg.EXPECTED_BOND_RETURN,
                                cfg.STOCK_VOLATILITY, cfg.BOND_VOLATILITY,
                                cfg.STOCK_BOND_CORRELATION, cfg.INVESTMENT_FEE_RATE)
    _finite("stock return", stock_return)
    if cfg.STOCK_VOLATILITY <= 0:
        raise ValueError("stock volatility must be > 0 to standardize a known stock return")
    stock_mean = cfg.EXPECTED_STOCK_RETURN - cfg.INVESTMENT_FEE_RATE
    # Standardized stock shock implied by the known stock return.
    z1 = (stock_return - stock_mean) / cfg.STOCK_VOLATILITY
    z2 = np.random.standard_normal()
    rho = cfg.STOCK_BOND_CORRELATION
    z2_correlated = rho * z1 + np.sqrt(1 - rho**2) * z2
    bond_mean = cfg.EXPECTED_BOND_RETURN - cfg.INVESTMENT_FEE_RATE
    return bond_mean + cfg.BOND_VOLATILITY * z2_correlated


# ---------------------------------------------------------------------------
# Historical replay: "if you had retired in a real year"
# ---------------------------------------------------------------------------
# historical_returns.py holds REAL (after-inflation) stock and bond returns, so
# they drop straight into this all-real engine with no deflating.
HISTORICAL_FIRST_YEAR = min(_hist.HISTORICAL_RETURNS)
HISTORICAL_LAST_YEAR = max(_hist.HISTORICAL_RETURNS)


def historical_replay_years(retirement_age: int, start_year: int) -> List[int]:
    """Calendar year of market data used for each simulated year of a replay.

    Retirement starts in ``start_year``: the first retirement year earns
    ``start_year``'s returns, the next year the year after, and so on to the
    plan's end. The working years before it use the years just before
    ``start_year`` (retiring in 1966 at 48 from age 40 works through 1958-1965).
    Index ``i`` is simulated year ``i`` (age ``cfg.YOUR_AGE + i``).
    """
    retirement_age = max(int(retirement_age), int(cfg.YOUR_AGE))
    first = int(start_year) - (retirement_age - int(cfg.YOUR_AGE))
    return list(range(first, first + int(cfg.plan_end_age()) - int(cfg.YOUR_AGE)))


def historical_replay_return(data_year: int, current_age: int, retirement_age: int) -> float:
    """One year's portfolio return in a historical replay.

    Inside the data (1926-2025) the stock and bond sleeves earn that year's
    real returns, less ``cfg.INVESTMENT_FEE_RATE``, at the plan's mix for this
    age. Real data is not clamped. Outside the data the year earns the plan's
    expected MEDIAN (geometric) real return for the same mix, after fees, with
    no randomness (``cfg.geometric_portfolio_return``), so the replay stays
    deterministic.
    """
    stock_alloc, bond_alloc = cfg.calculate_asset_allocation(current_age, retirement_age)
    _validate_allocation(stock_alloc, bond_alloc)
    fee = _finite("investment fee rate", cfg.INVESTMENT_FEE_RATE)
    pair = _hist.HISTORICAL_RETURNS.get(int(data_year))
    if pair is None:
        return cfg.geometric_portfolio_return(
            stock_alloc, cfg.EXPECTED_STOCK_RETURN, cfg.EXPECTED_BOND_RETURN,
            cfg.STOCK_VOLATILITY, cfg.BOND_VOLATILITY, cfg.STOCK_BOND_CORRELATION, fee)
    stock, bond = pair
    return stock_alloc * (stock - fee) + bond_alloc * (bond - fee)


def calculate_blended_return(stock_alloc: float, bond_alloc: float) -> float:
    """
    One year's blended ARITHMETIC portfolio return, clamped to
    [MIN_BLENDED_RETURN, MAX_BLENDED_RETURN] with the clamp moment-matched:
    the draw's mean and volatility are the configured portfolio mean and
    volatility, not the shifted/shrunken moments a plain clamped normal has.

    Volatility drag is NOT subtracted here. The config means are arithmetic,
    and compounding arithmetic draws already gives a median growth of about
    mean - blended_variance/2 (the geometric rate). Subtracting it again
    would count the drag twice. Deterministic displays that need one expected
    rate use cfg.geometric_portfolio_return, which nets the drag once.

    Args:
        stock_alloc: Fraction allocated to stocks (0-1)
        bond_alloc: Fraction allocated to bonds (0-1)

    Returns:
        Blended annual return for the portfolio
    """
    _validate_allocation(stock_alloc, bond_alloc)
    _validate_return_parameters(cfg.EXPECTED_STOCK_RETURN, cfg.EXPECTED_BOND_RETURN,
                                cfg.STOCK_VOLATILITY, cfg.BOND_VOLATILITY,
                                cfg.STOCK_BOND_CORRELATION, cfg.INVESTMENT_FEE_RATE)
    return _draw_blended_return(
        stock_alloc, bond_alloc,
        cfg.EXPECTED_STOCK_RETURN - cfg.INVESTMENT_FEE_RATE,
        cfg.EXPECTED_BOND_RETURN - cfg.INVESTMENT_FEE_RATE,
        cfg.STOCK_VOLATILITY, cfg.BOND_VOLATILITY, cfg.STOCK_BOND_CORRELATION)


def _progressive_tax(brackets: List[Tuple[float, float]], taxable_income: float) -> float:
    """
    Calculate tax on ``taxable_income`` using a progressive bracket schedule.

    Shared implementation for the federal, California, and any other
    progressive ``calculate_tax`` methods. ``brackets`` is a list of
    (income_threshold, marginal_rate) tuples in ascending order, the last of
    which uses float('inf') as its threshold.

    Args:
        brackets: List of (income_threshold, tax_rate) tuples
        taxable_income: Income after deductions

    Returns:
        Total tax owed under the progressive schedule
    """
    return cfg.progressive_tax(brackets, taxable_income)


class AccountType(Enum):
    """
    Types of investment accounts with different tax treatments.

    Attributes:
        TRADITIONAL_401K: Traditional 401(k) - pre-tax contributions, taxed on withdrawal
        TRADITIONAL_IRA: Traditional IRA - pre-tax contributions, taxed on withdrawal
        ROTH_401K: Roth 401(k) - post-tax contributions, tax-free withdrawals
        ROTH_IRA: Roth IRA - post-tax contributions, tax-free withdrawals
        TAXABLE: Taxable brokerage account - capital gains treatment
        HSA: Health Savings Account - triple tax advantaged
        CASH: Cash savings account - no growth, no tax
        COLLEGE_529: 529 education savings - tax-free for qualified education expenses
    """
    TRADITIONAL_401K = "traditional_401k"
    TRADITIONAL_IRA = "traditional_ira"
    ROTH_401K = "roth_401k"
    ROTH_IRA = "roth_ira"
    TAXABLE = "taxable"
    HSA = "hsa"
    CASH = "cash"
    COLLEGE_529 = "college_529"


# Distributions from these count as retirement income for state exclusions.
_TRADITIONAL_TYPES = (AccountType.TRADITIONAL_401K, AccountType.TRADITIONAL_IRA)


def normalize_past_roth_conversions(value, owner: str = "you") -> List[Dict[str, float]]:
    """Past Roth IRA conversions as dated layers, oldest first.

    Each entry is ``{"tax_year": int, "taxable": $, "nontaxable": $}`` (a
    ``(tax_year, taxable, nontaxable)`` tuple is also accepted): the part
    included in income in the conversion year and the converted-basis
    part. ``None``/empty means none recorded. Anything else malformed --
    a non-positive or fractional year, a negative or non-finite amount --
    raises: a silently dropped or re-dated conversion would misstate the
    five-year recapture clock, so it is never guessed at.
    """
    if value is None:
        return []
    if isinstance(value, (str, bytes, dict)) or not hasattr(value, "__iter__"):
        raise ValueError(
            f"past Roth conversions for {owner!r} must be a list of "
            "{'tax_year', 'taxable', 'nontaxable'} entries")
    out: List[Dict[str, float]] = []
    for entry in value:
        if isinstance(entry, dict):
            year = entry.get("tax_year")
            taxable = entry.get("taxable", 0.0)
            nontaxable = entry.get("nontaxable", 0.0)
        elif isinstance(entry, (list, tuple)) and len(entry) == 3:
            year, taxable, nontaxable = entry
        else:
            raise ValueError(
                f"past Roth conversion for {owner!r} must be a "
                "{'tax_year', 'taxable', 'nontaxable'} entry, "
                f"got {entry!r}")
        for label, amount in (("taxable", taxable), ("nontaxable", nontaxable)):
            if (isinstance(amount, bool) or amount is None
                    or not isinstance(amount, (int, float))
                    or not math.isfinite(float(amount))
                    or float(amount) < 0):
                raise ValueError(
                    f"past Roth conversion {label} amount for {owner!r} "
                    f"must be finite and >= 0, got {amount!r}")
        if (isinstance(year, bool) or year is None
                or not isinstance(year, (int, float))
                or not math.isfinite(float(year))
                or int(year) != float(year) or int(year) <= 0):
            raise ValueError(
                f"past Roth conversion tax_year for {owner!r} must be a "
                f"positive whole year, got {year!r}")
        if float(taxable) + float(nontaxable) <= 0:
            continue
        out.append({"tax_year": float(int(year)),
                    "taxable": float(taxable),
                    "nontaxable": float(nontaxable)})
    out.sort(key=lambda c: c["tax_year"])
    return out


@dataclass
class Account:
    """
    Individual investment account with balance tracking and tax treatment.

    Attributes:
        name: Account identifier (e.g., 'your_401k', 'partner_roth_ira')
        account_type: Type of account determining tax treatment
        balance: Current account balance
        owner: Account owner ('you', 'partner', or 'child1', 'child2', ... for 529s)
        cost_basis: For taxable accounts, the adjusted basis of the holdings.
            ``None`` (the default) means unknown: the account starts at
            ``DEFAULT_COST_BASIS_RATIO`` of its balance. An explicit value --
            including 0, and including more than the balance (an underwater
            position, whose sale realizes a loss) -- is preserved as given,
            except that a basis stated with a zero balance is ignored
            (zeroed): there are no holdings for it to attach to, and treating
            it as basis would invent a loss on the first contribution's sale
            (an opening loss carryforward is not an input). Ignored (zeroed)
            for non-taxable accounts too.
    """
    name: str
    account_type: AccountType
    balance: float
    owner: str
    cost_basis: Optional[float] = None
    # Roth opening history. None = unknown: the portfolio applies the legacy
    # assumption (whole opening balance is contribution/designated basis and
    # the five-year clock is already seasoned). An explicit 0 is meaningful:
    # the opening balance is all earnings / unseasoned history is supplied
    # separately via first_roth_tax_year.
    roth_contribution_basis: Optional[float] = None
    first_roth_tax_year: Optional[int] = None
    # Past Roth IRA conversions still in the opening balance (see
    # normalize_past_roth_conversions). A separate ordering layer from
    # contribution basis, which excludes them.
    past_roth_conversions: Any = None
    # After-tax basis inside a traditional account (Form 8606 / after-tax
    # 401(k) basis). 0 = the legacy all-pre-tax assumption.
    traditional_basis: float = 0.0

    def __post_init__(self):
        if self.account_type != AccountType.TAXABLE:
            self.cost_basis = 0.0
            return
        if isinstance(self.balance, bool) or not math.isfinite(float(self.balance)):
            raise ValueError(f"taxable account {self.name!r}: balance must be finite")
        if float(self.balance) < 0:
            raise ValueError(f"taxable account {self.name!r}: balance cannot be negative")
        if self.cost_basis is None:
            self.cost_basis = float(self.balance) * DEFAULT_COST_BASIS_RATIO
            return
        if isinstance(self.cost_basis, bool) or not math.isfinite(float(self.cost_basis)):
            raise ValueError(f"taxable account {self.name!r}: cost basis must be finite")
        if float(self.cost_basis) < 0:
            raise ValueError(f"taxable account {self.name!r}: cost basis cannot be negative")
        if float(self.balance) == 0 and float(self.cost_basis) > 0:
            # Basis with no holdings (a stale basis left behind after the
            # balance was zeroed, say) must not break the plan, and must not
            # be kept either: it is not account basis, and keeping it would
            # invent a loss on the first contribution's sale. It is also not
            # converted into a capital-loss carryforward -- opening
            # carryforwards are not an input yet (documented limitation), and
            # a stale basis is not evidence of a realized loss. Ignore it.
            self.cost_basis = 0.0
            return
        self.cost_basis = float(self.cost_basis)


@dataclass
class TaxBrackets:
    """
    Progressive federal income-tax brackets.

    The default field is the 2026 married-filing-jointly schedule; callers pass
    ``brackets=cfg.get_federal_brackets()`` to select the MFJ / Single / HOH
    table for the active ``cfg.FILING_STATUS`` (finding #8).

    Implements the progressive federal income tax system where income
    is taxed at increasing marginal rates as income rises through brackets.

    Attributes:
        brackets: List of (income_threshold, tax_rate) tuples defining tax brackets
    """
    brackets: List[Tuple[float, float]] = field(
        default_factory=lambda: list(cfg.FEDERAL_BRACKETS_BY_STATUS[cfg._FILING_MFJ]))

    def calculate_tax(self, taxable_income: float) -> float:
        """
        Calculate federal income tax using progressive bracket system.

        Args:
            taxable_income: Income after deductions

        Returns:
            Total federal income tax owed
        """
        return _progressive_tax(self.brackets, taxable_income)


@dataclass
class CaliforniaTaxBrackets:
    """
    California's married-filing-jointly return (2026), read from
    state_tax_data: the brackets, the two personal exemption credits and the
    1% Behavioral Health Services Tax above $1M (cfg.state_income_tax).

    Kept as a convenience for callers that want the CA joint table directly.
    The engine itself uses StateIncomeTax, which covers every state, filing
    status, deduction and retirement-income rule. Exposes the
    ``calculate_tax(taxable_income)`` interface every state model shares.

    Attributes:
        brackets: List of (income_threshold, tax_rate) tuples defining CA tax brackets
    """
    brackets: List[Tuple[float, float]] = field(
        default_factory=lambda: list(cfg.state_tax_rules("CA", "MFJ")["brackets"]))

    def calculate_tax(self, taxable_income: float) -> float:
        """
        Calculate California state income tax using progressive bracket system.

        Args:
            taxable_income: Income after deductions

        Returns:
            Total California state income tax owed
        """
        rules = dict(cfg.state_tax_rules("CA", "MFJ", people=2), brackets=self.brackets)
        return cfg.state_income_tax(rules, taxable_income)


@dataclass
class NoStateTax:
    """State tax model for states with no income tax (e.g. TX, FL, WA).

    Exposes the same ``calculate_tax(taxable_income)`` interface as
    CaliforniaTaxBrackets so it can be swapped in transparently.
    """
    brackets: List[Tuple[float, float]] = field(default_factory=lambda: [
        (float('inf'), 0.0)
    ])

    def calculate_tax(self, taxable_income: float) -> float:
        return 0.0


@dataclass
class FlatRateStateTax:
    """State tax model applying a single flat rate to all taxable income."""
    rate: float = 0.0

    def calculate_tax(self, taxable_income: float) -> float:
        if taxable_income <= 0:
            return 0.0
        return taxable_income * self.rate


@dataclass
class StateIncomeTax:
    """One STATE return: brackets, deduction and rules for one filing status.

    Built from ``cfg.state_tax_rules`` (state_tax_data.py: all 50 states + DC,
    plus "No state tax" and the flat-rate "Other"). ``calculate_tax`` takes
    income AFTER ``deduction`` (the state's standard deduction plus personal
    exemptions), like every other bracket model here, and applies the state's
    exemption credits and surtax (cfg.state_income_tax). ``seniors`` (people
    65+ on the return) and ``dependents`` (children under 17) size the credits;
    the portfolio updates them each year (AccountPortfolio.update_ages).
    """
    rules: dict
    seniors: int = 0
    dependents: int = 0
    _tax_memo: dict = field(default_factory=dict, repr=False, compare=False)

    @property
    def code(self) -> str:
        return self.rules["code"]

    @property
    def deduction(self) -> float:
        return float(self.rules["deduction"])

    @property
    def brackets(self) -> List[Tuple[float, float]]:
        return self.rules["brackets"]

    def calculate_tax(self, taxable_income: float) -> float:
        # Marginal booking re-prices the same before/after figures many
        # times a year; rules are fixed for this instance and the credit
        # counts are in the key, so memoizing is exact.
        key = (taxable_income, self.seniors, self.dependents)
        hit = self._tax_memo.get(key)
        if hit is None:
            if len(self._tax_memo) > 512:
                self._tax_memo.clear()
            hit = cfg.state_income_tax(
                self.rules, taxable_income, self.seniors, self.dependents)
            self._tax_memo[key] = hit
        return hit


def _select_state_tax_brackets(status=None, people=None) -> StateIncomeTax:
    """The state income-tax model of one return, from cfg.STATE_CHOICE.

    A two-letter code -> that state's table; "No state tax" -> zero; "Other" ->
    flat cfg.YOUR_MARGINAL_TAX_RATE above the federal standard deduction.
    Unknown values fall back to CA so existing results are unchanged.
    ``status``/``people`` default to the active filing status and the return's
    personal exemptions (two on a joint return with a partner, else one).
    """
    status = cfg.normalize_filing_status(status)
    if people is None:
        people = 2 if (status == cfg._FILING_MFJ and cfg.has_partner()) else 1
    # The portfolio's model is the retirement-phase one: RETIREMENT_STATE_CHOICE
    # (None = same as STATE_CHOICE) lets a plan retire in another state.
    choice = getattr(cfg, "RETIREMENT_STATE_CHOICE", None)
    if choice is None:
        choice = getattr(cfg, "STATE_CHOICE", "CA")
    return StateIncomeTax(cfg.state_tax_rules(choice, status, people=people))


# Federal LTCG brackets, married filing jointly (kept for callers that read the
# joint table; every status is in cfg.LTCG_BRACKETS_BY_STATUS).
LTCG_BRACKETS = cfg.LTCG_BRACKETS_BY_STATUS[cfg._FILING_MFJ]


def calculate_ltcg_tax(gains: float, other_income: float, status=None) -> float:
    """Federal long-term capital gains tax (0% / 15% / 20%).

    ``gains`` stack on top of ``other_income`` (TAXABLE ordinary income, after
    the standard deduction), per the IRS Qualified Dividends and Capital Gain
    worksheet. ``status`` picks the bracket table (default the active one).
    """
    if gains <= 0:
        return 0
    brackets = cfg.LTCG_BRACKETS_BY_STATUS[cfg.normalize_filing_status(status)]
    tax = 0.0
    lower = 0.0
    start = max(0.0, other_income)
    end = start + gains
    for upper, rate in brackets:
        lo = max(start, lower)
        hi = min(end, upper)
        if hi > lo:
            tax += (hi - lo) * rate
        lower = upper
        if upper >= end:
            break
    return tax


# Helper: map AccountType to the coarse withdrawal-log category used by the UI.
# Returns None for account types we do not surface (e.g. COLLEGE_529).
def _withdrawal_category(account_type: "AccountType") -> Optional[str]:
    if account_type == AccountType.CASH:
        return 'cash'
    if account_type == AccountType.TAXABLE:
        return 'taxable'
    if account_type in (AccountType.TRADITIONAL_401K, AccountType.TRADITIONAL_IRA):
        return 'traditional'
    if account_type in (AccountType.ROTH_401K, AccountType.ROTH_IRA):
        return 'roth'
    if account_type == AccountType.HSA:
        return 'hsa'
    return None


def _withdrawal_order(your_age: float, is_medical: bool) -> List[Tuple[List["AccountType"], str]]:
    """
    Return the tax-efficient withdrawal order as a list of
    (account_types, tax_treatment) tuples.

    Selection mirrors the prior inline tables in _withdraw_single_pass:
    - Non-medical: before age 59.5 prioritize penalty-free accounts (Roth
      contributions ahead of traditional; HSA non-medical last); after 59.5
      use the standard order (traditional before Roth).
    - Medical: HSA first (tax-free for qualified medical), then the same
      remaining ordering split on the 59.5 boundary.
    """
    if is_medical:
        if your_age < cfg.EARLY_WITHDRAWAL_AGE_401K_IRA:
            return [
                ([AccountType.CASH], "none"),
                ([AccountType.HSA], "none"),  # Tax-free for medical
                ([AccountType.TAXABLE], "ltcg"),
                ([AccountType.ROTH_401K, AccountType.ROTH_IRA], "roth"),
                ([AccountType.TRADITIONAL_401K, AccountType.TRADITIONAL_IRA], "income_early"),
            ]
        return [
            ([AccountType.CASH], "none"),
            ([AccountType.HSA], "none"),
            ([AccountType.TAXABLE], "ltcg"),
            ([AccountType.TRADITIONAL_401K, AccountType.TRADITIONAL_IRA], "income"),
            ([AccountType.ROTH_401K, AccountType.ROTH_IRA], "roth"),
        ]

    if your_age < cfg.EARLY_WITHDRAWAL_AGE_401K_IRA:
        return [
            ([AccountType.CASH], "none"),
            ([AccountType.TAXABLE], "ltcg"),
            # Roth CONTRIBUTIONS can be withdrawn tax/penalty-free
            ([AccountType.ROTH_401K, AccountType.ROTH_IRA], "roth"),
            # Traditional accounts: income tax + 10% penalty
            ([AccountType.TRADITIONAL_401K, AccountType.TRADITIONAL_IRA], "income_early"),
            # HSA for non-medical: income tax + 20% penalty (WORST option, last resort)
            # HSA should be LAST before age 65 for non-medical (20% > 10% penalty)
            ([AccountType.HSA], "none" if is_medical else "hsa_nonmedical"),
        ]
    # After 59.5, standard withdrawal order
    return [
        ([AccountType.CASH], "none"),
        ([AccountType.TAXABLE], "ltcg"),
        ([AccountType.TRADITIONAL_401K, AccountType.TRADITIONAL_IRA], "income"),
        ([AccountType.ROTH_401K, AccountType.ROTH_IRA], "roth"),
        # A non-medical HSA draw keeps its 20% additional tax until age 65
        # (cfg.EARLY_WITHDRAWAL_AGE_HSA), NOT 59.5 — tagging it "income" across the
        # whole >=59.5 branch skipped the penalty for ages 59.5-64 and made the
        # 'hsa_nonmedical' handler's own 65 guard unreachable.
        ([AccountType.HSA],
         "none" if is_medical
         else ("income" if your_age >= cfg.EARLY_WITHDRAWAL_AGE_HSA else "hsa_nonmedical")),
    ]


def _level_payment(balance: float, annual_rate: float, years: int) -> float:
    """Level monthly principal + interest that retires ``balance`` over ``years``.

    Used to build an amortization schedule anchored to the loan balance the user
    actually entered, so home equity can be credited with principal repayment.
    Deliberately derived from (balance, term) at the engine's standard
    ``MORTGAGE_RATE_FOR_PAYOFF`` rather than from the stored monthly payment,
    which is all-in (it includes property tax and insurance).
    """
    try:
        balance = max(0.0, float(balance))
        years = int(years)
    except (TypeError, ValueError):
        return 0.0
    if balance <= 0 or years <= 0:
        return 0.0
    n = years * 12
    r = max(0.0, float(annual_rate)) / 12.0
    if r <= 0:
        return balance / n
    return balance * r / (1.0 - (1.0 + r) ** -n)


class AccountPortfolio:
    """
    Manages multiple accounts with tax-efficient strategies.

    Implements realistic tax modeling including:
    - Federal income tax with standard deduction, by filing status
    - State income tax (any state, from state_tax_data)
    - Two separate returns for an unmarried couple, each person's income on
      their own (the partner's share is tracked in the year_partner_* fields)
    - Social Security taxation (up to 85% taxable)
    - Early withdrawal penalties (10% on 401k/IRA before 59.5)
    - Net Investment Income Tax (NIIT) 3.8% surtax
    - Medicare IRMAA surcharges for high earners
    """

    def __init__(self):
        self.accounts: Dict[str, Account] = {}
        # Returns filed this year. A married couple or a single person files one
        # (keyed "you"); an unmarried couple files two -- "you" on
        # cfg.FILING_STATUS and "partner" as Single -- and each person's income
        # is taxed on their own return (cfg.files_two_returns).
        self.two_returns = cfg.files_two_returns()
        self.return_status = {"you": cfg.return_status("you"),
                              "partner": cfg.return_status("partner")}
        # Federal brackets selected from cfg.FILING_STATUS (MFJ / Single / HOH).
        # MFJ remains the default (byte-identical to the prior hardcoded table);
        # Single/HOH pull the 2026 IRS schedules so the filing-status selector
        # actually changes federal tax (finding #8).
        self.federal_tax_brackets = TaxBrackets(
            brackets=list(cfg.get_federal_brackets(self.return_status["you"])))
        # State income-tax model of the primary return, from cfg.STATE_CHOICE
        # (any state; "No state tax" -> zero, "Other" -> flat rate). The
        # attribute keeps its historical name.
        self.ca_tax_brackets = _select_state_tax_brackets(self.return_status["you"])
        if self.two_returns:
            self._partner_federal_brackets = TaxBrackets(
                brackets=list(cfg.get_federal_brackets(cfg._FILING_SINGLE)))
            self._partner_state_tax = _select_state_tax_brackets(cfg._FILING_SINGLE, people=1)
        else:
            self._partner_federal_brackets = self.federal_tax_brackets
            self._partner_state_tax = self.ca_tax_brackets
        self.total_taxes_paid = 0.0
        self.total_early_withdrawal_penalties = 0.0
        self.total_niit_paid = 0.0
        # The state-income-tax part of total_taxes_paid (booked wherever a tax is),
        # so the per-year log can report state and federal separately.
        self.total_state_taxes_paid = 0.0
        self.total_ss_taxes_paid = 0.0
        self.yearly_history: List[Dict] = []
        # Aggregate Monte Carlo runs discard per-year logs; skipping their
        # construction is exact (record_year's mortgage side effect stays).
        self.record_history = True
        self.home_equity = cfg.HOME_EQUITY * cfg.HOME_EQUITY_ACCESSIBLE_PCT
        # Lifetime total drawn from the backstop (reported in batch results),
        # and the part of it still outstanding against the home held NOW.
        # The outstanding draw is settled out of the sale proceeds when that
        # home is sold (_sell_home), so the same equity is not collected a
        # second time as proceeds; the lifetime total is not reset, so
        # paths_using_home_equity still sees the draw after a move.
        self.home_equity_used = 0.0
        self.home_equity_outstanding = 0.0
        # --- Home state for the housing timeline (cfg.housing_events) --------
        # These mirror the config's housing representation so that, with no
        # timeline (no HOME_EVENTS, no legacy house move), the engine reads
        # mortgage payment + payoff from config exactly as before
        # (byte-identical). When an event fires, apply_housing_events() mutates
        # this state (sell, buy, start renting) and the expense paths read the
        # engine values instead of config.
        self.mortgage_annual = float(cfg.MORTGAGE_ANNUAL)
        self.mortgage_payoff_age = cfg.YOUR_AGE + cfg.MORTGAGE_YEARS_REMAINING
        self.mortgage_monthly = float(cfg.MORTGAGE_MONTHLY)
        self.home_value = float(cfg.HOME_VALUE)
        # Property tax + insurance rate of the home held now. None = the plan's
        # HOME_CARRYING_COST_PCT; a purchase with its own "carrying_pct" sets it.
        self.home_carrying_pct = None
        # Monthly rent while renting (0 once a home is bought).
        self.rent_monthly = (float(getattr(cfg, "SPEND_RENT_MONTHLY", 0) or 0)
                             if cfg.is_renter() else 0.0)
        # What today's home cost, for tax on its sale, in NOMINAL dollars (what
        # was paid; basis is never indexed for inflation). None = no taxable
        # gain (basis = its value when sold); a purchased home's basis is its
        # price in the dollars of the purchase year.
        basis = getattr(cfg, "HOME_COST_BASIS", None)
        self.home_cost_basis = None if basis is None else float(basis)
        self.house_moved = False          # True once any housing event has fired
        self._home_events = None          # normalized timeline, read on first use
        self._home_events_done = set()
        # Loan balance, tracked so principal repayment can be credited to the
        # accessible-equity reserve (see refresh_home_equity). Anchored at the
        # KNOWN starting balance; the P&I payment is derived from it rather than
        # read off ``mortgage_monthly`` because that figure is all-in (it bundles
        # property tax + insurance) and would overstate principal paydown.
        # NOMINAL dollars, like the fixed-rate loan itself: the balance and the
        # P&I below amortize in dollars of the day, and are converted to the
        # engine's today's dollars (/ cfg.cpi_index) wherever they meet real
        # flows (real_mortgage_balance). ``mortgage_annual`` / ``mortgage_monthly``
        # stay the all-in payment in dollars of the year the loan began
        # (``_mortgage_origin_age``); cfg.mortgage_real_annual deflates its P&I.
        self.mortgage_balance = float(cfg.MORTGAGE_BALANCE)
        self._mortgage_origin_age = cfg.YOUR_AGE
        # Rate of the loan currently being paid down (switches at a house move).
        self._mortgage_rate = float(cfg.MORTGAGE_RATE_FOR_PAYOFF)
        self._mortgage_pi = _level_payment(
            self.mortgage_balance, self._mortgage_rate,
            cfg.MORTGAGE_YEARS_REMAINING,
        )
        self._last_recorded_age = None
        # Count of working years where spending + after-tax electives exceeded
        # after-tax income (accumulation sweep found no surplus to invest). The
        # UI can surface this; it never crashes the sim.
        self.overspent_years = 0
        self.year_ordinary_income = 0.0
        # Cumulative income recognized this year that the ACTIVE state model
        # exempts from state tax (Social Security where the state exempts it,
        # retirement-income exclusions). Subtracted from year_ordinary_income
        # wherever a STATE (not federal) taxable base is computed. See
        # _state_taxable_base().
        self.year_state_exempt_income = 0.0
        self.year_investment_income = 0.0  # RAW net realized gain/loss (signed)
        # The partner's own-return part of the three totals above (two returns
        # only; always 0 on a joint or single return). The primary's part is
        # the total minus this, so code that sets year_ordinary_income directly
        # keeps attributing it to the primary.
        self.year_partner_income = 0.0
        self.year_partner_state_exempt = 0.0
        self.year_partner_investment = 0.0
        # Social Security this year, per return: benefits received and the
        # taxable part recognized into year_ordinary_income. Their difference
        # is the ACA MAGI add-back (premium-tax-credit MAGI counts ALL of
        # Social Security; IRMAA MAGI counts only the taxable part, already
        # in AGI). Set by _collect/_true_up_social_security_tax (retirement)
        # and simulate_accumulation_year (working years); reset each year.
        self.year_ss_benefits = {"you": 0.0, "partner": 0.0}
        self.year_ss_taxable = {"you": 0.0, "partner": 0.0}
        self._current_year_pension = 0.0
        # Whether taxable SS has actually been RECOGNIZED into ordinary
        # income this year (the true-up), as opposed to merely quoted
        # provisionally in year_ss_taxable.  Conversion sizing reads it
        # so taxable SS is counted once, neither skipped nor doubled.
        self._ss_tax_recognized = {"you": False, "partner": False}
        # MAGI history for the IRMAA two-year lookback, keyed by the
        # PRIMARY's age in the income year: {age: {"you": magi,
        # "partner": magi}} with each return's own IRMAA MAGI (on a joint
        # return both entries hold the joint figure). Recorded at the end of
        # every accumulation and retirement year (record_magi_history) and
        # seeded from cfg.IRMAA_PRIOR_MAGI_* for the two years before the
        # plan starts, so a plan starting at 64/65+ can price its first
        # Medicare years from real prior income instead of a proxy.
        self.magi_history: Dict[int, Dict[str, float]] = {}
        for _back, _you_key, _partner_key in (
                (2, "IRMAA_PRIOR_MAGI_2Y_AGO", "PARTNER_IRMAA_PRIOR_MAGI_2Y_AGO"),
                (1, "IRMAA_PRIOR_MAGI_1Y_AGO", "PARTNER_IRMAA_PRIOR_MAGI_1Y_AGO")):
            _you = getattr(cfg, _you_key, None)
            _partner = getattr(cfg, _partner_key, None)
            if _you is None and _partner is None:
                continue
            _entry = {}
            for _owner, _val in (("you", _you), ("partner", _partner)):
                if _val is not None:
                    if not np.isfinite(float(_val)):
                        raise ValueError(f"cfg.{_you_key if _owner == 'you' else _partner_key} "
                                         "must be a finite MAGI figure or None")
                    _entry[_owner] = float(_val)
            # A joint return's seed is both spouses' lookback MAGI.
            if not self.two_returns and "you" in _entry:
                _entry.setdefault("partner", _entry["you"])
            self.magi_history[int(cfg.YOUR_AGE) - _back] = _entry
        # Income recognized by a housing event that fired BEFORE this year's
        # reset_yearly_income() (the retirement loops apply housing events,
        # then simulate_retirement_year resets): the home-sale gain and any
        # draw funding a purchase. reset_yearly_income(age) restores it when
        # the age matches, so the gain reaches that year's ACA MAGI and the
        # IRMAA history instead of being wiped. See apply_housing_events.
        self._pending_housing_income = None
        # Long-term capital-loss carryforward ENTERING the current year, per
        # return (all modeled gains/losses are long-term, so one character).
        # year_investment_income holds this year's RAW net realized gain/loss
        # (signed; losses are negative); the carryforward and the $3,000
        # deduction limit turn that into the effective capital income that
        # enters AGI/MAGI (_effective_capital_income). reset_yearly_income()
        # is the year boundary that rolls the unused excess forward.
        self.capital_loss_carryforward = {"you": 0.0, "partner": 0.0}
        # Retirement-income exclusion used so far this year, per person.
        self._retirement_excluded = {"you": 0.0, "partner": 0.0}
        self.total_roth_conversions = 0.0
        self.roth_conversion_taxes = 0.0
        # --- Early-retirement access strategies -----------------------------
        # Age the owner separated from service. Set when retirement begins; the
        # Rule of 55 needs it because the exception depends on the age you LEFT
        # the employer, not just your current age.
        self.separation_age = None
        # The partner's own separation age, in THEIR age (set with separation_age).
        self.partner_separation_age = None
        # 72(t) SEPP: the annual payment is fixed at the schedule's start age.
        self.sepp_annual_amount = None
        self.sepp_start_age = None
        # Notional balance of the sub-account designated for the 72(t). None means
        # "no carve-out — the schedule acts on the whole traditional balance".
        self.sepp_carveout_balance = None
        self.total_sepp_distributions = 0.0
        self.total_pension_income = 0.0
        # --- Roth ledgers (per owner, IRA and designated Roth kept apart) ---
        # IRS ordering aggregates one owner's Roth IRAs, never spouses and
        # never a Roth IRA with a designated Roth 401(k).  ``roth_conversion_
        # cohorts`` stays as the historical [(primary_age, gross_amount)]
        # compatibility view; the remaining taxable/nontaxable layers live in
        # _roth_ira_cohorts and are consumed FIFO.
        self.roth_conversion_cohorts: List[Tuple[float, float]] = []
        self._roth_ira_basis: Dict[str, float] = {}
        self._roth_ira_cohorts: Dict[str, List[Dict[str, float]]] = {}
        self._roth_ira_cohorts_gross: Dict[str, List[Dict[str, float]]] = {}
        # First Roth IRA tax year per owner; 0 is the legacy "seasoned"
        # sentinel for an opening balance with unknown history, None means
        # no Roth IRA funding has happened yet.
        self._roth_ira_first_year: Dict[str, Optional[int]] = {}
        self._roth_401k_basis: Dict[str, float] = {}
        self._roth_401k_first_year: Dict[str, Optional[int]] = {}
        # In-plan Roth rollover recapture layers per owner.
        self._roth_401k_rollovers: Dict[str, List[Dict[str, float]]] = {}
        self._traditional_ira_basis: Dict[str, float] = {}
        self._roth_opening_credited: Dict[str, Tuple[str, str, float]] = {}
        # Opening past-conversion layers credited per account name, so
        # replacing the account removes exactly its own layers.
        self._roth_opening_cohorts: Dict[str, Tuple[str, list, list]] = {}
        # Compatibility scalar: remaining Roth IRA contribution basis plus
        # remaining designated Roth basis, household-wide.  Kept in sync by
        # _sync_roth_compat(); new code should use the per-owner ledgers.
        self.roth_contribution_basis = 0.0
        self._roth_basis_drawn = 0.0
        # Contributions stopped because Coast FIRE kicked in (for reporting).
        self.coasting = False
        self.total_aca_premiums = 0.0
        self.total_medicare_premiums = 0.0
        # Track ages for standard deduction calculation
        self.current_your_age = cfg.YOUR_AGE
        self.current_partner_age = cfg.PARTNER_AGE
        # True in retirement years when a still-working partner's employer plan
        # covers the household (set each year by simulate_retirement_year).
        self.employer_health_coverage = False
        # Child tax credit in the portfolio's federal tax. True in every
        # simulated year (set by simulate_retirement_year /
        # simulate_accumulation_year): the portfolio tax is booked as the
        # CHANGE in the whole-year household tax, so when working-year tax
        # already claimed the credit against wages, only the incremental
        # credit a draw/conversion/gain unlocks is booked here -- never
        # twice, and a remainder past the refundable cap is not discarded.
        # ``child_credit_earned_income`` is each return's Box-1 wages for
        # the refundable part (0 when retired; withdrawals, pensions,
        # Social Security and gains are not earned income).
        self.child_credit_in_portfolio_tax = False
        self.child_credit_earned_income = {"you": 0.0, "partner": 0.0}
        # Children claimed per return in the working-year tax, for the
        # state dependent credit on portfolio draws (the federal allocation
        # itself is re-optimized over the whole year; see
        # _household_federal_tax).
        self.child_credit_state_allocation = None
        self.children_under_17_count = 0
        # Track for dynamic spending guardrails
        self.initial_retirement_portfolio = 0.0
        self.target_portfolio_inflation_adjusted = 0.0
        # Track LTC costs
        self.total_ltc_costs = 0.0
        self.ltc_needs_by_age = {}  # Store whether LTC is needed for each age
        # Per-year withdrawal log (populated during retirement phase). Each entry:
        #   {'age', 'cash', 'taxable', 'traditional', 'roth', 'hsa',
        #    'total', 'portfolio_value', 'withdrawal_pct',
        #    'total_taxes', 'ss_tax', 'niit', 'penalties'}
        # 'portfolio_value' is the PRE-withdrawal total balance for the year (denominator).
        # 'total_taxes' is the real taxes paid that year (fed + state income + LTCG +
        #    NIIT + SS + RMD + Roth-conversion tax, excluding penalties); 'ss_tax',
        #    'niit', and 'penalties' are the separable components of that year.
        self.withdrawal_log: List[Dict] = []
        # Per-year household spending (today's/real dollars). Each row:
        #   {'age', 'living', 'total'} where 'living' is the guardrail-adjusted
        # base living expense (the amount markets + spending guardrails flex in
        # retirement) and 'total' additionally includes healthcare/LTC/car. Used
        # by the UI's spending-range boxplot to show the cross-scenario spread.
        self.spending_log: List[Dict] = []
        # Scratch accumulator: category-summed withdrawals for the CURRENT retirement year.
        # simulate_retirement_year() resets this at the start of each year and
        # appends a consolidated row to withdrawal_log at the end.
        self._current_year_withdrawals: Dict[str, float] = {
            'cash': 0.0, 'taxable': 0.0, 'traditional': 0.0, 'roth': 0.0, 'hsa': 0.0,
        }
        # Part of this year's reinvested surplus that came from the health-premium
        # true-up (cash Pass 1 withdrew for a premium that turned out lower).
        self._premium_excess_returned: float = 0.0

    def set_retirement_baseline(self, inflation_factor: float = 1.0):
        """Set the baseline portfolio value at retirement for spending guardrails."""
        self.initial_retirement_portfolio = self.get_total_balance()
        self.target_portfolio_inflation_adjusted = self.initial_retirement_portfolio

    def update_target_portfolio(self, inflation_factor: float):
        """Update target portfolio for inflation (for spending guardrails)."""
        if self.initial_retirement_portfolio > 0:
            self.target_portfolio_inflation_adjusted = self.initial_retirement_portfolio * inflation_factor

    # ------------------------------------------------------------------
    # Roth ledger helpers
    # ------------------------------------------------------------------
    def _sync_roth_compat(self):
        self.roth_contribution_basis = (
            sum(self._roth_ira_basis.values()) + sum(self._roth_401k_basis.values()))

    def _tax_year_for_age(self, your_age: float) -> int:
        return int(cfg.CURRENT_YEAR + round(float(your_age) - float(cfg.YOUR_AGE)))

    def _note_roth_first_year(self, ledger, owner, tax_year):
        current = ledger.get(owner)
        if current is None or (current != 0 and tax_year < current):
            ledger[owner] = int(tax_year)

    def _ensure_roth_account(self, owner: str, account_type: AccountType) -> Account:
        """First existing same-owner account of ``account_type`` (insertion
        order, so multiple Roth IRAs aggregate deterministically), creating
        one if none exists.  A conversion therefore never has nowhere to go
        and never lands in the other owner's account."""
        for account in self.accounts.values():
            if account.owner == owner and account.account_type == account_type:
                return account
        prefix = "your" if owner == "you" else owner
        base = f"{prefix}_roth_ira" if account_type == AccountType.ROTH_IRA \
            else f"{prefix}_roth_401k"
        name, suffix = base, 2
        while name in self.accounts:
            name = f"{base}_{suffix}"
            suffix += 1
        account = Account(name, account_type, 0.0, owner)
        self.add_account(account)
        return account

    def add_account(self, account: Account):
        # Validate past conversions before mutating anything: they are
        # Roth IRA layers, and recording one on any other account is a
        # caller error, never re-homed or silently dropped.
        past = normalize_past_roth_conversions(
            account.past_roth_conversions, account.owner)
        if past and account.account_type != AccountType.ROTH_IRA:
            raise ValueError(
                "past Roth conversions belong to a Roth IRA, not "
                f"{account.name!r} ({account.account_type.value})")
        # Replacing an account must not double-count its opening basis.
        credited = self._roth_opening_credited.pop(account.name, None)
        if credited is not None:
            owner, kind, amount = credited
            ledger = (self._roth_ira_basis if kind == "ira"
                      else self._roth_401k_basis if kind == "401k"
                      else self._traditional_ira_basis)
            ledger[owner] = max(0.0, ledger.get(owner, 0.0) - amount)
        past_credited = self._roth_opening_cohorts.pop(account.name, None)
        if past_credited is not None:
            owner, remaining, gross = past_credited
            for ledger, layers in ((self._roth_ira_cohorts, remaining),
                                   (self._roth_ira_cohorts_gross, gross)):
                kept = [c for c in ledger.get(owner, [])
                        if all(c is not layer for layer in layers)]
                if kept:
                    ledger[owner] = kept
                else:
                    ledger.pop(owner, None)
        self.accounts[account.name] = account
        if account.account_type in (AccountType.ROTH_IRA, AccountType.ROTH_401K):
            is_ira = account.account_type == AccountType.ROTH_IRA
            basis_ledger = self._roth_ira_basis if is_ira else self._roth_401k_basis
            year_ledger = (self._roth_ira_first_year if is_ira
                           else self._roth_401k_first_year)
            past_total = sum(c["taxable"] + c["nontaxable"] for c in past)
            if account.roth_contribution_basis is None:
                # Legacy unknown-history assumption, now explicit: the whole
                # opening balance is basis.  Supplying an explicit basis
                # (including 0) overrides it.  Recorded past conversions
                # come out of that whole-balance figure first, so the same
                # dollars are not both contribution basis and a conversion
                # layer.
                basis = max(0.0, float(account.balance) - past_total)
            else:
                basis = max(0.0, float(account.roth_contribution_basis))
            basis_ledger[account.owner] = basis_ledger.get(account.owner, 0.0) + basis
            self._roth_opening_credited[account.name] = (
                account.owner, "ira" if is_ira else "401k", basis)
            if past:
                remaining = [dict(c) for c in past]
                gross = [dict(c) for c in past]
                # FIFO by tax year across opening and later conversions:
                # keep the owner's layers sorted, stable for same-year.
                self._roth_ira_cohorts[account.owner] = sorted(
                    self._roth_ira_cohorts.get(account.owner, []) + remaining,
                    key=lambda c: c["tax_year"])
                self._roth_ira_cohorts_gross[account.owner] = sorted(
                    self._roth_ira_cohorts_gross.get(account.owner, []) + gross,
                    key=lambda c: c["tax_year"])
                self._roth_opening_cohorts[account.name] = (
                    account.owner, remaining, gross)
            if account.first_roth_tax_year is not None:
                self._note_roth_first_year(
                    year_ledger, account.owner, int(account.first_roth_tax_year))
            if past:
                # A recorded conversion dates the qualified clock: the
                # first Roth IRA year is no later than that conversion,
                # unless an earlier explicit year was just noted.  This
                # replaces the seasoned sentinel a balance-only account
                # would have taken.
                first_past = int(past[0]["tax_year"])
                current = year_ledger.get(account.owner)
                if current is None or current == 0 or first_past < current:
                    year_ledger[account.owner] = first_past
            elif (account.first_roth_tax_year is None
                    and float(account.balance) > 0
                    and year_ledger.get(account.owner) is None):
                # Unknown opening history: seasoned clock (legacy default).
                year_ledger[account.owner] = 0
            self._sync_roth_compat()
        elif account.account_type == AccountType.TRADITIONAL_IRA:
            basis = max(0.0, float(account.traditional_basis or 0.0))
            if basis:
                self._traditional_ira_basis[account.owner] = (
                    self._traditional_ira_basis.get(account.owner, 0.0) + basis)
                self._roth_opening_credited[account.name] = (
                    account.owner, "trad_ira", basis)

    def get_total_balance(self) -> float:
        return sum(a.balance for a in self.accounts.values())

    def get_investable_balance(self) -> float:
        """Spendable investable portfolio.

        Excludes earmarked 529 college balances, which ``_withdrawal_order``
        never taps for retirement, so they can't fund living expenses. This is
        the measure the net-worth-to-retire trigger uses (home equity isn't an
        account here, so it's already excluded).
        """
        return sum(a.balance for a in self.accounts.values()
                   if a.account_type != AccountType.COLLEGE_529)

    def get_balance_by_type(self, owner: Optional[str] = None) -> Dict[str, float]:
        """Balances by account category; ``owner="partner"`` counts only their accounts."""
        by_type = {}
        for account in self.accounts.values():
            if owner is not None and account.owner != owner:
                continue
            type_name = account.account_type.value
            by_type[type_name] = by_type.get(type_name, 0) + account.balance
        return by_type

    @staticmethod
    def owner_age(owner: str, your_age: float) -> float:
        """The age of the person who owns an account, given the primary's age:
        penalty-free ages (59.5, 65) and the Rule of 55 follow the owner."""
        if owner == "partner" and cfg.has_partner():
            return your_age - (cfg.YOUR_AGE - cfg.PARTNER_AGE)
        return your_age

    def reset_yearly_income(self, your_age: int = None):
        """Reset yearly income tracking at the start of each year.

        Income a housing event recognized before the reset for THIS age
        (``_pending_housing_income``: a retirement-year home-sale gain, a
        draw funding the purchase) is restored rather than wiped, so it
        counts in this year's ACA MAGI and in the recorded MAGI history.
        A pending entry for any other age is stale (an accumulation year's
        event, already counted in that year) and is dropped.

        The year just ended also rolls capital losses forward: it nets raw
        realized gain/loss against the carryforward entering it, deducts up
        to CAPITAL_LOSS_DEDUCTION_LIMIT, and carries the excess into the new
        year (IRS Topic No. 409). Only the part of that deduction the year's
        taxable income actually absorbs is consumed: in a year whose
        ordinary income does not clear the deduction, the $3,000 shelters
        nothing, so the saved loss is not wasted -- it carries forward whole
        (the Capital Loss Carryover Worksheet in IRS Pub. 550 preserves the
        unused part when taxable income is zero). The tracked ages still
        describe the year just ended here (update_ages runs after the reset),
        so the deduction read below is that year's.
        """
        for ret in ("you", "partner"):
            net = self._return_investment(ret) - self.capital_loss_carryforward[ret]
            if net >= 0:
                self.capital_loss_carryforward[ret] = 0.0
                continue
            loss = -net
            ordinary = max(0.0, self._return_income(ret))
            owner = "partner" if ret == "partner" else "you"
            deduction = self.get_standard_deduction(
                owner, ordinary - min(CAPITAL_LOSS_DEDUCTION_LIMIT, loss))
            absorbed = min(CAPITAL_LOSS_DEDUCTION_LIMIT, loss,
                           max(0.0, ordinary - deduction))
            self.capital_loss_carryforward[ret] = loss - absorbed
        self.year_ordinary_income = 0.0
        self.year_state_exempt_income = 0.0
        self.year_investment_income = 0.0
        self.year_partner_income = 0.0
        self.year_partner_state_exempt = 0.0
        self.year_partner_investment = 0.0
        self.year_ss_benefits = {"you": 0.0, "partner": 0.0}
        self.year_ss_taxable = {"you": 0.0, "partner": 0.0}
        self._ss_tax_recognized = {"you": False, "partner": False}
        self._retirement_excluded = {"you": 0.0, "partner": 0.0}
        pending = getattr(self, "_pending_housing_income", None)
        self._pending_housing_income = None
        if pending is not None and (your_age is None
                                    or pending["age"] == int(your_age)):
            self.year_ordinary_income = pending["ordinary"]
            self.year_state_exempt_income = pending["state_exempt"]
            self.year_investment_income = pending["investment"]
            self.year_partner_income = pending["partner_income"]
            self.year_partner_state_exempt = pending["partner_state_exempt"]
            self.year_partner_investment = pending["partner_investment"]

    # ------------------------------------------------------------------
    # Health-premium MAGI: per return, ACA vs IRMAA, and the lookback.
    # ------------------------------------------------------------------
    def ss_aca_addback(self, owner: str = "you") -> float:
        """Nontaxable Social Security of ``owner``'s return this year: the
        part premium-tax-credit MAGI adds back to AGI (it counts all of
        Social Security). IRMAA MAGI does not add it back."""
        return max(0.0, self.year_ss_benefits.get(owner, 0.0)
                   - self.year_ss_taxable.get(owner, 0.0))

    def current_magi_by_return(self, aca_total: float = None,
                               aca_by_return: dict = None) -> Dict[str, float]:
        """This year's ACA MAGI per return: ``{"you": ..., "partner": ...}``.

        ``aca_by_return`` (explicit, for direct callers/tests) wins. Else the
        partner's share is read from the year's tracked income (their
        ordinary + investment income + nontaxable-SS add-back) and the
        primary's is the remainder of ``aca_total``; with no total, both
        shares come from tracked income. On one return the partner entry
        mirrors the joint figure.
        """
        if aca_by_return is not None:
            you = float(aca_by_return.get("you", 0.0))
            partner = float(aca_by_return.get("partner", you))
            return {"you": you, "partner": partner}
        partner = (self._return_magi("partner")
                   + self.ss_aca_addback("partner"))
        if aca_total is None:
            you = (self._return_magi("you")
                   + self.ss_aca_addback("you"))
            if not self.two_returns:
                partner = you
            return {"you": you, "partner": partner}
        if not self.two_returns:
            return {"you": float(aca_total), "partner": float(aca_total)}
        # Provisional quotes pass a proxy total that can sit below the
        # partner income already recognized; keep both shares inside it.
        partner = min(max(partner, 0.0), max(0.0, float(aca_total)))
        return {"you": float(aca_total) - partner, "partner": partner}

    def _quote_magi_by_return(self, aca_total: float,
                              aca_by_return: dict = None) -> Dict[str, float]:
        """Per-return ACA MAGI for a quote: the explicit split when given;
        on two returns without one, an EVEN split of the household total --
        an explicit assumption for direct callers who only know the total.
        The engine always passes its tracked split (current_magi_by_return),
        so uneven incomes are priced owner-specifically there."""
        if aca_by_return is not None or not self.two_returns:
            return self.current_magi_by_return(aca_total, aca_by_return)
        half = float(aca_total) / 2.0
        return {"you": half, "partner": half}

    def irmaa_magi_for_premium_year(self, owner: str, your_age: int,
                                    current_aca_magi: float) -> float:
        """IRMAA MAGI pricing ``owner``'s Medicare premium at primary age
        ``your_age``: the MAGI recorded for that return two years earlier.

        Fallbacks, both explicit assumptions (config.py): SSA-44 relief
        (only when switched on with an event age, and only while the
        lookback year is the event year or earlier -- that return still
        holds pre-event income, so a work stoppage at 63 can relieve the
        age-65 premium priced from it) prices from the current year's
        MAGI as the estimate filed with SSA; a missing history entry (plan
        started less than two years ago, no prior-MAGI seed) also prices
        from the current year, the old convention. ``current_aca_magi`` is
        this year's ACA MAGI for the return; the nontaxable-SS add-back is
        removed because IRMAA MAGI counts taxable Social Security only.
        """
        current = float(current_aca_magi) - self.ss_aca_addback(owner)
        if getattr(cfg, "IRMAA_SSA44_RELIEF", False):
            event_age = getattr(cfg, "IRMAA_SSA44_EVENT_AGE", None)
            if event_age is None:
                raise ValueError(
                    "cfg.IRMAA_SSA44_RELIEF is on but IRMAA_SSA44_EVENT_AGE "
                    "is not set: name the primary's age in the qualifying "
                    "life-changing-event year (work stoppage/reduction etc.), "
                    "or switch relief off. Relief is never assumed.")
            if int(your_age) - 2 <= int(event_age) <= int(your_age):
                return current
        entry = self.magi_history.get(int(your_age) - 2)
        if entry is not None and owner in entry:
            return float(entry[owner])
        return current

    def record_magi_history(self, your_age: int) -> None:
        """Record this year's IRMAA MAGI per return under the primary's age,
        for the premium year two years later. Called at the end of every
        accumulation and retirement year, after all income (wages, draws,
        Roth conversions, realized and home-sale gains, taxable Social
        Security) is recognized. A year already recorded (a seeded prior
        year, or a repeated call) is not overwritten by a later partial
        reading of the same age."""
        age = int(your_age)
        if age in self.magi_history and age < int(cfg.YOUR_AGE):
            return
        you = self._return_magi("you")
        if self.two_returns:
            partner = self._return_magi("partner")
        else:
            partner = you
        self.magi_history[age] = {"you": float(you), "partner": float(partner)}

    def update_ages(self, your_age: int):
        """Update tracked ages for the standard deduction and the state
        exemption credits (people 65+ on each return; the state dependent
        credit starts on yours and is moved to the working-year claim's
        allocation by _apply_child_credit_state_allocation)."""
        self.current_your_age = your_age
        self.current_partner_age = your_age - (cfg.YOUR_AGE - cfg.PARTNER_AGE)
        kids = cfg.children_under_17(your_age - cfg.YOUR_AGE)
        self.children_under_17_count = kids
        state = self.ca_tax_brackets
        if hasattr(state, "seniors"):
            if self.two_returns:
                state.seniors = int(your_age >= 65)
                partner_state = self._partner_state_tax
                if hasattr(partner_state, "seniors"):
                    partner_state.seniors = int(self.current_partner_age >= 65)
                    partner_state.dependents = 0
            else:
                ages = [your_age] + ([self.current_partner_age]
                                     if int(state.rules.get("people", 1)) > 1 else [])
                state.seniors = sum(1 for a in ages if a >= 65)
            state.dependents = kids

    def seed_child_credit_from_cashflow(self, cf):
        """Seed this year's child-credit state from a working_year_cashflow
        result: the credit is on in the portfolio tax (booking only the
        increment past what the wage tax claimed), with each person's
        Box-1 earned income and the state dependent allocation."""
        self.child_credit_in_portfolio_tax = True
        self.child_credit_earned_income = {
            "you": float(cf.get("your_earned_income", 0.0)),
            "partner": float(cf.get("partner_earned_income", 0.0))}
        self.child_credit_state_allocation = cf.get("child_credit_allocation")
        self._apply_child_credit_state_allocation()

    def _apply_child_credit_state_allocation(self):
        """Point each state return's dependent credit at the children that
        return claimed in the working-year tax. Without a working-year
        claim (both retired) the children stay on yours for state purposes
        even if the federal allocation moves them -- a known approximation,
        since the federal allocation is only settled by the year's draws."""
        alloc = self.child_credit_state_allocation
        if not alloc or not self.two_returns:
            return
        if hasattr(self.ca_tax_brackets, "dependents"):
            self.ca_tax_brackets.dependents = int(alloc.get("you", 0))
        if hasattr(self._partner_state_tax, "dependents"):
            self._partner_state_tax.dependents = int(alloc.get("partner", 0))

    # ------------------------------------------------------------------
    # Returns: one (joint or single) or two (unmarried couple). ``owner`` is an
    # account owner ("you"/"partner"); ``ret`` is the return it lands on.
    # ------------------------------------------------------------------
    def _return_of(self, owner: str = "you") -> str:
        return "partner" if (self.two_returns and owner == "partner") else "you"

    def _return_income(self, ret: str = "you") -> float:
        if ret == "partner":
            return self.year_partner_income
        return self.year_ordinary_income - self.year_partner_income

    def _return_investment(self, ret: str = "you") -> float:
        if ret == "partner":
            return self.year_partner_investment
        return self.year_investment_income - self.year_partner_investment

    def _effective_capital_income(self, ret: str = "you",
                                  raw: Optional[float] = None) -> float:
        """Capital income of a return that actually enters AGI/MAGI, given
        ``raw`` net realized gain/loss this year (default: booked so far).

        The carryforward entering the year nets against it first. A net gain
        counts in full; a net loss counts only up to the $3,000 deduction
        limit (the rest carries forward -- see reset_yearly_income).
        """
        if raw is None:
            raw = self._return_investment(ret)
        net = raw - self.capital_loss_carryforward[ret]
        if net >= 0:
            return net
        return -min(CAPITAL_LOSS_DEDUCTION_LIMIT, -net)

    def _return_magi(self, ret: str = "you") -> float:
        """A return's MAGI so far: ordinary income plus EFFECTIVE capital
        income (not the raw realized figure, which can be a loss far beyond
        the deductible $3,000 or a gain a carryforward shelters)."""
        return self._return_income(ret) + self._effective_capital_income(ret)

    def _household_magi(self) -> float:
        """Household MAGI so far, summing each return's effective figure."""
        return self.year_ordinary_income + sum(
            self._effective_capital_income(ret) for ret in ("you", "partner"))

    def _federal_model(self, ret: str = "you") -> "TaxBrackets":
        return self._partner_federal_brackets if ret == "partner" else self.federal_tax_brackets

    def _federal_year_tax(self, owner: str, ordinary: float, gains: float) -> Tuple[float, float]:
        """``(income tax, NIIT)`` of ``owner``'s return for a year with ``ordinary``
        income (taxable Social Security included) and ``gains`` RAW net realized
        gain/loss (signed), worked out on the whole year at once in IRS order
        (Qualified Dividends and Capital Gain Tax Worksheet):

        * the loss carryforward entering the year nets against ``gains``; a
          remaining net loss deducts up to $3,000 against ordinary income and
          the excess carries forward, so MAGI = ordinary + effective capital
          income (``_effective_capital_income``), never the raw loss;
        * the deduction (senior deduction at that MAGI) takes ordinary
          income first; any unused part shelters gains;
        * net gains stack on top of ordinary TAXABLE income for the 0 / 15 / 20%
          limits, and the total is capped at the ordinary tax on all taxable income;
        * NIIT is 3.8% of the lesser of the net gains and the MAGI over its
          threshold (return of basis and sheltered gains pay none).

        Every event of the year is booked as the CHANGE in this figure
        (``_marginal_federal``), so the booked total always equals the whole-year
        figure, whatever order the income arrived in. With no gains it is the plain
        ordinary-tax schedule: nothing extra to compute in the common case.
        """
        # The child-credit allocation depends on BOTH returns' incomes and
        # earned income, so the memo key carries the other return's booked
        # income and the earned-income seed as well as this return's inputs.
        # Called twice per event plus inside withdrawal gross-up loops with
        # the same "before" figure, so remember this year's answers.
        age_key = (self.current_your_age, self.capital_loss_carryforward["you"],
                   self.capital_loss_carryforward["partner"],
                   self.child_credit_in_portfolio_tax,
                   self.children_under_17_count,
                   self.child_credit_earned_income.get("you", 0.0),
                   self.child_credit_earned_income.get("partner", 0.0))
        memo = self.__dict__.get("_federal_year_memo")
        if memo is None or memo[0] != age_key or len(memo[1]) > 512:
            memo = (age_key, {})
            self._federal_year_memo = memo
        ret = self._return_of(owner)
        other = "partner" if ret == "you" else "you"
        key = (owner, ordinary, gains,
               self._return_income(other), self._return_investment(other))
        hit = memo[1].get(key)
        if hit is not None:
            return hit
        result = self._household_federal_tax(
            {ret: (ordinary, gains),
             other: (self._return_income(other), self._return_investment(other))})[ret]
        memo[1][key] = result
        return result

    def _federal_return_gross(self, ret: str, ordinary: float,
                              gains: float) -> Tuple[float, float, float]:
        """``(pre-credit income tax, MAGI, NIIT)`` of one return for a year
        with ``ordinary`` income and ``gains`` RAW net realized gain/loss."""
        effective = self._effective_capital_income(ret, raw=gains)
        magi = ordinary + effective
        deduction = self.get_standard_deduction(ret, magi)
        # A net loss (effective < 0) is a deduction against ordinary income;
        # a net gain leaves ordinary income whole and stacks on top of it.
        ordinary_after_loss = ordinary + min(0.0, effective)
        ordinary_taxable = max(0.0, ordinary_after_loss - deduction)
        tax = self._federal_model(ret).calculate_tax(ordinary_taxable)
        gains = max(0.0, effective)
        if gains <= 0:
            return tax, magi, 0.0
        status = self.return_status[ret]
        sheltered = max(0.0, deduction - ordinary)        # unused deduction
        taxable_gains = max(0.0, gains - sheltered)
        worksheet = tax + calculate_ltcg_tax(taxable_gains, ordinary_taxable, status=status)
        # The worksheet's last line: never more than the ordinary tax on ALL taxable
        # income (gains in the top of the 12% band would otherwise pay 15% for 12%).
        tax = min(worksheet, self._federal_model(ret).calculate_tax(ordinary_taxable + taxable_gains))
        niit = cfg.calculate_niit(
            magi, gains,
            years_from_start=max(0, (self.current_your_age or cfg.YOUR_AGE) - cfg.YOUR_AGE),
            status=status,
        )
        return tax, magi, niit

    def _household_federal_tax(self, incomes) -> Dict[str, Tuple[float, float]]:
        """``{return: (income tax after child credit, NIIT)}`` for a whole
        year with ``incomes`` = ``{return: (ordinary, raw gains)}``.

        The children are allocated to the return(s) where the credit is
        worth most at THESE incomes (cfg.allocate_child_tax_credit): tax,
        phase-out MAGI and earned income are each return's own, so a
        retired primary's children can shelter a working partner's wages,
        a working primary's remainder past the refundable cap can shelter
        conversion/withdrawal/gain tax, and either retired partner's draw
        can absorb the nonrefundable credit. NIIT is not offset by the
        credit. On one return the earned income is both spouses'."""
        rets = ["you", "partner"] if self.two_returns else ["you"]
        gross = {ret: self._federal_return_gross(ret, *incomes[ret]) for ret in rets}
        if not self.child_credit_in_portfolio_tax or self.children_under_17_count <= 0:
            return {ret: (gross[ret][0], gross[ret][2]) for ret in rets}
        years = max(0, (self.current_your_age or cfg.YOUR_AGE) - cfg.YOUR_AGE)
        earned = self.child_credit_earned_income
        returns = [{
            "tax": gross[ret][0], "magi": gross[ret][1],
            "earned_income": (earned.get(ret, 0.0) if self.two_returns
                              else earned.get("you", 0.0) + earned.get("partner", 0.0)),
            "status": self.return_status[ret],
        } for ret in rets]
        _alloc, credits = cfg.allocate_child_tax_credit(
            self.children_under_17_count, returns, years)
        return {ret: (gross[ret][0] - credit, gross[ret][2])
                for ret, credit in zip(rets, credits)}

    def _marginal_federal(self, owner: str, ordinary: float = 0.0,
                          gains: float = 0.0) -> Tuple[float, float]:
        """``(income tax, NIIT)`` that ``ordinary`` more ordinary income and
        ``gains`` more realized gains add to the HOUSEHOLD, on top of what
        the year already holds. Pure (books nothing).

        Household, not just ``owner``'s return: new income can move the
        optimal child allocation to the other return, and booking only the
        owner's change would then claim the credit twice (once where it
        was, once where it moved). The change in the household whole-year
        figure telescopes, so prepaid working-year tax plus every booked
        change equals the final whole-year tax at the final allocation."""
        ret = self._return_of(owner)
        if not self.child_credit_in_portfolio_tax or self.children_under_17_count <= 0:
            base, prior = self._return_income(ret), self._return_investment(ret)
            before_tax, before_niit = self._federal_year_tax(owner, base, prior)
            after_tax, after_niit = self._federal_year_tax(
                owner, base + ordinary, prior + gains)
            return after_tax - before_tax, after_niit - before_niit
        booked = {r: (self._return_income(r), self._return_investment(r))
                  for r in ("you", "partner")}
        before = self._household_federal_tax(booked)
        after_incomes = dict(booked)
        after_incomes[ret] = (booked[ret][0] + ordinary, booked[ret][1] + gains)
        after = self._household_federal_tax(after_incomes)
        rets = before.keys()
        return (sum(after[r][0] - before[r][0] for r in rets),
                sum(after[r][1] - before[r][1] for r in rets))

    def _state_model(self, ret: str = "you"):
        return self._partner_state_tax if ret == "partner" else self.ca_tax_brackets

    def get_standard_deduction(self, owner: str = "you", magi: Optional[float] = None) -> float:
        """Federal deduction of ``owner``'s return, from current ages: the
        standard deduction, its 65+ add-on and the OBBBA senior deduction.

        The senior deduction phases out with the return's MAGI: ``magi`` if
        given, else the income and gains recognized on the return so far.
        """
        ret = self._return_of(owner)
        if magi is None:
            magi = self._return_magi(ret)
        years = max(0, (self.current_your_age or cfg.YOUR_AGE) - cfg.YOUR_AGE)
        if not self.two_returns:
            return cfg.get_standard_deduction(self.current_your_age, self.current_partner_age,
                                              magi, years)
        if ret == "partner":
            return cfg.standard_deduction_for_return(cfg._FILING_SINGLE, [self.current_partner_age],
                                                     magi, years)
        return cfg.standard_deduction_for_return(self.return_status["you"], [self.current_your_age],
                                                 magi, years)

    def _state_taxable_base(self, ret: str = "you") -> float:
        """Ordinary income actually subject to STATE tax this year on a return.

        Equal to the return's ordinary income (the federal-stacking total)
        minus whatever's been recognized as state-exempt so far (Social
        Security where the state exempts it, retirement-income exclusions).
        Federal calculations must keep using the ordinary income directly --
        this base is state-only.
        """
        if ret == "partner":
            return max(0.0, self.year_partner_income - self.year_partner_state_exempt)
        return max(0.0, (self.year_ordinary_income - self.year_partner_income)
                   - (self.year_state_exempt_income - self.year_partner_state_exempt))

    def _state_gain_share(self, ret: str = "you") -> float:
        """Share of a long-term gain the return's STATE taxes (1 minus its
        capital-gains exclusion: Arkansas 50%, South Carolina 44%, ...)."""
        rules = getattr(self._state_model(ret), "rules", None) or {}
        return 1.0 - float(rules.get("ltcg_exclusion", 0.0) or 0.0)

    def _state_base_with_gains(self, ret: str = "you") -> float:
        """The return's state base for the next dollar of income: the ordinary base
        (``_state_taxable_base``) plus gains already sold this year, after the state's
        exclusion. States tax gains as ordinary income, so income that comes after a
        sale starts above the gains in the state's brackets and deduction, whichever
        of the two the engine books first."""
        return (self._state_taxable_base(ret)
                + self._effective_capital_income(ret) * self._state_gain_share(ret))

    def _marginal_state_capital(self, ret: str, delta_raw: float) -> float:
        """State tax change from ``delta_raw`` more raw net gain/loss on a
        return, as the change in the whole-year state figure. Whole-year, not
        delta x share, because crossing into/out of a net loss, the $3,000
        limit and a carryforward all make the effective change differ from
        the raw one. The state's gain exclusion share applies symmetrically
        to the effective net gain or deductible loss -- an approximation:
        states set their own loss/carryforward rules, which are not modeled
        state by state."""
        state = self._state_model(ret)
        deduction = getattr(state, "deduction", cfg.CA_STANDARD_DEDUCTION_MFJ_2024)
        share = self._state_gain_share(ret)
        raw = self._return_investment(ret)
        base = self._state_taxable_base(ret)
        before = base + self._effective_capital_income(ret, raw=raw) * share
        after = base + self._effective_capital_income(ret, raw=raw + delta_raw) * share
        return (state.calculate_tax(max(0.0, after - deduction))
                - state.calculate_tax(max(0.0, before - deduction)))

    def _seeded_carryforward_credit(self, ordinary_by_ret: Dict[str, float]) -> float:
        """Tax benefit of the entering loss carryforward on income whose tax
        was already netted out elsewhere (working-year salary via
        working_year_cashflow, a working partner's seeded MAGI).

        Marginal booking assumes the year's starting figure already reflects
        the carryforward's $3,000 deduction; prepaid salary tax does not, so
        without this credit the deduction would be consumed at year end
        without ever reducing tax. Returns the federal+NIIT+state difference
        at the seeded ordinary income and no realized gains yet; later events
        book their change from that same starting figure, so prepaid tax
        minus this credit plus booked changes equals the whole-year tax.
        """
        seeded = {ret: ordinary for ret, ordinary in ordinary_by_ret.items()
                  if self.capital_loss_carryforward[ret] > 0 and ordinary > 0}
        if not seeded:
            return 0.0

        def whole_year() -> float:
            # Federal as a household: removing a carryforward can move the
            # child-credit allocation between returns, and only the
            # household change telescopes against the prepaid tax.
            incomes = {ret: (ordinary_by_ret.get(ret, self._return_income(ret)), 0.0)
                       for ret in ("you", "partner")}
            total = sum(tax + niit
                        for tax, niit in self._household_federal_tax(incomes).values())
            for ret in seeded:
                state = self._state_model(ret)
                deduction = getattr(state, "deduction", cfg.CA_STANDARD_DEDUCTION_MFJ_2024)
                base = self._state_taxable_base(ret)
                share = self._state_gain_share(ret)
                total += state.calculate_tax(max(
                    0.0, base + self._effective_capital_income(ret, raw=0.0) * share
                    - deduction))
            return total

        with_carry = whole_year()
        carries = {ret: self.capital_loss_carryforward[ret] for ret in seeded}
        for ret in seeded:
            self.capital_loss_carryforward[ret] = 0.0
        try:
            without_carry = whole_year()
        finally:
            self.capital_loss_carryforward.update(carries)
        return without_carry - with_carry

    def _state_exempt_portion(self, income: float, owner: str, is_social_security: bool,
                              retirement: bool) -> float:
        """How much of ``income`` the return's state exempts (pure, no mutation).

        Social Security follows the state's rule (exempt, taxed, or exempt below
        an income limit); traditional 401(k)/IRA distributions use the owner's
        remaining yearly retirement-income exclusion at their current age.
        """
        if income <= 0:
            return 0.0
        ret = self._return_of(owner)
        rules = getattr(self._state_model(ret), "rules", None)
        if not rules:
            return 0.0
        if is_social_security:
            agi = self._return_magi(ret) + income
            return income if cfg.state_exempts_social_security(rules, agi) else 0.0
        if retirement:
            who = "partner" if owner == "partner" else "you"
            age = self.current_partner_age if who == "partner" else self.current_your_age
            room = cfg.state_retirement_exclusion(rules, age) - self._retirement_excluded[who]
            return min(income, max(0.0, room))
        return 0.0

    def calculate_federal_tax_with_deduction(self, gross_income: float) -> float:
        """
        Calculate federal tax after applying standard deduction.

        This is the CORRECT way to calculate federal tax - apply the
        standard deduction BEFORE calculating tax.
        """
        standard_deduction = self.get_standard_deduction()
        taxable_income = max(0, gross_income - standard_deduction)
        return self.federal_tax_brackets.calculate_tax(taxable_income)

    def quote_marginal_tax_on_income(self, income: float, is_state_taxable: bool = True,
                                     owner: str = "you", retirement: bool = False) -> float:
        """
        Return the marginal federal + state tax on ``income`` stacked on top of
        the income already recognized on ``owner``'s return this year, WITHOUT
        mutating any state.

        Kept side-effect-free so it can be used for a provisional estimate (e.g.
        sizing withdrawals against a taxable-SS quote) and then again for the
        final booked tax, without double-counting income into
        ``year_ordinary_income``. ``calculate_marginal_tax_on_income`` delegates
        here and adds the side effect.

        ``is_state_taxable=False`` marks the income as taxable Social Security:
        the state's Social Security rule decides whether it is state-exempt
        (most states exempt it) without touching the federal side -- see
        ``_state_taxable_base``. ``retirement=True`` marks a traditional
        401(k)/IRA distribution, eligible for the state's retirement-income
        exclusion. ``owner`` picks the return on an unmarried couple's two.
        """
        return sum(self._marginal_tax_parts(income, is_state_taxable, owner, retirement))

    def _marginal_tax_parts(self, income: float, is_state_taxable: bool = True,
                            owner: str = "you", retirement: bool = False) -> Tuple[float, float]:
        """``(federal, state)`` marginal tax behind ``quote_marginal_tax_on_income``
        (federal includes any NIIT the income adds)."""
        income_tax, niit, state_tax = self._marginal_tax_breakdown(
            income, is_state_taxable, owner, retirement)
        return income_tax + niit, state_tax

    def _marginal_tax_breakdown(self, income: float, is_state_taxable: bool = True,
                                owner: str = "you",
                                retirement: bool = False) -> Tuple[float, float, float]:
        """``(federal income tax, NIIT, state tax)`` on ``income`` of ordinary income."""
        if income <= 0:
            return 0.0, 0.0, 0.0

        ret = self._return_of(owner)

        # Federal: the change in the whole-year figure (_federal_year_tax), which
        # re-prices gains already realized this year (they stack on top of this
        # income), the senior deduction and NIIT.
        federal_tax, niit = self._marginal_federal(owner, ordinary=income)

        # State tax on the non-exempt part, after the state's own deduction.
        state = self._state_model(ret)
        state_deduction = getattr(state, "deduction", cfg.CA_STANDARD_DEDUCTION_MFJ_2024)
        state_base = self._state_base_with_gains(ret)
        taxable_part = income - self._state_exempt_portion(
            income, owner, not is_state_taxable, retirement)
        state_taxable_before = max(0, state_base - state_deduction)
        state_taxable_after = max(0, state_base + taxable_part - state_deduction)
        state_tax = state.calculate_tax(state_taxable_after) - state.calculate_tax(state_taxable_before)

        return federal_tax, niit, state_tax

    def calculate_marginal_tax_on_income(self, income: float, is_state_taxable: bool = True,
                                         owner: str = "you", retirement: bool = False) -> float:
        """
        Calculate marginal tax on additional income with standard deduction, and
        RECOGNIZE that income into ``year_ordinary_income`` (side-effecting).

        The standard deduction is applied to total income before calculating
        the marginal tax on additional income.

        The state-exempt part (Social Security under ``is_state_taxable=False``,
        a ``retirement`` distribution's exclusion) is also recognized into
        ``year_state_exempt_income`` so LATER same-year income (another
        withdrawal, an LTCG event) correctly computes ITS state tax as if this
        income had never entered the state base.
        """
        if income <= 0:
            return 0

        exempt = self._state_exempt_portion(income, owner, not is_state_taxable, retirement)
        federal_tax, niit, state_tax = self._marginal_tax_breakdown(
            income, is_state_taxable=is_state_taxable, owner=owner, retirement=retirement)
        tax = federal_tax + niit + state_tax
        self.total_state_taxes_paid += state_tax
        self.total_niit_paid += niit
        ret = self._return_of(owner)
        self.year_ordinary_income += income
        if ret == "partner":
            self.year_partner_income += income
        if exempt > 0:
            self.year_state_exempt_income += exempt
            if ret == "partner":
                self.year_partner_state_exempt += exempt
            if retirement:
                self._retirement_excluded["partner" if owner == "partner" else "you"] += exempt
        return tax

    def apply_returns(self, annual_return: float):
        for account in self.accounts.values():
            if account.account_type != AccountType.CASH:
                growth = account.balance * annual_return
                account.balance += growth
        # The designated 72(t) sub-account is real traditional money (already grown
        # above); this notional ledger tracks how much of it is left, so it has to
        # grow at the same rate or the schedule would appear to exhaust it early.
        if self.sepp_carveout_balance:
            self.sepp_carveout_balance *= (1.0 + annual_return)

    def contribute(self, account_name: str, amount: float,
                   roth_source: Optional[str] = None,
                   taxable_amount: float = 0.0,
                   your_age: Optional[float] = None):
        """Deposit ``amount`` and classify Roth dollars by source.

        ``roth_source`` is one of ``contribution`` (direct Roth IRA),
        ``conversion`` (backdoor / converted principal; ``taxable_amount``
        is the part included in income), ``designated`` (Roth 401(k)
        deferral / catch-up) or ``in_plan_rollover`` (mega-backdoor;
        ``taxable_amount`` is converted earnings subject to recapture).
        The default infers contribution for a Roth IRA and designated for a
        Roth 401(k), preserving the old call sites that mean those things.
        """
        if account_name not in self.accounts:
            return
        account = self.accounts[account_name]
        amount = float(amount)
        if amount < 0 and account.account_type == AccountType.TAXABLE:
            # A negative deposit is a sale: basis leaves pro-rata with the
            # holdings sold, not dollar-for-dollar.
            if account.balance > 0:
                keep = max(0.0, account.balance + amount) / account.balance
                account.cost_basis = max(0.0, account.cost_basis * keep)
            account.balance += amount
            return
        if amount < 0 and account.account_type in (
                AccountType.ROTH_IRA, AccountType.ROTH_401K):
            # Consume the ledger BEFORE shrinking the balance: designated
            # Roth basis/earnings are pro-rata on the PRE-distribution
            # balance, so consuming afterwards overstated the basis share
            # (a $50k draw from $100k/$50k-basis consumed all $50k of basis
            # instead of $25k).
            age = self.current_your_age if your_age is None else your_age
            self._consume_roth_ledger(account, -amount, age)
            account.balance += amount
            return
        account.balance += amount
        if account.account_type == AccountType.TAXABLE:
            account.cost_basis += amount
            return
        if account.account_type not in (AccountType.ROTH_IRA, AccountType.ROTH_401K):
            return
        age = self.current_your_age if your_age is None else your_age
        tax_year = self._tax_year_for_age(age)
        if amount == 0:
            return
        owner = account.owner
        if account.account_type == AccountType.ROTH_IRA:
            source = roth_source or "contribution"
            self._note_roth_first_year(self._roth_ira_first_year, owner, tax_year)
            if source == "conversion":
                taxable = min(amount, max(0.0, float(taxable_amount or 0.0)))
                cohort = {"tax_year": float(tax_year), "taxable": taxable,
                          "nontaxable": amount - taxable}
                self._roth_ira_cohorts.setdefault(owner, []).append(dict(cohort))
                self._roth_ira_cohorts_gross.setdefault(owner, []).append(cohort)
            else:
                self._roth_ira_basis[owner] = \
                    self._roth_ira_basis.get(owner, 0.0) + amount
        else:
            source = roth_source or "designated"
            self._note_roth_first_year(self._roth_401k_first_year, owner, tax_year)
            # Designated deferrals and in-plan rollovers both become basis
            # (the taxable part of a rollover was included in income).
            self._roth_401k_basis[owner] = \
                self._roth_401k_basis.get(owner, 0.0) + amount
            if source == "in_plan_rollover":
                taxable = min(amount, max(0.0, float(taxable_amount or 0.0)))
                self._roth_401k_rollovers.setdefault(owner, []).append(
                    {"tax_year": float(tax_year), "taxable": taxable,
                     "nontaxable": amount - taxable})
        self._sync_roth_compat()

    def _roth_balance(self, owner: str, account_type: AccountType) -> float:
        return sum(a.balance for a in self.accounts.values()
                   if a.owner == owner and a.account_type == account_type)

    def _rule55_waives(self, owner: str, your_age: float) -> bool:
        """Rule of 55 for THIS owner: separated from the employer whose
        qualified plan this is during/after the year they reached 55
        (modeled as separation age >= 55; see docs/TAX_MODEL.md §8).
        Applies to the whole qualified-plan distribution, designated
        Roth earnings included -- it waives the 10% additional tax,
        never the income tax on a nonqualified Roth distribution."""
        if not getattr(cfg, "RULE_OF_55_ENABLED", False):
            return False
        separation_age = (self.partner_separation_age if owner == "partner"
                          else self.separation_age)
        return (separation_age is not None
                and separation_age >= cfg.RULE_OF_55_MIN_SEPARATION_AGE
                and self.owner_age(owner, your_age) >= separation_age)

    def _cap_sepp_carveout(self) -> None:
        """The designated 72(t) ledger can never exceed the primary's
        remaining traditional balance. A discretionary draw, conversion
        or RMD that invades the designated money therefore shrinks the
        ledger instead of letting later SEPP payments draw the same
        dollars a second time from money outside the schedule. (The
        retroactive bust penalty for invading it is still not modeled;
        see docs/TAX_MODEL.md §8.) Draws that stay within the
        non-designated pool leave the ledger untouched, because the
        remaining traditional total still covers it."""
        if self.sepp_carveout_balance is None:
            return
        primary_trad = sum(
            a.balance for a in self.accounts.values()
            if a.owner == "you" and a.account_type in _TRADITIONAL_TYPES)
        self.sepp_carveout_balance = min(
            self.sepp_carveout_balance, max(0.0, primary_trad))

    def _roth_draw_rank(self, account: Account, your_age: float) -> int:
        """Tax cost of the NEXT dollar from this Roth account, as a rank:
        0 tax/penalty-free, 1 penalty-only (unseasoned conversion
        principal), 2 taxable earnings, no penalty, 3 taxable earnings
        plus penalty. Withdrawal ordering uses it so a tax-free basis
        dollar is never left behind while another owner's (or the
        designated Roth's) taxable earnings are drawn first."""
        owner = account.owner
        owner_age = self.owner_age(owner, your_age)
        tax_year = self._tax_year_for_age(your_age)
        under_595 = owner_age < cfg.EARLY_WITHDRAWAL_AGE_401K_IRA
        if account.account_type == AccountType.ROTH_IRA:
            first = self._roth_ira_first_year.get(owner)
            if first is not None and tax_year >= first + 5 and not under_595:
                return 0
            if self._roth_ira_basis.get(owner, 0.0) > 0:
                return 0
            for cohort in self._roth_ira_cohorts.get(owner, []):
                if cohort["taxable"] + cohort["nontaxable"] <= 0:
                    continue
                if tax_year >= cohort["tax_year"] + 5 or cohort["taxable"] <= 0:
                    return 0
                return 1 if under_595 else 0
            return 3 if under_595 else 2
        first = self._roth_401k_first_year.get(owner)
        if first is not None and tax_year >= first + 5 and not under_595:
            return 0
        total = self._roth_balance(owner, AccountType.ROTH_401K)
        basis = self._roth_401k_basis.get(owner, 0.0)
        if total <= 0 or basis >= total:
            return 0
        if not under_595 or self._rule55_waives(owner, your_age):
            return 2
        return 3

    def _consume_roth_ledger(self, account: Account, amount: float,
                             your_age: float) -> Tuple[float, float]:
        """Consume Roth layers for a distribution of ``amount``.

        Returns ``(taxable_earnings, penalty_base)`` under IRS ordering,
        without booking tax.  Roth IRA: regular contributions, then
        conversion cohorts FIFO (taxable part before nontaxable), then
        earnings.  Designated Roth: pro-rata basis/earnings, with in-plan
        rollover recapture approximated by allocating basis consumed to
        the oldest rollover layers first.
        """
        owner = account.owner
        owner_age = self.owner_age(owner, your_age)
        tax_year = self._tax_year_for_age(your_age)
        under_595 = owner_age < cfg.EARLY_WITHDRAWAL_AGE_401K_IRA
        remaining = max(0.0, float(amount))
        if account.account_type == AccountType.ROTH_IRA:
            first = self._roth_ira_first_year.get(owner)
            qualified = (first is not None and tax_year >= first + 5
                         and not under_595)
            basis = self._roth_ira_basis.get(owner, 0.0)
            take = min(remaining, basis)
            self._roth_ira_basis[owner] = basis - take
            remaining -= take
            self._roth_basis_drawn += take
            penalty_base = 0.0
            for cohort in self._roth_ira_cohorts.get(owner, []):
                if remaining <= 0:
                    break
                for layer in ("taxable", "nontaxable"):
                    if remaining <= 0:
                        break
                    take = min(remaining, cohort[layer])
                    cohort[layer] -= take
                    remaining -= take
                    self._roth_basis_drawn += take
                    if (layer == "taxable" and under_595
                            and tax_year < cohort["tax_year"] + 5):
                        penalty_base += take
            earnings = remaining
            self._sync_roth_compat()
            if qualified:
                return 0.0, 0.0
            if under_595:
                penalty_base += earnings
            return earnings, penalty_base
        # Designated Roth 401(k): pro-rata, never contributions-first.
        total = self._roth_balance(owner, AccountType.ROTH_401K)
        basis = self._roth_401k_basis.get(owner, 0.0)
        first = self._roth_401k_first_year.get(owner)
        qualified = (first is not None and tax_year >= first + 5
                     and not under_595)
        if total <= 0:
            return 0.0, 0.0
        basis_share = min(1.0, max(0.0, basis / total))
        basis_consumed = min(basis, remaining * basis_share)
        earnings = max(0.0, remaining - basis_consumed)
        self._roth_401k_basis[owner] = basis - basis_consumed
        self._roth_basis_drawn += basis_consumed
        penalty_base = earnings if under_595 else 0.0
        # Recapture: basis consumed is allocated to rollover layers FIFO.
        alloc = basis_consumed
        for cohort in self._roth_401k_rollovers.get(owner, []):
            if alloc <= 0:
                break
            for layer in ("taxable", "nontaxable"):
                if alloc <= 0:
                    break
                take = min(alloc, cohort[layer])
                cohort[layer] -= take
                alloc -= take
                if (layer == "taxable" and under_595
                        and tax_year < cohort["tax_year"] + 5):
                    penalty_base += take
        self._sync_roth_compat()
        if qualified:
            return 0.0, 0.0
        return earnings, penalty_base

    def _roth_distribution_tax(self, account: Account, amount: float,
                               your_age: float) -> Tuple[float, float]:
        """``(income_tax, penalty)`` for a Roth distribution, consuming the
        owner's ledger.  With ROTH_LADDER_ENABLED off this is the legacy
        simplification (Roth always tax/penalty-free) -- an explicit
        optimistic assumption, not tax law; the ledger still consumes in
        IRS order so the accounting stays coherent."""
        earnings, penalty_base = self._consume_roth_ledger(account, amount, your_age)
        if not getattr(cfg, "ROTH_LADDER_ENABLED", False):
            return 0.0, 0.0
        tax = (self.calculate_marginal_tax_on_income(earnings, owner=account.owner)
               if earnings > 0 else 0.0)
        # Separation-from-service exception (Rule of 55): a designated
        # Roth distribution from that employer's qualified plan escapes
        # the 10% additional tax on its earnings / in-plan-rollover
        # recapture part, exactly as a pre-tax 401(k) distribution does.
        # Income tax on nonqualified earnings above still applies.
        if (account.account_type == AccountType.ROTH_401K
                and self._rule55_waives(account.owner, your_age)):
            penalty_base = 0.0
        penalty = penalty_base * cfg.EARLY_WITHDRAWAL_PENALTY_401K_IRA
        if penalty > 0:
            self.total_early_withdrawal_penalties += penalty
        return tax, penalty

    def _traditional_taxable_portion(self, account: Account,
                                     amount: float) -> float:
        """Taxable part of a traditional distribution, recovering basis
        pro-rata (aggregate for the owner's traditional IRAs, per-account
        for a 401(k)) and reducing the basis ledger."""
        amount = max(0.0, float(amount))
        if account.account_type == AccountType.TRADITIONAL_IRA:
            basis = self._traditional_ira_basis.get(account.owner, 0.0)
            total = self._roth_balance(account.owner, AccountType.TRADITIONAL_IRA)
            if basis <= 0 or total <= 0:
                return amount
            recovered = min(basis, amount * min(1.0, basis / total))
            self._traditional_ira_basis[account.owner] = basis - recovered
            return amount - recovered
        basis = max(0.0, float(account.traditional_basis or 0.0))
        if basis <= 0 or account.balance <= 0:
            return amount
        recovered = min(basis, amount * min(1.0, basis / account.balance))
        account.traditional_basis = basis - recovered
        return amount - recovered

    def roth_penalty_free_amount(self, your_age: float) -> float:
        """Roth dollars reachable without the 10% additional tax at
        ``your_age`` (primary age): per owner, Roth IRA contribution basis
        plus conversion layers in IRS order (full balance once the owner
        is 59.5), and a designated Roth balance only once qualified -- a
        nonqualified designated distribution is pro-rata earnings, so none
        of it is counted as penalty-free bridge fuel.

        Conversion order matters: a seasoned layer is reachable whole,
        and so is the nontaxable part of an unseasoned layer (backdoor
        principal was never included in income, so no recapture applies),
        but an unseasoned TAXABLE layer blocks everything behind it --
        ordering forces a withdrawal through it, penalty and all, before
        any later layer or earnings can be reached."""
        tax_year = self._tax_year_for_age(your_age)
        total = 0.0
        owners = {a.owner for a in self.accounts.values()
                  if a.account_type in (AccountType.ROTH_IRA, AccountType.ROTH_401K)}
        for owner in owners:
            owner_age = self.owner_age(owner, your_age)
            ira_balance = self._roth_balance(owner, AccountType.ROTH_IRA)
            if owner_age >= cfg.EARLY_WITHDRAWAL_AGE_401K_IRA:
                total += max(0.0, ira_balance)
            else:
                reachable = self._roth_ira_basis.get(owner, 0.0)
                for cohort in self._roth_ira_cohorts.get(owner, []):
                    if tax_year >= cohort["tax_year"] + 5:
                        reachable += cohort["taxable"] + cohort["nontaxable"]
                    elif cohort["taxable"] > 0:
                        break
                    else:
                        reachable += cohort["nontaxable"]
                total += min(max(0.0, ira_balance), reachable)
            first = self._roth_401k_first_year.get(owner)
            if ((owner_age >= cfg.EARLY_WITHDRAWAL_AGE_401K_IRA
                    and first is not None and tax_year >= first + 5)
                    or self._rule55_waives(owner, your_age)):
                # Qualified, or Rule-of-55: no 10% additional tax on any
                # part of the distribution (earnings may still be taxed).
                total += max(0.0, self._roth_balance(owner, AccountType.ROTH_401K))
        return total

    def withdraw_tax_efficient(self, amount_needed: float, is_medical: bool = False,
                               your_age: float = 60,
                               allowed_account_types=None) -> Tuple[float, float]:
        """
        Withdraw enough to cover a NET cash need, funding the income tax and
        early-withdrawal penalties out of additional withdrawals ("gross-up").

        The single-pass helper below withdraws a gross target and returns the
        gross withdrawn plus the tax+penalty it incurred. Because that tax is
        itself funded from the portfolio (and the tax on the gross-up is again
        taxable), we iterate: fund the net need, then keep funding whatever net
        shortfall remains after taxes/penalties, until the shortfall is within
        GROSSUP_TOLERANCE, a pass can withdraw nothing (portfolio depleted), or
        we hit GROSSUP_MAX_ITERATIONS. State (balances, cost basis, year income,
        penalty/NIIT totals, per-year withdrawal buckets) accumulates naturally
        across passes because each pass resumes from the current balances.

        Args:
            amount_needed: NET amount that must remain after taxes/penalties
            is_medical: Whether withdrawal is for qualified medical expenses
            your_age: Current age (for early withdrawal penalty calculation)

        Returns:
            Tuple of (total_amount_withdrawn, total_taxes_and_penalties_paid)
        """
        total_withdrawn = 0.0
        total_cost = 0.0
        # Net cash delivered so far = gross withdrawn minus taxes/penalties paid.
        net_shortfall = amount_needed

        for _ in range(GROSSUP_MAX_ITERATIONS):
            if net_shortfall <= GROSSUP_TOLERANCE:
                break
            withdrawn, cost = self._withdraw_single_pass(
                net_shortfall, is_medical=is_medical, your_age=your_age,
                allowed_account_types=allowed_account_types,
            )
            total_withdrawn += withdrawn
            total_cost += cost
            # Recompute the outstanding NET shortfall: what we still owe minus
            # the additional net cash this pass delivered (gross minus its cost).
            net_shortfall -= (withdrawn - cost)
            if withdrawn <= 0:
                # Portfolio (including home-equity backup) is exhausted; no
                # further pass can reduce the shortfall. Stop to preserve the
                # depletion / failure condition upstream.
                break

        return total_withdrawn, total_cost

    def pay_roth_conversion_tax(self, amount: float,
                                your_age: float = 60) -> Tuple[float, float, float]:
        """Fund conversion tax from outside accounts first.

        Policy (explicit): cash/taxable first, grossed up for tax on the
        funding withdrawal.  Only if outside money cannot deliver the full
        net amount does the draw fall back to the normal withdrawal order
        (which may touch Roth/traditional money and its tax/penalties).
        Returns ``(gross_withdrawn, funding_cost, shortfall)``; a positive
        shortfall means the tax could not be fully paid from the portfolio
        and the caller must not book the year as solvent on that basis.
        """
        if amount <= 0:
            return 0.0, 0.0, 0.0
        gross, cost = self.withdraw_tax_efficient(
            amount, is_medical=False, your_age=your_age,
            allowed_account_types=(AccountType.CASH, AccountType.TAXABLE))
        delivered = gross - cost
        shortfall = amount - delivered
        if shortfall > GROSSUP_TOLERANCE:
            gross2, cost2 = self.withdraw_tax_efficient(
                shortfall, is_medical=False, your_age=your_age)
            gross += gross2
            cost += cost2
            delivered += gross2 - cost2
            shortfall = amount - delivered
        return gross, cost, max(0.0, shortfall)

    def _traditional_penalty_free(self, account, your_age: float) -> bool:
        """Whether a draw from this traditional account escapes the 10%
        early-withdrawal penalty for its OWNER: owner past 59.5, or the
        Rule of 55 on their employer 401(k) after separating at 55+. A
        scheduled SEPP payment never reaches the withdrawal waterfall, so
        it is not a penalty-free source here."""
        separation_age = (self.partner_separation_age
                          if account.owner == "partner" else self.separation_age)
        return cfg.calculate_early_withdrawal_penalty(
            1.0, account.account_type.value,
            self.owner_age(account.owner, your_age),
            separation_age=separation_age, sepp_covered=False) == 0

    def _withdrawal_plan(self, your_age: float, is_medical: bool):
        """Owner-aware withdrawal steps: (account_types, treatment, filter).

        ``_withdrawal_order`` splits on the PRIMARY's age alone, which
        charged avoidable penalties to age-gap couples: past the primary's
        59.5 it drained a younger partner's penalized traditional account
        (in dict order) before the primary's penalty-free one, and before
        59.5 it drained Roth before an older partner's penalty-free
        traditional money. The plan therefore splits traditional accounts
        by whether THIS account's owner can draw penalty-free: those come
        before Roth (the standard post-59.5 order), penalized ones after
        Roth (the pre-59.5 order). When both owners are on the same side
        of 59.5 and no Rule of 55 applies, this is exactly the old order.
        ``filter`` is "free"/"penalized" on the two traditional steps."""
        trad = [AccountType.TRADITIONAL_401K, AccountType.TRADITIONAL_IRA]
        roth = [AccountType.ROTH_401K, AccountType.ROTH_IRA]
        steps = [([AccountType.CASH], "none", None)]
        if is_medical:
            steps.append(([AccountType.HSA], "none", None))
        steps += [
            ([AccountType.TAXABLE], "ltcg", None),
            (trad, "income", "free"),
            (roth, "roth", None),
            (trad, "income_early", "penalized"),
        ]
        if not is_medical:
            # HSA non-medical last; the handler applies the 20% penalty by
            # the OWNER's age (until their 65), whatever the primary's age.
            steps.append(([AccountType.HSA], "hsa_nonmedical", None))
        return steps

    def _withdraw_single_pass(self, amount_needed: float, is_medical: bool = False,
                              your_age: float = 60,
                              allowed_account_types=None) -> Tuple[float, float]:
        """
        Withdraw a GROSS target from accounts in tax-efficient order, applying
        early-withdrawal penalties, and return the gross withdrawn plus the
        tax+penalty incurred.

        This is one pass of the gross-up solver in withdraw_tax_efficient(); it
        does NOT itself fund the taxes it computes. Callers other than the
        gross-up loop should not use it directly.

        Args:
            amount_needed: Gross amount to withdraw this pass
            is_medical: Whether withdrawal is for qualified medical expenses
            your_age: Current age (for early withdrawal penalty calculation)

        Returns:
            Tuple of (gross_withdrawn, taxes_and_penalties_paid)
        """
        remaining = amount_needed
        taxes_paid = 0.0
        penalties_paid = 0.0
        withdrawals = []

        # Withdrawal order - adjusted to avoid early withdrawal penalties when
        # possible, with medical expenses prioritizing the HSA (tax-free for
        # qualified medical). The plan is owner-aware (see _withdrawal_plan):
        # penalty-free traditional money (owner past 59.5, or Rule of 55)
        # comes before Roth, and penalized traditional money after it, so an
        # age-gap couple never pays a penalty one partner's accounts could
        # have avoided.
        withdrawal_order = self._withdrawal_plan(your_age, is_medical)

        for account_types, base_treatment, trad_filter in withdrawal_order:
            if remaining <= 0:
                break
            if allowed_account_types is not None:
                account_types = [t for t in account_types
                                 if t in allowed_account_types]
                if not account_types:
                    continue
            # Only this step's account types can be drawn, so sort just
            # those (relative order/tie-breaks unchanged) instead of
            # re-sorting every account at every step of every pass.
            candidates = [a for a in self.accounts.values()
                          if a.account_type in account_types and a.balance > 0]
            if len(candidates) <= 1:
                pass
            elif base_treatment == "roth":
                # Cheapest next dollar first (see _roth_draw_rank): a
                # younger partner's tax-free contribution basis before an
                # older owner's taxable-but-unqualified earnings, and
                # basis before pro-rata designated-Roth earnings. Ties
                # keep Roth IRA before designated Roth, then insertion.
                indexed = list(enumerate(candidates))
                indexed.sort(key=lambda pair: (
                    self._roth_draw_rank(pair[1], your_age)
                    if pair[1].account_type in (
                        AccountType.ROTH_IRA, AccountType.ROTH_401K) else 9,
                    0 if pair[1].account_type == AccountType.ROTH_IRA else 1,
                    pair[0]))
                candidates = [a for _, a in indexed]
            elif base_treatment == "ltcg":
                # Lowest embedded-gain ratio first: selling the
                # high-basis (or loss) brokerage account before a
                # zero-basis one realizes less gain -- and less ACA
                # MAGI -- for the same cash. Insertion order previously
                # drained the primary's account whatever its basis.
                indexed = list(enumerate(candidates))
                indexed.sort(key=lambda pair: (
                    (1.0 - pair[1].cost_basis / pair[1].balance)
                    if pair[1].account_type == AccountType.TAXABLE
                    and pair[1].balance > 0 else 9.0,
                    pair[0]))
                candidates = [a for _, a in indexed]
            elif trad_filter is not None:
                # Basis-rich traditional money first within the free /
                # penalized split: each gross dollar then carries less
                # taxable income (and, when penalized, less 10% tax).
                def _trad_taxable_frac(account):
                    if account.account_type == AccountType.TRADITIONAL_IRA:
                        total = self._roth_balance(
                            account.owner, AccountType.TRADITIONAL_IRA)
                        basis = self._traditional_ira_basis.get(
                            account.owner, 0.0)
                    elif account.account_type == AccountType.TRADITIONAL_401K:
                        total = account.balance
                        basis = max(0.0, float(account.traditional_basis or 0.0))
                    else:
                        return 9.0
                    if total <= 0:
                        return 9.0
                    return 1.0 - min(1.0, basis / total)
                indexed = list(enumerate(candidates))
                indexed.sort(key=lambda pair: (
                    _trad_taxable_frac(pair[1]), pair[0]))
                candidates = [a for _, a in indexed]
            elif base_treatment == "hsa_nonmedical":
                # An owner past 65 pays no HSA penalty; draw theirs first.
                indexed = list(enumerate(candidates))
                indexed.sort(key=lambda pair: (
                    0 if self.owner_age(pair[1].owner, your_age)
                    >= cfg.EARLY_WITHDRAWAL_AGE_HSA else 1,
                    pair[0]))
                candidates = [a for _, a in indexed]
            for account in candidates:
                if remaining <= 0:
                    break
                if trad_filter is not None and account.account_type in _TRADITIONAL_TYPES:
                    penalty_free = self._traditional_penalty_free(account, your_age)
                    if penalty_free != (trad_filter == "free"):
                        continue
                if account.account_type in account_types and account.balance > 0:
                    withdraw_amount = min(remaining, account.balance)
                    tax = 0
                    penalty = 0
                    # The plan's traditional steps are already split by the
                    # owner's penalty status, so the treatment stands.
                    tax_treatment = base_treatment

                    if tax_treatment == "none":
                        tax = 0
                        penalty = 0

                    elif tax_treatment == "ltcg":
                        # Average-cost (pro-rata) realization, signed: selling
                        # withdraw_amount of a balance with cost_basis of basis
                        # realizes withdraw_amount - basis_sold, where
                        # basis_sold is the same fraction of the basis. Basis
                        # above balance therefore realizes a LOSS (negative
                        # gains), which nets against the year's other gains,
                        # deducts up to $3,000, and carries forward -- it is
                        # never clamped away. No small-balance shortcut: a
                        # $100 account's gain/loss and basis are real too.
                        basis_sold = account.cost_basis * withdraw_amount / account.balance
                        gains = withdraw_amount - basis_sold
                        ret = self._return_of(account.owner)
                        # Federal LTCG/NIIT and state tax: the change in the
                        # whole-year figures (_marginal_federal /
                        # _marginal_state_capital), so gains stack on taxable
                        # ordinary income and on gains already realized, a loss
                        # reverses tax already booked this year, and every
                        # account/pass continues where the last stopped. All on
                        # the return of the account's owner.
                        federal_ltcg, niit = self._marginal_federal(
                            account.owner, gains=gains)
                        state_ltcg = self._marginal_state_capital(ret, gains)
                        # Raw net realized gain/loss this year (signed).
                        self.year_investment_income += gains
                        if ret == "partner":
                            self.year_partner_investment += gains
                        self.total_niit_paid += niit
                        self.total_state_taxes_paid += state_ltcg
                        tax = federal_ltcg + state_ltcg + niit
                        account.cost_basis = max(0.0, account.cost_basis - basis_sold)

                    elif tax_treatment == "income":
                        # Regular income tax (after 59.5, no penalty); any
                        # after-tax traditional basis is recovered tax-free.
                        taxable = (self._traditional_taxable_portion(
                            account, withdraw_amount)
                            if account.account_type in _TRADITIONAL_TYPES
                            else withdraw_amount)
                        tax = self.calculate_marginal_tax_on_income(
                            taxable, owner=account.owner,
                            retirement=account.account_type in _TRADITIONAL_TYPES)

                    elif tax_treatment == "income_early":
                        # Income tax PLUS 10% early withdrawal penalty — unless
                        # an exception applies (Rule of 55 on an employer plan,
                        # or an active 72(t) SEPP schedule).
                        taxable = (self._traditional_taxable_portion(
                            account, withdraw_amount)
                            if account.account_type in _TRADITIONAL_TYPES
                            else withdraw_amount)
                        tax = self.calculate_marginal_tax_on_income(
                            taxable, owner=account.owner,
                            retirement=account.account_type in _TRADITIONAL_TYPES)
                        # 72(t) coverage is NOT claimed here. A SEPP exempts only
                        # the SCHEDULED distribution, and that distribution never
                        # reaches this function -- _collect_sepp takes it directly
                        # off the traditional balances (penalty-free) before any
                        # discretionary withdrawal runs. Every dollar that DOES
                        # arrive here is therefore an extra, unscheduled draw,
                        # which is fully penalized (and in reality would bust the
                        # schedule if it touched the designated sub-account).
                        # Previously a plain `sepp_active` boolean was passed as
                        # sepp_covered for the ENTIRE withdraw_amount, with no
                        # reference to the SEPP amount or the designated balance,
                        # turning an active 72(t) into a universal penalty waiver.
                        # The owner's own age and separation date decide the penalty.
                        is_partner = account.owner == "partner"
                        penalty = cfg.calculate_early_withdrawal_penalty(
                            taxable, account.account_type.value,
                            self.owner_age(account.owner, your_age),
                            separation_age=(self.partner_separation_age if is_partner
                                            else self.separation_age),
                            sepp_covered=False,
                        )
                        self.total_early_withdrawal_penalties += penalty

                    elif tax_treatment == "hsa_nonmedical":
                        # HSA non-medical before 65: income tax + 20% penalty
                        tax = self.calculate_marginal_tax_on_income(withdraw_amount,
                                                                    owner=account.owner)
                        owner_age = self.owner_age(account.owner, your_age)
                        if owner_age < cfg.EARLY_WITHDRAWAL_AGE_HSA:
                            penalty = cfg.calculate_early_withdrawal_penalty(
                                withdraw_amount, 'hsa', owner_age, is_medical=False
                            )
                            self.total_early_withdrawal_penalties += penalty

                    elif tax_treatment == "roth":
                        # Per-owner, per-account-type Roth rules (see
                        # _roth_distribution_tax).  Runs at every age so the
                        # qualified-distribution five-year clock still taxes
                        # earnings after 59.5 when it has not run.
                        tax, penalty = self._roth_distribution_tax(
                            account, withdraw_amount, your_age)

                    account.balance -= withdraw_amount
                    remaining -= withdraw_amount
                    taxes_paid += tax
                    penalties_paid += penalty
                    withdrawals.append((account.name, withdraw_amount, tax, penalty))

                    # Per-year withdrawal tracking: bucket by account category.
                    # simulate_retirement_year() flushes these into withdrawal_log.
                    category = _withdrawal_category(account.account_type)
                    if category is not None:
                        self._current_year_withdrawals[category] = (
                            self._current_year_withdrawals.get(category, 0.0) + withdraw_amount
                        )

        self._cap_sepp_carveout()
        # Use home equity as last resort (never for a restricted draw such
        # as conversion-tax funding from outside accounts)
        if (remaining > 0 and allowed_account_types is None
                and self.home_equity > 0 and cfg.USE_HOME_AS_BACKUP):
            home_contribution = min(remaining, self.home_equity)
            self.home_equity -= home_contribution
            self.home_equity_used += home_contribution
            self.home_equity_outstanding = (
                getattr(self, "home_equity_outstanding", 0.0) + home_contribution)
            remaining -= home_contribution

        total_cost = taxes_paid + penalties_paid
        self.total_taxes_paid += total_cost
        return amount_needed - remaining, total_cost

    def _amortize_year_capped(self, extra_annual: float = 0.0):
        """Run 12 months of amortization, capping extra principal at what the
        loan can actually absorb.

        Returns ``(end_balance, extra_actually_applied)`` and mutates nothing, so
        the expense calculation and the balance update can agree in the payoff
        year. Without the cap the scheduled payment can retire the loan in, say,
        month 3 while the full year's extra is still billed as an outflow --
        cash leaves the portfolio against principal that no longer exists.

        With ``extra_annual=0`` the balance is identical to the previous
        scheduled-only amortization.
        """
        bal = max(0.0, self.mortgage_balance)
        if bal <= 0 or self._mortgage_pi <= 0:
            return bal, 0.0
        r = max(0.0, getattr(self, "_mortgage_rate", cfg.MORTGAGE_RATE_FOR_PAYOFF)) / 12.0
        extra_monthly = max(0.0, float(extra_annual or 0.0)) / 12.0
        applied = 0.0
        for _ in range(12):
            if bal <= 0:
                break
            after_scheduled = bal * (1.0 + r) - self._mortgage_pi
            if after_scheduled <= 0:
                bal = 0.0
                break
            take = min(extra_monthly, after_scheduled)
            applied += take
            bal = after_scheduled - take
            if bal < 0.01:
                bal = 0.0
                break
        return (0.0 if bal < 0.01 else bal), applied

    def _amortize_mortgage_year(self, extra_annual: float = 0.0) -> None:
        """Advance the loan balance 12 months (principal repayment only).

        ``extra_annual`` is additional principal for the year, applied evenly
        across the 12 months (so it compounds into the interest saving the way a
        real monthly prepayment does, rather than as one year-end lump).
        """
        if self.mortgage_balance <= 0 or self._mortgage_pi <= 0:
            self.mortgage_balance = max(0.0, self.mortgage_balance)
            return
        self.mortgage_balance, _ = self._amortize_year_capped(extra_annual)

    def real_mortgage_balance(self, your_age=None) -> float:
        """The (nominal) loan balance in today's dollars at ``your_age``
        (default: the age last recorded, else today)."""
        if your_age is None:
            your_age = cfg.YOUR_AGE if self._last_recorded_age is None else self._last_recorded_age
        return max(0.0, self.mortgage_balance) / cfg.cpi_index(your_age)

    def refresh_home_equity(self) -> None:
        """Recompute the accessible-equity reserve from value minus principal
        (both in today's dollars).

        The draw still outstanding against this home
        (``home_equity_outstanding``) is netted out so a prior draw is not
        silently restored by the next year's paydown. A draw settled at a
        past sale no longer nets against the home held now.
        """
        if not getattr(cfg, "TRACK_HOME_EQUITY_PAYDOWN", False):
            return
        gross = max(0.0, self.home_value - self.real_mortgage_balance())
        self.home_equity = max(
            0.0, gross * cfg.HOME_EQUITY_ACCESSIBLE_PCT
            - getattr(self, "home_equity_outstanding", 0.0)
        )

    def seasoned_conversion_basis(self, your_age: float,
                                  owner: Optional[str] = None) -> float:
        """Converted principal (gross, before any withdrawals) that has
        cleared its five-taxable-year recapture period (household total, or
        one owner's).  Remaining layers are in _roth_ira_cohorts."""
        tax_year = self._tax_year_for_age(your_age)
        owners = [owner] if owner is not None else list(self._roth_ira_cohorts_gross)
        return sum(c["taxable"] + c["nontaxable"]
                   for o in owners for c in self._roth_ira_cohorts_gross.get(o, [])
                   if tax_year >= c["tax_year"] + 5)

    def unseasoned_conversion_basis(self, your_age: float,
                                    owner: Optional[str] = None) -> float:
        """Converted principal (gross) still inside its five-year window."""
        tax_year = self._tax_year_for_age(your_age)
        owners = [owner] if owner is not None else list(self._roth_ira_cohorts_gross)
        return sum(c["taxable"] + c["nontaxable"]
                   for o in owners for c in self._roth_ira_cohorts_gross.get(o, [])
                   if tax_year < c["tax_year"] + 5)

    def record_year(self, year: int, age: int):
        # A year has elapsed since the last snapshot -> pay down the mortgage and
        # re-derive the accessible equity. record_year() is the single per-year
        # boundary every simulation path already crosses exactly once, so this
        # covers accumulation, retirement and the net-worth-target variants
        # without touching each loop. The first (t=0) call only refreshes, so the
        # opening reserve still equals today's real equity.
        if self._last_recorded_age is not None and age > self._last_recorded_age:
            if getattr(cfg, "TRACK_HOME_EQUITY_PAYDOWN", False):
                # Extra principal is attributed to the year being CLOSED, which
                # is the year whose expense assembly already charged it. It is
                # entered in today's dollars; the loan takes dollars of that year.
                self._amortize_mortgage_year(
                    cfg.extra_mortgage_payment_for_age(self._last_recorded_age)
                    * cfg.cpi_index(self._last_recorded_age)
                    if hasattr(cfg, "extra_mortgage_payment_for_age") else 0.0
                )
        self._last_recorded_age = age
        self.refresh_home_equity()
        if not self.record_history:
            return
        record = {
            'year': year, 'age': age, 'total': self.get_total_balance(),
            'by_type': self.get_balance_by_type(),
            # The partner's share of by_type, so penalty-free access can follow
            # each owner's own age (an older partner's 401(k) opens first).
            'partner_by_type': self.get_balance_by_type("partner"),
            'roth_penalty_free': self.roth_penalty_free_amount(age),
            'accounts': {name: acc.balance for name, acc in self.accounts.items()},
            'home_equity': self.home_equity, 'home_equity_used': self.home_equity_used,
            'home_equity_outstanding': getattr(self, "home_equity_outstanding", 0.0),
            # Loan state, so the UI can chart real home equity (value − principal)
            # instead of the accessible reserve. Both in today's dollars.
            'home_value': self.home_value,
            'mortgage_balance': self.real_mortgage_balance(age),
        }
        self.yearly_history.append(record)

    def _convert_for_owner(self, owner: str, amount: float,
                           your_age: float) -> Tuple[float, float]:
        """Convert ``amount`` of ``owner``'s traditional money into that
        owner's Roth IRA (created if missing, before anything is drained).
        Returns ``(converted, tax)``; tax is on the taxable portion only --
        traditional IRA basis is recovered pro-rata across the owner's
        traditional IRAs, 401(k) basis pro-rata within the account."""
        destination = self._ensure_roth_account(owner, AccountType.ROTH_IRA)
        remaining = max(0.0, float(amount))
        if owner == "you" and getattr(cfg, "SEPP_72T_ENABLED", False):
            # A conversion is elective: never fund it from the designated
            # 72(t) account, which would modify/bust the series. Before
            # the schedule starts the designated amount is the configured
            # carve-out; once a whole-balance schedule is running, all of
            # the primary's traditional money is designated.
            primary_trad = sum(
                a.balance for a in self.accounts.values()
                if a.owner == "you" and a.account_type in _TRADITIONAL_TYPES)
            if self.sepp_carveout_balance is not None:
                designated = self.sepp_carveout_balance
            elif self.sepp_annual_amount is not None:
                designated = primary_trad
            else:
                designated = min(
                    float(getattr(cfg, "SEPP_72T_CARVEOUT", 0.0) or 0.0),
                    primary_trad)
            remaining = min(remaining, max(0.0, primary_trad - designated))
        converted = 0.0
        taxable_total = 0.0
        # With the Rule of 55 on, convert IRA money before the employer
        # 401(k): converting the 401(k) (a rollover out of the plan)
        # forfeits penalty-free access to exactly those dollars, while
        # IRA dollars never had it.
        sources = list(self.accounts.values())
        if getattr(cfg, "RULE_OF_55_ENABLED", False):
            sources.sort(key=lambda a: (
                0 if a.account_type == AccountType.TRADITIONAL_IRA else 1))
        for account in sources:
            if remaining <= 0:
                break
            if account.owner != owner or account.account_type not in _TRADITIONAL_TYPES:
                continue
            take = min(remaining, max(0.0, account.balance))
            if take <= 0:
                continue
            taxable = self._traditional_taxable_portion(account, take)
            account.balance -= take
            remaining -= take
            converted += take
            taxable_total += taxable
        if converted <= 0:
            return 0.0, 0.0
        destination.balance += converted
        tax_year = self._tax_year_for_age(your_age)
        self._note_roth_first_year(self._roth_ira_first_year, owner, tax_year)
        cohort = {"tax_year": float(tax_year), "taxable": taxable_total,
                  "nontaxable": converted - taxable_total}
        self._roth_ira_cohorts.setdefault(owner, []).append(dict(cohort))
        self._roth_ira_cohorts_gross.setdefault(owner, []).append(cohort)
        self.roth_conversion_cohorts.append((float(your_age), float(converted)))
        tax = self.calculate_marginal_tax_on_income(taxable_total, owner=owner)
        self._cap_sepp_carveout()
        return converted, tax

    def _roth_conversion_room(self, ret: str, your_age: int) -> float:
        """Gross conversion that fills ``ret``'s ordinary income to the
        target, sized AFTER Social Security.

        Taxable Social Security is ordinary income, but in a retirement
        year it is only recognized in the true-up AFTER conversions run
        (its taxable part depends on the year's full provisional income).
        Sizing on the bare bracket room therefore overshot the target by
        the whole taxable benefit -- and by more as the conversion itself
        dragged more benefits into taxable income.  Solve instead for
        the conversion ``C`` with
        ``ordinary + C + taxable_ss(other_magi + C) == target``, where
        ``other_magi`` is the return's MAGI so far (ordinary plus
        effective capital income, taxable SS not yet in it).  The
        taxable-SS formula is monotone in ``C``, so bisection is exact
        enough; with no benefits (or taxable SS already recognized) this
        is the old bare room, unchanged.  ``C`` is gross converted
        dollars, treated as income as before: a conversion carrying
        traditional-IRA basis underfills by its nontaxable part, the
        conservative direction.
        """
        target = cfg.roth_conversion_target(self.return_status[ret])
        room = target - self._return_income(ret)
        if room <= 0:
            return 0.0
        benefits = float(self.year_ss_benefits.get(ret, 0.0) or 0.0)
        if benefits <= 0 or self._ss_tax_recognized.get(ret):
            return room
        other_magi = self._return_magi(ret)
        years = max(0, int(your_age) - int(cfg.YOUR_AGE))

        def total_with(conversion: float) -> float:
            return conversion + cfg.calculate_taxable_social_security(
                benefits, other_magi + conversion,
                years_from_start=years, status=self.return_status[ret])

        if total_with(0.0) >= room:
            return 0.0
        lo, hi = 0.0, room
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            if total_with(mid) <= room:
                lo = mid
            else:
                hi = mid
        return lo

    def perform_roth_conversion(self, your_age: int) -> Tuple[float, float]:
        """Perform Roth conversion to fill up lower tax brackets.

        Converted dollars always land in the SAME owner's Roth IRA, which
        is created if the owner has none (a Roth 401(k) is not an IRA
        conversion destination).  They never disappear and never cross
        owners.  Sizing counts taxable Social Security (see
        ``_roth_conversion_room``)."""
        if not cfg.ENABLE_ROTH_CONVERSION:
            return 0.0, 0.0
        if your_age >= cfg.ROTH_CONVERSION_STOP_AGE:
            return 0.0, 0.0
        if self.two_returns:
            return self._perform_roth_conversion_two_returns(your_age)

        bracket_room = self._roth_conversion_room("you", your_age)
        if bracket_room <= 0:
            return 0.0, 0.0
        conversion_target = min(bracket_room, cfg.ROTH_CONVERSION_MAX_ANNUAL)
        # Plan the per-owner allocation (insertion order, as before) before
        # draining anything, so destinations can be validated/created first.
        planned: Dict[str, float] = {}
        remaining = conversion_target
        for account in self.accounts.values():
            if remaining <= 0:
                break
            if account.account_type in _TRADITIONAL_TYPES and account.balance > 0:
                take = min(remaining, account.balance)
                planned[account.owner] = planned.get(account.owner, 0.0) + take
                remaining -= take
        if not planned:
            return 0.0, 0.0
        conversion_amount = 0.0
        tax_paid = 0.0
        for owner, amount in planned.items():
            converted, tax = self._convert_for_owner(owner, amount, your_age)
            conversion_amount += converted
            tax_paid += tax
        self.total_roth_conversions += conversion_amount
        self.roth_conversion_taxes += tax_paid
        self.total_taxes_paid += tax_paid
        return conversion_amount, tax_paid

    def _perform_roth_conversion_two_returns(self, your_age: int) -> Tuple[float, float]:
        """Roth conversion for an unmarried couple: each person fills THEIR OWN
        return up to the target for its filing status, converting their own
        traditional money into their own Roth IRA (created if missing). The
        yearly cap (ROTH_CONVERSION_MAX_ANNUAL) is shared by the household."""
        cap_left = float(cfg.ROTH_CONVERSION_MAX_ANNUAL)
        total_converted = 0.0
        total_tax = 0.0
        for owner in ("you", "partner"):
            room = self._roth_conversion_room(owner, your_age)
            target = min(room, cap_left)
            if target <= 0:
                continue
            available = sum(a.balance for a in self.accounts.values()
                            if a.owner == owner
                            and a.account_type in _TRADITIONAL_TYPES
                            and a.balance > 0)
            amount = min(target, available)
            if amount <= 0:
                continue
            converted, tax = self._convert_for_owner(owner, amount, your_age)
            total_converted += converted
            total_tax += tax
            cap_left -= converted
        if total_converted <= 0:
            return 0.0, 0.0
        self.total_roth_conversions += total_converted
        self.roth_conversion_taxes += total_tax
        self.total_taxes_paid += total_tax
        return total_converted, total_tax

    def quote_health_insurance_cost(self, your_age: int, modified_agi: float,
                                     inflation_factor: float = 1.0,
                                     magi_by_return: dict = None) -> float:
        """Total of ``quote_health_insurance_parts`` (side-effect free)."""
        medicare, marketplace = self.quote_health_insurance_parts(
            your_age, modified_agi, inflation_factor, magi_by_return=magi_by_return)
        return medicare + marketplace

    def quote_health_insurance_parts(self, your_age: int, modified_agi: float,
                                     inflation_factor: float = 1.0,
                                     magi_by_return: dict = None) -> Tuple[float, float]:
        """
        Return ``(Medicare part, marketplace part)`` of the health insurance
        premium for the given MAGI WITHOUT mutating any running totals. The
        split matters for an age-gapped couple (one spouse on Medicare, the
        other on the marketplace): booking the whole quote by the primary's
        age alone put the younger spouse's marketplace cost in the Medicare
        total (and vice versa before the primary turned 65).

        ``modified_agi`` is THIS year's ACA MAGI for the household (AGI plus
        nontaxable Social Security); ``magi_by_return`` optionally gives its
        per-return split (``{"you": ..., "partner": ...}``) for an unmarried
        couple, whose two tax households are priced separately. Without it
        the total is split evenly (an explicit assumption for direct
        callers); the engine passes its tracked split.

        Medicare is priced per enrollee from the IRMAA MAGI of THEIR return
        two years earlier (``irmaa_magi_for_premium_year``: recorded history,
        prior-year seeds, explicit SSA-44 relief, or the current-year
        fallback), never from a household total split evenly. So the
        Medicare part of a provisional and a true-up quote in the same year
        is identical; only the marketplace part moves with current MAGI.

        Kept side-effect-free so it can be called for a provisional estimate
        (before withdrawals realize gains / Roth conversions add income) and then
        again for the true MAGI, without double-counting into the premium totals.

        Priced PER COVERED ADULT from each person's OWN age, because Medicare
        eligibility is individual. Branching on the primary's age alone meant an
        age-gapped couple lost the younger spouse's marketplace premium entirely
        the year the primary turned 65 (while still being billed TWO Medicare
        premiums, one of them for someone not yet eligible).

        The MAGI-driven figure above is PREMIUMS ONLY.
        cfg.HEALTHCARE_COSTS_BY_AGE is wired in two different ways because its
        bands mean two different things (see config.py's note):

          * pre-65, the 'early_retirement' band IS the full-price premium, so it
            drives calculate_aca_premium's unsubsidized ceiling. No floor is
            applied here -- flooring would override a legitimate subsidy and
            charge a low-income early retiree full price. With
            cfg.MODEL_ACA_AGE_RATED on, the band is NOT used: the marketplace
            cost is the age/household-rated premium plus out-of-pocket from
            quote_marketplace_cost (which also covers children at home).
          * 65+, the 'medicare_*' bands are premium PLUS care, and out-of-pocket
            is charged nowhere else in the engine, so the band acts as an ALL-IN
            floor. max() rather than sum() avoids double-counting the premium,
            and IRMAA still wins where it exceeds the band. The bands are for a
            couple: each Medicare adult is charged half the band for their OWN
            age (cfg.healthcare_cost_per_adult), so a single person pays one share.

        Covered adults = you plus a partner whenever there is one
        (cfg.has_partner), married or not: an unmarried partner needs coverage
        too.
        """
        owners = ["you"] + (["partner"] if cfg.has_partner() else [])
        ages = {"you": your_age, "partner": self.current_partner_age}
        n_adults = len(owners)
        by_return = self._quote_magi_by_return(modified_agi, magi_by_return)

        on_medicare = [o for o in owners if ages[o] >= cfg.MEDICARE_AGE]
        on_marketplace = n_adults - len(on_medicare)

        medicare_part = 0.0
        marketplace_part = 0.0
        if on_medicare:
            medicare = sum(
                cfg.calculate_medicare_irmaa(
                    self.irmaa_magi_for_premium_year(o, your_age, by_return[o]),
                    inflation_factor, enrollees=1,
                    status=self.return_status[o])
                for o in on_medicare)
            # All-in (premium + care) floor on the Medicare members only -- see
            # docstring. One per-adult share per Medicare member, each by their
            # own age, applied BEFORE a pre-65 spouse's marketplace cost is added
            # so that cost can't mask it.
            if getattr(cfg, "MODEL_HEALTHCARE_COST_FLOOR", False):
                all_in = sum(cfg.healthcare_cost_per_adult(ages[o], inflation_factor)
                             for o in on_medicare)
                medicare = max(medicare, all_in)
            medicare_part += medicare
        if self.employer_health_coverage:
            pass  # the working partner's employer plan covers the pre-Medicare household
        elif getattr(cfg, "MODEL_ACA_AGE_RATED", False):
            # Age/household-rated premium + out-of-pocket for the marketplace
            # members (pre-Medicare adults + children at home). See config.py.
            premium, oop = self.quote_marketplace_cost(
                your_age, [ages[o] for o in owners], modified_agi,
                inflation_factor, magi_by_return=by_return
            )
            marketplace_part += premium + oop
        elif on_marketplace and cfg.ACA_ENABLED:
            # Legacy flat band: calculate_aca_premium quotes a whole-household
            # premium against a family-of-four FPL, so charge the per-adult
            # share for whoever is still pre-Medicare. This compatibility
            # mode still prices an unmarried couple as one household; the
            # age-rated mode above is the per-tax-household model.
            household_aca = cfg.calculate_aca_premium(modified_agi) * inflation_factor
            marketplace_part += household_aca * (on_marketplace / n_adults)

        return medicare_part, marketplace_part

    def _marketplace_households(self, your_age: int, adult_ages, modified_agi: float,
                                magi_by_return: dict = None):
        """Marketplace tax households as ``[(aca_magi, adult_ages, kid_ages,
        household_size)]``: one for a married/single household, two for an
        unmarried couple (separate applications; children sit on the
        primary's return, the same allocation the tax code paths use).
        ``adult_ages`` are the covered adults' ages, primary first; a
        Medicare adult stays in their tax household's FPL size but is not a
        marketplace member."""
        kids = cfg.children_at_home_ages(your_age)
        if not self.two_returns or len(adult_ages) < 2:
            return [(float(modified_agi), list(adult_ages), kids,
                     len(adult_ages) + len(kids))]
        by_return = self._quote_magi_by_return(modified_agi, magi_by_return)
        return [
            (by_return["you"], [adult_ages[0]], kids, 1 + len(kids)),
            (by_return["partner"], [adult_ages[1]], [], 1),
        ]

    def quote_marketplace_cost(self, your_age: int, adult_ages, modified_agi: float,
                               inflation_factor: float = 1.0,
                               magi_by_return: dict = None) -> Tuple[float, float]:
        """
        Age-rated marketplace (premium, out-of-pocket) for this year, in the
        caller's healthcare-factor dollars. Side-effect-free; used by
        quote_health_insurance_cost when cfg.MODEL_ACA_AGE_RATED is on.

        Members = pre-Medicare adults among ``adult_ages`` + children at home
        (cfg.children_at_home_ages). Each tax household (one married, two for
        an unmarried couple) is priced on its own ACA MAGI -- AGI plus
        nontaxable Social Security -- and its own FPL household size (a
        Medicare spouse stays in it). The living base's SPEND_HEALTH line is
        netted against out-of-pocket for the members' share of everyone at
        home so it is not counted twice.
        """
        if not cfg.ACA_ENABLED:
            return 0.0, 0.0
        kids = cfg.children_at_home_ages(your_age)
        adults = [a for a in adult_ages if a < cfg.MEDICARE_AGE]
        members = adults + kids
        if not members:
            return 0.0, 0.0
        premium = 0.0
        for magi, hh_adults, hh_kids, household in self._marketplace_households(
                your_age, adult_ages, modified_agi, magi_by_return):
            pre = [a for a in hh_adults if a < cfg.MEDICARE_AGE]
            if not pre and not hh_kids:
                continue
            premium += cfg.aca_marketplace_premium(
                magi, pre, hh_kids, household, inflation_factor,
                years=self._years_from_today(your_age),
            )
        everyone = len(adult_ages) + len(kids)
        oop = cfg.aca_oop_annual(len(members), len(members) / everyone,
                                 inflation_factor, members)
        return premium, oop

    @staticmethod
    def _years_from_today(your_age: int) -> int:
        """Plan years from the first simulated year (premium growth is counted from it)."""
        return max(0, int(your_age) - int(cfg.YOUR_AGE))

    def marketplace_cliff(self, your_age: int, modified_agi: float,
                          inflation_factor: float = 1.0,
                          magi_by_return: dict = None):
        """(over the 400% FPL cliff?, credit lost) for this year's marketplace
        tax household(s), or None when nobody is on the marketplace (employer
        plan, Medicare, no age-rated model). ``modified_agi`` is ACA MAGI.
        An unmarried couple's two households are judged separately and the
        lost credits summed. Side-effect-free, same households and dollars
        as quote_marketplace_cost."""
        if (not cfg.ACA_ENABLED or not getattr(cfg, "MODEL_ACA_AGE_RATED", False)
                or self.employer_health_coverage):
            return None
        ages = [your_age] + ([self.current_partner_age] if cfg.has_partner() else [])
        kids = cfg.children_at_home_ages(your_age)
        adults = [a for a in ages if a < cfg.MEDICARE_AGE]
        if not adults and not kids:
            return None
        over = False
        lost = 0.0
        for magi, hh_adults, hh_kids, household in self._marketplace_households(
                your_age, ages, modified_agi, magi_by_return):
            pre = [a for a in hh_adults if a < cfg.MEDICARE_AGE]
            if not pre and not hh_kids:
                continue
            hh_over, hh_lost = cfg.aca_marketplace_cliff(
                magi, pre, hh_kids, household, inflation_factor,
                years=self._years_from_today(your_age),
            )
            over = over or hh_over
            lost += hh_lost
        return over, lost

    def calculate_health_insurance_cost(self, your_age: int, modified_agi: float,
                                         inflation_factor: float = 1.0,
                                         magi_by_return: dict = None) -> float:
        """
        Calculate health insurance cost (ACA or Medicare with IRMAA) and record
        it into the running premium totals.

        ``modified_agi`` is this year's ACA MAGI; Medicare IRMAA inside the
        quote reads each return's MAGI from two years prior (see
        quote_health_insurance_cost).
        """
        medicare, marketplace = self.quote_health_insurance_parts(
            your_age, modified_agi, inflation_factor, magi_by_return=magi_by_return)
        self.total_medicare_premiums += medicare
        self.total_aca_premiums += marketplace
        return medicare + marketplace

    def withdraw_529_for_college(self, your_age: int, inflation_factor: float = 1.0) -> float:
        """
        Withdraw from each child's 529 for that child's college bill this year
        (tax-free), up to the 529's balance.

        Returns:
            Amount withdrawn from 529 accounts to cover college expenses
        """
        college_expenses = cfg.calculate_college_expenses(your_age)
        total_withdrawn = 0
        for child, expense in college_expenses.items():
            account = self.accounts.get(f"{child}_529") if child != "total" else None
            if expense > 0 and account is not None:
                withdraw_amount = min(expense * inflation_factor, account.balance)
                account.balance -= withdraw_amount
                total_withdrawn += withdraw_amount
        return total_withdrawn

    # ------------------------------------------------------------------
    # Lifecycle big-purchase helpers (car purchase, housing timeline)
    # ------------------------------------------------------------------
    def owns_home(self) -> bool:
        """Whether the household owns its home now (else it rents). The rule of
        ``cfg.is_renter``: a home value or a mortgage payment means owning."""
        return self.home_value > 0 or self.mortgage_annual > 0

    def has_mortgage_for_age(self, your_age: int) -> bool:
        """
        Whether a mortgage payment is still owed at ``your_age``.

        Without a housing timeline this defers to config (``cfg.has_mortgage``)
        so behavior is byte-identical to before. With one, it reads the engine's
        mortgage state, which apply_housing_events() may have switched to a new
        loan (new payoff age) or ended by a sale.
        """
        if not _housing_timeline_on():
            return cfg.has_mortgage(your_age)
        return your_age < self.mortgage_payoff_age

    def mortgage_expense_for_age(self, your_age: int) -> float:
        """
        Annual housing loan outflow owed at ``your_age`` (0 once paid off).

        Without a housing timeline this uses config (byte-identical). With one
        it uses engine state, so the payment amount and payoff timing reflect
        every purchase and sale so far.

        When extra principal is configured, two things change -- and both are
        required for a prepayment sweep to be meaningful:

          * the TRACKED BALANCE becomes authoritative for "is there still a
            loan?". Both fallbacks above decide that from a config SCHEDULE (an
            age), which cannot know the balance was retired early -- so without
            this the engine would keep billing a paid-off mortgage and
            prepayment would look like pure cost with no benefit.
          * the extra principal is added to the outflow, so it costs real cash.

        Gated on ``extra_mortgage_payment_enabled()`` so the default path is
        untouched.
        """
        extra_on = (hasattr(cfg, "extra_mortgage_payment_enabled")
                    and cfg.extra_mortgage_payment_enabled())
        timeline = _housing_timeline_on()

        if extra_on and getattr(cfg, "TRACK_HOME_EQUITY_PAYDOWN", False):
            if self.mortgage_balance <= 0:
                return 0.0
            # Never bill more principal than the loan can absorb this year. The
            # cap must account for the scheduled payments too, not just the
            # opening balance -- in the payoff year the schedule alone may
            # retire the loan, and billing the full extra on top would spend
            # cash against principal that is already gone. The extra is entered
            # in today's dollars and paid in dollars of the year.
            cpi = cfg.cpi_index(your_age)
            _, extra = self._amortize_year_capped(
                cfg.extra_mortgage_payment_for_age(your_age) * cpi)
            return self.scheduled_mortgage_real(your_age) + extra / cpi

        if not timeline:
            return self.scheduled_mortgage_real(your_age) if cfg.has_mortgage(your_age) else 0.0
        return self.scheduled_mortgage_real(your_age) if your_age < self.mortgage_payoff_age else 0.0

    def scheduled_mortgage_real(self, your_age: int) -> float:
        """The scheduled all-in payment at ``your_age`` in today's dollars:
        escrow flat, the fixed P&I deflated since the loan began
        (cfg.mortgage_real_annual). Without a housing timeline that is config's
        loan; with one, the loan the engine holds now."""
        if not _housing_timeline_on():
            return cfg.mortgage_real_annual(cfg.MORTGAGE_ANNUAL, cfg.HOME_VALUE, your_age)
        return cfg.mortgage_real_annual(self.mortgage_annual, self.home_value, your_age,
                                        self._mortgage_origin_age, self.home_carrying_pct)

    def housing_expense_for_age(self, your_age: int) -> float:
        """
        Housing outflow at ``your_age``: rent while renting; for an owner the
        mortgage outflow while one is owed, else property tax + insurance on the
        home currently held (``self.home_value``). Engine twin of
        ``cfg.housing_annual``. The all-in payment already includes escrow, so
        the carrying cost is only added once no payment is owed.
        """
        if not self.owns_home():
            return self.rent_monthly * 12.0
        mortgage = self.mortgage_expense_for_age(your_age)
        if mortgage > 0:
            return mortgage
        return mortgage + cfg.home_carrying_cost_annual(self.home_value, self.home_carrying_pct)

    def pay_lump_sum(self, amount: float, your_age: float) -> Tuple[float, float]:
        """
        Fund a one-time cash outflow (e.g. a car purchase) from the portfolio in
        the standard tax-efficient order, grossing up for any taxes/penalties.

        Returns (gross_withdrawn, taxes_and_penalties_paid). A no-op for amount<=0.
        """
        if amount <= 0:
            return 0.0, 0.0
        return self.withdraw_tax_efficient(amount, is_medical=False, your_age=your_age)

    def apply_housing_events(self, your_age: int) -> bool:
        """
        Apply the housing timeline's events at ``your_age`` (cfg.housing_events:
        HOME_EVENTS plus the legacy single house move), each once. Returns True
        if any fired. Runs before the year's expenses so that year already pays
        the new housing cost.

        Each event:
          1. sells the home if one is owned (_sell_home): net proceeds = value -
             remaining principal - selling costs - any backstop draw still
             outstanding against it - tax on the gain above the exclusion,
             into cash;
          2. then either buys (_buy_home): down payment (price - loan) + costs
             from the portfolio, and the new loan, value and accessible equity
             replace the old; or starts renting (_start_renting): costs from the
             portfolio, no home, the new rent from now on.
        """
        if not _housing_timeline_on():
            return False
        if self._home_events is None:
            self._home_events = cfg.housing_events()
        # Income this event recognizes (home-sale gain, draws funding a
        # purchase) belongs to THIS year. The retirement loops call here
        # before simulate_retirement_year resets yearly income, which used
        # to wipe the gain out of that year's ACA MAGI and the IRMAA
        # history; capture the delta as pending so the reset for this age
        # restores it. In accumulation years (reset already done) the
        # pending entry simply goes stale and is dropped next reset.
        _before = (self.year_ordinary_income, self.year_state_exempt_income,
                   self.year_investment_income, self.year_partner_income,
                   self.year_partner_state_exempt, self.year_partner_investment)
        fired = False
        for i, event in enumerate(self._home_events):
            if event["age"] != your_age or i in self._home_events_done:
                continue
            self._home_events_done.add(i)
            if self.owns_home():
                self._sell_home(your_age, event["selling_cost_pct"])
            if event["action"] == cfg.HOME_SELL_RENT:
                self._start_renting(your_age, event)
            else:
                self._buy_home(your_age, event)
            fired = True
        if fired:
            self.house_moved = True
            _after = (self.year_ordinary_income, self.year_state_exempt_income,
                      self.year_investment_income, self.year_partner_income,
                      self.year_partner_state_exempt, self.year_partner_investment)
            _delta = [a - b for a, b in zip(_after, _before)]
            if any(_delta):
                self._pending_housing_income = {
                    "age": int(your_age), "ordinary": _delta[0],
                    "state_exempt": _delta[1], "investment": _delta[2],
                    "partner_income": _delta[3],
                    "partner_state_exempt": _delta[4],
                    "partner_investment": _delta[5],
                }
        return fired

    # The single-move name, kept for callers and tests that predate the timeline.
    maybe_execute_house_move = apply_housing_events

    def _sell_home(self, your_age: int, selling_cost_pct: float) -> None:
        """Sell the home held now; net proceeds land in cash."""
        # Prefer the TRACKED loan balance: it is anchored to the balance the user
        # entered and amortized forward, whereas the fallback estimator has to
        # reconstruct principal from the payment — and that payment is all-in (it
        # bundles property tax + insurance), which overstates the outstanding
        # principal and so understated sale proceeds (~$61k on the packaged
        # profile). Fall back to the estimator when paydown tracking is off.
        # Everything below is today's dollars at ``your_age``: the nominal loan
        # balance is deflated (real_mortgage_balance).
        cpi = cfg.cpi_index(your_age)
        if getattr(cfg, "TRACK_HOME_EQUITY_PAYDOWN", False):
            remaining_principal = self.real_mortgage_balance(your_age)
        else:
            # The payment is in dollars of the loan's first year; the estimate
            # is nominal, then deflated to today's dollars.
            months_remaining = max(0, (self.mortgage_payoff_age - your_age) * 12)
            remaining_principal = cfg.estimate_remaining_mortgage_principal(
                self.mortgage_monthly, months_remaining
            ) * cfg.cpi_index(self._mortgage_origin_age) / cpi
        selling_costs = self.home_value * selling_cost_pct
        # Equity already collected through the backstop is settled out of the
        # proceeds: that money was spent once, so paying the full proceeds
        # again would collect the same equity twice. The reserve is zeroed
        # before any payment below (or the down payment on the next home) can
        # draw on the home that was just sold. ``home_equity_used`` keeps the
        # lifetime total for reporting; only the outstanding draw settles.
        outstanding = max(0.0, getattr(self, "home_equity_outstanding", 0.0))
        self.home_equity_outstanding = 0.0
        self.home_equity = 0.0
        net_proceeds = (max(0.0, self.home_value - remaining_principal
                            - selling_costs) - outstanding)
        # Main-home gain above the exclusion ($250k per owner, $500k joint) is a
        # long-term capital gain. Paid from the proceeds, any rest from savings.
        # Tax law fixes the basis and the exclusion in nominal dollars (neither
        # is indexed), so in today's dollars both shrink with inflation and a
        # home held flat in real terms still shows the inflation as a gain.
        basis = self.home_value if self.home_cost_basis is None else self.home_cost_basis / cpi
        taxable_gain = self.home_value - selling_costs - basis - cfg.home_sale_exclusion() / cpi
        tax = self._tax_home_sale_gain(taxable_gain) if taxable_gain > 0 else 0.0
        self._deposit_cash(max(0.0, net_proceeds - tax))
        if tax > net_proceeds:
            # Also covers proceeds too small to settle the outstanding draw.
            self.pay_lump_sum(tax - net_proceeds, your_age)

    def _tax_home_sale_gain(self, gain: float) -> float:
        """Tax on the taxable part of a home-sale gain, stacked on this year's
        income: the same pieces as a taxable-account sale in _withdraw_single_pass
        (federal LTCG by filing status, state as ordinary income less any state
        capital-gains exclusion, NIIT), on the owner's return. Unmarried
        co-owners (two returns) each report half."""
        if gain <= 0:
            return 0.0
        shares = [("you", gain / 2.0), ("partner", gain / 2.0)] if self.two_returns else [("you", gain)]
        total = 0.0
        for ret, part in shares:
            owner = "partner" if ret == "partner" else "you"
            federal, niit = self._marginal_federal(owner, gains=part)
            # Whole-year state figure, so a loss carryforward shelters a home
            # gain the same way it shelters a brokerage gain.
            state = self._marginal_state_capital(ret, part)
            self.year_investment_income += part
            if ret == "partner":
                self.year_partner_investment += part
            self.total_niit_paid += niit
            self.total_state_taxes_paid += state
            total += federal + state + niit
        self.total_taxes_paid += total
        return total

    def _buy_home(self, your_age: int, event: dict) -> None:
        """Buy ``event``'s home: down payment + costs from the portfolio (after
        any sale proceeds landed, so cash is used first), then switch the loan,
        value and accessible-equity reserve to it."""
        down_payment = max(0.0, event["price"] - event["loan"])
        self.pay_lump_sum(down_payment + event["costs"], your_age)
        # The price and loan are today's dollars; the purchase happens in
        # dollars of this year (cfg.cpi_index), which is what the basis and the
        # fixed-rate loan are then fixed in.
        cpi = cfg.cpi_index(your_age)
        self.home_value = float(event["price"])
        self.home_cost_basis = self.home_value * cpi
        self.home_carrying_pct = event.get("carrying_pct")
        self.mortgage_monthly = float(event["monthly"])
        self.mortgage_annual = float(event["monthly"]) * 12.0
        self.mortgage_payoff_age = your_age + event["years"]
        self._mortgage_origin_age = your_age
        self.home_equity = down_payment * cfg.HOME_EQUITY_ACCESSIBLE_PCT
        # A draw against a previous home was settled at its sale; it does
        # not net against this home's reserve.
        self.home_equity_outstanding = 0.0
        self.rent_monthly = 0.0
        # Re-anchor the amortization schedule on the NEW loan so equity starts
        # rebuilding from the down payment at this age.
        self.mortgage_balance = float(event["loan"]) * cpi
        self._mortgage_rate = event["rate"]          # the new loan's own rate
        self._mortgage_pi = _level_payment(
            self.mortgage_balance, self._mortgage_rate, event["years"],
        )

    def _start_renting(self, your_age: int, event: dict) -> None:
        """Rent from now on: moving costs from the portfolio, no home or loan."""
        self.pay_lump_sum(event["costs"], your_age)
        self.home_value = self.home_cost_basis = 0.0
        self.home_carrying_pct = None
        self.mortgage_monthly = self.mortgage_annual = 0.0
        self.mortgage_payoff_age = your_age
        self.mortgage_balance = self._mortgage_pi = 0.0
        self.home_equity = 0.0
        self.home_equity_outstanding = 0.0
        self.rent_monthly = float(event["rent"])

    def _deposit_cash(self, amount: float) -> None:
        """Deposit a lump sum of liquid cash into the portfolio (into 'your_cash'
        if present, else the first CASH account, else create one)."""
        if amount <= 0:
            return
        if 'your_cash' in self.accounts:
            self.accounts['your_cash'].balance += amount
            return
        for account in self.accounts.values():
            if account.account_type == AccountType.CASH:
                account.balance += amount
                return
        self.add_account(Account("house_sale_cash", AccountType.CASH, amount, "you"))

    def _deposit_taxable(self, amount: float) -> None:
        """Reinvest a lump sum into a taxable brokerage account (into
        'your_brokerage' if present, else the first TAXABLE account, else create
        one). Uses ``contribute`` so cost basis is tracked (the reinvested
        after-tax dollars are the basis; only future growth is taxable)."""
        if amount <= 0:
            return
        if 'your_brokerage' in self.accounts:
            self.contribute('your_brokerage', amount)
            return
        for name, account in self.accounts.items():
            if account.account_type == AccountType.TAXABLE:
                self.contribute(name, amount)
                return
        self.add_account(Account("reinvest_brokerage", AccountType.TAXABLE, 0.0, "you"))
        self.contribute("reinvest_brokerage", amount)


def partner_age_at_retirement(retirement_age: float) -> float:
    """The partner's age in the year you reach ``retirement_age``."""
    return retirement_age - (cfg.YOUR_AGE - cfg.PARTNER_AGE)


def create_initial_portfolio() -> AccountPortfolio:
    """Create portfolio with current account balances."""
    portfolio = AccountPortfolio()
    portfolio.add_account(Account("your_401k", AccountType.TRADITIONAL_401K, cfg.YOUR_401K, "you"))
    portfolio.add_account(Account(
        "your_roth_ira", AccountType.ROTH_IRA, cfg.YOUR_ROTH_IRA, "you",
        roth_contribution_basis=getattr(cfg, "YOUR_ROTH_IRA_CONTRIBUTION_BASIS", None),
        first_roth_tax_year=getattr(cfg, "YOUR_FIRST_ROTH_IRA_TAX_YEAR", None),
        past_roth_conversions=getattr(cfg, "YOUR_PAST_ROTH_CONVERSIONS", None)))
    # A $0 designated Roth with recorded history still gets its account, so
    # the basis / first-year clock the user entered is not dropped before
    # the first catch-up or mega-backdoor dollar lands there.
    if (getattr(cfg, "YOUR_ROTH_401K", 0)
            or getattr(cfg, "YOUR_ROTH_401K_BASIS", None) is not None
            or getattr(cfg, "YOUR_FIRST_ROTH_401K_TAX_YEAR", None) is not None):
        portfolio.add_account(Account(
            "your_roth_401k", AccountType.ROTH_401K, cfg.YOUR_ROTH_401K, "you",
            roth_contribution_basis=getattr(cfg, "YOUR_ROTH_401K_BASIS", None),
            first_roth_tax_year=getattr(cfg, "YOUR_FIRST_ROTH_401K_TAX_YEAR", None)))
    portfolio.add_account(Account(
        "your_trad_ira", AccountType.TRADITIONAL_IRA, cfg.YOUR_TRADITIONAL_IRA, "you",
        traditional_basis=float(getattr(cfg, "YOUR_TRADITIONAL_IRA_BASIS", 0) or 0)))
    portfolio.add_account(Account("your_hsa", AccountType.HSA, cfg.YOUR_HSA, "you"))
    portfolio.add_account(Account(
        "your_brokerage", AccountType.TAXABLE, cfg.YOUR_BROKERAGE, "you",
        cost_basis=getattr(cfg, "YOUR_BROKERAGE_COST_BASIS", None)))
    portfolio.add_account(Account("your_cash", AccountType.CASH, cfg.YOUR_CASH, "you"))
    # A single household has no partner accounts, so stray partner balances
    # (an old profile, a preset's sample numbers) can't count as savings.
    if cfg.has_partner():
        portfolio.add_account(Account("partner_401k", AccountType.TRADITIONAL_401K, cfg.PARTNER_401K, "partner"))
        portfolio.add_account(Account(
            "partner_roth_ira", AccountType.ROTH_IRA, cfg.PARTNER_ROTH_IRA, "partner",
            roth_contribution_basis=getattr(
                cfg, "PARTNER_ROTH_IRA_CONTRIBUTION_BASIS", None),
            first_roth_tax_year=getattr(cfg, "PARTNER_FIRST_ROTH_IRA_TAX_YEAR", None),
            past_roth_conversions=getattr(
                cfg, "PARTNER_PAST_ROTH_CONVERSIONS", None)))
        if (getattr(cfg, "PARTNER_ROTH_401K", 0)
                or getattr(cfg, "PARTNER_ROTH_401K_BASIS", None) is not None
                or getattr(cfg, "PARTNER_FIRST_ROTH_401K_TAX_YEAR", None) is not None):
            portfolio.add_account(Account(
                "partner_roth_401k", AccountType.ROTH_401K, cfg.PARTNER_ROTH_401K,
                "partner",
                roth_contribution_basis=getattr(cfg, "PARTNER_ROTH_401K_BASIS", None),
                first_roth_tax_year=getattr(
                    cfg, "PARTNER_FIRST_ROTH_401K_TAX_YEAR", None)))
        if getattr(cfg, "PARTNER_TRADITIONAL_IRA", 0):
            portfolio.add_account(Account(
                "partner_trad_ira", AccountType.TRADITIONAL_IRA,
                cfg.PARTNER_TRADITIONAL_IRA, "partner",
                traditional_basis=float(
                    getattr(cfg, "PARTNER_TRADITIONAL_IRA_BASIS", 0) or 0)))
        portfolio.add_account(Account(
            "partner_brokerage", AccountType.TAXABLE, cfg.PARTNER_BROKERAGE, "partner",
            cost_basis=getattr(cfg, "PARTNER_BROKERAGE_COST_BASIS", None)))
        portfolio.add_account(Account("partner_cash", AccountType.CASH, cfg.PARTNER_CASH, "partner"))
    # One 529 per child (starts at $0, funded from birth when college funding is on)
    for i in range(1, len(cfg.CHILDREN) + 1):
        portfolio.add_account(Account(f"child{i}_529", AccountType.COLLEGE_529, 0, f"child{i}"))
    return portfolio


def _contribute_529s(portfolio: AccountPortfolio, amounts) -> None:
    """Deposit this year's 529 saving into each child's own account."""
    for i, amount in enumerate(amounts, 1):
        if amount > 0:
            portfolio.contribute(f"child{i}_529", amount)


def _your_comp_for_age(your_age: int) -> Dict[str, Optional[float]]:
    """The primary's comp-table row for ``your_age``: base, wages (total_comp),
    the Manual-mode ``saved`` figure and the optional explicit ``after_tax``.

    Ages not in the table are projected from the LAST row (not a hard-coded
    age) by YOUR_SALARY_GROWTH_RATE, so custom tables of any age range work.
    All zero when the table is empty.
    """
    table = cfg.YOUR_COMPENSATION_BY_AGE
    if not table:
        return {"base": 0.0, "wages": 0.0, "saved": 0.0, "after_tax": None}
    if your_age in table:
        row, growth = table[your_age], 1.0
    else:
        last_age = max(table.keys())
        row = table[last_age]
        growth = (1 + cfg.YOUR_SALARY_GROWTH_RATE) ** (your_age - last_age)
    base = float(row.get("base", 0.0) or 0.0)
    wages = row.get("total_comp")
    if wages is None:
        wages = base + float(row.get("bonus", 0.0) or 0.0) + float(row.get("rsu_gross", 0.0) or 0.0)
    after_tax = row.get("after_tax")
    return {"base": base * growth, "wages": float(wages) * growth,
            "saved": float(row.get("saved", 0.0) or 0.0) * growth,
            "after_tax": None if after_tax is None else float(after_tax) * growth}


def _partner_wages_for_age(your_age: int) -> Tuple[float, float]:
    """The partner's (base, wages) in the year you are ``your_age``:
    PARTNER_SALARY (+ bonus + RSU for wages) grown at PARTNER_SALARY_GROWTH_RATE."""
    growth = (1 + cfg.PARTNER_SALARY_GROWTH_RATE) ** (your_age - cfg.YOUR_AGE)
    base = float(cfg.PARTNER_SALARY) * growth
    wages = (float(cfg.PARTNER_SALARY)
             + float(getattr(cfg, "PARTNER_BONUS_AMOUNT", 0.0) or 0.0)
             + float(getattr(cfg, "PARTNER_RSU_AMOUNT", 0.0) or 0.0)) * growth
    return base, wages


def _partner_works_at(your_age: int, retirement_age=None) -> bool:
    """Does the partner earn in the year you are ``your_age``? Their own
    PARTNER_RETIREMENT_AGE when set, else they stop with you
    (``retirement_age``; None = you still work). The rule of
    run_detailed_simulation's _partner_working_at."""
    if not cfg.has_partner():
        return False
    pra = getattr(cfg, "PARTNER_RETIREMENT_AGE", None)
    if pra is None:
        return retirement_age is None or your_age < retirement_age
    return (your_age - (cfg.YOUR_AGE - cfg.PARTNER_AGE)) < int(pra)


def _ss_wages(person: str, your_age: int, retirement_age=None) -> float:
    """Wages the earnings test counts for ``person`` in the year you are
    ``your_age`` (0 once they have stopped work)."""
    if person == "you":
        if retirement_age is not None and your_age >= retirement_age:
            return 0.0
        return _your_comp_for_age(your_age)["wages"]
    return _partner_wages_for_age(your_age)[1] if _partner_works_at(your_age, retirement_age) else 0.0


def social_security_for_year(your_age: int, retirement_age=None,
                             partner_working: Optional[bool] = None,
                             cache: Optional[dict] = None) -> Dict[str, float]:
    """The household's Social Security this year after the earnings test
    (today's dollars): ``{"total", "withheld", "you", "partner"}``.

    Before their own full retirement age (cfg.ss_fra, by birth year) a
    claimant who still earns wages has part or all of the benefit withheld
    (cfg.ss_earnings_test_withholding, each person on their own wages and
    their own benefit plus any spousal top-up they receive; a worker's
    excess earnings also withholding a spouse's top-up on their record is
    not modeled). From full retirement age each component is recomputed
    as if it had started later by the months withheld from THAT component
    (SSA's adjustment of the reduction factor): the own benefit by
    ss_claim_factor, the spousal top-up by ss_spousal_factor from the age
    the top-up started. Scaling the whole check by the own-benefit ratio
    (the old route) over-credited a top-up that started late or was never
    withheld. Months are fractional (withheld dollars over the monthly
    component), an approximation of SSA's whole months, and withheld
    dollars are allocated across components pro-rata.

    ``retirement_age`` is the age you stop work (None = you work this year and
    every year before). The partner works by ``_partner_works_at``;
    ``partner_working`` overrides that for this year only. ``cache`` (a dict
    kept for one simulated path) remembers each person's months withheld, which
    no longer change once they reach full retirement age.
    """
    import math
    claim = cfg.SS_CLAIM_AGE
    components = cfg.social_security_components_by_person(your_age, claim)
    out = {"you": float(components["you"]["total"]),
           "partner": float(components["partner"]["total"]), "withheld": 0.0}
    if getattr(cfg, "SS_EARNINGS_TEST_ENABLED", False) and (out["you"] > 0 or out["partner"] > 0):
        gap = cfg.YOUR_AGE - cfg.PARTNER_AGE
        claims = {"you": cfg._clamp_claim_age(claim),
                  "partner": cfg._clamp_claim_age(
                      getattr(cfg, "PARTNER_SS_CLAIM_AGE", None) or claim)}
        topup_starts = {"you": max(claims["you"], claims["partner"] + gap),
                        "partner": max(claims["partner"], claims["you"] - gap)}
        for person, offset in (("you", 0), ("partner", gap)):
            benefit = out[person]
            person_age = your_age - offset
            person_claim = claims[person]
            fra = cfg.ss_fra(person)
            if benefit <= 0 or person_claim >= fra:
                continue
            if person_age < math.ceil(fra):
                if person == "partner" and partner_working is not None:
                    wages = _partner_wages_for_age(your_age)[1] if partner_working else 0.0
                else:
                    wages = _ss_wages(person, your_age, retirement_age)
                withheld = cfg.ss_earnings_test_withholding(
                    benefit, wages, person_age, fra=fra)
                out[person] -= withheld
                out["withheld"] += withheld
                continue
            # From full retirement age: credit back, per component, the
            # months withheld from it before FRA.
            key = (person, retirement_age)
            months = None if cache is None else cache.get(key)
            if not isinstance(months, dict):
                months = {"own": 0.0, "spousal": 0.0}
                first = int(math.ceil(person_claim)) + offset
                for age_then in range(first, int(math.ceil(fra)) + offset):
                    then = cfg.social_security_components_by_person(age_then, claim)[person]
                    if then["total"] <= 0:
                        continue
                    held = cfg.ss_earnings_test_withholding(
                        then["total"], _ss_wages(person, age_then, retirement_age),
                        age_then - offset, fra=fra)
                    if held <= 0:
                        continue
                    for comp in ("own", "spousal"):
                        if then[comp] > 0:
                            held_comp = held * then[comp] / then["total"]
                            months[comp] += 12.0 * held_comp / then[comp]
                if cache is not None:
                    cache[key] = months
            credited = components[person]["survivor"]
            if components[person]["own"] > 0:
                start = min(float(fra), person_claim + months["own"] / 12.0)
                credited += (components[person]["own"]
                             * cfg.ss_claim_factor(start, fra)
                             / cfg.ss_claim_factor(person_claim, fra))
            if components[person]["spousal"] > 0:
                top_start = topup_starts[person]
                start = min(float(fra), top_start + months["spousal"] / 12.0)
                base_factor = cfg.ss_spousal_factor(top_start, fra)
                credited += (components[person]["spousal"]
                             * cfg.ss_spousal_factor(start, fra) / base_factor
                             if base_factor > 0 else components[person]["spousal"])
            out[person] = credited
    out["total"] = out["you"] + out["partner"]
    return out


def _contribution_for_year(desired: float, limit_now: float, limit_year: float) -> float:
    """This year's contribution for an account whose set amount is ``desired``
    (an amount in today's dollars, set against today's age limit ``limit_now``).

    A set amount below today's limit is a deliberate amount: it stays flat and is
    only held down to the year's own limit. An amount AT today's limit means "the
    max" (Auto-allocate, a Max out click, a typed-in limit), so it follows the
    limit as the person ages and the 50+, 60-63 (401(k)) and 55+ (HSA) catch-ups
    apply from the year they start. Pay caps are applied by the caller."""
    if limit_now > 0 and desired >= limit_now:
        return float(limit_year)
    return max(0.0, min(float(desired), float(limit_year)))


def working_year_cashflow(your_age: int, partner_working: bool = True,
                          you_working: bool = True) -> Dict[str, Any]:
    """One working year's pay, pre-tax savings, taxes and take-home.

    Deterministic (no portfolio, no random draws), so the engine and the UI's
    per-year charts read the same numbers: simulate_accumulation_year and a
    partner who keeps working after you retire (_simulate_partner_working_year)
    use it for their cash flow; utils.sim_runner uses it for the tax and
    savings charts.

    * Your wages = the comp-table row's total_comp (base + bonus + RSU); your
      other income = YOUR_OTHER_INCOME (no FICA, while you work).
    * Partner wages = PARTNER_SALARY + PARTNER_BONUS_AMOUNT + PARTNER_RSU_AMOUNT,
      grown at PARTNER_SALARY_GROWTH_RATE; plus PARTNER_OTHER_INCOME.
    * 401(k)/HSA deferrals are capped at the IRS limits and at the pay itself.
      The HSA limit covers your deferral plus your employer's deposit
      (YOUR_HSA_MATCH, flat in today's dollars); the deposit is extra
      compensation, not paid from take-home (``your_hsa_employer``).
      Each employer match is dollar for dollar on the deferral, up to the match
      % of base pay -- contributing less than the match % earns less match.
    * Taxes: cfg.working_year_taxes (federal by filing status, the state's
      table, FICA per earner; two returns for an unmarried couple).
    * The partner's Roth IRA is limited by earned income and the IRA limit, with
      no income phase-out: above the direct-Roth range it is a backdoor Roth, as
      for you (YOUR_BACKDOOR_ROTH).
    * A comp row that sets ``after_tax`` overrides your computed take-home
      (older profiles); the tax totals reported for that year are scaled to it.

    Pass ``you_working=False`` for a year you're retired but your partner still
    works, ``partner_working=False`` for a year they've stopped.
    """
    years_from_start = your_age - cfg.YOUR_AGE
    current_year = cfg.CURRENT_YEAR + years_from_start
    partner_age = your_age - (cfg.YOUR_AGE - cfg.PARTNER_AGE)

    # ----- You -----------------------------------------------------------
    comp = (_your_comp_for_age(your_age) if you_working
            else {"base": 0.0, "wages": 0.0, "saved": 0.0, "after_tax": None})
    base_salary = comp["base"]
    your_wages = comp["wages"]
    your_other = float(getattr(cfg, "YOUR_OTHER_INCOME", 0.0) or 0.0) if you_working else 0.0
    your_401k = your_match = your_after_tax_401k = your_hsa = your_roth = 0.0
    your_hsa_employer = 0.0
    your_401k_roth = partner_401k_roth = 0.0
    if you_working:
        limit_401k = cfg.get_401k_limit(your_age, current_year)
        desired = float(getattr(cfg, "YOUR_401K_CONTRIBUTION", limit_401k))
        your_401k = max(0.0, min(_contribution_for_year(
            desired, cfg.get_401k_limit(cfg.YOUR_AGE, cfg.CURRENT_YEAR), limit_401k), your_wages))
        your_match = min(your_401k, base_salary * cfg.YOUR_401K_MATCH_PCT)
        # SECURE 2.0: a high earner's catch-up goes in as Roth (after tax).
        your_401k_roth = cfg.roth_catchup_amount(
            your_401k, your_age, current_year, _your_comp_for_age(your_age - 1)["wages"])
        # Mega backdoor Roth: after-tax 401(k) up to the 415(c) total-additions
        # room left after the deferral and the match (see simulate_accumulation_year).
        after_tax_pct = float(getattr(cfg, "YOUR_AFTER_TAX_401K_PCT", 0.0) or 0.0)
        if after_tax_pct > 0:
            room = max(0.0, cfg.get_401k_total_limit(your_age, current_year)
                       - your_401k - your_match)
            your_after_tax_401k = min(after_tax_pct * base_salary, room)
        hsa_limit = cfg.get_hsa_limit(your_age, current_year, is_family=cfg.hsa_is_family())
        desired = float(getattr(cfg, "YOUR_HSA_CONTRIBUTION", hsa_limit))
        hsa_now = cfg.get_hsa_limit(cfg.YOUR_AGE, cfg.CURRENT_YEAR, is_family=cfg.hsa_is_family())
        # The IRS limit covers your deferral AND your employer's deposit, so the
        # employer's amount (a flat amount in today's dollars, YOUR_HSA_MATCH) comes
        # off the room for yours. A set amount at today's room still means "the max".
        employer = max(0.0, float(getattr(cfg, "YOUR_HSA_MATCH", 0.0) or 0.0))
        your_hsa_employer = min(employer, hsa_limit)
        your_hsa = max(0.0, min(_contribution_for_year(
            desired, max(0.0, hsa_now - employer), hsa_limit - your_hsa_employer),
            your_wages - your_401k))
        ira_limit = cfg.get_ira_limit(your_age, current_year)
        your_roth = max(0.0, _contribution_for_year(
            float(getattr(cfg, "YOUR_BACKDOOR_ROTH", ira_limit)),
            cfg.get_ira_limit(cfg.YOUR_AGE, cfg.CURRENT_YEAR), ira_limit))

    # ----- Partner -------------------------------------------------------
    partner_base = partner_wages = partner_other = 0.0
    partner_401k = partner_match = 0.0
    if partner_working:
        partner_base, partner_wages = _partner_wages_for_age(your_age)
        partner_other = float(getattr(cfg, "PARTNER_OTHER_INCOME", 0.0) or 0.0)
        limit_401k = cfg.get_401k_limit(partner_age, current_year)
        desired = float(getattr(cfg, "PARTNER_401K_CONTRIBUTION", limit_401k))
        partner_401k = max(0.0, min(_contribution_for_year(
            desired, cfg.get_401k_limit(cfg.PARTNER_AGE, cfg.CURRENT_YEAR), limit_401k), partner_wages))
        partner_match = min(partner_401k, partner_base
                            * float(getattr(cfg, "PARTNER_401K_MATCH_PCT", 0.0) or 0.0))
        partner_401k_roth = cfg.roth_catchup_amount(
            partner_401k, partner_age, current_year, _partner_wages_for_age(your_age - 1)[1])

    # Pensions pay from each owner's start age, working or not. This cashflow
    # carries pensions only in a year you work (in a year you are retired the
    # retirement path collects both, even if your partner still works, so a
    # pension is never counted twice or lost). The taxable part is ordinary
    # income (state
    # retirement exclusion, no FICA); the untaxed part is plain cash.
    _pensions = cfg.pension_by_person(your_age)
    your_pension = _pensions["you"] if you_working else {"gross": 0.0, "taxable": 0.0}
    partner_pension = (_pensions["partner"] if you_working
                       else {"gross": 0.0, "taxable": 0.0})

    # Social Security claimed while you still work. Benefits start at the claim
    # age whether or not you have retired (the retirement path only adds them in
    # retirement years, so an early claim used to pay the reduced amount from
    # retirement on, never before). The earnings test applies: before full
    # retirement age part of each earner's benefit is withheld, and it comes
    # back as a higher benefit after (social_security_for_year). The taxable part
    # (provisional-income rule) is taxed as ordinary income without FICA; the
    # rest is tax-free cash.
    ss_total = ss_taxable = ss_withheld = 0.0
    ss_by_person = {"you": 0.0, "partner": 0.0}
    ss_taxable_by_person = {"you": 0.0, "partner": 0.0}
    if you_working and getattr(cfg, "INCLUDE_SOCIAL_SECURITY", False):
        ss_year = social_security_for_year(your_age, None, partner_working=partner_working)
        ss_total, ss_withheld = float(ss_year["total"]), float(ss_year["withheld"])
        ss_by_person = {"you": float(ss_year["you"]),
                        "partner": float(ss_year["partner"])}
        if ss_total > 0:
            if cfg.files_two_returns():
                # Unmarried couple: each person's benefit is taxed on
                # their OWN return, against their own other AGI and
                # filing status. (The old route taxed the household
                # total on the primary's return and gave the partner's
                # return none of it.)
                other_agi = {
                    "you": (your_wages - (your_401k - your_401k_roth) - your_hsa
                            + your_other + your_pension["taxable"]),
                    "partner": (partner_wages - (partner_401k - partner_401k_roth)
                                + partner_other + partner_pension["taxable"]),
                }
                for person in ("you", "partner"):
                    ss_taxable_by_person[person] = (
                        cfg.calculate_taxable_social_security(
                            ss_by_person[person], other_agi[person],
                            years_from_start=years_from_start,
                            status=cfg.return_status(person)))
            else:
                other_agi = (your_wages + partner_wages + your_other + partner_other
                             + your_pension["taxable"] + partner_pension["taxable"]
                             - (your_401k - your_401k_roth) - (partner_401k - partner_401k_roth)
                             - your_hsa)
                joint_taxable = cfg.calculate_taxable_social_security(
                    ss_total, other_agi, years_from_start=years_from_start,
                    status=cfg.normalize_filing_status())
                # Attribute the joint taxable part pro-rata to benefits,
                # so each person's untaxed cash lands with them.
                for person in ("you", "partner"):
                    ss_taxable_by_person[person] = (
                        joint_taxable * ss_by_person[person] / ss_total)
            ss_taxable = sum(ss_taxable_by_person.values())

    # Student loan interest deduction (DEBTS of kind "student_loan"): above the
    # line on your return, phased out by that return's AGI before it.
    if cfg.files_two_returns():
        sl_status = cfg.return_status("you")
        sl_magi = (your_wages - (your_401k - your_401k_roth) - your_hsa + your_other
                   + your_pension["taxable"] + ss_taxable_by_person["you"])
    else:
        sl_status = cfg.normalize_filing_status()
        sl_magi = (your_wages + partner_wages + your_other + partner_other
                   + your_pension["taxable"] + partner_pension["taxable"] + ss_taxable
                   - (your_401k - your_401k_roth) - (partner_401k - partner_401k_roth) - your_hsa)
    student_loan_deduction = cfg.student_loan_interest_deduction(your_age, sl_magi, sl_status)

    taxes = cfg.working_year_taxes(
        your_wages, partner_wages,
        your_deduction=student_loan_deduction,
        your_other=your_other, partner_other=partner_other,
        your_pension=your_pension["taxable"],
        partner_pension=partner_pension["taxable"],
        # Taxable SS as its own income type: federal ordinary income,
        # state-taxed only where the state's SS rule taxes it.
        your_ss_taxable=ss_taxable_by_person["you"],
        partner_ss_taxable=ss_taxable_by_person["partner"],
        # Only the pre-tax part of each deferral lowers taxable pay; a Roth
        # catch-up is paid from after-tax pay (it is still FICA wages).
        your_401k=your_401k - your_401k_roth, partner_401k=partner_401k - partner_401k_roth,
        your_hsa=your_hsa, your_hsa_employer=your_hsa_employer,
        your_age=your_age, partner_age=partner_age, years_from_start=years_from_start,
    )
    two = taxes["two_returns"]

    partner_roth = partner_roth_direct = partner_roth_backdoor = 0.0
    if partner_working:
        ira_limit = cfg.get_ira_limit(partner_age, current_year)
        desired = _contribution_for_year(
            float(getattr(cfg, "PARTNER_ROTH_CONTRIBUTION", ira_limit)),
            cfg.get_ira_limit(cfg.PARTNER_AGE, cfg.CURRENT_YEAR), ira_limit)
        joint = (not two) and cfg.normalize_filing_status() == cfg._FILING_MFJ
        # An IRA contribution needs earned income (a spouse's counts on a joint return).
        # No income phase-out: above the direct-Roth range it goes in as a backdoor
        # Roth, exactly as YOUR_BACKDOOR_ROTH does for you (cfg.roth_ira_allowed
        # would zero it and the money would drift into taxable brokerage).
        earned = partner_wages + (max(0.0, your_wages - your_roth) if joint else 0.0)
        partner_roth = min(desired, earned)
        # Direct vs backdoor split, for withdrawability: the direct part
        # (what the phase-out allows at this return's MAGI, approximated
        # by its AGI) is contribution basis; the rest is a nontaxable
        # conversion layer, kept exactly as your backdoor is.  Booking
        # the whole amount as basis made a partner's backdoor dollars
        # jump ahead of older unseasoned taxable conversions in the
        # ordering rules, where yours wait behind them.
        return_agi = (taxes["partner"]["agi"] if two
                      else taxes["you"]["agi"] + taxes["partner"]["agi"])
        partner_roth_direct = cfg.roth_ira_allowed(
            partner_roth, return_agi, status=cfg.return_status("partner"))
        partner_roth_backdoor = partner_roth - partner_roth_direct

    # Take-home is after every payroll deferral, the Roth catch-up included.
    your_take_home = taxes["you"]["take_home"] - your_401k_roth
    partner_take_home = taxes["partner"]["take_home"] - partner_401k_roth
    federal, state, fica = taxes["federal"], taxes["state"], taxes["fica"]
    if comp["after_tax"] is not None:
        # Explicit take-home override: report the tax it implies, split like
        # the rule-based tax.
        your_take_home = comp["after_tax"]
        implied = max(0.0, taxes["you"]["gross"] - taxes["you"]["deferrals"] - your_401k_roth
                      - your_take_home)
        rule = taxes["you"]["total"]
        if rule > 0:
            k = implied / rule
            federal += taxes["you"]["federal"] * (k - 1)
            state += taxes["you"]["state"] * (k - 1)
            fica += taxes["you"]["fica"] * (k - 1)
        else:
            federal += implied

    # The untaxed part of each person's benefit arrives as their cash
    # (the taxed part is already in take-home through working_year_taxes).
    your_take_home += ss_by_person["you"] - ss_taxable_by_person["you"]
    partner_take_home += ss_by_person["partner"] - ss_taxable_by_person["partner"]
    # The untaxed part of each pension arrives as cash the same way (the taxed
    # part is already in take-home through working_year_taxes).
    your_take_home += your_pension["gross"] - your_pension["taxable"]
    partner_take_home += partner_pension["gross"] - partner_pension["taxable"]

    return {
        "years_from_start": years_from_start, "current_year": current_year,
        "partner_age": partner_age, "two_returns": two,
        "social_security": ss_total, "social_security_withheld": ss_withheld,
        "social_security_taxable": ss_taxable,
        "social_security_you": ss_by_person["you"],
        "social_security_partner": ss_by_person["partner"],
        "social_security_taxable_you": ss_taxable_by_person["you"],
        "social_security_taxable_partner": ss_taxable_by_person["partner"],
        "your_pension": your_pension["gross"],
        "your_pension_taxable": your_pension["taxable"],
        "partner_pension": partner_pension["gross"],
        "partner_pension_taxable": partner_pension["taxable"],
        "student_loan_deduction": student_loan_deduction,
        "base_salary": base_salary, "your_wages": your_wages, "your_other": your_other,
        "saved": comp["saved"],
        "your_401k": your_401k, "your_401k_roth": your_401k_roth, "your_match": your_match,
        "your_after_tax_401k": your_after_tax_401k, "your_hsa": your_hsa,
        "your_hsa_employer": your_hsa_employer,
        "your_roth": your_roth,
        "partner_base": partner_base, "partner_wages": partner_wages,
        "partner_other": partner_other, "partner_401k": partner_401k,
        "partner_401k_roth": partner_401k_roth,
        "partner_match": partner_match, "partner_roth": partner_roth,
        "partner_roth_direct": partner_roth_direct,
        "partner_roth_backdoor": partner_roth_backdoor,
        "your_agi": taxes["you"]["agi"], "partner_agi": taxes["partner"]["agi"],
        # Box-1 earned income per person (child-credit refundable part) and
        # the working-year child allocation, for the portfolio tax to book
        # only the incremental credit on later draws (never twice).
        "your_earned_income": taxes["you"]["earned_income"],
        "partner_earned_income": taxes["partner"]["earned_income"],
        "child_credit": taxes["child_credit"],
        "child_credit_allocation": taxes["child_credit_allocation"],
        "your_take_home": your_take_home,
        "partner_take_home": partner_take_home,
        "federal": federal, "state": state, "fica": fica,
        "total_tax": federal + state + fica,
        "gross_income": (your_wages + your_other + partner_wages + partner_other
                         + ss_total + your_pension["gross"] + partner_pension["gross"]),
        "taxes": taxes,
    }


def _contribute_partner_roth(portfolio: AccountPortfolio, cf: Dict[str, Any]) -> None:
    """Deposit the partner's Roth IRA money by source: the direct part as
    contribution basis, the backdoor part as a nontaxable conversion
    layer (taxable part 0, the same clean-backdoor assumption
    YOUR_BACKDOOR_ROTH makes -- no earnings or pre-tax IRA pro-rata)."""
    if cf.get("partner_roth_direct", 0.0) > 0:
        portfolio.contribute("partner_roth_ira", cf["partner_roth_direct"],
                             roth_source="contribution")
    if cf.get("partner_roth_backdoor", 0.0) > 0:
        portfolio.contribute("partner_roth_ira", cf["partner_roth_backdoor"],
                             roth_source="conversion", taxable_amount=0.0)


def _simulate_partner_working_year(
    portfolio: AccountPortfolio, your_age: int, current_year: int,
    years_from_start: int, married: bool,
) -> Tuple[float, float, float]:
    """Run the partner's WORKING-year cash flow in a year YOU are retired (the
    separate-partner-retirement-age feature): make their pre-tax 401(k) +
    employer match and direct Roth contributions, and return their take-home.

    Uses working_year_cashflow(you_working=False), so their pay is taxed by the
    same rules as in your working years. Returns ``(after_tax, taxable_income,
    roth_contribution)``: ``taxable_income`` is the partner's AGI (pay minus
    pre-tax 401(k), plus other income) and ``roth_contribution`` the after-tax
    elective already funded here. ``married`` is ignored (the Roth limit now
    follows income); it stays in the signature for existing callers.
    """
    cf = working_year_cashflow(your_age, partner_working=True, you_working=False)
    portfolio.contribute("partner_401k",
                         cf["partner_401k"] - cf["partner_401k_roth"] + cf["partner_match"])
    if cf["partner_401k_roth"] > 0:     # Roth catch-up: designated Roth 401(k)
        acct = portfolio._ensure_roth_account("partner", AccountType.ROTH_401K)
        portfolio.contribute(acct.name, cf["partner_401k_roth"],
                             roth_source="designated")
    _contribute_partner_roth(portfolio, cf)
    # Their working-year tax already claimed the child credit against their
    # wages (on whichever return it was worth most); seed the portfolio tax
    # with the earned income so a draw/conversion this year books only the
    # incremental credit past the refundable cap, at the whole-year MAGI.
    portfolio.seed_child_credit_from_cashflow(cf)
    return cf["partner_take_home"], cf["partner_agi"], cf["partner_roth"]


def simulate_accumulation_year(portfolio: AccountPortfolio, your_age: int, annual_return: float,
                               partner_working: bool = True) -> bool:
    """Simulate one year of accumulation (working phase).

    ``partner_working`` is True by default (the household-wide behavior that
    predates the separate-partner-retirement-age feature). When False, the
    partner has already retired while the primary keeps working: their salary
    and contributions stop, and if the household's remaining take-home no longer
    covers the year's spending the shortfall is drawn from the portfolio.

    Returns True while solvent, False if a partner-retired-early drawdown
    depletes the portfolio. The default path always returns True.
    """
    portfolio.apply_returns(annual_return)
    # Start a fresh tax year. Without this, ``year_ordinary_income`` (and the
    # tracked ages used for the age-65 standard-deduction add-on) were only ever
    # reset inside simulate_retirement_year, so any working-year portfolio draw
    # (car purchase, house down payment) was taxed off a stale base that RATCHETED
    # upward across accumulation years -- the tax on a purchase depended on how
    # many purchases preceded it.
    portfolio.reset_yearly_income(your_age)
    portfolio.update_ages(your_age)
    # Working-year tax (cfg.working_year_taxes) claims the child tax credit
    # against wages; the portfolio tax stays on so any draw this year books
    # only the incremental credit (seeded from the cashflow below).
    portfolio.child_credit_in_portfolio_tax = True
    portfolio.child_credit_earned_income = {"you": 0.0, "partner": 0.0}
    portfolio.child_credit_state_allocation = None

    # Coast FIRE: past the coast age the household keeps working just enough to
    # cover expenses, so NO new contributions are made — but nothing is withdrawn
    # either. The portfolio simply compounds untouched until real retirement.
    # Returns were already applied above, so an early return here is exactly
    # "growth, no contributions, no drawdown".
    if (getattr(cfg, "COAST_FIRE_ENABLED", False)
            and your_age >= getattr(cfg, "COAST_FIRE_AGE", 999)):
        portfolio.coasting = True
        # Still a working year for MAGI: record its AGI per return so a
        # coast year at 63-64 prices Medicare at 65-66 (the two-year
        # lookback) instead of falling back to a retirement-year proxy.
        _cf = working_year_cashflow(your_age, partner_working=partner_working)
        portfolio.seed_child_credit_from_cashflow(_cf)
        portfolio.total_pension_income += _cf["your_pension"] + _cf["partner_pension"]
        portfolio.year_ordinary_income = max(0.0, _cf["your_agi"] + _cf["partner_agi"])
        if portfolio.two_returns:
            portfolio.year_partner_income = max(0.0, _cf["partner_agi"])
        portfolio.record_magi_history(your_age)
        return True

    # This year's pay, pre-tax savings, taxes and take-home for both earners:
    # one deterministic function shared with the UI (working_year_cashflow).
    cf = working_year_cashflow(your_age, partner_working=partner_working)
    portfolio.seed_child_credit_from_cashflow(cf)
    portfolio.total_pension_income += cf["your_pension"] + cf["partner_pension"]
    base_salary = cf["base_salary"]
    saved_after_tax = cf["saved"]

    # Your 401(k) deferral (capped at the IRS limit and your pay) plus the
    # employer match, which only matches what you actually defer.
    # A high earner's catch-up is Roth (SECURE 2.0): it was paid from take-home
    # in working_year_cashflow and lands in the Roth account (the engine has no
    # separate Roth 401(k); the tax treatment is the same).
    your_401k_contribution = cf["your_401k"]
    your_401k_match = cf["your_match"]
    portfolio.contribute("your_401k", your_401k_contribution - cf["your_401k_roth"]
                         + your_401k_match)
    if cf["your_401k_roth"] > 0:
        acct = portfolio._ensure_roth_account("you", AccountType.ROTH_401K)
        portfolio.contribute(acct.name, cf["your_401k_roth"],
                             roth_source="designated")

    # Mega backdoor Roth: after-tax 401(k) contributions up to the 415(c) total-
    # additions limit (after the employee deferral + employer match), converted
    # in-plan to the designated Roth 401(k) -- not the Roth IRA, whose ordering
    # rules differ.  The after-tax principal is nontaxable; earnings converted
    # in-plan are not modeled (assumed converted before they accrue), so the
    # recapture layer's taxable part is 0.  Funded from take-home (added to
    # after-tax electives below), so it reallocates savings from the taxable
    # brokerage sweep into Roth. 0% -> no-op.
    your_after_tax_401k = cf["your_after_tax_401k"]
    if your_after_tax_401k > 0:
        acct = portfolio._ensure_roth_account("you", AccountType.ROTH_401K)
        portfolio.contribute(acct.name, your_after_tax_401k,
                             roth_source="in_plan_rollover", taxable_amount=0.0)

    your_hsa_contribution = cf["your_hsa"]
    # Your deferral plus your employer's deposit (not paid from take-home).
    portfolio.contribute("your_hsa", your_hsa_contribution + cf["your_hsa_employer"])

    your_roth_contribution = cf["your_roth"]

    # 529 contributions, one per child (elective; funded from after-tax
    # take-home below).
    child_529s = cfg.child_529_contributions(your_age)
    contribution_529 = sum(child_529s)

    # ------------------------------------------------------------------
    # Partner pre-tax + Roth contributions (computed here so the household
    # residual sweep below can net partner's after-tax income and electives).
    # When the partner has already retired (partner_working=False), they earn
    # and contribute nothing this year -- their salary and contributions drop to
    # zero and the residual sweep naturally routes everything to the primary.
    # ------------------------------------------------------------------
    if partner_working:
        portfolio.contribute("partner_401k",
                             cf["partner_401k"] - cf["partner_401k_roth"] + cf["partner_match"])
        if cf["partner_401k_roth"] > 0:
            acct = portfolio._ensure_roth_account("partner", AccountType.ROTH_401K)
            portfolio.contribute(acct.name, cf["partner_401k_roth"],
                                 roth_source="designated")
        _contribute_partner_roth(portfolio, cf)
    partner_after_tax = cf["partner_take_home"]
    partner_roth_contribution = cf["partner_roth"]

    # ------------------------------------------------------------------
    # Recognize this year's income into the tax year, so any portfolio draw
    # later in this function (house-move down payment, car purchase) is taxed at
    # the household's real MARGINAL rate instead of from a $0 income base. The
    # wages' own tax is already netted out of take-home (working_year_cashflow);
    # this is only the stacking base. An unmarried couple's partner part sits on
    # the partner's own return.
    # ------------------------------------------------------------------
    portfolio.year_ordinary_income = max(0.0, cf["your_agi"] + cf["partner_agi"])
    if portfolio.two_returns:
        portfolio.year_partner_income = max(0.0, cf["partner_agi"])
    # Social Security claimed while working: benefits/taxable split per
    # return for the ACA add-back (taxable SS is already inside your_agi).
    if cf.get("social_security", 0.0) > 0:
        # Exact per-person benefits/taxable parts from the cash flow (the
        # ACA add-back is per return); on one return the whole benefit
        # sits on the primary's, as _social_security_by_return has it.
        if portfolio.two_returns:
            portfolio.year_ss_benefits = {
                "you": float(cf.get("social_security_you", 0.0) or 0.0),
                "partner": float(cf.get("social_security_partner", 0.0) or 0.0)}
            portfolio.year_ss_taxable = {
                "you": float(cf.get("social_security_taxable_you", 0.0) or 0.0),
                "partner": float(cf.get("social_security_taxable_partner", 0.0) or 0.0)}
        else:
            portfolio.year_ss_benefits = {
                "you": float(cf["social_security"]), "partner": 0.0}
            portfolio.year_ss_taxable = {
                "you": float(cf.get("social_security_taxable", 0.0) or 0.0),
                "partner": 0.0}
        for _owner in ("you", "partner"):
            # Already inside the AGI seeded into year_ordinary_income.
            portfolio._ss_tax_recognized[_owner] = (
                portfolio.year_ss_taxable[_owner] > 0)
    # Salary tax was netted out of take-home without the loss carryforward's
    # $3,000 deduction; credit its benefit to this year's cash (below).
    if portfolio.two_returns:
        seeded = {"you": max(0.0, cf["your_agi"]),
                  "partner": max(0.0, cf["partner_agi"])}
    else:
        seeded = {"you": portfolio.year_ordinary_income}
    loss_carry_credit = portfolio._seeded_carryforward_credit(seeded)

    # ------------------------------------------------------------------
    # Housing timeline (accumulation phase). Executed BEFORE computing living
    # expenses so that a working-year purchase, move or sale already pays the
    # NEW housing cost this year. No timeline -> no-op. (Sale proceeds land in
    # cash before the down payment + car are drawn.)
    # ------------------------------------------------------------------
    portfolio.apply_housing_events(your_age)

    # ------------------------------------------------------------------
    # Household take-home for the year: pay minus pre-tax deferrals minus
    # federal + state + FICA (or a comp row's explicit after_tax).
    # ------------------------------------------------------------------
    your_after_tax = cf["your_take_home"]
    household_after_tax = your_after_tax + partner_after_tax + loss_carry_credit

    # Living expenses for the WORKING year via the existing helper. The
    # accumulation loop runs in the all-real frame (inflation factor 1.0). This
    # already includes mortgage (has_mortgage), the granular household base
    # (SPEND_* incl. PARTNER_OTHER_MONTHLY), and child costs.
    living = cfg.calculate_annual_expenses(your_age, 1.0, childcare_factor=1.0)
    # With a housing timeline the config housing term (today's home for the
    # whole plan) no longer reflects reality; swap in the engine's using the
    # SAME delta as calculate_retirement_expenses. Guarded so the no-timeline
    # path is byte-identical. Housing, not just mortgage, so rent stops once you
    # buy and the post-payoff carrying cost follows the engine's home.
    if _mortgage_swap_active(portfolio):
        living += _housing_swap_delta(portfolio, your_age)

    # College while still working: each child's 529 pays this year's bill and
    # the budget covers what it can't (as in retirement, where the bill is an
    # expense and the 529 draw an offset). Without this, college during the
    # working years was never paid and the 529 sat untouched for good.
    college_bill = cfg.calculate_college_expenses(your_age)["total"]
    if college_bill > 0:
        living += college_bill - portfolio.withdraw_529_for_college(your_age)

    # Consumer debts: this year's payments (minimums + extra, in today's
    # dollars; see cfg.debt_payment_for_age). Spending like any other: in the
    # Auto modes they come out of the brokerage sweep below -- the extra
    # payment is money that would otherwise have been saved -- and stop once
    # the debts are paid off. (Manual mode invests fixed amounts, so, as with
    # all spending, they only bite when spending passes take-home.)
    # No debts -> 0 and nothing changes.
    debt_payment = cfg.debt_payment_for_age(your_age)
    if debt_payment > 0:
        living += debt_payment

    # Extra savings (What-if lever): you spend this much less each working year
    # and invest it. Lower spending is the money's source, so nothing is created:
    # the Auto sweep carries it into the brokerage by itself, and Manual mode adds
    # it to the fixed amount below. Capped at this year's spending.
    extra_saved = min(max(0.0, float(getattr(cfg, "EXTRA_ANNUAL_SAVINGS", 0) or 0)), max(0.0, living))
    living -= extra_saved

    # Record working-year spending too (deterministic, so no cross-scenario
    # spread — it anchors the spending-range chart before retirement). Living
    # expenses already include housing/children/base, so living == total here.
    if portfolio.record_history:
        portfolio.spending_log.append({
        "age": int(your_age), "living": float(living), "total": float(living),
    })

    # After-tax electives funded from take-home (401k employee, HSA, and the
    # employer match are pre-tax / employer money already EXCLUDED from
    # after_tax, so they are NOT subtracted here). The mega-backdoor after-tax
    # 401(k) IS after-tax money, so it belongs here — it reduces the brokerage
    # sweep dollar-for-dollar (reallocating that saving into Roth).
    your_after_tax_electives = your_roth_contribution + contribution_529 + your_after_tax_401k
    partner_after_tax_electives = partner_roth_contribution
    after_tax_electives = your_after_tax_electives + partner_after_tax_electives

    # Residual = un-spent after-tax income available to invest in brokerage.
    # ``raw_residual`` keeps the sign so a partner-retired-early shortfall (below)
    # can be detected; the sweep itself still floors at 0 exactly as before.
    raw_residual = household_after_tax - living - after_tax_electives
    residual = max(0.0, raw_residual)

    savings_mode = str(getattr(cfg, "SAVINGS_MODE", "Auto"))
    # Amount by which a user-set brokerage FLOOR exceeds this year's real
    # surplus. Funded from the portfolio at the end of the year (see below);
    # 0 in the overwhelmingly common case that income covers the floor.
    _floor_excess_to_fund = 0.0
    your_brokerage_override = getattr(cfg, "YOUR_BROKERAGE_CONTRIBUTION", None)
    partner_brokerage_override = (getattr(cfg, "PARTNER_BROKERAGE_CONTRIBUTION", None)
                                  if cfg.has_partner() else None)

    if savings_mode.startswith("Auto"):
        # AUTO: sweep the full residual into taxable brokerage. The flat
        # per-person overrides act as a FLOOR (never invest less than the user
        # explicitly configured).
        your_floor = float(your_brokerage_override) if your_brokerage_override else 0.0
        partner_floor = (
            float(partner_brokerage_override) if partner_brokerage_override else 0.0
        )
        total_brokerage = max(residual, your_floor + partner_floor)
        # Any part of the floor not covered by income has to come from
        # somewhere real -- tracked here, withdrawn at the end of the year.
        _floor_excess_to_fund = max(0.0, total_brokerage - residual)

        # Attribution: the couple SPLITS HOUSEHOLD EXPENSES EVENLY, so each person
        # first covers HALF of living from their own after-tax income, then banks
        # their OWN remainder in their OWN brokerage. Because the higher earner has
        # more left after their equal half, the residual is NOT split 50/50 -- it
        # lands mostly (or entirely) in the higher earner's account. If one
        # person's income can't cover their half, the other effectively funds the
        # shortfall, so their whole remainder is theirs. The two shares always sum
        # to total_brokerage (dollar-conserving); this is purely account
        # attribution (both are taxable brokerage, so results are unchanged).
        half_living = 0.5 * living
        your_capacity = max(0.0, your_after_tax - your_after_tax_electives)
        partner_capacity = max(0.0, partner_after_tax - partner_after_tax_electives)
        # Per-person share of expenses. Default: split all living evenly. If
        # PRIMARY_PAYS_HOUSING, the primary covers the full mortgage/housing and
        # only the rest is split evenly.
        if bool(getattr(cfg, "PRIMARY_PAYS_HOUSING", False)):
            if _mortgage_swap_active(portfolio):
                mortgage_year = portfolio.housing_expense_for_age(your_age)
            else:
                mortgage_year = cfg.owner_housing_annual(your_age)
            rest = max(0.0, living - mortgage_year)
            your_expense = mortgage_year + 0.5 * rest
            partner_expense = 0.5 * rest
        else:
            your_expense = partner_expense = half_living
        your_after_half = your_capacity - your_expense
        partner_after_half = partner_capacity - partner_expense
        pos_total = max(0.0, your_after_half) + max(0.0, partner_after_half)
        if pos_total > 0:
            your_share = max(0.0, your_after_half) / pos_total
        else:
            your_share = 1.0  # neither covers their half from income -> route to primary
        to_brokerage = total_brokerage * your_share
        to_brokerage_partner = total_brokerage - to_brokerage

        if residual <= 0.0:
            # Spend + electives exceeded income this year; flag it for the UI.
            # (total_brokerage may still be > 0 if a user-set floor applies.)
            portfolio.overspent_years += 1

        portfolio.contribute("your_roth_ira", your_roth_contribution,
                             roth_source="conversion", taxable_amount=0.0)  # Backdoor
        _contribute_529s(portfolio, child_529s)
        portfolio.contribute("your_brokerage", max(0.0, to_brokerage))
        portfolio.contribute("partner_brokerage", max(0.0, to_brokerage_partner))
    else:
        # MANUAL: preserve the legacy flat-override behavior EXACTLY (no sweep).
        if your_brokerage_override is not None and float(your_brokerage_override) > 0:
            to_brokerage = float(your_brokerage_override)
        else:
            # Subtract the mega-backdoor after-tax 401(k) too — it's funded from
            # the same take-home pool, so leaving it out would double-fund it
            # (phantom dollars: contributed to Roth AND left in brokerage).
            to_brokerage = saved_after_tax - your_roth_contribution - contribution_529 - your_after_tax_401k
        to_brokerage = max(0.0, to_brokerage)

        # Disposable-income sanity clamp: an over-configured profile (e.g. huge
        # 401k + HSA + backdoor Roth) must not fund more than the year's gross
        # salary. Shrink the discretionary tail (brokerage first, then the
        # backdoor Roth) so total elective contributions never exceed income.
        elective_total = (
            your_401k_contribution
            + your_hsa_contribution
            + your_roth_contribution
            + your_after_tax_401k
            + contribution_529
            + to_brokerage
        )
        overshoot = elective_total - base_salary
        if overshoot > 0:
            trim = min(to_brokerage, overshoot)
            to_brokerage -= trim
            overshoot -= trim
            if overshoot > 0:
                your_roth_contribution = max(0.0, your_roth_contribution - overshoot)

        # Extra savings (lower spending, see above). Only the part that is new
        # surplus: in a deficit year the lower spending already shrinks the
        # draw from the portfolio. Added after the pay-limit trim, because this
        # money is real (it came out of spending), so the trim must not drop it.
        to_brokerage += min(extra_saved, max(0.0, raw_residual))

        portfolio.contribute("your_roth_ira", your_roth_contribution,
                             roth_source="conversion", taxable_amount=0.0)  # Backdoor
        _contribute_529s(portfolio, child_529s)
        portfolio.contribute("your_brokerage", to_brokerage)

        if partner_brokerage_override is not None and float(partner_brokerage_override) > 0:
            to_brokerage_partner = float(partner_brokerage_override)
        else:
            to_brokerage_partner = (
                partner_after_tax - partner_roth_contribution - cfg.PARTNER_ANNUAL_SPENDING
            )
        portfolio.contribute("partner_brokerage", max(0, to_brokerage_partner))

    # ------------------------------------------------------------------
    # ESPP discount benefit (CONSERVATION #18c). YOUR_ESPP_PCT and
    # YOUR_ESPP_DISCOUNT were previously read by no engine function (dead inputs).
    # An ESPP lets the employee buy company stock at a discount; the discount is
    # employer-subsidized value (extra compensation) on the shares purchased.
    # Model it simply as an additional after-tax deposit into taxable brokerage:
    #   espp_benefit = base_salary * YOUR_ESPP_PCT * YOUR_ESPP_DISCOUNT
    # This is additive to net worth (employer money on top of normal savings) and
    # is $0 whenever either knob is 0 (the default), so feature-OFF is a no-op.
    espp_pct = float(getattr(cfg, "YOUR_ESPP_PCT", 0.0) or 0.0)
    espp_discount = float(getattr(cfg, "YOUR_ESPP_DISCOUNT", 0.0) or 0.0)
    espp_benefit = base_salary * espp_pct * espp_discount
    if espp_benefit > 0:
        portfolio.contribute("your_brokerage", espp_benefit)

    # ------------------------------------------------------------------
    # Lifecycle big purchases (accumulation phase). Car purchase(s): a one-time
    # cash outlay funded from the portfolio. Kept as a SEPARATE portfolio
    # outflow -- NOT a living expense, NOT part of the residual. (The house move
    # already fired above.) Default OFF -> no-op.
    # ------------------------------------------------------------------
    car_cost = cfg.calculate_car_purchase(your_age)
    if car_cost > 0:
        portfolio.pay_lump_sum(car_cost, your_age)

    # ------------------------------------------------------------------
    # Partner-retired-early shortfall (separate-partner-retirement-age feature).
    # If the partner has stopped working while the primary keeps working and the
    # household's take-home no longer covers the year's spending, draw the
    # shortfall from the portfolio tax-efficiently ("cover bills, draw the rest").
    #
    # A spending deficit must be FUNDED, not discarded. This previously ran only
    # when `not partner_working`, so in the normal case (anyone still working) a
    # negative ``raw_residual`` was merely floored at zero above and the shortfall
    # vanished — the household spent money that was never funded, inflating both
    # the ending balance and the reported success rate (a probe showed a $170k/yr
    # shortfall disappear with the portfolio untouched).
    # Compare NET delivered (gross withdrawn minus taxes/penalties) against the
    # shortfall: the tax on a withdrawal does not buy groceries.
    # ------------------------------------------------------------------
    if raw_residual < 0:
        shortfall = -raw_residual
        withdrawn, cost = portfolio.withdraw_tax_efficient(
            shortfall, is_medical=False, your_age=your_age
        )
        net_delivered = withdrawn - cost
        if _fell_short(net_delivered, shortfall):
            return False

    # A brokerage-contribution FLOOR above the year's actual surplus must also be
    # funded from the portfolio. Previously the AUTO branch did
    # ``total_brokerage = max(residual, floors)`` and then contribute()d that
    # amount with no offsetting withdrawal -- so any floor exceeding income
    # CREATED money out of nothing. Distinct from the deficit case above (which
    # only covers raw_residual < 0): here the residual can be comfortably
    # POSITIVE and still short of the floor. Measured on a real profile, a floor
    # about 9% above the year's surplus inflated success by ~7pp.
    #
    # Funding it (rather than clamping the floor) is the faithful reading of "I
    # will invest at least $X": in reality you would sell something, and the tax
    # on that sale is exactly why over-configuring a floor is a bad idea.
    #
    # KNOWN LIMITATION (second-order, and only for a MISCONFIGURED floor): this
    # withdrawal runs AFTER the contribution, so it can draw on the just-added
    # taxable basis and therefore realises no gain. A real household selling to
    # fund the gap would tap PRE-EXISTING assets and owe tax. Dollar conservation
    # is correct either way -- only the tax drag of an over-set floor is
    # understated -- so this is left rather than reordering the well-tested
    # deficit path above.
    if _floor_excess_to_fund > 0:
        withdrawn, cost = portfolio.withdraw_tax_efficient(
            _floor_excess_to_fund, is_medical=False, your_age=your_age
        )
        net_delivered = withdrawn - cost
        if _fell_short(net_delivered, _floor_excess_to_fund):
            return False
    # Record this working year's MAGI per return for the IRMAA lookback:
    # the last working years at 63-64 set Medicare premiums at 65-66.
    portfolio.record_magi_history(your_age)
    return True


def _housing_timeline_on() -> bool:
    """Is there a housing timeline (HOME_EVENTS or the legacy house move)? Then
    the engine's own home state, not config, decides housing costs."""
    return bool(getattr(cfg, "HOUSE_MOVE_ENABLED", False)) or bool(getattr(cfg, "HOME_EVENTS", None))


def _mortgage_swap_active(portfolio) -> bool:
    """Whether the ENGINE's housing figure should replace the config one.

    True with a housing timeline (purchases, moves and sales change what the
    household pays) and ALSO whenever extra principal is configured --
    otherwise the extra payment never reaches the expense total on the
    no-timeline path, and the tracked early payoff would be invisible to the
    expense side.
    """
    if portfolio is None:
        return False
    if _housing_timeline_on():
        return True
    return (hasattr(cfg, "extra_mortgage_payment_enabled")
            and cfg.extra_mortgage_payment_enabled()
            and getattr(cfg, "TRACK_HOME_EQUITY_PAYDOWN", False))


def _housing_swap_delta(portfolio, your_age: int) -> float:
    """Engine-minus-config housing at ``your_age`` (today's dollars).

    0 unless ``_mortgage_swap_active``; otherwise the amount that replaces the
    config housing term (``cfg.housing_annual``: today's mortgage, rent or
    carrying cost) with the engine's (timeline- and extra-principal-aware)
    figure. Rent is part of both, so a renter who buys stops paying it.
    """
    if portfolio is None or not _mortgage_swap_active(portfolio):
        return 0.0
    return portfolio.housing_expense_for_age(your_age) - cfg.housing_annual(your_age)


def _retirement_housing_expense(
    current_age: int, general_factor: float = 1.0, portfolio=None
) -> float:
    """Housing dollars inside ``calculate_retirement_expenses`` for this year.

    Built from the SAME pieces that put housing into that total: the config term
    (``cfg.housing_annual``: mortgage / rent / post-payoff carrying cost), the
    engine swap (``_housing_swap_delta``) and the general inflation factor. The
    later-years spending reduction leaves housing alone.
    """
    return (cfg.housing_annual(current_age)
            + _housing_swap_delta(portfolio, current_age)) * general_factor


def calculate_retirement_expenses(
    current_age: int,
    inflation_factors: Dict[str, float],
    retirement_age: Optional[int] = None,
    portfolio: Optional["AccountPortfolio"] = None,
) -> float:
    """
    Calculate retirement expenses with all adjustments.

    This helper function consolidates expense calculation logic to prevent
    duplication and bugs from inconsistent updates.

    NOTE: Healthcare insurance premiums (ACA/Medicare) are calculated separately
    in simulate_retirement_year() via calculate_health_insurance_cost().
    This function only includes base living expenses, NOT insurance premiums.

    Args:
        current_age: Person's current age
        inflation_factors: Dict with inflation factors by category
        retirement_age: Age retirement began. Places the go-go years, the
            later-years reduction and the lifecycle preset's retirement-relative
            ages, and the optional vacation add-on. None = the plain age rules.
        portfolio: Portfolio whose engine housing state replaces the config
            housing term once a housing timeline exists (purchases, moves,
            sales). None / no timeline keeps the exact prior behavior.

    Returns:
        Total annual retirement expenses (adjusted for age, leisure, college)
        Does NOT include health insurance premiums (added separately)
    """
    base_expenses = cfg.calculate_annual_expenses(
        current_age,
        inflation_factors['general'],
        childcare_factor=inflation_factors['childcare'],
        retirement=True,
        retirement_age=retirement_age,
    )

    # Housing timeline: replace the config housing term with the engine's.
    # Only when a portfolio is supplied and the swap is active, so the default
    # path is byte-identical.
    if portfolio is not None and _mortgage_swap_active(portfolio):
        base_expenses += _housing_swap_delta(portfolio, current_age) * inflation_factors['general']

    # NOTE: Healthcare insurance premiums are added separately in simulate_retirement_year()
    # via portfolio.calculate_health_insurance_cost() which calculates ACA or Medicare premiums.
    # We do NOT add HEALTHCARE_INCREASE_PRE_MEDICARE here to avoid double-counting.

    # Go-go years: extra travel/hobby spending from retirement until
    # retirement_leisure_end_age (70, or 5 years after a late retirement).
    if (current_age < cfg.retirement_leisure_end_age(retirement_age)
            and (retirement_age is None or current_age >= retirement_age)):
        base_expenses += cfg.retirement_leisure_increase() * inflation_factors['general']

    # Later years (75, or 10 years after a late retirement): living spending
    # drops. Housing is held out -- the payment or rent doesn't shrink -- and
    # mirrored in _retirement_housing_expense.
    late = cfg.late_retirement_factor(current_age, retirement_age)
    if late != 1.0:
        housing = _retirement_housing_expense(current_age, inflation_factors['general'], portfolio)
        base_expenses = housing + (base_expenses - housing) * late

    # Add college expenses (from COLLEGE_START_AGE, for each child)
    college_costs = cfg.calculate_college_expenses(current_age)
    base_expenses += college_costs['total'] * inflation_factors['general']

    # Retirement "go-go years" vacation spending (optional; OFF by default).
    # Grows with the general inflation factor like other base liabilities.
    if retirement_age is not None:
        base_expenses += (
            cfg.calculate_retirement_vacation(current_age, retirement_age)
            * inflation_factors['general']
        )

    return base_expenses


def _apply_spending_guardrails(
    portfolio: AccountPortfolio, expenses: float, annual_return: float,
    your_age: Optional[int] = None, inflation_factor: float = 1.0,
) -> float:
    """
    Apply the dynamic spending adjustments (portfolio-based guardrails and
    return-based adjustment) to the discretionary portion of expenses.

    With MODEL_GUARDRAILS_EXCLUDE_HOUSING (and ``your_age`` supplied) this year's
    housing -- ``_retirement_housing_expense``, the same term inside ``expenses``
    -- is always fixed, and DISCRETIONARY_EXPENSE_RATIO applies only to the
    non-housing remainder.

    Returns the adjusted total expenses (fixed + adjusted discretionary).
    """
    # ==========================================================================
    # DYNAMIC SPENDING ADJUSTMENTS
    # ==========================================================================
    # Split expenses into fixed and discretionary components
    discretionary_ratio = cfg.DISCRETIONARY_EXPENSE_RATIO
    housing = 0.0
    if your_age is not None and getattr(cfg, "MODEL_GUARDRAILS_EXCLUDE_HOUSING", False):
        # Capped at ``expenses`` so a direct caller's synthetic total can't go
        # negative on the non-housing side.
        housing = min(expenses, max(0.0, _retirement_housing_expense(
            your_age, inflation_factor, portfolio)))
    if housing > 0:
        discretionary_expenses = (expenses - housing) * discretionary_ratio
        fixed_expenses = expenses - discretionary_expenses
    else:
        fixed_expenses = expenses * (1 - discretionary_ratio)
        discretionary_expenses = expenses * discretionary_ratio

    # 1. Portfolio-based guardrails (apply to discretionary portion)
    portfolio_adjustment = cfg.calculate_spending_adjustment(
        portfolio.get_total_balance(),
        portfolio.target_portfolio_inflation_adjusted
    )

    # 2. Return-based adjustment (apply to discretionary portion)
    # This adjusts spending based on THIS YEAR's market returns
    return_adjustment = cfg.calculate_return_based_spending_adjustment(annual_return)

    # Combine adjustments (multiplicative) - only affects discretionary
    # Example: 0.95 (portfolio down) * 0.80 (bad returns) = 0.76 total on discretionary
    combined_discretionary_adjustment = portfolio_adjustment * return_adjustment

    # Clamp combined adjustment to the configured bounds (default 60% to 140%
    # of discretionary).
    combined_discretionary_adjustment = max(
        getattr(cfg, "GUARDRAIL_MIN_DISCRETIONARY_FACTOR", 0.60),
        min(getattr(cfg, "GUARDRAIL_MAX_DISCRETIONARY_FACTOR", 1.40),
            combined_discretionary_adjustment),
    )

    # Apply adjustment to discretionary expenses only
    adjusted_discretionary = discretionary_expenses * combined_discretionary_adjustment
    adjusted_expenses = fixed_expenses + adjusted_discretionary
    return adjusted_expenses


def _collect_sepp(
    portfolio: AccountPortfolio, your_age: int
) -> Tuple[float, float]:
    """Take this year's 72(t) SEPP distribution from traditional accounts.

    Structurally the same as an RMD — a fixed, mandatory-once-started draw taxed
    as ordinary income — but PENALTY-FREE before 59.5, which is the whole point
    of the strategy. The annual amount is locked in at the start age from the
    then-current traditional balance and does not float with the market.

    Returns (sepp_total, sepp_tax); (0, 0) when the strategy is off or the
    schedule has run its course.
    """
    if not getattr(cfg, "SEPP_72T_ENABLED", False):
        return 0.0, 0.0
    start_age = getattr(cfg, "SEPP_72T_START_AGE", None)
    if start_age is None or your_age < start_age:
        return 0.0, 0.0
    # Once age 59.5 is reached AND the 5-year minimum is served, the schedule is
    # over; ordinary penalty-free access takes over from here.
    if not cfg.sepp_72t_must_continue(your_age, start_age):
        return 0.0, 0.0

    # The schedule is the PRIMARY's: SEPP_72T_START_AGE is their age and
    # the payment is amortized over their life expectancy. Drawing
    # pro-rata from a partner's accounts made the partner's money
    # penalty-free under a schedule that was never theirs (and sized
    # the payment on the household balance). A partner's own SEPP is
    # not a modeled input.
    trad = [a for a in portfolio.accounts.values()
            if a.owner == "you"
            and a.account_type in (AccountType.TRADITIONAL_401K,
                                  AccountType.TRADITIONAL_IRA)]
    total_trad = sum(a.balance for a in trad)

    # Lock the annual payment on the first year of the schedule, amortizing only
    # the DESIGNATED balance. Splitting a sub-account off for the 72(t) is the
    # standard way to right-size it: the rest of the traditional money stays
    # outside the schedule (no 5-year lock-in, still convertible to Roth).
    if portfolio.sepp_annual_amount is None:
        carveout = float(getattr(cfg, "SEPP_72T_CARVEOUT", 0.0) or 0.0)
        basis = min(carveout, total_trad) if carveout > 0 else total_trad
        portfolio.sepp_annual_amount = cfg.sepp_72t_annual_amount(basis, your_age)
        portfolio.sepp_start_age = start_age
        # Notional ledger for the designated account: it grows with the market
        # (see apply_returns) and is drawn down by each payment. When it runs dry
        # the schedule ends — a 72(t) may terminate without penalty once the
        # designated account is exhausted, and crucially the payments can never
        # reach into the traditional money that was left outside it.
        portfolio.sepp_carveout_balance = basis if carveout > 0 else None

    target = float(portfolio.sepp_annual_amount or 0.0)
    if target <= 0:
        return 0.0, 0.0

    # Draw pro-rata across traditional accounts, capped by what's left — and, when
    # a carve-out was designated, by what remains in it.
    available = total_trad
    if portfolio.sepp_carveout_balance is not None:
        if portfolio.sepp_carveout_balance <= 0:
            return 0.0, 0.0          # designated account exhausted -> schedule over
        available = min(available, portfolio.sepp_carveout_balance)
    take = min(target, available)
    if take <= 0:
        return 0.0, 0.0
    drawn = 0.0
    taxable_by_owner: Dict[str, float] = {}
    for account in trad:
        if drawn >= take or account.balance <= 0:
            continue
        share = take * (account.balance / total_trad) if total_trad > 0 else 0.0
        amount = min(share, account.balance, take - drawn)
        # After-tax basis inside the account is recovered pro-rata
        # tax-free (Form 8606 / plan basis), exactly as for a
        # discretionary draw; taxing the gross double-taxed that basis
        # and left it stranded in the ledger to shelter a later draw.
        taxable = portfolio._traditional_taxable_portion(account, amount)
        account.balance -= amount
        drawn += amount
        taxable_by_owner[account.owner] = (
            taxable_by_owner.get(account.owner, 0.0) + taxable)
    if portfolio.sepp_carveout_balance is not None:
        portfolio.sepp_carveout_balance = max(0.0, portfolio.sepp_carveout_balance - drawn)
    tax = sum(portfolio.calculate_marginal_tax_on_income(amount, owner=owner, retirement=True)
              for owner, amount in taxable_by_owner.items())
    if tax > 0:
        portfolio.total_taxes_paid += tax
    portfolio.total_sepp_distributions += drawn
    return drawn, tax


def _collect_rmds(
    portfolio: AccountPortfolio, your_age: int, partner_age: int,
    partner_working: bool = False
) -> Tuple[float, float]:
    """
    Take required minimum distributions from traditional accounts and compute the
    income tax on them. Drains balances and rolls RMD tax into total_taxes_paid.

    Returns (rmd_total, rmd_tax).
    """
    # RMDs - must be taken and are taxable as ordinary income
    # Each person's RMDs start when THEY reach their RMD start age
    # (SECURE 2.0, by birth year). Birth year is derived from the age
    # inputs through the tax year, not read from cfg.YOUR_BIRTH_YEAR /
    # PARTNER_BIRTH_YEAR: those globals are frozen at import (age 25)
    # and only the UI re-syncs them, so a direct-API plan for a
    # 1951-59-born owner silently used the born-1960+ start age of 75.
    rmd_total = 0
    rmd_tax = 0
    tax_year = portfolio._tax_year_for_age(your_age)
    for account in portfolio.accounts.values():
        if account.account_type in [AccountType.TRADITIONAL_401K, AccountType.TRADITIONAL_IRA]:
            owner_age = partner_age if account.owner == "partner" else your_age
            # Still-working exception: a partner still employed by the
            # plan sponsor may delay RMDs from THAT employer's 401(k)
            # until retirement (assumed not a 5% owner and the plan
            # allows it). Their IRA RMDs are never delayable.
            if (partner_working and account.owner == "partner"
                    and account.account_type == AccountType.TRADITIONAL_401K):
                continue
            owner_birth_year = tax_year - int(round(owner_age))

            # Calculate RMD start age based on owner's birth year
            rmd_start_age = cfg.get_rmd_start_age(owner_birth_year)

            # Only take RMD if owner has reached their RMD age
            if owner_age >= rmd_start_age:
                rmd_amount = cfg.calculate_rmd(account.balance, owner_age, rmd_start_age)
                if rmd_amount > 0:
                    actual_rmd = min(rmd_amount, account.balance)
                    # Basis recovery: the after-tax part of an RMD is
                    # tax-free pro-rata (Form 8606), as for any other
                    # traditional distribution. Taxing the gross
                    # double-taxed basis and never reduced the ledger.
                    taxable = portfolio._traditional_taxable_portion(
                        account, actual_rmd)
                    account.balance -= actual_rmd
                    rmd_total += actual_rmd
                    rmd_tax += portfolio.calculate_marginal_tax_on_income(
                        taxable, owner=account.owner, retirement=True)
    if rmd_tax > 0:
        portfolio.total_taxes_paid += rmd_tax
    portfolio._cap_sepp_carveout()
    return rmd_total, rmd_tax


def _collect_pensions(
    portfolio: AccountPortfolio, your_age: int
) -> Tuple[float, float]:
    """Collect this retirement year's pensions and tax the taxable part.

    Each person's pension pays from their own start age (cfg.pension_by_person).
    The taxable part is ordinary income on the recipient's return, taxed like
    an RMD (state retirement-income exclusion included) and recognized into
    the year's income BEFORE Social Security is sized, so it counts in the SS
    provisional-income formula, ACA MAGI, the IRMAA history and Roth-conversion
    room. Both pensions are collected here even if the partner still works:
    the working-year cashflow carries pensions only in years the primary
    works, so nothing is counted twice. Returns (gross cash, tax).
    """
    total = 0.0
    tax = 0.0
    for owner, pension in cfg.pension_by_person(your_age).items():
        if pension["gross"] <= 0:
            continue
        total += pension["gross"]
        if pension["taxable"] > 0:
            tax += portfolio.calculate_marginal_tax_on_income(
                pension["taxable"], owner=owner, retirement=True)
    if tax > 0:
        portfolio.total_taxes_paid += tax
    portfolio.total_pension_income += total
    portfolio._current_year_pension = total
    return total, tax


def _collect_social_security(
    portfolio: AccountPortfolio, your_age: int, inflation_factor: float
) -> Tuple[float, float]:
    """
    Compute Social Security income (COLA-indexed) and a PROVISIONAL income tax on
    its taxable portion, purely to size this year's net-expense withdrawals.

    CONSERVATION (#18a): the taxable portion of SS is driven by the year's
    provisional income (IRS formula: other AGI + 50% of SS). At this point in the
    year only RMD income has been recognized -- the expense withdrawals and Roth
    conversion (which realize LTCG / traditional-account / conversion income) have
    NOT run yet, so ``year_ordinary_income`` understates the true provisional
    income and would under-tax SS. Consistent with the #3 MAGI-timing philosophy
    and the health-premium two-pass approach, this is only a PROVISIONAL quote:
    it is side-effect-free (does not touch running tax totals, does not mutate
    ``year_ordinary_income``). The real SS tax is recomputed and booked AFTER
    withdrawals + Roth conversion in ``_true_up_social_security_tax``.

    Returns (ss_income, provisional_ss_tax).
    """
    # Social Security income (inflation-adjusted since SS has COLA)
    ss_income = 0
    ss_tax = 0
    if cfg.INCLUDE_SOCIAL_SECURITY:
        # After the earnings test: a partner who still works may have part of
        # their benefit withheld, and benefits withheld before full retirement
        # age come back as a higher benefit after it.
        cache = portfolio.__dict__.setdefault("_ss_credit_months", {})
        ss_year = social_security_for_year(
            your_age, portfolio.separation_age, cache=cache)
        ss_income = ss_year["total"] * inflation_factor
        ss_parts = ({"you": float(ss_year["you"]) * inflation_factor,
                     "partner": float(ss_year["partner"]) * inflation_factor}
                    if "you" in ss_year and "partner" in ss_year else None)

        # Calculate taxable portion of Social Security (up to 85% taxable).
        if ss_income > 0:
            # Benefits per return, exact from the earnings-test split, for
            # the ACA MAGI add-back (all of Social Security counts there;
            # only the taxable part counts for IRMAA).
            for owner, ss_part in _social_security_by_return(
                    portfolio, ss_income, parts=ss_parts):
                portfolio.year_ss_benefits[owner] = float(ss_part)
            # Use income recognized so far (RMDs) as a lower-bound "other AGI".
            # Provisional (non-booking) tax quote to size withdrawals; the
            # state's Social Security rule applies (most states exempt it).
            for owner, ss_part in _social_security_by_return(
                    portfolio, ss_income, parts=ss_parts):
                taxable_ss = cfg.calculate_taxable_social_security(
                    ss_part, portfolio._return_magi(owner),
                    years_from_start=max(0, your_age - cfg.YOUR_AGE),
                    status=portfolio.return_status[owner],
                )
                portfolio.year_ss_taxable[owner] = float(taxable_ss)
                if taxable_ss > 0:
                    ss_tax += portfolio.quote_marginal_tax_on_income(
                        taxable_ss, is_state_taxable=False, owner=owner)
    return ss_income, ss_tax


def _social_security_by_return(portfolio: AccountPortfolio, ss_income: float,
                               parts: dict = None):
    """[(owner, benefits)] per tax return: the whole household benefit on one
    return, or each person's own benefit on an unmarried couple's two.

    ``parts`` is the exact per-person split from social_security_for_year
    (after the earnings test and its credit-back), which the engine always
    passes or has already recorded in year_ss_benefits. Without it (direct
    callers with only a household total) the split follows each person's
    benefit at the current ages (claim factors, spousal top-up and the
    payable share included), scaled to ``ss_income`` -- the old split
    weighted by the raw FRA amounts, which misattributed benefits between
    returns whenever claim ages or withholding differed."""
    if not portfolio.two_returns or ss_income <= 0:
        return [("you", ss_income)]
    if parts is None:
        recorded = getattr(portfolio, "year_ss_benefits", {}) or {}
        if abs(sum(recorded.values()) - ss_income) < 0.01 and ss_income > 0:
            parts = recorded
    if parts is not None:
        return [("you", float(parts.get("you", 0.0))),
                ("partner", float(parts.get("partner", 0.0)))]
    age = portfolio.current_your_age or cfg.YOUR_AGE
    exact = cfg.social_security_by_person(age, cfg.SS_CLAIM_AGE)
    total = exact["you"] + exact["partner"]
    if total <= 0:
        return [("you", ss_income)]
    return [("you", ss_income * exact["you"] / total),
            ("partner", ss_income * exact["partner"] / total)]


def _true_up_social_security_tax(
    portfolio: AccountPortfolio, ss_income: float, provisional_ss_tax: float
) -> float:
    """
    Recompute the taxable portion of Social Security from the year's FULLY
    realized ordinary income (after expense withdrawals + Roth conversion) and
    book the real SS tax into the running totals (CONSERVATION #18a).

    ``other_agi`` for the IRS provisional-income formula is all recognized
    income EXCLUDING the taxable SS itself: the current ordinary income plus the
    year's realized capital gains (``year_ordinary_income`` +
    ``year_investment_income``, per return). SS tax was quoted, not recognized,
    in ``_collect_social_security``. The final taxable SS is then recognized into
    ``year_ordinary_income`` and its tax booked once.

    Returns the FINAL (booked) SS tax so the caller can net it against SS income.
    """
    if not cfg.INCLUDE_SOCIAL_SECURITY or ss_income <= 0:
        return 0.0

    ss_tax = 0.0
    for owner, ss_part in _social_security_by_return(portfolio, ss_income):
        taxable_ss = cfg.calculate_taxable_social_security(
            ss_part, portfolio._return_magi(owner),
            years_from_start=max(0, (portfolio.current_your_age or cfg.YOUR_AGE) - cfg.YOUR_AGE),
            status=portfolio.return_status[owner],
        )
        # Final benefits/taxable split for the ACA add-back: benefits less
        # taxable is added to AGI for premium-tax-credit MAGI in Pass 2.
        portfolio.year_ss_benefits[owner] = float(ss_part)
        portfolio.year_ss_taxable[owner] = float(taxable_ss)
        if taxable_ss > 0:
            ss_tax += portfolio.calculate_marginal_tax_on_income(
                taxable_ss, is_state_taxable=False, owner=owner)
            # Taxable SS is now inside year_ordinary_income; conversion
            # sizing must not count it a second time.
            portfolio._ss_tax_recognized[owner] = True
    if ss_tax <= 0:
        return 0.0

    portfolio.total_ss_taxes_paid += ss_tax
    portfolio.total_taxes_paid += ss_tax
    return ss_tax


def _assemble_health_ltc_car_expenses(
    portfolio: AccountPortfolio, your_age: int, adjusted_expenses: float,
    healthcare_factor: float
) -> Tuple[float, float, float]:
    """
    Quote the PROVISIONAL health-insurance premium (Pass 1), model long-term care
    for ages 85+, and compute the one-time car outlay for this year.

    Returns (health_insurance, ltc_cost, car_cost).
    """
    # ------------------------------------------------------------------
    # Health insurance (ACA subsidy before 65, Medicare + IRMAA after) is
    # MAGI-driven, but the premium is itself an expense that drives the
    # withdrawals which realize the LTCG and Roth-conversion income that make
    # up MAGI. That circularity is resolved with a two-pass estimate:
    #
    #   Pass 1 (here): quote a PROVISIONAL premium from the income known so far
    #                  (RMDs + taxable SS) plus the historical expenses*0.5
    #                  proxy, purely to size this year's withdrawals. This uses
    #                  the side-effect-free quote (does not touch premium totals).
    #   Pass 2 (below, after withdrawals + Roth conversion): recompute the
    #                  premium from ACTUAL ACA MAGI = year_ordinary_income +
    #                  year_investment_income (realized gains + conversion
    #                  income) + nontaxable Social Security, record it, and
    #                  fund any shortfall vs the provisional premium with a
    #                  supplemental withdrawal (re-quoting if that withdrawal
    #                  itself raises MAGI). The Medicare/IRMAA part reads
    #                  MAGI from two years earlier in both passes, so it does
    #                  not move between them.
    # ------------------------------------------------------------------
    # ACA MAGI counts all of Social Security; year_ordinary_income does not
    # yet hold even the taxable part, so add the year's benefits whole.
    provisional_agi = (portfolio.year_ordinary_income + (adjusted_expenses * 0.5)
                       + sum(portfolio.year_ss_benefits.values()))
    health_insurance = portfolio.quote_health_insurance_cost(
        your_age, provisional_agi, healthcare_factor,
        magi_by_return=portfolio.current_magi_by_return(provisional_agi),
    )

    # Long-term care (LTC) modeling for ages 85+
    ltc_cost = 0.0
    if cfg.LTC_ENABLED and your_age >= cfg.LTC_START_AGE:
        # Determine if LTC is needed this year (cached for consistency across calculations)
        if your_age not in portfolio.ltc_needs_by_age:
            # First time at this age - do a stochastic draw
            import random
            portfolio.ltc_needs_by_age[your_age] = random.random() < cfg.LTC_PROBABILITY

        needs_ltc = portfolio.ltc_needs_by_age[your_age]
        ltc_cost = cfg.calculate_ltc_cost(your_age, healthcare_factor, needs_ltc)
        portfolio.total_ltc_costs += ltc_cost

    # Lifecycle car purchase (retirement phase): a one-time cash outlay folded
    # into this year's expenses so it flows through the normal withdrawal +
    # solvency machinery. OFF by default -> calculate_car_purchase returns 0.
    car_cost = cfg.calculate_car_purchase(your_age)
    return health_insurance, ltc_cost, car_cost


def _unspend_year_withdrawals(portfolio: AccountPortfolio, amount: float) -> None:
    """Take ``amount`` back out of this year's withdrawal accumulator, pro rata
    across the source buckets, because cash that was withdrawn was put back into
    the portfolio instead of spent. Keeps the withdrawal log's "money consumed"
    consistent with the balances. The log's per-source figures are gross of tax,
    so the tax already paid on the returned cash stays in the log."""
    wk = portfolio._current_year_withdrawals
    total = sum(wk.values())
    if amount <= 0 or total <= 0:
        return
    keep = max(0.0, 1.0 - amount / total)
    for key in wk:
        wk[key] *= keep


def _fund_net_expenses(
    portfolio: AccountPortfolio, your_age: int, adjusted_expenses: float,
    health_insurance: float, ltc_cost: float, car_cost: float,
    ss_income: float, ss_tax: float, rmd_total: float, rmd_tax: float,
    college_529_withdrawn: float, healthcare_factor: float,
    partner_income: float = 0.0, partner_magi: float = 0.0,
    sepp_total: float = 0.0, sepp_tax: float = 0.0,
    pension_total: float = 0.0, pension_tax: float = 0.0,
) -> Tuple[bool, float]:
    """
    Fund this year's net expenses via tax-efficient withdrawals, run the Roth
    conversion, true-up the health-insurance premium from actual MAGI (Pass 2),
    and apply the solvency check.

    ``partner_income`` is the after-tax take-home of a partner who is STILL
    WORKING while the primary is retired (separate-partner-retirement-age
    feature); it offsets the withdrawal need just like Social Security / RMD
    proceeds, and any surplus is banked into taxable brokerage by the existing
    surplus path below. ``partner_magi`` is that partner's earned income; it is
    already part of year_ordinary_income (seeded by simulate_retirement_year),
    so the Pass-2 ACA/IRMAA MAGI includes it. Both default to 0.0 -> byte-identical when the partner isn't
    working (the household-wide behavior that predates the feature).

    Returns (solvent, rmd_total, reinvested_surplus). ``solvent`` is False when
    withdrawals cannot cover the shortfall-tolerance fraction of net expenses.
    ``rmd_total`` is
    returned unchanged for the caller's downstream log flush.
    """
    total_expenses = adjusted_expenses + health_insurance + ltc_cost + car_cost

    # Calculate net expenses after SS income (minus SS tax), RMD after-tax proceeds, and 529 withdrawals
    ss_after_tax = ss_income - ss_tax
    rmd_after_tax = rmd_total - rmd_tax
    # 72(t) SEPP proceeds are after-tax cash in hand, so they reduce what has to
    # be withdrawn this year exactly like SS or RMD proceeds do.
    sepp_after_tax = max(0.0, sepp_total - sepp_tax)
    # Pension cash after its tax offsets the withdrawal need the same way;
    # any surplus is banked by the reinvested-surplus path below.
    pension_after_tax = pension_total - pension_tax
    covering_income = (ss_after_tax + rmd_after_tax + sepp_after_tax
                       + pension_after_tax
                       + college_529_withdrawn + partner_income)
    net_expenses = total_expenses - covering_income

    # CONSERVATION (#4): when after-tax SS + RMD proceeds + 529 withdrawals exceed
    # this year's spending, the excess cash is NOT destroyed. RMDs are mandatory
    # withdrawals that drained real traditional balances; proceeds not needed for
    # spending are, in reality, reinvested into a taxable brokerage account. Deposit
    # the positive surplus back into the portfolio instead of clamping it away.
    reinvested_surplus = 0.0
    if net_expenses < 0:
        reinvested_surplus = -net_expenses
        portfolio._deposit_taxable(reinvested_surplus)
        net_expenses = 0.0

    # Split expenses into medical and other (for HSA withdrawal optimization)
    medical_portion = MEDICAL_EXPENSE_PORTION_PRE_MEDICARE if your_age < cfg.MEDICARE_AGE else MEDICAL_EXPENSE_PORTION_POST_MEDICARE
    medical_expenses = net_expenses * medical_portion
    other_expenses = net_expenses - medical_expenses

    # Withdraw with early withdrawal penalty awareness
    withdrawn_medical, tax_medical = portfolio.withdraw_tax_efficient(
        medical_expenses, is_medical=True, your_age=your_age
    )
    withdrawn_other, tax_other = portfolio.withdraw_tax_efficient(
        other_expenses, is_medical=False, your_age=your_age
    )

    # Roth conversion (fill up lower brackets before SS kicks in)
    # IMPORTANT: must run AFTER expense withdrawals so year_ordinary_income reflects
    # all income recognized this year, preventing accidental bracket overflow
    roth_conversion, roth_tax = portfolio.perform_roth_conversion(your_age)

    # CONSERVATION (#3): perform_roth_conversion books the conversion income tax
    # into the running totals but the converted principal moved intact from
    # traditional to Roth, so the tax itself must come from somewhere. The standard
    # modeling assumption is that Roth-conversion tax is paid from OUTSIDE funds
    # (taxable/cash), not by shrinking the conversion. Fund it with a real
    # withdrawal so total portfolio dollars actually decrease by the tax paid.
    roth_tax_shortfall = 0.0
    if roth_tax > 0:
        _gross, _cost, roth_tax_shortfall = portfolio.pay_roth_conversion_tax(
            roth_tax, your_age=your_age)

    total_withdrawn = withdrawn_medical + withdrawn_other
    # NET cash actually delivered to spending: taxes and penalties on a withdrawal
    # do not pay for groceries. The solvency test below compares this (not the
    # gross) against the need — otherwise a year is declared solvent after the
    # portfolio is emptied while expenses go underfunded by the whole tax bill.
    net_delivered = (withdrawn_medical - tax_medical) + (withdrawn_other - tax_other)

    # ------------------------------------------------------------------
    # SS tax true-up (CONSERVATION #18a): _collect_social_security only QUOTED a
    # provisional SS tax from RMD-only income. Now that expense withdrawals + the
    # Roth conversion have recognized the rest of the year's ordinary income,
    # recompute the taxable-SS portion from the full provisional income and book
    # the real SS tax. The taxable-SS portion is now recognized into
    # year_ordinary_income (so the health-premium true-up below sees it too). The
    # provisional SS tax was already netted into covering_income when sizing the
    # withdrawals, so only the ADDITIONAL tax vs the provisional quote is an
    # unfunded shortfall -- fund that delta with a real withdrawal.
    # ------------------------------------------------------------------
    real_ss_tax = _true_up_social_security_tax(portfolio, ss_income, ss_tax)
    ss_tax_shortfall = real_ss_tax - ss_tax
    if ss_tax_shortfall > 0:
        extra_ss_withdrawn, extra_ss_cost = portfolio.withdraw_tax_efficient(
            ss_tax_shortfall, is_medical=False, your_age=your_age
        )
        withdrawn_other += extra_ss_withdrawn
        total_withdrawn += extra_ss_withdrawn
        # Net, not gross: the tax on this supplemental withdrawal does not
        # pay the SS tax bill. Crediting the gross figure declared the year
        # solvent when the portfolio emptied delivering less than the need.
        net_delivered += extra_ss_withdrawn - extra_ss_cost
        net_expenses += ss_tax_shortfall

    # ------------------------------------------------------------------
    # Pass 2: true-up health insurance from ACTUAL MAGI.
    # Withdrawals above realized LTCG (year_investment_income) and the Roth
    # conversion added ordinary income (year_ordinary_income). Recompute the
    # premium from real MAGI = ordinary + investment income and record it. If
    # the true premium exceeds the provisional one that sized the withdrawals,
    # fund the delta with a supplemental withdrawal so the year stays solvent.
    # ------------------------------------------------------------------
    # A working partner's pay is already in year_ordinary_income (seeded at the
    # start of simulate_retirement_year), so partner_magi is not added again.
    # ACA MAGI: household MAGI with EFFECTIVE capital income (loss
    # carryforward applied, not raw realized gain/loss) plus nontaxable
    # Social Security add-back. IRMAA reads two-year-old MAGI per return.
    def _actual_aca_magi():
        return (portfolio._household_magi()
                + portfolio.ss_aca_addback("you")
                + portfolio.ss_aca_addback("partner"))

    actual_magi = _actual_aca_magi()
    true_parts = portfolio.quote_health_insurance_parts(
        your_age, actual_magi, healthcare_factor,
        magi_by_return=portfolio.current_magi_by_return(actual_magi),
    )
    true_health_insurance = true_parts[0] + true_parts[1]
    # The year's logged premium becomes the true one (the logged row is this year's).
    if portfolio.spending_log and portfolio.spending_log[-1].get("age") == int(your_age):
        portfolio.spending_log[-1]["health"] = float(true_health_insurance)
        # Did income clear the 400% FPL cliff this year, and what credit did that cost?
        cliff = portfolio.marketplace_cliff(
            your_age, actual_magi, healthcare_factor,
            magi_by_return=portfolio.current_magi_by_return(actual_magi))
        if cliff is not None:
            portfolio.spending_log[-1].update(
                magi=float(actual_magi), aca_over=bool(cliff[0]), aca_lost=float(cliff[1]))
    # Record the TRUE premium into the running totals (once), split by part
    # so an age-gapped spouse's marketplace cost is not booked as Medicare.
    portfolio.total_medicare_premiums += true_parts[0]
    portfolio.total_aca_premiums += true_parts[1]

    premium_shortfall = true_health_insurance - health_insurance
    if premium_shortfall > 0:
        # The extra premium was not covered by the Pass-1 withdrawals. Fund it
        # now (non-medical: a health-insurance premium is not a qualified HSA
        # medical expense). That supplemental withdrawal can itself realize
        # income and push ACA MAGI over the 400% cliff (or up a subsidy
        # band), so re-quote from the post-withdrawal MAGI and fund any
        # further delta, bounded: the premium is capped at full price, so
        # this fixed point is reached in a couple of passes (eight allowed,
        # so a cliff crossed only on a late re-quote is still funded rather
        # than merely booked). (IRMAA does not move: it reads two-year-old
        # MAGI; this year's spike lands in the recorded history for the
        # premium year two years out.)
        for _pass in range(8):
            extra_withdrawn, extra_cost = portfolio.withdraw_tax_efficient(
                premium_shortfall, is_medical=False, your_age=your_age
            )
            withdrawn_other += extra_withdrawn
            total_withdrawn += extra_withdrawn
            # Net of the withdrawal's own tax/penalties, as above: crediting
            # the gross amount inflated the solvency test by that tax.
            net_delivered += extra_withdrawn - extra_cost
            net_expenses += premium_shortfall
            _requote_magi = _actual_aca_magi()
            requoted_parts = portfolio.quote_health_insurance_parts(
                your_age, _requote_magi, healthcare_factor,
                magi_by_return=portfolio.current_magi_by_return(_requote_magi),
            )
            requoted = requoted_parts[0] + requoted_parts[1]
            if requoted <= true_health_insurance + 0.01:
                break
            delta = requoted - true_health_insurance
            # Book the additional premium by part, and keep the logged
            # premium/MAGI at the final figures.
            portfolio.total_medicare_premiums += requoted_parts[0] - true_parts[0]
            portfolio.total_aca_premiums += requoted_parts[1] - true_parts[1]
            true_parts = requoted_parts
            true_health_insurance = requoted
            actual_magi = _actual_aca_magi()
            if portfolio.spending_log and portfolio.spending_log[-1].get("age") == int(your_age):
                portfolio.spending_log[-1]["health"] = float(true_health_insurance)
                cliff = portfolio.marketplace_cliff(
                    your_age, actual_magi, healthcare_factor,
                    magi_by_return=portfolio.current_magi_by_return(actual_magi))
                if cliff is not None:
                    portfolio.spending_log[-1].update(
                        magi=float(actual_magi), aca_over=bool(cliff[0]),
                        aca_lost=float(cliff[1]))
            premium_shortfall = delta
    elif premium_shortfall < 0:
        # The Pass-1 withdrawals were sized on a higher provisional premium.
        # Lower the need by the excess, then return to taxable brokerage only
        # what Pass 1 really delivered beyond the true need (never more than the
        # excess). ``net_expenses`` is the clamped Pass-1 need and
        # ``reinvested_surplus`` is the part clamped away, so their difference is
        # the signed need: surplus = excess - Pass-1 shortfall. When Pass 1 fell
        # short, nothing is returned. Solvency is judged BEFORE the deposit.
        excess_premium = -premium_shortfall
        pass1_short = max(0.0, net_expenses - net_delivered)
        premium_returned = max(0.0, excess_premium - pass1_short)
        net_expenses = max(0.0, net_expenses - excess_premium)
        if premium_returned > 0:
            portfolio._deposit_taxable(premium_returned)
            reinvested_surplus += premium_returned
            portfolio._premium_excess_returned = premium_returned
            _unspend_year_withdrawals(portfolio, min(premium_returned, net_delivered))

    # Solvency is judged on NET cash delivered, not gross withdrawn: taxes and
    # penalties reduce what is available to spend. Using the gross figure reported
    # depletion a year late and could turn a final-year depletion into a counted
    # success. (A premium excess is returned only after this test would pass.)
    if roth_tax_shortfall > GROSSUP_TOLERANCE:
        # The conversion tax itself could not be paid from the portfolio:
        # the year is not solvent merely because living expenses were met.
        return False, rmd_total, reinvested_surplus
    if _fell_short(net_delivered, net_expenses):
        return False, rmd_total, reinvested_surplus

    return True, rmd_total, reinvested_surplus


def _flush_withdrawal_log(
    portfolio: AccountPortfolio, your_age: int, rmd_total: float,
    pre_withdrawal_total: float, taxes_start: float, niit_start: float,
    ss_tax_start: float, penalties_start: float,
    roth_conversion_start: float = 0.0, roth_conversion_tax_start: float = 0.0,
    reinvested_surplus: float = 0.0, state_tax_start: float = 0.0,
    sepp_total: float = 0.0,
) -> None:
    """
    Append this retirement year's consolidated withdrawal + tax-attribution row
    to portfolio.withdrawal_log, using the pre-withdrawal snapshot as denominator
    and the start-of-year running-total snapshots for per-year tax deltas.
    """
    if not portfolio.record_history:
        return
    # --- Per-year withdrawal tracking: flush the accumulator into the log ---
    # RMDs drain traditional balances and are the functional equivalent of a
    # mandatory withdrawal, so they count toward the year's withdrawals — BUT any
    # RMD/SS/529 proceeds beyond this year's spending were reinvested into taxable
    # (they never left the portfolio to be spent). Subtract that reinvested
    # surplus so `total`/`withdrawal_pct` reflect money actually consumed, not the
    # forced-out-then-put-back RMD overflow (which otherwise inflated the rate).
    # A premium excess returned to the portfolio came from this year's expense
    # withdrawals (already taken out of the buckets below), not from the RMD.
    # A SEPP payment is a mandatory traditional withdrawal exactly like
    # an RMD; omitting it understated the year's withdrawal total/rate
    # by the whole payment. Mandatory proceeds reinvested as surplus
    # are netted pro-rata across the RMD and SEPP gross amounts.
    mandatory_surplus = max(
        0.0, float(reinvested_surplus) - portfolio._premium_excess_returned)
    mandatory_gross = max(0.0, float(rmd_total)) + max(0.0, float(sepp_total))
    net_mandatory_out = max(0.0, mandatory_gross - mandatory_surplus)
    if mandatory_gross > 0:
        net_rmd_out = net_mandatory_out * max(0.0, float(rmd_total)) / mandatory_gross
        net_sepp_out = net_mandatory_out - net_rmd_out
    else:
        net_rmd_out = net_sepp_out = 0.0
    wk = portfolio._current_year_withdrawals
    total_wd = (
        wk.get('cash', 0.0) + wk.get('taxable', 0.0) + wk.get('traditional', 0.0)
        + wk.get('roth', 0.0) + wk.get('hsa', 0.0) + net_mandatory_out
    )
    denom = max(1.0, pre_withdrawal_total)
    # Per-year tax attribution (ADDITIVE / backward compatible): end-of-year minus
    # start-of-year deltas of the cumulative running totals. `total_taxes_paid`
    # rolls in penalties (withdraw_tax_efficient adds taxes+penalties), so subtract
    # the penalty delta to report pure taxes. Components that are readily separable
    # (SS tax, NIIT, early-withdrawal penalties) are logged alongside the total.
    year_penalties = portfolio.total_early_withdrawal_penalties - penalties_start
    year_ss_tax = portfolio.total_ss_taxes_paid - ss_tax_start
    year_niit = portfolio.total_niit_paid - niit_start
    year_state_tax = portfolio.total_state_taxes_paid - state_tax_start
    year_total_taxes = (portfolio.total_taxes_paid - taxes_start) - year_penalties
    # finding #14 — Roth-conversion delta for THIS year (traditional -> Roth
    # transfer, not a withdrawal/spend). Reported as its own field so chart
    # code can render it as a distinct, clearly-labeled transfer band rather
    # than folding it silently into `total_taxes` (only the conversion tax
    # previously showed up there) or `traditional`/`roth` withdrawals (neither
    # of which the conversion touches — see perform_roth_conversion, which
    # moves balances directly and never goes through withdraw_tax_efficient).
    year_roth_conversion = portfolio.total_roth_conversions - roth_conversion_start
    year_roth_conversion_tax = portfolio.roth_conversion_taxes - roth_conversion_tax_start
    portfolio.withdrawal_log.append({
        'age': int(your_age),
        'cash': float(wk.get('cash', 0.0)),
        'taxable': float(wk.get('taxable', 0.0)),
        # RMDs drain traditional balances — fold the net (post-reinvestment) RMD
        # outflow into the traditional bucket so total == sum of buckets.
        'traditional': float(wk.get('traditional', 0.0) + net_mandatory_out),
        'roth': float(wk.get('roth', 0.0)),
        'hsa': float(wk.get('hsa', 0.0)),
        'total': float(total_wd),
        'portfolio_value': float(pre_withdrawal_total),
        'withdrawal_pct': float(total_wd / denom),
        # --- RMD attribution (ADDITIVE — does not change any total above) ---
        # `traditional` above is forced RMDs + chosen draws combined, so the UI
        # previously could not show how much of a year's draw was MANDATORY.
        # These split it without altering `traditional`/`total`/`withdrawal_pct`:
        #   rmd_gross         the full IRS-forced withdrawal for the year
        #   rmd_spent         the part that funded spending (== the amount folded
        #                     into `traditional`; the remainder was reinvested)
        #   traditional_chosen  discretionary traditional draws only
        # Invariant: traditional == traditional_chosen + rmd_spent + sepp_spent.
        'rmd_gross': float(max(0.0, float(rmd_total))),
        'rmd_spent': float(net_rmd_out),
        'sepp_gross': float(max(0.0, float(sepp_total))),
        'sepp_spent': float(net_sepp_out),
        'traditional_chosen': float(wk.get('traditional', 0.0)),
        # Real per-year taxes paid this retirement year (see comment above).
        'total_taxes': float(max(0.0, year_total_taxes)),
        'ss_tax': float(max(0.0, year_ss_tax)),
        'niit': float(max(0.0, year_niit)),
        # The state-income-tax part of total_taxes (federal = total_taxes - niit - state_tax).
        'state_tax': float(max(0.0, year_state_tax)),
        'penalties': float(max(0.0, year_penalties)),
        # Transfer, NOT spending/withdrawal — deliberately excluded from `total`.
        # Pension cash received this year (income, not a withdrawal).
        'pension': float(max(0.0, getattr(portfolio, "_current_year_pension", 0.0))),
        'roth_conversion': float(max(0.0, year_roth_conversion)),
        'roth_conversion_tax': float(max(0.0, year_roth_conversion_tax)),
    })


def simulate_retirement_year(
    portfolio: AccountPortfolio,
    your_age: int,
    expenses: float,
    annual_return: float,
    inflation_factor: float = 1.0,
    retirement_age: int = 50,
    healthcare_factor: float = None,
    partner_income: float = 0.0,
    partner_magi: float = 0.0,
    partner_working: bool = False,
) -> bool:
    """
    Simulate one year of retirement with realistic tax modeling.

    Includes:
    - RMD calculations and taxation
    - Social Security with proper taxation (up to 85% taxable)
    - Roth conversion strategy
    - Health insurance (ACA/Medicare with IRMAA)
    - Early withdrawal penalties before 59.5
    - NIIT on investment income
    - Standard deduction applied to federal taxes
    - Dynamic spending adjustment (guardrails)
    - Return-based discretionary spending adjustment

    ALL-REAL frame: ``inflation_factor`` is the GENERAL factor (constant 1.0 in the
    all-real convention) and applies to real-flat liabilities -- Social Security
    (COLA-indexed, so real-flat is correct), the guardrail target, and 529/college.
    ``healthcare_factor`` is the healthcare-category factor (grows at the real-excess
    rate) and applies to the categories that outpace general CPI: ACA/Medicare
    premiums and long-term care. If not supplied it defaults to ``inflation_factor``
    so direct callers/tests keep their prior single-factor behavior.
    """
    if healthcare_factor is None:
        healthcare_factor = inflation_factor
    # Age-aware reset: restores income a housing event recognized for this
    # year before the reset (home-sale gain) instead of wiping it.
    portfolio.reset_yearly_income(your_age)
    # A partner still working while you're retired: their pay is this year's
    # first income on the return, so withdrawals, Roth conversions and the
    # Social Security formula all stack on top of it (their own tax was netted
    # out of partner_income by working_year_cashflow).
    if partner_magi > 0:
        # ADD to whatever the reset restored (a housing event's draw funding
        # a purchase, recognized before the reset): assigning here wiped
        # that income out of the year's tax stacking, ACA MAGI and IRMAA
        # history whenever a partner was still working.
        portfolio.year_ordinary_income += float(partner_magi)
        if portfolio.two_returns:
            portfolio.year_partner_income += float(partner_magi)
    portfolio.update_ages(your_age)
    # A young child still qualifies for the child tax credit in retirement.
    # It is always on in the portfolio tax: both retired, the nonrefundable
    # part offsets withdrawal/conversion/gain tax on whichever return it is
    # worth most (no earned income, so no refundable part); a still-working
    # partner's wage tax already claimed it, and the marginal booking then
    # adds only the increment a draw unlocks past the refundable cap, at
    # the whole-year MAGI -- never twice, never discarded.
    portfolio.child_credit_in_portfolio_tax = True
    if partner_working:
        # _simulate_partner_working_year seeded the exact Box-1 earned
        # income and state allocation. A direct caller who only passes
        # partner_magi gets it as the earned-income proxy (their AGI).
        if portfolio.child_credit_earned_income.get("partner", 0.0) <= 0:
            portfolio.child_credit_earned_income = {
                "you": 0.0, "partner": max(0.0, float(partner_magi))}
        portfolio._apply_child_credit_state_allocation()
    else:
        portfolio.child_credit_earned_income = {"you": 0.0, "partner": 0.0}
        portfolio.child_credit_state_allocation = None
    if partner_magi > 0:
        # The partner's salary tax (netted out of partner_income) did not
        # reflect the loss carryforward's deduction; credit it to their cash.
        ret = "partner" if portfolio.two_returns else "you"
        partner_income += portfolio._seeded_carryforward_credit(
            {ret: float(partner_magi)})
    portfolio.employer_health_coverage = partner_working and getattr(
        cfg, "PARTNER_EMPLOYER_HEALTH_COVERAGE", False)
    portfolio.update_target_portfolio(inflation_factor)

    # Snapshot cumulative tax/penalty running totals so the per-year deltas can be
    # logged into withdrawal_log below. The engine accumulates all taxes into these
    # running totals (RMD tax, SS tax, LTCG/NIIT via withdraw_tax_efficient, Roth
    # conversion tax, penalties); taking the end-of-year minus start-of-year delta
    # captures the taxes actually attributable to THIS retirement year regardless of
    # which code path recorded them.
    _taxes_start = portfolio.total_taxes_paid
    _niit_start = portfolio.total_niit_paid
    _state_tax_start = portfolio.total_state_taxes_paid
    _ss_tax_start = portfolio.total_ss_taxes_paid
    _penalties_start = portfolio.total_early_withdrawal_penalties
    _roth_conversion_start = portfolio.total_roth_conversions
    _roth_conversion_tax_start = portfolio.roth_conversion_taxes

    # Reset per-year withdrawal accumulator and snapshot pre-withdrawal portfolio.
    # This becomes the denominator for the withdrawal-rate plot.
    portfolio._current_year_withdrawals = {
        'cash': 0.0, 'taxable': 0.0, 'traditional': 0.0, 'roth': 0.0, 'hsa': 0.0,
    }
    portfolio._premium_excess_returned = 0.0
    pre_withdrawal_total = portfolio.get_total_balance()

    # Calculate partner's age
    partner_age = your_age - (cfg.YOUR_AGE - cfg.PARTNER_AGE)

    # Record the age employment ended. The Rule of 55 exception depends on the
    # age you SEPARATED FROM SERVICE, not merely your current age, so capture it
    # the first time we enter the retirement phase.
    if portfolio.separation_age is None:
        portfolio.separation_age = float(retirement_age)
        # The partner leaves work at their own retirement age (theirs, not yours);
        # without one they retire with you.
        _pra = getattr(cfg, "PARTNER_RETIREMENT_AGE", None)
        portfolio.partner_separation_age = (float(_pra) if _pra is not None
                                            else float(partner_age_at_retirement(retirement_age)))

    # Spending guardrails: adjust the discretionary portion of expenses
    # (housing held fixed when MODEL_GUARDRAILS_EXCLUDE_HOUSING).
    # Whether the portfolio rule (a deep fall from the retirement balance, not only a
    # loss year) trims this year -- for the spending log's "deep" flag. Same inputs as
    # the rule inside _apply_spending_guardrails.
    portfolio_rule_trims = cfg.calculate_spending_adjustment(
        portfolio.get_total_balance(), portfolio.target_portfolio_inflation_adjusted) < 1.0
    adjusted_expenses = _apply_spending_guardrails(
        portfolio, expenses, annual_return, your_age, inflation_factor
    )
    # What the rules took off this year (today's dollars, 0 if they raised spending
    # or changed nothing), taken before debt payments are added back.
    guardrail_cut = max(0.0, float(expenses) - float(adjusted_expenses))
    # Consumer debts still owed in retirement: their payments (today's dollars,
    # cfg.debt_payment_for_age) are withdrawn like other spending. Added after
    # the guardrails: a loan payment can't be trimmed in a bad year.
    debt_payment = cfg.debt_payment_for_age(your_age)
    if debt_payment > 0:
        adjusted_expenses += debt_payment

    # RMD collection (drains traditional balances, computes RMD tax).
    rmd_total, rmd_tax = _collect_rmds(portfolio, your_age, partner_age,
                                       partner_working=partner_working)

    # 72(t) SEPP: a fixed, penalty-free draw from traditional accounts that,
    # once started, must run for the longer of 5 years or until 59.5.
    sepp_total, sepp_tax = _collect_sepp(portfolio, your_age)

    # Pensions first: their taxable part is ordinary income the Social
    # Security provisional-income formula and conversion room stack on.
    pension_total, pension_tax = _collect_pensions(portfolio, your_age)

    # Social Security income + tax on its taxable portion.
    ss_income, ss_tax = _collect_social_security(portfolio, your_age, inflation_factor)

    # 529 withdrawals for college expenses (tax-free)
    college_529_withdrawn = portfolio.withdraw_529_for_college(your_age, inflation_factor)

    # Health / LTC / car expense assembly (Pass-1 provisional premium).
    health_insurance, ltc_cost, car_cost = _assemble_health_ltc_car_expenses(
        portfolio, your_age, adjusted_expenses, healthcare_factor
    )

    # Record this year's spending for the cross-scenario spending-range chart.
    # 'living' is the guardrail-adjusted base living expense (what markets +
    # guardrails flex); 'total' adds healthcare + LTC + car. Recorded in today's
    # (real) dollars, consistent with the all-real engine frame.
    if portfolio.record_history:
        portfolio.spending_log.append({
        "age": int(your_age),
        "living": float(adjusted_expenses),
        "total": float(adjusted_expenses + health_insurance + ltc_cost + car_cost),
        # How much the portfolio and return rules trimmed this year (retirement
        # years only), for the "chance you ever cut spending" figure.
        "cut": guardrail_cut,
        # True when the portfolio rule (a deep fall from the retirement balance) was
        # part of this year's trim, not only the loss-year rule.
        "deep": bool(guardrail_cut > 0 and portfolio_rule_trims),
        # The premium (ACA before 65, Medicare after), so the spending chart can
        # show what the engine really pays. Trued up from actual MAGI in
        # _fund_net_expenses.
        "health": float(health_insurance),
    })

    # Net-expense withdrawals + Roth conversion + premium true-up + solvency.
    # A still-working partner's take-home (partner_income) offsets the withdrawal
    # need and their earned income (partner_magi) is folded into the ACA/IRMAA
    # MAGI; both are 0.0 unless the separate-partner-retirement-age feature has
    # the partner working past the primary's retirement.
    solvent, rmd_total, reinvested_surplus = _fund_net_expenses(
        portfolio, your_age, adjusted_expenses, health_insurance, ltc_cost,
        car_cost, ss_income, ss_tax, rmd_total, rmd_tax, college_529_withdrawn,
        healthcare_factor, partner_income=partner_income, partner_magi=partner_magi,
        sepp_total=sepp_total, sepp_tax=sepp_tax,
        pension_total=pension_total, pension_tax=pension_tax,
    )
    if not solvent:
        return False

    # Record this year's MAGI per return for the IRMAA lookback two years
    # out (conversions/gains at 63-64 price Medicare at 65-66).
    portfolio.record_magi_history(your_age)

    # Withdrawal-log flush for this retirement year.
    _flush_withdrawal_log(
        portfolio, your_age, rmd_total, pre_withdrawal_total,
        _taxes_start, _niit_start, _ss_tax_start, _penalties_start,
        _roth_conversion_start, _roth_conversion_tax_start,
        reinvested_surplus=reinvested_surplus, state_tax_start=_state_tax_start,
        sepp_total=sepp_total,
    )

    # Apply the return the CALLER passed in. ``_run_retirement_phase`` builds it
    # from the historical stress sequence when one was supplied, else from a
    # correlated parametric draw, so re-drawing here would (and previously did)
    # mean no historical sequence ever reached the portfolio, the
    # RETURN_BASED_SPENDING guardrail reacted to a return the portfolio never
    # earned, and two RNG draws were burned per retirement year. Passing -30%
    # used to produce +29.7% growth. This now matches simulate_accumulation_year,
    # which has always applied its argument directly.
    portfolio.apply_returns(annual_return)

    return True


def _run_retirement_phase(portfolio, retirement_age, inflation_factors,
                          historical_returns, verbose, partner_working_at,
                          replay_years: Optional[List[int]] = None) -> bool:
    """Run the decumulation phase from ``retirement_age`` to ``cfg.plan_end_age()``.

    Shared by ``run_detailed_simulation`` (fixed retirement age) and
    ``run_detailed_simulation_networth`` (retire when net worth hits a target).
    ``partner_working_at(age) -> bool`` decides whether the partner still earns in
    a given retirement year (for the separate-partner-retirement-age feature);
    pass ``lambda a: False`` when both retire together. Returns True while solvent,
    False the first year withdrawals can't be funded. Set the retirement baseline
    (``portfolio.set_retirement_baseline``) before calling. ``replay_years``
    (``historical_replay_years``) replays real market years instead of drawing.
    """
    years_until_retirement = retirement_age - cfg.YOUR_AGE
    years_in_retirement = cfg.plan_end_age() - retirement_age
    for year in range(years_in_retirement):
        current_age = retirement_age + year
        current_year = cfg.CURRENT_YEAR + years_until_retirement + year

        # Housing events landing in retirement must run BEFORE expenses are
        # computed so this year's housing reflects the purchase or sale. No-op
        # without a housing timeline.
        portfolio.apply_housing_events(current_age)

        base_expenses = calculate_retirement_expenses(
            current_age, inflation_factors, retirement_age=retirement_age,
            portfolio=portfolio,
        )

        historical_year_index = years_until_retirement + year
        if replay_years is not None:
            annual_return = historical_replay_return(
                replay_years[historical_year_index], current_age, retirement_age)
        elif historical_returns and historical_year_index < len(historical_returns):
            # NOTE: NOMINAL config returns deflated to REAL by the single-year general
            # inflation rate (see accumulation-phase note above for the bug this fixes).
            single_year_inflation = cfg.INFLATION_RATES['general']
            stock_return = historical_returns[historical_year_index] - single_year_inflation
            # Bonds are a stochastic draw correlated (rho) to the historical
            # stock shock, not the fixed EXPECTED_BOND_RETURN.
            bond_return = generate_correlated_bond_for_stock(stock_return)
            stock_alloc, bond_alloc = cfg.calculate_asset_allocation(current_age, retirement_age)
            _validate_allocation(stock_alloc, bond_alloc)
            annual_return = stock_alloc * stock_return + bond_alloc * bond_return
            annual_return = clamp_return(annual_return)
        else:
            # Correlated arithmetic returns, after fees
            stock_alloc, bond_alloc = cfg.calculate_asset_allocation(current_age, retirement_age)
            annual_return = calculate_blended_return(stock_alloc, bond_alloc)

        # Partner still working after the primary retired (feature): make their
        # 401(k)/Roth contributions and hand their take-home to the year's
        # funding as an income offset (surplus is banked), plus their wages to
        # the ACA/IRMAA MAGI. Zero when partner_working_at returns False.
        partner_income = 0.0
        partner_magi = 0.0
        if partner_working_at(current_age):
            years_from_start = current_age - cfg.YOUR_AGE
            married = cfg.normalize_filing_status() == cfg._FILING_MFJ
            p_after_tax, p_taxable, p_roth = _simulate_partner_working_year(
                portfolio, current_age, current_year, years_from_start, married
            )
            # Net cash the partner brings home = after-tax minus the after-tax
            # elective they already funded (Roth), mirroring how the accumulation
            # residual nets partner electives before the brokerage sweep.
            partner_income = max(0.0, p_after_tax - p_roth)
            partner_magi = p_taxable

        success = simulate_retirement_year(
            portfolio, current_age, base_expenses, annual_return,
            inflation_factors['general'], retirement_age,
            healthcare_factor=inflation_factors['healthcare'],
            partner_income=partner_income, partner_magi=partner_magi,
            partner_working=partner_working_at(current_age),
        )

        if not success:
            if verbose:
                print(f"  Ran out of money at age {current_age}")
            return False

        update_inflation_factors(inflation_factors)

        portfolio.record_year(current_year + 1, current_age + 1)
        if verbose and year % 10 == 0:
            print(f"  Age {current_age}: ${portfolio.get_total_balance()/1e6:.2f}M")

    return True


def _seed_rngs(seed: Optional[int]) -> None:
    """Seed both random sources the engine draws from (numpy and ``random``).
    ``None`` leaves them as they are. An out-of-range seed raises ValueError
    (see ``_validate_seed``) instead of numpy's, before either RNG is touched."""
    seed = _validate_seed(seed)
    if seed is not None:
        np.random.seed(seed)
        import random as random_module
        random_module.seed(seed)


def path_seed(seed: Optional[int], i: int) -> Optional[int]:
    """Seed of path ``i`` in a seeded Monte Carlo batch: ``seed + i``.

    Every path restarts its own random stream, so a path's market draws don't
    depend on how many numbers the paths before it used. With one stream per
    batch, a small input change that alters one path's draw count (it fails a
    year sooner, or an event fires) shifted every later path onto different
    numbers, and the success rate jumped by points instead of moving smoothly.
    It also makes a run split into chunks (seed of a chunk = seed + its first
    path's index) give exactly the paths of one unsplit run.

    The sum wraps modulo 2**32: a base seed near the top of the valid range
    used to overflow on the last paths, which then crashed and were dropped
    from the success denominator. Wrapping only changes inputs that used to
    crash; every previously valid path seed is unchanged, and split/unsplit
    equivalence still holds because both sides wrap identically."""
    seed = _validate_seed(seed)
    if seed is None:
        return None
    if isinstance(i, bool) or not isinstance(i, (int, np.integer)) or int(i) < 0:
        raise ValueError(f"path index must be a non-negative integer, got {i!r}")
    return (seed + int(i)) % (SEED_MAX + 1)


def run_detailed_simulation(
    retirement_age: int,
    verbose: bool = False,
    historical_sequence: Optional[str] = None,
    random_seed: Optional[int] = None,
    historical_start_year: Optional[int] = None,
    record_history: bool = True,
) -> Tuple[bool, AccountPortfolio]:
    """
    Run full simulation with all features.

    Args:
        retirement_age: Age to retire at
        verbose: Print progress updates
        historical_sequence: Use historical returns sequence (e.g., 'dot_com_crisis')
        random_seed: Optional seed for reproducible results
        historical_start_year: Replay real market history with retirement
            starting in this calendar year (see ``historical_replay_years`` and
            ``historical_replay_return``): every year's stock and bond returns
            come from historical_returns.py, with no random market draws. The
            non-market draws (healthcare inflation, long-term care) still use
            ``random_seed``. Can't be combined with ``historical_sequence``.
    """
    if historical_start_year is not None and historical_sequence:
        raise ValueError("pass historical_sequence or historical_start_year, not both")
    # Validate before seeding: an unknown sequence used to fall through to a
    # plain parametric run (silently the wrong mode), and a bad seed should
    # not leave the RNGs half-seeded.
    _validate_seed(random_seed)
    if historical_sequence and historical_sequence not in cfg.SEQUENCE_TESTS:
        raise ValueError(
            f"unknown historical_sequence {historical_sequence!r}; "
            f"expected one of {sorted(cfg.SEQUENCE_TESTS)}")
    _seed_rngs(random_seed)

    # Guard: if retirement_age is less than current age, clamp to current age
    # (treat as "retire right now") so the simulation doesn't rewind time.
    if retirement_age < cfg.YOUR_AGE:
        retirement_age = cfg.YOUR_AGE
    replay_years = (historical_replay_years(retirement_age, historical_start_year)
                    if historical_start_year is not None else None)

    portfolio = create_initial_portfolio()
    portfolio.record_history = record_history
    inflation_factors = {'general': 1.0, 'healthcare': 1.0, 'childcare': 1.0}
    historical_returns = []
    if historical_sequence:
        historical_returns = cfg.get_historical_returns_for_sequence(historical_sequence)

    portfolio.record_year(cfg.CURRENT_YEAR, cfg.YOUR_AGE)
    years_until_retirement = retirement_age - cfg.YOUR_AGE

    # ------------------------------------------------------------------
    # Partner retirement timing (separate-partner-retirement-age feature).
    # ``_partner_working_at(your_age)`` reports whether the partner is still
    # earning in the year the primary is that age. When PARTNER_RETIREMENT_AGE is
    # None (the default) or there is no partner, it exactly tracks the primary's
    # own working state, so both loops below reproduce the original household-wide
    # switch byte-for-byte. Set it and the partner can retire before the primary
    # (stop earning during accumulation) or after (keep earning into retirement).
    # A single household has no partner, so no partner working years at all.
    # ------------------------------------------------------------------
    _partner_ret_age = getattr(cfg, "PARTNER_RETIREMENT_AGE", None)
    _has_partner = cfg.has_partner()
    _age_gap = cfg.YOUR_AGE - cfg.PARTNER_AGE  # primary_age - partner_age (constant)

    def _partner_working_at(your_age_now: int) -> bool:
        if not _has_partner:
            return False
        if _partner_ret_age is None:
            return your_age_now < retirement_age  # default: partner retires with primary
        return (your_age_now - _age_gap) < int(_partner_ret_age)

    # Accumulation phase
    for year in range(years_until_retirement):
        current_age = cfg.YOUR_AGE + year
        current_year = cfg.CURRENT_YEAR + year

        if replay_years is not None:
            # Real market data: applied as is, not clamped.
            annual_return = historical_replay_return(replay_years[year], current_age,
                                                     retirement_age)
        elif historical_returns and year < len(historical_returns):
            # NOTE: historical_returns from config.py HISTORICAL_RETURNS are NOMINAL
            # and must be deflated to REAL to match the all-real engine frame.
            # Subtract the SINGLE-YEAR general inflation rate (not the cumulative
            # factor). The old code subtracted (inflation_factors['general'] - 1.0),
            # a cumulative factor that over-deflated more every year; and in the
            # all-real frame that factor is pinned at 1.0, so it would deflate by 0.
            single_year_inflation = cfg.INFLATION_RATES['general']
            stock_return = historical_returns[year] - single_year_inflation
            # Split the historical stock shock across the portfolio: the bond
            # sleeve gets a stochastic draw correlated to that stock shock,
            # rather than riding the equity return.
            bond_return = generate_correlated_bond_for_stock(stock_return)
            stock_alloc, bond_alloc = cfg.calculate_asset_allocation(current_age, retirement_age)
            annual_return = clamp_return(stock_alloc * stock_return + bond_alloc * bond_return)
        else:
            # Correlated arithmetic returns, after fees. The working-years mix
            # is STOCK_ALLOCATION, except a bond tent's pre-retirement ramp.
            stock_alloc, bond_alloc = cfg.calculate_asset_allocation(current_age, retirement_age)
            annual_return = calculate_blended_return(stock_alloc, bond_alloc)  # already clamped

        acc_solvent = simulate_accumulation_year(
            portfolio, current_age, annual_return,
            partner_working=_partner_working_at(current_age),
        )
        if not acc_solvent:
            # A partner-retired-early drawdown depleted the portfolio while the
            # primary was still working (feature-only path; never reached in the
            # default case where partner_working is always True here).
            if verbose:
                print(f"  Ran out of money at age {current_age}")
            return False, portfolio

        update_inflation_factors(inflation_factors)

        portfolio.record_year(current_year + 1, current_age + 1)
        if verbose and year % 5 == 0:
            print(f"  Age {current_age}: ${portfolio.get_total_balance()/1e6:.2f}M")

    # Retirement phase
    # Set baseline portfolio for spending guardrails
    portfolio.set_retirement_baseline(inflation_factors['general'])

    if not _run_retirement_phase(portfolio, retirement_age, inflation_factors,
                                 historical_returns, verbose, _partner_working_at,
                                 replay_years):
        return False, portfolio

    return True, portfolio


def run_detailed_simulation_networth(
    networth_target: float,
    max_work_age: int = 70,
    verbose: bool = False,
    random_seed: Optional[int] = None,
    record_history: bool = True,
) -> Tuple[bool, AccountPortfolio, int]:
    """Retire the moment the INVESTABLE portfolio first reaches ``networth_target``.

    Answers "what net worth lets us stop working?" rather than "at what age?":
    both partners keep working (and contributing) until the household's investable
    balance hits the target, then BOTH retire that year and decumulate to the
    plan's end (``cfg.plan_end_age()``). If the target isn't reached by
    ``max_work_age``, they retire then anyway (with less than the target). If the
    target is at/below today's balance, they retire immediately.

    Returns ``(success, portfolio, retire_age)``. Parametric returns only (no
    historical sequence) — this drives the net-worth sweep.
    """
    _seed_rngs(random_seed)

    portfolio = create_initial_portfolio()
    portfolio.record_history = record_history
    inflation_factors = {'general': 1.0, 'healthcare': 1.0, 'childcare': 1.0}
    portfolio.record_year(cfg.CURRENT_YEAR, cfg.YOUR_AGE)

    # Can't work past the plan horizon; keep at least a few retirement years.
    cap_age = max(cfg.YOUR_AGE, min(int(max_work_age), cfg.plan_end_age() - 1))

    year = 0
    # Accumulate (both partners working) until the investable portfolio first
    # reaches the target, or we hit the work-cap age. Measured on the spendable
    # investable balance (get_investable_balance excludes earmarked 529 funds),
    # so we never "retire" on money that can't cover retirement expenses.
    while (cfg.YOUR_AGE + year) < cap_age and portfolio.get_investable_balance() < networth_target:
        current_age = cfg.YOUR_AGE + year
        current_year = cfg.CURRENT_YEAR + year
        annual_return = clamp_return(
            calculate_blended_return(cfg.STOCK_ALLOCATION, cfg.BOND_ALLOCATION)
        )
        acc_solvent = simulate_accumulation_year(
            portfolio, current_age, annual_return, partner_working=cfg.has_partner()
        )
        if not acc_solvent:  # rare partner-retired-early-style drawdown depletion
            return False, portfolio, current_age
        update_inflation_factors(inflation_factors)
        portfolio.record_year(current_year + 1, current_age + 1)
        year += 1

    retire_age = cfg.YOUR_AGE + year
    portfolio.set_retirement_baseline(inflation_factors['general'])
    # Both partners retire together at the trigger -> no partner work income.
    success = _run_retirement_phase(
        portfolio, retire_age, inflation_factors, [], verbose, lambda a: False
    )
    return success, portfolio, retire_age


def run_monte_carlo_networth(
    networth_target: float, n_simulations: int = 1000,
    max_work_age: int = 70, random_seed: Optional[int] = None,
) -> Dict:
    """Monte Carlo of the net-worth-trigger sim: success rate + the distribution
    of the age at which the household reaches ``networth_target`` and retires.
    With ``random_seed``, path ``i`` is seeded ``random_seed + i`` (see
    ``path_seed``)."""
    n_simulations = _validate_n_simulations(n_simulations)
    _validate_seed(random_seed)
    validate_monte_carlo_config()
    successes = 0
    retire_ages: List[int] = []
    for i in range(n_simulations):
        ok, _p, rage = run_detailed_simulation_networth(
            networth_target, max_work_age=max_work_age, random_seed=path_seed(random_seed, i),
            record_history=False)
        if ok:
            successes += 1
        retire_ages.append(rage)
    return {
        'networth_target': float(networth_target),
        **_success_stats(successes, n_simulations),
        'median_retire_age': float(np.median(retire_ages)) if retire_ages else None,
        'p10_retire_age': float(np.percentile(retire_ages, 10)) if retire_ages else None,
        'p90_retire_age': float(np.percentile(retire_ages, 90)) if retire_ages else None,
    }


def run_monte_carlo_detailed(retirement_age: int, n_simulations: int = 1000, random_seed: Optional[int] = None) -> Dict:
    """
    Run Monte Carlo simulation with detailed tax tracking.

    Args:
        retirement_age: Age to retire at
        n_simulations: Number of simulations to run
        random_seed: Optional seed for reproducible results. Path ``i`` is
            seeded ``random_seed + i`` (see ``path_seed``).
    """
    n_simulations = _validate_n_simulations(n_simulations)
    _validate_seed(random_seed)
    validate_monte_carlo_config(retirement_age)
    successes = 0
    final_balances = []
    total_taxes = []
    roth_conversions = []
    aca_premiums = []
    early_penalties = []
    niit_taxes = []
    ss_taxes = []
    ltc_costs = []

    home_equity_used = []
    for i in range(n_simulations):
        success, portfolio = run_detailed_simulation(
            retirement_age, random_seed=path_seed(random_seed, i),
            record_history=False)
        if success:
            successes += 1
        home_equity_used.append(float(getattr(portfolio, 'home_equity_used', 0.0) or 0.0))
        final_balances.append(portfolio.get_total_balance())
        total_taxes.append(portfolio.total_taxes_paid)
        roth_conversions.append(portfolio.total_roth_conversions)
        aca_premiums.append(portfolio.total_aca_premiums + portfolio.total_medicare_premiums)
        early_penalties.append(portfolio.total_early_withdrawal_penalties)
        niit_taxes.append(portfolio.total_niit_paid)
        ss_taxes.append(portfolio.total_ss_taxes_paid)
        ltc_costs.append(portfolio.total_ltc_costs)

    return {
        'retirement_age': retirement_age,
        **_success_stats(successes, n_simulations),
        # Success can be funded by the home-equity backstop while final
        # balances exclude the house; report the reliance next to the rate.
        'paths_using_home_equity': int(sum(1 for v in home_equity_used if v > 0)),
        'median_home_equity_used': float(np.median(home_equity_used)),
        'median_final': np.median(final_balances),
        'percentile_10': np.percentile(final_balances, 10),
        'percentile_25': np.percentile(final_balances, 25),
        'percentile_75': np.percentile(final_balances, 75),
        'percentile_90': np.percentile(final_balances, 90),
        'median_taxes': np.median(total_taxes),
        'median_roth_conversions': np.median(roth_conversions),
        'median_health_premiums': np.median(aca_premiums),
        'median_early_penalties': np.median(early_penalties),
        'median_niit': np.median(niit_taxes),
        'median_ss_taxes': np.median(ss_taxes),
        'median_ltc_costs': np.median(ltc_costs),
    }


def run_sequence_of_returns_analysis(retirement_age: int, n_simulations: int = 1000,
                                     random_seed: Optional[int] = DEFAULT_MC_SEED) -> Dict:
    """Run sequence of returns risk analysis.

    Every leg (baseline and each historical sequence) replays the same path
    seeds -- common random numbers, like the planner -- so differences are
    the sequence, not independent sampling noise. ``random_seed=None``
    restores the old unseeded behavior.
    """
    n_simulations = _validate_n_simulations(n_simulations)
    _validate_seed(random_seed)
    results = {}

    print(f"Running Monte Carlo baseline ({n_simulations} simulations)...")
    mc_result = run_monte_carlo_detailed(retirement_age, n_simulations,
                                         random_seed=random_seed)
    results['monte_carlo'] = {
        'name': 'Random Monte Carlo',
        'success_rate': mc_result['success_rate'],
        'median_final': mc_result['median_final'],
        'percentile_10': mc_result['percentile_10'],
        'description': f'{n_simulations} random simulations'
    }

    for seq_name, seq_info in cfg.SEQUENCE_TESTS.items():
        print(f"Running {seq_info['name']}...")
        successes = 0
        final_balances = []
        n_seq_runs = min(100, n_simulations)

        for i in range(n_seq_runs):
            success, portfolio = run_detailed_simulation(
                retirement_age, verbose=False, historical_sequence=seq_name,
                random_seed=path_seed(random_seed, i), record_history=False,
            )
            if success:
                successes += 1
            final_balances.append(portfolio.get_total_balance())

        results[seq_name] = {
            'name': seq_info['name'],
            'successes': successes,
            'n_simulations': n_seq_runs,
            'success_rate': successes / n_seq_runs,
            'median_final': np.median(final_balances),
            'percentile_10': np.percentile(final_balances, 10),
            'description': seq_info['description'],
            'years': seq_info['years']
        }

    return results


def print_sequence_analysis_report(results: Dict, retirement_age: int):
    """Print formatted report of sequence analysis."""
    print("\n" + "=" * 70)
    print(f"SEQUENCE OF RETURNS RISK ANALYSIS - Retire at Age {retirement_age}")
    print("=" * 70)

    sorted_results = sorted(results.items(), key=lambda x: x[1]['success_rate'])

    print(f"\n{'Scenario':<40} {'Success Rate':>12} {'Median Final':>15}")
    print("-" * 70)

    for name, data in sorted_results:
        success_pct = f"{data['success_rate']:.1%}"
        median_str = f"${data['median_final']/1e6:.2f}M"
        print(f"{data['name']:<40} {success_pct:>12} {median_str:>15}")


def generate_correlated_returns_for_scenario(scenario: str = None) -> Tuple[float, float]:
    """
    Generate correlated stock and bond returns for a specific return scenario.

    Order of operations:
    1. Deduct investment fees from expected returns
    2. Add stochastic variation

    Returns are ARITHMETIC, like generate_correlated_returns: compounding
    them supplies the volatility drag, so none is subtracted here.

    Args:
        scenario: One of 'conservative', 'historical', 'pessimistic', 'forward'

    Returns:
        Tuple of (stock_return, bond_return) for the year
    """
    params = cfg.get_return_parameters(scenario)
    _validate_return_parameters(
        params['stock_return'], params['bond_return'],
        params['stock_volatility'], params['bond_volatility'],
        params.get('stock_bond_correlation', cfg.STOCK_BOND_CORRELATION),
        cfg.INVESTMENT_FEE_RATE)

    z1 = np.random.standard_normal()
    z2 = np.random.standard_normal()

    rho = params.get('stock_bond_correlation', cfg.STOCK_BOND_CORRELATION)
    z2_correlated = rho * z1 + np.sqrt(1 - rho**2) * z2

    # Step 1: Deduct investment fees from expected returns
    stock_mean = params['stock_return'] - cfg.INVESTMENT_FEE_RATE
    bond_mean = params['bond_return'] - cfg.INVESTMENT_FEE_RATE

    # Step 2: Generate returns with stochastic variation
    stock_return = stock_mean + params['stock_volatility'] * z1
    bond_return = bond_mean + params['bond_volatility'] * z2_correlated

    return stock_return, bond_return


def run_monte_carlo_with_scenario(
    retirement_age: int,
    scenario: str = 'conservative',
    n_simulations: int = 1000,
    random_seed: Optional[int] = None
) -> Dict:
    """Run Monte Carlo simulation with a specific return scenario. With
    ``random_seed``, path ``i`` is seeded ``random_seed + i`` (see ``path_seed``).

    An unknown scenario raises before any simulation runs (it used to run
    every path under the conservative fallback, then KeyError assembling the
    result)."""
    n_simulations = _validate_n_simulations(n_simulations)
    _validate_seed(random_seed)
    params = cfg.get_return_parameters(scenario)  # raises on unknown scenario
    _validate_return_parameters(
        params['stock_return'], params['bond_return'],
        params['stock_volatility'], params['bond_volatility'],
        params.get('stock_bond_correlation', cfg.STOCK_BOND_CORRELATION),
        cfg.INVESTMENT_FEE_RATE)
    validate_monte_carlo_config(retirement_age)

    successes = 0
    final_balances = []
    home_equity_used = []
    total_taxes = []
    roth_conversions = []
    aca_premiums = []
    early_penalties = []

    # Partner retirement timing (see run_detailed_simulation for the rationale).
    # Constant across all simulations; None tracks the primary's own working
    # state so this scenario path stays byte-identical when unused. No partner,
    # no partner working years.
    _partner_ret_age = getattr(cfg, "PARTNER_RETIREMENT_AGE", None)
    _has_partner = cfg.has_partner()
    _age_gap = cfg.YOUR_AGE - cfg.PARTNER_AGE

    def _partner_working_at(your_age_now: int) -> bool:
        if not _has_partner:
            return False
        if _partner_ret_age is None:
            return your_age_now < retirement_age
        return (your_age_now - _age_gap) < int(_partner_ret_age)

    for i in range(n_simulations):
        _seed_rngs(path_seed(random_seed, i))
        portfolio = create_initial_portfolio()
        portfolio.record_history = False
        inflation_factors = {'general': 1.0, 'healthcare': 1.0, 'childcare': 1.0}
        portfolio.record_year(cfg.CURRENT_YEAR, cfg.YOUR_AGE)
        years_until_retirement = retirement_age - cfg.YOUR_AGE

        # Accumulation phase
        acc_solvent = True
        for year in range(years_until_retirement):
            current_age = cfg.YOUR_AGE + year
            current_year = cfg.CURRENT_YEAR + year

            stock_alloc, bond_alloc = cfg.calculate_asset_allocation(current_age, retirement_age)
            _validate_allocation(stock_alloc, bond_alloc)
            annual_return = _draw_blended_return(
                stock_alloc, bond_alloc,
                params['stock_return'] - cfg.INVESTMENT_FEE_RATE,
                params['bond_return'] - cfg.INVESTMENT_FEE_RATE,
                params['stock_volatility'], params['bond_volatility'],
                params.get('stock_bond_correlation', cfg.STOCK_BOND_CORRELATION))

            acc_solvent = simulate_accumulation_year(
                portfolio, current_age, annual_return,
                partner_working=_partner_working_at(current_age),
            )

            update_inflation_factors(inflation_factors)

            portfolio.record_year(current_year + 1, current_age + 1)
            if not acc_solvent:
                break

        # Retirement phase
        # Set baseline portfolio for spending guardrails
        portfolio.set_retirement_baseline(inflation_factors['general'])

        # A partner-retired-early drawdown that depleted the portfolio during
        # accumulation is an outright failure -- don't run the retirement phase.
        success = acc_solvent
        years_in_retirement = cfg.plan_end_age() - retirement_age
        for year in range(years_in_retirement if acc_solvent else 0):
            current_age = retirement_age + year
            current_year = cfg.CURRENT_YEAR + (retirement_age - cfg.YOUR_AGE) + year

            portfolio.apply_housing_events(current_age)

            base_expenses = calculate_retirement_expenses(
                current_age, inflation_factors, retirement_age=retirement_age,
                portfolio=portfolio,
            )

            stock_alloc, bond_alloc = cfg.calculate_asset_allocation(current_age, retirement_age)
            _validate_allocation(stock_alloc, bond_alloc)
            annual_return = _draw_blended_return(
                stock_alloc, bond_alloc,
                params['stock_return'] - cfg.INVESTMENT_FEE_RATE,
                params['bond_return'] - cfg.INVESTMENT_FEE_RATE,
                params['stock_volatility'], params['bond_volatility'],
                params.get('stock_bond_correlation', cfg.STOCK_BOND_CORRELATION))

            partner_income = 0.0
            partner_magi = 0.0
            if _partner_working_at(current_age):
                years_from_start = current_age - cfg.YOUR_AGE
                married = cfg.normalize_filing_status() == cfg._FILING_MFJ
                p_after_tax, p_taxable, p_roth = _simulate_partner_working_year(
                    portfolio, current_age, current_year, years_from_start, married
                )
                partner_income = max(0.0, p_after_tax - p_roth)
                partner_magi = p_taxable

            result = simulate_retirement_year(
                portfolio, current_age, base_expenses, annual_return,
                inflation_factors['general'], retirement_age,
                healthcare_factor=inflation_factors['healthcare'],
                partner_income=partner_income, partner_magi=partner_magi,
                partner_working=_partner_working_at(current_age),
            )

            if not result:
                success = False
                break

            update_inflation_factors(inflation_factors)

            portfolio.record_year(current_year + 1, current_age + 1)

        if success:
            successes += 1
        home_equity_used.append(float(getattr(portfolio, 'home_equity_used', 0.0) or 0.0))
        final_balances.append(portfolio.get_total_balance())
        total_taxes.append(portfolio.total_taxes_paid)
        roth_conversions.append(portfolio.total_roth_conversions)
        aca_premiums.append(portfolio.total_aca_premiums + portfolio.total_medicare_premiums)
        early_penalties.append(portfolio.total_early_withdrawal_penalties)

    return {
        'retirement_age': retirement_age,
        'scenario': scenario,
        'scenario_name': cfg.RETURN_SCENARIOS[scenario]['name'],
        **_success_stats(successes, n_simulations),
        'paths_using_home_equity': int(sum(1 for v in home_equity_used if v > 0)),
        'median_home_equity_used': float(np.median(home_equity_used)),
        'median_final': np.median(final_balances),
        'percentile_10': np.percentile(final_balances, 10),
        'percentile_25': np.percentile(final_balances, 25),
        'percentile_75': np.percentile(final_balances, 75),
        'percentile_90': np.percentile(final_balances, 90),
        'median_taxes': np.median(total_taxes),
        'median_roth_conversions': np.median(roth_conversions),
        'median_health_premiums': np.median(aca_premiums),
        'median_early_penalties': np.median(early_penalties),
    }


def compare_return_scenarios(
    retirement_ages: List[int] = None,
    n_simulations: int = 1000,
    random_seed: Optional[int] = DEFAULT_MC_SEED
) -> Dict:
    """
    Compare results across all return scenarios.

    Args:
        retirement_ages: List of retirement ages to test (default: [45, 50, 55])
        n_simulations: Number of Monte Carlo runs per scenario
        random_seed: Base seed replayed for every scenario and age (common
            random numbers), so scenario gaps are not sampling noise.
            ``None`` restores the old unseeded behavior.

    Returns:
        Dict with results for each scenario and retirement age combination
    """
    n_simulations = _validate_n_simulations(n_simulations)
    _validate_seed(random_seed)
    if retirement_ages is None:
        retirement_ages = [45, 50, 55]

    results = {}
    scenarios = list(cfg.RETURN_SCENARIOS.keys())

    for ret_age in retirement_ages:
        results[ret_age] = {}
        for scenario in scenarios:
            print(f"Running {scenario} scenario for retirement age {ret_age}...")
            result = run_monte_carlo_with_scenario(ret_age, scenario, n_simulations,
                                                   random_seed=random_seed)
            results[ret_age][scenario] = result

    return results


def print_scenario_comparison_report(results: Dict):
    """Print formatted report comparing return scenarios."""
    print("\n" + "=" * 80)
    print("RETURN SCENARIO COMPARISON")
    print("=" * 80)

    for ret_age, scenarios in results.items():
        print(f"\n--- Retirement Age {ret_age} ---")
        print(f"{'Scenario':<20} {'Success Rate':>12} {'Median Final':>15} {'10th %ile':>15}")
        print("-" * 65)

        for scenario, data in scenarios.items():
            success_pct = f"{data['success_rate']:.1%}"
            median_str = f"${data['median_final']/1e6:.2f}M"
            p10_str = f"${data['percentile_10']/1e6:.2f}M"
            print(f"{data['scenario_name']:<20} {success_pct:>12} {median_str:>15} {p10_str:>15}")


if __name__ == "__main__":
    print("=" * 70)
    print("ACCOUNT-BASED SIMULATION TEST (WITH REALISTIC TAX MODELING)")
    print("=" * 70)
    print("\nTax features implemented:")
    print("  - Standard deduction ($29,200 MFJ + age 65+ additions)")
    print("  - Social Security taxation (up to 85% taxable)")
    print("  - Early withdrawal penalties (10% on 401k/IRA before 59.5)")
    print("  - HSA penalties (20% for non-medical before 65)")
    print("  - NIIT (3.8% on investment income above $250k)")
    print("  - Medicare IRMAA surcharges for high earners")

    print("\nRunning single simulation (retire at 50)...\n")
    success, portfolio = run_detailed_simulation(50, verbose=True)

    print(f"\n{'SUCCESS' if success else 'FAILED'}")
    print(f"\nFinal account balances:")
    for name, account in portfolio.accounts.items():
        if account.balance > 0:
            print(f"  {name}: ${account.balance:,.0f}")

    print(f"\nTotal: ${portfolio.get_total_balance():,.0f}")
    print(f"\n--- TAX BREAKDOWN ---")
    print(f"Total taxes paid: ${portfolio.total_taxes_paid:,.0f}")
    print(f"  - SS taxes: ${portfolio.total_ss_taxes_paid:,.0f}")
    print(f"  - Early withdrawal penalties: ${portfolio.total_early_withdrawal_penalties:,.0f}")
    print(f"  - NIIT: ${portfolio.total_niit_paid:,.0f}")
    print(f"\nTotal Roth conversions: ${portfolio.total_roth_conversions:,.0f}")
    print(f"Total ACA premiums: ${portfolio.total_aca_premiums:,.0f}")
    print(f"Total Medicare premiums: ${portfolio.total_medicare_premiums:,.0f}")
    print(f"Total LTC costs: ${portfolio.total_ltc_costs:,.0f}")

    print("\n" + "=" * 70)
    print("SEQUENCE OF RETURNS ANALYSIS")
    print("=" * 70)
    seq_results = run_sequence_of_returns_analysis(50, n_simulations=500)
    print_sequence_analysis_report(seq_results, 50)


def mortgage_payoff_projection(extra_annual: float = 0.0,
                               max_age: int = 120) -> dict:
    """Deterministically project when the mortgage is retired.

    Amortisation depends only on (balance, rate, payment, extra) -- NOT on market
    returns -- so this is exact and free, rather than something to mine out of
    Monte Carlo output (where per-year loan state isn't even surfaced).

    Mirrors the engine's own schedule: ``_level_payment`` at
    ``MORTGAGE_RATE_FOR_PAYOFF`` for today's loan, then the housing timeline
    (cfg.housing_events): a purchase replaces the loan with its own, a sale to
    rent ends it. Kept next to ``_amortize_mortgage_year`` so the two stay
    consistent.

    ``extra_annual`` is paid only in the years inside the configured window
    (EXTRA_MORTGAGE_PAYMENT_START_AGE / _STOP_AGE, cfg.extra_mortgage_payment_in_window),
    exactly as the engine charges it.

    Like the engine, the loan is nominal: ``extra_annual`` is today's dollars
    (paid as ``extra_annual * cfg.cpi_index(age)`` dollars of the year), a
    purchase's loan is set in dollars of its year, and ``total_interest`` adds
    up each year's interest in today's dollars.

    Returns ``{payoff_age, total_interest, years_saved_vs_scheduled}``;
    ``payoff_age`` is None when the loan outlives ``max_age``.
    """
    rate = max(0.0, float(cfg.MORTGAGE_RATE_FOR_PAYOFF))
    r = rate / 12.0
    start_age = int(cfg.YOUR_AGE)
    bal = float(cfg.MORTGAGE_BALANCE or 0.0)
    pi = _level_payment(bal, rate, int(cfg.MORTGAGE_YEARS_REMAINING or 0))
    extra_annual = max(0.0, float(extra_annual or 0.0))

    events = cfg.housing_events()
    last_purchase = max((e["age"] for e in events if e["action"] != cfg.HOME_SELL_RENT),
                        default=None)

    interest = 0.0
    payoff_age = None
    age = start_age
    while age <= max_age:
        for e in events:
            if e["age"] != age:
                continue
            if e["action"] == cfg.HOME_SELL_RENT:
                bal, pi = 0.0, 0.0                      # sold: the loan is repaid
            else:
                # The new loan's own rate, in dollars of the purchase year.
                bal, rate = e["loan"] * cfg.cpi_index(age), e["rate"]
                r = rate / 12.0
                pi = _level_payment(bal, rate, e["years"])
        if bal <= 0:
            # Only conclude "paid off" once no future purchase can revive the loan.
            if payoff_age is None and not (last_purchase is not None and age < last_purchase):
                payoff_age = age
                break
        else:
            cpi = cfg.cpi_index(age)
            in_window = cfg.extra_mortgage_payment_in_window(age)
            extra_monthly = (extra_annual * cpi / 12.0) if in_window else 0.0
            for _ in range(12):
                if bal <= 0:
                    break
                interest += bal * r / cpi
                bal = bal * (1.0 + r) - pi - extra_monthly
                if bal < 0:
                    bal = 0.0
                    break
            if bal < 0.01:
                bal = 0.0
        age += 1

    scheduled_payoff = None
    if extra_annual > 0:
        base = mortgage_payoff_projection(0.0, max_age=max_age)
        scheduled_payoff = base.get("payoff_age")
    years_saved = None
    if payoff_age is not None and scheduled_payoff is not None:
        years_saved = scheduled_payoff - payoff_age

    return {"payoff_age": payoff_age, "total_interest": interest,
            "years_saved_vs_scheduled": years_saved}
