"""Forecast weekly 311 demand by complaint category, 13 weeks (one quarter) ahead.

Model: regression on annual Fourier terms + a holiday-week flag, with
ARMA(1,1) errors (statsmodels SARIMAX), on log volume. Fourier terms describe
yearly seasonality with a handful of parameters, which suits ~2 years of
history better than a 52-lag seasonal model.

There is deliberately no linear trend term: with two years of data it
extrapolated badly (37% error from one backtest origin). The ARMA errors
already let the level drift.

Every model is backtested from three origins (13, 26 and 39 weeks before the
end), 13 weeks ahead each, and compared with two baselines on the same weeks.
A forecast is only useful if it beats "same as last week" and "same week last
year".

Outputs (data/marts):
  forecast_weekly.parquet    history + forecast with an 80% interval
  forecast_backtest.parquet  MAPE per category: model vs. baselines
"""
from __future__ import annotations

import logging
import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX

from pipeline import config

log = logging.getLogger("forecast")
HORIZON = 13
FOURIER_K = 3
MIN_WEEKS = 60
BACKTEST_CUTS = (13, 26, 39)


def features(weeks: pd.DatetimeIndex) -> pd.DataFrame:
    doy = weeks.dayofyear.to_numpy() / 365.25
    cols = {}
    for k in range(1, FOURIER_K + 1):
        cols[f"sin{k}"] = np.sin(2 * np.pi * k * doy)
        cols[f"cos{k}"] = np.cos(2 * np.pi * k * doy)
    # Weeks containing Thanksgiving, Christmas or New Year: volume drops sharply.
    # Weeks start on Monday, so Thursday is +3 days and Sunday is +6 days.
    thursday = weeks + pd.Timedelta(days=3)
    sunday = weeks + pd.Timedelta(days=6)
    thanksgiving = (thursday.month == 11) & (thursday.day >= 22) & (thursday.day <= 28)
    christmas = (weeks.month == 12) & (weeks.day <= 25) & ((sunday.day >= 25) | (sunday.month == 1))
    new_year = (sunday.month == 1) & (sunday.day <= 7) & ((weeks.month == 12) | (weeks.day == 1))
    cols["holiday"] = (thanksgiving | christmas | new_year).astype(float)
    return pd.DataFrame(cols, index=weeks)


def fit_predict(y: pd.Series, horizon: int):
    future = pd.date_range(y.index[-1] + pd.Timedelta(weeks=1), periods=horizon, freq="W-MON")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = SARIMAX(np.log(y), exog=features(y.index), order=(1, 0, 1), trend="c")
        res = model.fit(disp=False)
        pred = res.get_forecast(horizon, exog=features(future))
    ci = pred.conf_int(alpha=0.2)  # 80% interval
    return pd.DataFrame(
        {
            "forecast": np.exp(pred.predicted_mean.to_numpy()),
            "lower_80": np.exp(ci.iloc[:, 0].to_numpy()),
            "upper_80": np.exp(ci.iloc[:, 1].to_numpy()),
        },
        index=future,
    )


def mape(actual, pred) -> float:
    actual, pred = np.asarray(actual, float), np.asarray(pred, float)
    return float(np.mean(np.abs(actual - pred) / actual))


def main() -> None:
    weekly = pd.read_parquet(config.MARTS_DIR / "mart_weekly_volume.parquet")
    weekly["week_start"] = pd.to_datetime(weekly["week_start"])
    total = weekly.groupby("week_start", as_index=False)["requests"].sum().assign(complaint_category="All requests")
    weekly = pd.concat([weekly, total], ignore_index=True)

    frames, backtests = [], []
    for category, grp in weekly.groupby("complaint_category"):
        y = grp.set_index("week_start")["requests"].asfreq("W-MON").fillna(0)
        if len(y) < MIN_WEEKS or (y <= 0).any():
            log.info("skipping %s: too short or has empty weeks", category)
            continue
        # Rolling-origin backtest: forecast 13 weeks from 3 different cut-offs.
        scores = {"model": [], "naive": [], "seasonal": [], "coverage": []}
        for cut in BACKTEST_CUTS:
            train, test = y.iloc[:-cut], y.iloc[-cut:][:HORIZON]
            fc = fit_predict(train, HORIZON)
            seasonal = y.shift(52).loc[test.index]
            scores["model"].append(mape(test, fc["forecast"]))
            scores["naive"].append(mape(test, np.repeat(train.iloc[-1], HORIZON)))
            scores["seasonal"].append(mape(test, seasonal) if seasonal.notna().all() else np.nan)
            scores["coverage"].append(float(((test >= fc["lower_80"]) & (test <= fc["upper_80"])).mean()))
        backtests.append({
            "complaint_category": category,
            "model_mape": float(np.mean(scores["model"])),
            "naive_mape": float(np.mean(scores["naive"])),
            "seasonal_naive_mape": float(np.mean(scores["seasonal"])),
            "interval_coverage_80": float(np.mean(scores["coverage"])),
            "weeks_of_history": len(y),
        })

        # Final forecast on all data.
        fc = fit_predict(y, HORIZON)
        hist = pd.DataFrame({"actual": y})
        out = pd.concat([hist, fc]).rename_axis("week_start").reset_index()
        out["complaint_category"] = category
        frames.append(out)

    if not backtests:
        raise SystemExit(f"Not enough history to forecast: need {MIN_WEEKS}+ complete weeks")
    bt = pd.DataFrame(backtests).sort_values("model_mape")
    bt["beats_baselines"] = bt["model_mape"] < bt[["naive_mape", "seasonal_naive_mape"]].min(axis=1)
    pd.concat(frames, ignore_index=True).to_parquet(config.MARTS_DIR / "forecast_weekly.parquet", index=False)
    bt.to_parquet(config.MARTS_DIR / "forecast_backtest.parquet", index=False)
    log.info("backtest (3 origins x 13 weeks):\n%s", bt.round(3).to_string(index=False))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main()
