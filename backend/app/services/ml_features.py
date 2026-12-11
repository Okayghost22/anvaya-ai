"""Shared, importable feature transformation helpers for persisted ML pipelines."""

import numpy as np
import pandas as pd


def build_forecast_feature_matrix(X_df: pd.DataFrame) -> np.ndarray:
    """Derive trend, cyclical seasonality, and lag features from the 9 forecast columns."""
    doy = X_df["DayOfYear"].to_numpy(dtype=float)
    dow = X_df["DayOfWeek"].to_numpy(dtype=float)
    month = X_df["Month"].to_numpy(dtype=float)
    time_idx = X_df["TimeIndex"].to_numpy(dtype=float)
    lag1 = X_df["Revenue_Lag_1"].to_numpy(dtype=float)
    lag7 = X_df["Revenue_Lag_7"].to_numpy(dtype=float)
    lag14 = X_df["Revenue_Lag_14"].to_numpy(dtype=float)
    roll7 = X_df["Rolling_Mean_7"].to_numpy(dtype=float)

    is_weekend = np.isin(dow, [5, 6]).astype(float)
    is_q4 = np.isin(month, [10, 11, 12]).astype(float)
    sin_year = np.sin(2.0 * np.pi * doy / 365.25)
    cos_year = np.cos(2.0 * np.pi * doy / 365.25)
    sin_week = np.sin(2.0 * np.pi * dow / 7.0)
    cos_week = np.cos(2.0 * np.pi * dow / 7.0)

    return np.column_stack(
        [
            time_idx,
            is_weekend,
            is_q4,
            sin_year,
            cos_year,
            sin_week,
            cos_week,
            lag1,
            lag7,
            lag14,
            roll7,
        ]
    )


def add_domain_anomaly_features(df: pd.DataFrame) -> np.ndarray:
    """Compute leakage-free domain consistency ratios from transaction columns."""
    revenue = df["Revenue"].to_numpy(dtype=float)
    units = np.maximum(df["Units_Sold"].to_numpy(dtype=float), 1.0)
    unit_price = np.maximum(df["Unit_Price"].to_numpy(dtype=float), 1e-6)
    discount = np.clip(df["Discount"].to_numpy(dtype=float), 0.0, 99.0)
    cost = df["Cost"].to_numpy(dtype=float)
    profit_margin = df["Profit_Margin"].to_numpy(dtype=float)

    expected_gross = units * unit_price * (1.0 - discount / 100.0)
    price_ratio = revenue / np.maximum(expected_gross, 1e-6)
    cost_to_rev = cost / np.maximum(revenue, 1e-6)

    return np.column_stack(
        [
            profit_margin,
            price_ratio,
            cost_to_rev,
            np.log1p(np.maximum(revenue, 0.0)),
            np.log1p(np.maximum(cost, 0.0)),
        ]
    )
