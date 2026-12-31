from __future__ import annotations

import pandas as pd


def volume(df: pd.DataFrame) -> int:
    """Return total complaint volume. Grain: one row per complaint ticket."""
    return int(len(df))


def median_time_to_close_hours(df: pd.DataFrame, col: str = "hours_to_close") -> float | None:
    """Return median (50th percentile) hours to close across non-null durations."""
    values = df[col].dropna()
    return None if values.empty else float(values.median())


def p90_time_to_close_hours(df: pd.DataFrame, col: str = "hours_to_close") -> float | None:
    """Return 90th percentile hours to close across non-null durations."""
    values = df[col].dropna()
    return None if values.empty else float(values.quantile(0.90))


def open_backlog(df: pd.DataFrame, status_col: str = "status", open_value: str = "OPEN") -> int:
    """Return count of unresolved complaints matching open_value."""
    return int((df[status_col] == open_value).sum())


def share_closed_within_sla(
    df: pd.DataFrame,
    hours_col: str = "hours_to_close",
    allowed_col: str = "allowed_hours",
) -> float | None:
    """Return share (0.0 to 1.0) of complaints resolved within allowed_hours."""
    valid = df.dropna(subset=[hours_col, allowed_col])
    if valid.empty:
        return None
    return float((valid[hours_col] <= valid[allowed_col]).mean())