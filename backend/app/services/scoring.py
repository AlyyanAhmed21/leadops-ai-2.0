"""Canonical deterministic BANT scoring rules."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Score:
    total: int
    tier: str

def calculate_score(budget: int, authority: int, need: int, timeline: int) -> Score:
    values = (budget, authority, need, timeline)
    if any(type(value) is not int or not 0 <= value <= 25 for value in values):
        raise ValueError("Each BANT component must be an integer from 0 to 25.")
    total = sum(values)
    tier = "hot" if total >= 75 else "warm" if total >= 50 else "cold"
    return Score(total=total, tier=tier)
