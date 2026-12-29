"""Open-source Monte Carlo retirement simulator with realistic tax modeling.

License: MIT

The engine names are loaded lazily (PEP 562): importing a light submodule
such as ``retirement_sim.config`` or ``retirement_sim.debts`` must not drag
in ``account_simulation`` (and numpy with it). The welcome screen, money
check-up and Learn topics only need config/debts; the full engine loads on
first use of one of the names below, exactly as before.
"""
import importlib as _importlib

__version__ = "0.1.0"
__license__ = "MIT"

_LAZY = {
    "run_monte_carlo_detailed": "account_simulation",
    "run_detailed_simulation": "account_simulation",
    "simulate_accumulation_year": "account_simulation",
    "simulate_retirement_year": "account_simulation",
    "AccountPortfolio": "account_simulation",
    "TaxBrackets": "account_simulation",
    "CaliforniaTaxBrackets": "account_simulation",
    "config": "config",
}

__all__ = [
    "run_monte_carlo_detailed",
    "run_detailed_simulation",
    "simulate_accumulation_year",
    "simulate_retirement_year",
    "AccountPortfolio",
    "TaxBrackets",
    "CaliforniaTaxBrackets",
    "config",
    "__version__",
    "__license__",
]


def __getattr__(name):
    module_name = _LAZY.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module = _importlib.import_module(f".{module_name}", __name__)
    value = module if name == module_name else getattr(module, name)
    globals()[name] = value          # cache: later lookups skip __getattr__
    return value


def __dir__():
    return sorted(set(globals()) | set(__all__))
