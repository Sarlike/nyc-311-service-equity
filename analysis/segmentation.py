"""Segment NYC ZIP codes by what they complain about and how well they are served.

Method
  * Features per ZIP: share of requests in each complaint category, the
    mix-adjusted wait index, due-date hit rate, and, when Census data is
    present, requests per 1,000 residents and median household income.
  * Standardise, then k-means. k is picked by silhouette score in 3..7.
  * Each segment gets a plain-English name from its most distinctive features,
    so the output reads like a business segmentation, not "Cluster 2".

Outputs (data/marts):
  zip_segments.parquet      one row per ZIP with its segment
  segment_profiles.parquet  one row per segment with average features
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from pipeline import config

log = logging.getLogger("segmentation")
RANDOM_STATE = 311

FEATURE_LABELS = {
    "log_wait_index": ("slow service", "fast service"),
    "on_time_rate": ("mostly on time", "often late"),
    "log_requests_per_1k": ("high request volume", "low request volume"),
    "log_income": ("higher income", "lower income"),
}


def build_features() -> pd.DataFrame:
    # Sorted so k-means (fixed seed) gives the same segments however the mart rows are ordered.
    equity = pd.read_parquet(config.MARTS_DIR / "mart_zip_equity.parquet").sort_values("modzcta", ignore_index=True)
    mix = pd.read_parquet(config.MARTS_DIR / "zip_complaint_mix.parquet")

    shares = mix.pivot_table(index="modzcta", columns="complaint_category", values="requests", fill_value=0)
    shares = shares.div(shares.sum(axis=1), axis=0)
    shares.columns = [f"share_{c}" for c in shares.columns]

    df = equity.set_index("modzcta").join(shares, how="inner")
    df["log_wait_index"] = np.log(df["wait_index"])
    df["on_time_rate"] = df["on_time_rate"].fillna(df["on_time_rate"].median())

    # Population comes from NYC's MODZCTA file, so this works without Census data.
    df = df[df["population"] >= 1000]   # skip areas that are mostly offices or parks
    df["log_requests_per_1k"] = np.log1p(df["requests_per_1k_residents"])

    if df["median_household_income"].notna().mean() > 0.8:
        df["log_income"] = np.log(df["median_household_income"].fillna(df["median_household_income"].median()))
    else:
        log.warning("No Census income data: segmenting without income")
    return df


def name_segment(members: pd.DataFrame, city_shares: pd.Series) -> tuple[str, str, float, float]:
    """Plain-English name: the complaint category this segment has most *more of*
    than the city (as a ratio), plus its service level.

    Returns (name, distinctive_category, segment_share, city_share).
    """
    shares = members[city_shares.index].mean()
    lift = (shares / city_shares).where(shares >= 0.05)  # ignore tiny categories
    top = lift.idxmax()
    category = top.removeprefix("share_")
    wait = members["wait_index"].median()
    service = "slower service" if wait > 1.05 else "faster service" if wait < 0.95 else "typical service"
    return f"{category} hotspots · {service}", category, float(shares[top]), float(city_shares[top])


def main() -> None:
    df = build_features()
    feature_cols = [c for c in df.columns if c.startswith("share_")] + [
        c for c in FEATURE_LABELS if c in df.columns
    ]
    X = StandardScaler().fit_transform(df[feature_cols])

    # Pick k by silhouette, but only among solutions where every segment holds
    # at least 5% of areas: a 2-area "segment" is an outlier, not a segment.
    min_size = max(5, int(0.05 * len(df)))
    scores, valid = {}, {}
    for k in range(3, 8):
        labels = KMeans(n_clusters=k, n_init=20, random_state=RANDOM_STATE).fit_predict(X)
        scores[k] = silhouette_score(X, labels)
        valid[k] = np.bincount(labels).min() >= min_size
    candidates = {k: s for k, s in scores.items() if valid[k]} or scores
    best_k = max(candidates, key=candidates.get)
    log.info("silhouette by k: %s -> k=%d", {k: round(v, 3) for k, v in scores.items()}, best_k)

    km = KMeans(n_clusters=best_k, n_init=50, random_state=RANDOM_STATE).fit(X)
    df["segment_id"] = km.labels_

    share_cols = [c for c in df.columns if c.startswith("share_")]
    city_shares = (df[share_cols].mul(df["requests"], axis=0).sum() / df["requests"].sum())
    details = {i: name_segment(df[df["segment_id"] == i], city_shares) for i in range(best_k)}
    names = {i: d[0] for i, d in details.items()}
    # Make names unique if two segments share the same top features.
    seen: dict[str, int] = {}
    for i, n in names.items():
        seen[n] = seen.get(n, 0) + 1
        if seen[n] > 1:
            names[i] = f"{n} ({seen[n]})"
    df["segment"] = df["segment_id"].map(names)

    profile_cols = ["requests", "wait_index", "on_time_rate", "median_resolution_hours",
                    "median_household_income", "requests_per_1k_residents", "population"]
    profiles = (
        df.groupby("segment")
        .agg(zips=("segment_id", "size"),
             **{c: (c, "median") for c in profile_cols},
             **{c: (c, "mean") for c in df.columns if c.startswith("share_")})
        .reset_index()
        .sort_values("wait_index", ascending=False)
    )
    profiles["silhouette"] = scores[best_k]
    info = {names[i]: details[i] for i in details}   # final (unique) name -> details
    profiles["distinctive_category"] = profiles["segment"].map(lambda n: info[n][1])
    profiles["distinctive_share"] = profiles["segment"].map(lambda n: info[n][2])
    profiles["city_share"] = profiles["segment"].map(lambda n: info[n][3])

    out_cols = ["borough", "segment", "segment_id", "wait_index", "requests", "top_complaint_type",
                "median_household_income", "requests_per_1k_residents"]
    df.reset_index()[["modzcta", *out_cols]].to_parquet(config.MARTS_DIR / "zip_segments.parquet", index=False)
    profiles.to_parquet(config.MARTS_DIR / "segment_profiles.parquet", index=False)
    log.info("segments:\n%s", profiles[["segment", "zips", "wait_index", "on_time_rate"]].to_string(index=False))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main()
