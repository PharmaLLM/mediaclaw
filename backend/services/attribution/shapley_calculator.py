from __future__ import annotations

import math
import random
from itertools import combinations
from typing import Callable, Optional
from loguru import logger


def _coalition_value(
    coalition: frozenset,
    channel_revenues: dict[str, float],
    interaction_matrix: Optional[dict[tuple[str, str], float]] = None,
) -> float:
    value = sum(channel_revenues.get(ch, 0) for ch in coalition)
    if interaction_matrix:
        channels = list(coalition)
        for i in range(len(channels)):
            for j in range(i + 1, len(channels)):
                key = (channels[i], channels[j])
                value += interaction_matrix.get(key, 0)
    return value


def exact_shapley_values(
    channels: list[str],
    channel_revenues: dict[str, float],
    interaction_matrix: Optional[dict[tuple[str, str], float]] = None,
) -> dict[str, float]:
    n = len(channels)
    if n == 0:
        return {}
    if n == 1:
        return {channels[0]: channel_revenues.get(channels[0], 0)}

    shapley = {}
    for ch in channels:
        value = 0.0
        others = [c for c in channels if c != ch]
        for size in range(len(others) + 1):
            for subset in combinations(others, size):
                s = frozenset(subset)
                s_with = frozenset(subset + (ch,))
                v_with = _coalition_value(s_with, channel_revenues, interaction_matrix)
                v_without = _coalition_value(s, channel_revenues, interaction_matrix)
                marginal = v_with - v_without
                weight = math.factorial(len(s)) * math.factorial(n - len(s) - 1) / math.factorial(n)
                value += weight * marginal
        shapley[ch] = value

    return shapley


def monte_carlo_shapley_values(
    channels: list[str],
    channel_revenues: dict[str, float],
    interaction_matrix: Optional[dict[tuple[str, str], float]] = None,
    num_samples: int = 1000,
) -> dict[str, float]:
    n = len(channels)
    if n == 0:
        return {}
    if n == 1:
        return {channels[0]: channel_revenues.get(channels[0], 0)}

    shapley_sum = {ch: 0.0 for ch in channels}

    for _ in range(num_samples):
        perm = list(channels)
        random.shuffle(perm)
        prev_value = 0.0
        for i, ch in enumerate(perm):
            coalition = frozenset(perm[: i + 1])
            curr_value = _coalition_value(coalition, channel_revenues, interaction_matrix)
            shapley_sum[ch] += curr_value - prev_value
            prev_value = curr_value

    return {ch: s / num_samples for ch, s in shapley_sum.items()}


def compute_shapley_with_confidence(
    channels: list[str],
    channel_revenues: dict[str, float],
    interaction_matrix: Optional[dict[tuple[str, str], float]] = None,
    num_bootstrap: int = 200,
    num_mc_samples: int = 500,
    confidence_level: float = 0.95,
) -> dict[str, dict]:
    n = len(channels)

    if n <= 8:
        base_values = exact_shapley_values(channels, channel_revenues, interaction_matrix)
    else:
        base_values = monte_carlo_shapley_values(channels, channel_revenues, interaction_matrix, num_mc_samples)

    bootstrap_values = {ch: [] for ch in channels}
    revenue_list = list(channel_revenues.values())
    total_revenue = sum(revenue_list)

    for _ in range(num_bootstrap):
        noise = [random.gauss(1.0, 0.1) for _ in revenue_list]
        noisy_revenues = {}
        for i, ch in enumerate(channels):
            raw = revenue_list[i] * noise[i]
            noisy_revenues[ch] = max(0, raw)

        scale = total_revenue / max(sum(noisy_revenues.values()), 1e-9)
        noisy_revenues = {ch: v * scale for ch, v in noisy_revenues.items()}

        if n <= 8:
            sv = exact_shapley_values(channels, noisy_revenues, interaction_matrix)
        else:
            sv = monte_carlo_shapley_values(channels, noisy_revenues, interaction_matrix, min(num_mc_samples, 200))

        for ch in channels:
            bootstrap_values[ch].append(sv.get(ch, 0))

    alpha = (1 - confidence_level) / 2
    results = {}
    for ch in channels:
        vals = sorted(bootstrap_values[ch])
        lo = vals[int(alpha * len(vals))]
        hi = vals[int((1 - alpha) * len(vals))]
        results[ch] = {
            "shapley_value": round(base_values.get(ch, 0), 4),
            "confidence_interval": {
                "low": round(lo, 4),
                "high": round(hi, 4),
            },
            "confidence_level": confidence_level,
        }

    return results


def calculate_shapley_weights(
    touchpoints: list[dict],
    channel_revenues: Optional[dict[str, float]] = None,
) -> list[float]:
    if not touchpoints:
        return []

    channel_counts: dict[str, int] = {}
    for tp in touchpoints:
        ch = tp.get("channel", "unknown")
        channel_counts[ch] = channel_counts.get(ch, 0) + 1

    channels = list(channel_counts.keys())

    if not channel_revenues:
        channel_revenues = {ch: count / len(touchpoints) for ch, count in channel_counts.items()}

    if len(channels) <= 8:
        shapley = exact_shapley_values(channels, channel_revenues)
    else:
        shapley = monte_carlo_shapley_values(channels, channel_revenues)

    total = sum(shapley.values())
    if total == 0:
        return [1.0 / len(touchpoints)] * len(touchpoints)

    channel_weight = {ch: v / total for ch, v in shapley.items()}
    weights = []
    for tp in touchpoints:
        ch = tp.get("channel", "unknown")
        weights.append(channel_weight.get(ch, 0))

    return weights
