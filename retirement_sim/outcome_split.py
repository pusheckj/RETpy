"""Pure helpers for 3-way Monte Carlo outcome classification.

Classifies each simulation path into one of three mutually exclusive outcomes:
- ``full_success``: solvent with no qualifying guardrail spending cut.
- ``reduced_success``: solvent with at least one qualifying spending cut.
- ``depleted``: ran out of portfolio assets regardless of cuts.

Input cut rows match ``retirement_sim.mc_parallel.run_cuts``:
``[cut_amount, deep_flag]``, where ``cut_amount`` is in dollars and
``deep_flag`` is truthy (``1``/``True``) for deep portfolio-rule cuts.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Literal

OutcomeLabel = Literal["full_success", "reduced_success", "depleted"]

MIN_CUT_DOLLARS: float = 1.0


def has_qualifying_cut(
    cuts: Sequence[Sequence[float]] | None,
    *,
    deep_only: bool = False,
    min_cut: float = MIN_CUT_DOLLARS,
) -> bool:
    """Return True if a path recorded at least one qualifying spending cut.

    Args:
        cuts: Sequence of ``[cut_amount, deep_flag]`` rows (as returned by
            ``mc_parallel.run_cuts``), or ``None``.
        deep_only: When True, count only rows whose second entry is truthy.
        min_cut: Minimum dollar amount for a cut row to qualify (default 1.0).

    Returns:
        True if at least one row meets the threshold (and deep filter).
    """
    if not cuts:
        return False
    for row in cuts:
        amount = float(row[0]) if len(row) >= 1 and row[0] is not None else 0.0
        if amount < min_cut:
            continue
        if deep_only:
            is_deep = bool(row[1]) if len(row) >= 2 else False
            if not is_deep:
                continue
        return True
    return False


def classify_path_outcome(
    success: bool,
    cuts: Sequence[Sequence[float]] | None = None,
    *,
    deep_only: bool = False,
    min_cut: float = MIN_CUT_DOLLARS,
) -> OutcomeLabel:
    """Classify a single Monte Carlo path into a 3-way outcome label.

    Args:
        success: Whether the path remained solvent through the horizon.
        cuts: Optional sequence of ``[cut_amount, deep_flag]`` rows.
        deep_only: When True, only deep cuts count as ``reduced_success``.
        min_cut: Minimum dollar cut threshold (default 1.0).

    Returns:
        One of ``"full_success"``, ``"reduced_success"``, or ``"depleted"``.
    """
    if not success:
        return "depleted"
    if has_qualifying_cut(cuts, deep_only=deep_only, min_cut=min_cut):
        return "reduced_success"
    return "full_success"


def summarize_outcome_split(
    outcomes: Iterable[bool],
    cuts_by_run: Iterable[Sequence[Sequence[float]] | None],
    *,
    deep_only: bool = False,
    min_cut: float = MIN_CUT_DOLLARS,
) -> dict[str, int | float]:
    """Summarize mutually exclusive 3-way outcomes across Monte Carlo paths.

    Args:
        outcomes: Per-path solvency booleans in run order.
        cuts_by_run: Per-path cut row lists matching ``mc_parallel.sim_task``
            ``cuts_by_run`` in the same run order.
        deep_only: When True, only deep cuts count as ``reduced_success``.
        min_cut: Minimum dollar cut threshold (default 1.0).

    Returns:
        Dictionary with counts (``n``, ``full_success``, ``reduced_success``,
        ``depleted``) and rates (``full_success_rate``, ``reduced_success_rate``,
        ``depleted_rate``, ``success_rate``). Rates are ``0.0`` when ``n == 0``.

    Raises:
        ValueError: If ``outcomes`` and ``cuts_by_run`` have different lengths.
    """
    outcome_list = list(outcomes)
    cuts_list = list(cuts_by_run)
    if len(outcome_list) != len(cuts_list):
        raise ValueError(
            f"Length mismatch: {len(outcome_list)} outcomes vs {len(cuts_list)} cuts_by_run"
        )

    counts: dict[OutcomeLabel, int] = {
        "full_success": 0,
        "reduced_success": 0,
        "depleted": 0,
    }
    for success, cuts in zip(outcome_list, cuts_list):
        label = classify_path_outcome(
            bool(success),
            cuts,
            deep_only=deep_only,
            min_cut=min_cut,
        )
        counts[label] += 1

    n = len(outcome_list)
    full = counts["full_success"]
    reduced = counts["reduced_success"]
    depleted = counts["depleted"]

    if n == 0:
        return {
            "n": 0,
            "full_success": 0,
            "reduced_success": 0,
            "depleted": 0,
            "full_success_rate": 0.0,
            "reduced_success_rate": 0.0,
            "depleted_rate": 0.0,
            "success_rate": 0.0,
        }

    return {
        "n": n,
        "full_success": full,
        "reduced_success": reduced,
        "depleted": depleted,
        "full_success_rate": full / n,
        "reduced_success_rate": reduced / n,
        "depleted_rate": depleted / n,
        "success_rate": (full + reduced) / n,
    }
