"""
Deterministic feature engineering for sensor time series.

Per spec section 38 ("use deterministic programming wherever it's better"),
all numeric feature computation lives here in plain pandas/numpy — never
delegated to the LLM.
"""
from __future__ import annotations

import pandas as pd


def build_sensor_feature_frame(readings: pd.DataFrame, normal_min: float, normal_max: float) -> pd.DataFrame:
    """
    readings: DataFrame with columns ['timestamp', 'value'], sorted ascending by timestamp.
    Returns a frame with rolling stats, rate of change, and normal-range deviation.
    """
    df = readings.sort_values("timestamp").reset_index(drop=True).copy()
    mid = (normal_min + normal_max) / 2
    span = max(1e-6, (normal_max - normal_min) / 2)

    df["rolling_mean_4"] = df["value"].rolling(window=4, min_periods=1).mean()
    df["rolling_std_4"] = df["value"].rolling(window=4, min_periods=1).std().fillna(0.0)
    df["rate_of_change"] = df["value"].diff().fillna(0.0)
    df["pct_rate_of_change"] = df["value"].pct_change().replace([float("inf"), float("-inf")], 0.0).fillna(0.0)
    df["deviation_from_normal"] = (df["value"] - mid) / span  # 0 = centered, >1 = above normal_max
    df["out_of_range"] = ((df["value"] < normal_min) | (df["value"] > normal_max)).astype(int)

    return df


def summarize_trend(df: pd.DataFrame, window_points: int) -> dict:
    """Simple deterministic trend summary over the last `window_points` rows."""
    recent = df.tail(window_points)
    if recent.empty:
        return {"trend": "flat", "pct_change": 0.0, "start_value": None, "end_value": None}
    start_v, end_v = float(recent["value"].iloc[0]), float(recent["value"].iloc[-1])
    pct_change = 0.0 if start_v == 0 else (end_v - start_v) / abs(start_v) * 100
    if pct_change > 8:
        trend = "increasing"
    elif pct_change < -8:
        trend = "decreasing"
    else:
        trend = "flat"
    return {"trend": trend, "pct_change": round(pct_change, 1), "start_value": round(start_v, 2), "end_value": round(end_v, 2)}
