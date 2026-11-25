"""Statistical helpers implemented strictly with stdlib math and numpy."""

from __future__ import annotations

import math
from typing import Iterable

import numpy as np

from . import config as C


def rng(offset: int = 0) -> np.random.Generator:
    """Return a deterministic numpy Generator seeded from config.SEED."""
    return np.random.default_rng(C.SEED + offset)


def boot_diff_means(
    a: Iterable[float],
    b: Iterable[float],
    n: int | None = None,
    offset: int = 0,
    alpha: float = 0.05,
) -> tuple[float, float, float]:
    """Difference in means (a - b) with percentile bootstrap interval over units."""
    arr_a = np.asarray(list(a), dtype=float)
    arr_b = np.asarray(list(b), dtype=float)
    if len(arr_a) == 0 or len(arr_b) == 0:
        raise ValueError("Cannot bootstrap empty treatment or control array")
    reps = n or C.BOOT_N
    gen = rng(offset)
    draws = np.empty(reps, dtype=float)
    na, nb = len(arr_a), len(arr_b)
    for i in range(reps):
        draws[i] = arr_a[gen.integers(0, na, na)].mean() - arr_b[gen.integers(0, nb, nb)].mean()
    lo, hi = np.percentile(draws, [100.0 * alpha / 2.0, 100.0 * (1.0 - alpha / 2.0)])
    return float(arr_a.mean() - arr_b.mean()), float(lo), float(hi)


def two_prop_z(x1: float, n1: int, x2: float, n2: int) -> tuple[float, float, float, str]:
    """Two-sided z-test for two proportions plus a plain-words interpretation."""
    if n1 <= 0 or n2 <= 0:
        raise ValueError("Group sizes must be positive for two_prop_z")
    p1, p2 = x1 / n1, x2 / n2
    pool = (x1 + x2) / (n1 + n2)
    se = math.sqrt(max(0.0, pool * (1.0 - pool) * (1.0 / n1 + 1.0 / n2)))
    z = (p1 - p2) / se if se > 0 else 0.0
    p_val = math.erfc(abs(z) / math.sqrt(2.0))
    plain = (
        f"If there were no true difference between the two groups, a rate gap of "
        f"{(p1 - p2):+.2%} would occur by chance about {p_val:.1%} of the time."
    )
    return float(p1 - p2), float(z), float(p_val), plain


def srm_check(n_t: int, n_c: int, share_t: float = 0.5) -> tuple[float, float, str]:
    """Chi-square 1-df sample-ratio mismatch check against intended treatment share."""
    total = n_t + n_c
    if total <= 0 or not (0.0 < share_t < 1.0):
        raise ValueError("Invalid arm counts or target share for srm_check")
    exp_t, exp_c = total * share_t, total * (1.0 - share_t)
    chi2 = (n_t - exp_t) ** 2 / exp_t + (n_c - exp_c) ** 2 / exp_c
    p_val = math.erfc(math.sqrt(chi2 / 2.0))
    plain = (
        f"Observed {n_t} vs {n_c} split ({n_t / total:.2%} treatment vs expected {share_t:.2%}); "
        f"random assignment alone would deviate this much about {p_val:.1%} of the time."
    )
    return float(chi2), float(p_val), plain


def smd(a: Iterable[float], b: Iterable[float]) -> float:
    """Standardized mean difference; |SMD| > 0.10 flags pre-treatment imbalance."""
    arr_a = np.asarray(list(a), dtype=float)
    arr_b = np.asarray(list(b), dtype=float)
    if len(arr_a) < 2 or len(arr_b) < 2:
        return 0.0
    pooled_sd = math.sqrt((float(arr_a.var(ddof=1)) + float(arr_b.var(ddof=1))) / 2.0)
    return float((arr_a.mean() - arr_b.mean()) / pooled_sd) if pooled_sd > 0 else 0.0


def did_boot(
    pre_t: Iterable[float],
    post_t: Iterable[float],
    pre_c: Iterable[float],
    post_c: Iterable[float],
    **kwargs: object,
) -> tuple[float, float, float]:
    """Difference-in-differences bootstrap over paired workspace pre/post outcomes."""
    dt = np.asarray(list(post_t), dtype=float) - np.asarray(list(pre_t), dtype=float)
    dc = np.asarray(list(post_c), dtype=float) - np.asarray(list(pre_c), dtype=float)
    return boot_diff_means(dt, dc, **kwargs)  # type: ignore[arg-type]


def kitagawa(
    rate0: dict[str, float],
    share0: dict[str, float],
    rate1: dict[str, float],
    share1: dict[str, float],
) -> tuple[float, float]:
    """Exact Kitagawa decomposition: mix + within == overall1 - overall0."""
    segs = set(rate0) | set(rate1)
    mix = sum(
        (share1.get(s, 0.0) - share0.get(s, 0.0))
        * (rate0.get(s, 0.0) + rate1.get(s, 0.0))
        / 2.0
        for s in segs
    )
    within = sum(
        (rate1.get(s, 0.0) - rate0.get(s, 0.0))
        * (share0.get(s, 0.0) + share1.get(s, 0.0))
        / 2.0
        for s in segs
    )
    return float(mix), float(within)


def largest_remainder(values: list[float], total: float, decimals: int = 1) -> list[float]:
    """Round values so their displayed sum equals round(total, decimals) exactly."""
    scale = 10**decimals
    target = round(total * scale)
    floors = [math.floor(v * scale) for v in values]
    rem = target - sum(floors)
    if not (0 <= rem <= len(values)):
        raise AssertionError(
            f"Values do not sum to total within rounding bounds: rem={rem}, len={len(values)}"
        )
    order = sorted(range(len(values)), key=lambda i: values[i] * scale - floors[i], reverse=True)
    for idx in order[:rem]:
        floors[idx] += 1
    return [f / scale for f in floors]


def direction(lo: float | None, hi: float | None) -> str:
    """Determine objective direction strictly from interval bounds."""
    if lo is None or hi is None:
        return "unclear"
    if hi < 0:
        return "negative"
    if lo > 0:
        return "positive"
    return "unclear"


def confidence_label(lo: float | None, hi: float | None, design: str) -> str:
    """Assign High / Medium / Low confidence based on design quality and interval width."""
    if lo is None or hi is None:
        return "Low"
    width = abs(hi - lo)
    if design == "rct" and (hi < 0 or lo > 0) and width < 3.0:
        return "High"
    if design in ("rct", "did", "accounting") and width < 4.0:
        return "Medium"
    return "Low"
