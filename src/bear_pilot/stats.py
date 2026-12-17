import math
import random
from collections.abc import Sequence
from itertools import groupby
from statistics import correlation, median


def average_ranks(values: Sequence[float]) -> list[float]:
    ranks = [0.0] * len(values)
    start = 1
    for _, group in groupby(
        sorted(range(len(values)), key=values.__getitem__), key=values.__getitem__
    ):
        indices = list(group)
        rank = start + (len(indices) - 1) / 2
        for index in indices:
            ranks[index] = rank
        start += len(indices)
    return ranks


def spearman(left: Sequence[float], right: Sequence[float]) -> float | None:
    """Return the Pearson correlation of the ranks, with ties averaged."""
    if len(left) != len(right):
        raise ValueError("Spearman samples must have the same length")
    if len(set(left)) < 2 or len(set(right)) < 2:
        return None
    return correlation(average_ranks(left), average_ranks(right))


def wilson(successes: int, total: int, z: float = 1.96) -> tuple[float, float]:
    """Return the 95% Wilson score interval for a proportion."""
    if total == 0:
        return (0.0, 1.0)
    p = successes / total
    denominator = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    spread = (
        z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    )
    return (max(0.0, centre - spread), min(1.0, centre + spread))


def bootstrap_median(
    values: Sequence[float], rounds: int = 2000, seed: int = 2027
) -> tuple[float, float]:
    """Return a 95% percentile bootstrap interval for the median."""
    if not values:
        return (float("nan"), float("nan"))
    rng = random.Random(seed)
    medians = sorted(median(rng.choices(values, k=len(values))) for _ in range(rounds))
    return (medians[int(0.025 * rounds)], medians[int(0.975 * rounds) - 1])
