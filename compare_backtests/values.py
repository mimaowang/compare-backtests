"""Small shared checks for the two file readers and their reports."""

import math
from datetime import date


def text(value):
    return isinstance(value, str) and bool(value.strip())


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def names(value, label):
    if not isinstance(value, list) or not all(text(v) for v in value):
        raise ValueError(f"{label}: expected a list of nonempty strings")
    return value


def day(value):
    if not text(value) or date.fromisoformat(value).isoformat() != value:
        raise ValueError("expected date in YYYY-MM-DD form")
    return value
