"""Build private pace and win-probability context from organizer play-by-play."""

import argparse
import json
from pathlib import Path

import duckdb
import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

from .config import ROOT, DEFAULT_SEASON


def state_features(margin, seconds):
    minutes = np.maximum(np.asarray(seconds), 1) / 60
    return np.column_stack([
        margin / np.sqrt(minutes + 0.25),
        margin / (minutes + 1.25),
        np.sqrt(minutes / 48),
    ])


def snapshot_query(source, margin, final_margin, time, date, sequence):
    return f"""
        SELECT game_id, {date} AS date, {margin} AS margin, 2880 - ({time}) AS remaining,
               {final_margin} > 0 AS home_win
        FROM ({source})
        WHERE ({time}) >= 0 AND ({time}) < 2880 AND {margin} IS NOT NULL
          AND {final_margin} <> 0
        QUALIFY row_number() OVER (
          PARTITION BY game_id, floor(({time}) / 15) ORDER BY {sequence} DESC
        ) = 1
    """


def snapshot_weights(frame):
    return (1 / frame.groupby("game_id").game_id.transform("size")).to_numpy()


def calibration_metrics(observed, predicted, weights):
    buckets = np.minimum((predicted * 10).astype(int), 9)
    error = 0.0
    for bucket in np.unique(buckets):
        mask = buckets == bucket
        error += abs(np.sum(weights[mask] * (predicted[mask] - observed[mask])))
    return {
        "brier": float(np.average((predicted - observed) ** 2, weights=weights)),
        "ece": float(error / weights.sum()),
    }


def build_win_context(con, historical_path, events, games, training_season):
    prior = """
        WITH rows AS (
          SELECT row_number() OVER () AS seq, game_id, try_cast(date AS DATE) AS played,
                 CASE WHEN try_cast(period AS INTEGER) <= 4
                      THEN (try_cast(period AS INTEGER) - 1) * 720
                      ELSE 2880 + (try_cast(period AS INTEGER) - 5) * 300 END
                   + try_cast(split_part(elapsed, ':', 1) AS INTEGER) * 3600
                   + try_cast(split_part(elapsed, ':', 2) AS INTEGER) * 60
                   + try_cast(split_part(elapsed, ':', 3) AS DOUBLE) AS t,
                 try_cast(home_score AS INTEGER) - try_cast(away_score AS INTEGER) AS margin
          FROM read_csv(?, header=true, all_varchar=true, delim=',', quote='"', escape='"')
          WHERE lower(data_set) LIKE '%regular season%'
        )
        SELECT *, last_value(margin IGNORE NULLS) OVER (
          PARTITION BY game_id ORDER BY seq ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
        ) AS final_margin
        FROM rows WHERE played IS NOT NULL
    """
    current = """
        SELECT e.game_id, e.game_date, e.t, e.seq, e.home_score-e.away_score AS margin,
               g.final_h-g.final_a AS final_margin
        FROM read_parquet(?) e JOIN read_parquet(?) g USING (game_id)
        WHERE e.accepted AND e.valid AND lower(e.data_set) LIKE '%regular season%'
    """
    history = con.execute(snapshot_query(prior, "margin", "final_margin", "t", "played", "seq"), [str(historical_path)]).fetchdf()
    test = con.execute(snapshot_query(current, "margin", "final_margin", "t", "game_date", "seq"), [events, games]).fetchdf()
    if history.empty or test.empty or history.date.max() >= test.date.min():
        raise ValueError("Win probability requires an earlier training season and a separate evaluation season.")
    dates = sorted(history.date.unique())
    cutoff = dates[int(0.8 * len(dates))]
    fit = history[history.date < cutoff]
    calibrate = history[history.date >= cutoff]
    if set(fit.game_id) & set(calibrate.game_id):
        raise ValueError("A prior-season game crossed the calibration split.")
    model = LogisticRegression(C=10, max_iter=1000)
    model.fit(state_features(fit.margin, fit.remaining), fit.home_win, sample_weight=snapshot_weights(fit))
    calibration = IsotonicRegression(y_min=0.001, y_max=0.999, out_of_bounds="clip")
    calibration.fit(
        model.decision_function(state_features(calibrate.margin, calibrate.remaining)),
        calibrate.home_win,
        sample_weight=snapshot_weights(calibrate),
    )

    def predict(margin, seconds):
        return calibration.predict(model.decision_function(state_features(margin, seconds)))

    def leverage(margin, seconds):
        return predict(np.asarray(margin) + 2, seconds) - predict(np.asarray(margin) - 2, seconds)

    threshold = float(np.quantile(leverage(calibrate.margin, calibrate.remaining), 0.75))
    prediction = predict(test.margin, test.remaining)
    observed = test.home_win.astype(int).to_numpy()
    weights = snapshot_weights(test)
    late = (test.remaining <= 300).to_numpy()
    high = leverage(test.margin, test.remaining) >= threshold
    metrics = calibration_metrics(observed, prediction, weights)
    late_metrics = calibration_metrics(observed[late], prediction[late], weights[late])
    high_metrics = calibration_metrics(observed[high], prediction[high], weights[high])
    usable = (
        metrics["ece"] <= 0.05 and metrics["brier"] < 0.20
        and late_metrics["ece"] <= 0.05 and high_metrics["ece"] <= 0.05
        and threshold > 0 and (np.asarray(model.coef_[0, :2]) >= 0).all()
    )
    validation = {
        "training_season": training_season,
        "calibration_start": str(cutoff)[:10],
        "training_games": fit.game_id.nunique(),
        "calibration_games": calibrate.game_id.nunique(),
        "evaluation_games": test.game_id.nunique(),
        "evaluation_snapshots": len(test),
        "overall": metrics, "last_five_minutes": late_metrics, "higher_leverage": high_metrics,
        "higher_leverage_threshold": threshold, "usable": bool(usable),
    }
    return leverage, validation


def build_pace_context(con, events, games):
    pace = con.execute("""
        WITH counts AS (
          SELECT game_id, period, team, count(*) FILTER (WHERE event_type='shot'
                   AND result IN ('made','missed'))
               + 0.44 * count(*) FILTER (WHERE event_type='free throw' AND result IN ('made','missed'))
               + count(*) FILTER (WHERE event_type='turnover')
               - count(*) FILTER (WHERE event_type='rebound' AND type='offensive') AS possessions
          FROM read_parquet(?)
          WHERE accepted AND lower(data_set) LIKE '%regular season%' AND team IN (away_team, home_team)
          GROUP BY 1,2,3
        )
        SELECT game_id, period, avg(possessions) AS estimated_possessions, count(*) AS sides
        FROM counts GROUP BY 1,2
    """, [events]).fetchdf()
    games_frame = con.execute("""
        SELECT game_id, expected_seconds FROM read_parquet(?)
        WHERE accepted AND lower(data_set) LIKE '%regular season%'
    """, [games]).fetchdf()
    pace = pace[pace.sides == 2].copy()
    pace["period_seconds"] = np.where(pace.period <= 4, 720, 300)
    pace["possessions_per_second"] = pace.estimated_possessions / pace.period_seconds
    game_totals = pace.groupby("game_id")[["period_seconds", "estimated_possessions"]].sum().join(
        games_frame.set_index("game_id"), how="right"
    )
    pace48 = game_totals.estimated_possessions * 2880 / game_totals.period_seconds
    usable = (
        (game_totals.period_seconds == game_totals.expected_seconds).all()
        and pace48.between(65, 140).all() and (pace.possessions_per_second > 0).all()
    )
    return pace, {
        "games": len(game_totals), "periods": len(pace), "usable": bool(usable),
        "lowest_estimated_game_pace_per_48": float(pace48.min()),
        "median_estimated_game_pace_per_48": float(pace48.median()),
        "highest_estimated_game_pace_per_48": float(pace48.max()),
    }


def build_turnover_context(con, events, leverage, wp, output):
    turnovers = con.execute("""
        WITH events AS (
            SELECT game_id, team, period, t,
                   CASE WHEN rem <= 360 THEN 0 ELSE 720 END AS rem,
                   home_score-dh-away_score+da AS home_margin,
                   IF(team=home_team, home_score-dh-away_score+da, away_score-da-home_score+dh) AS margin,
                   IF(team=home_team, away_team, home_team) AS opponent_team,
                   IF(team=home_team, hkey, akey) AS lineup,
                   IF(team=home_team, akey, hkey) AS opponent,
                   IF(team=home_team, start_h, start_a) AS starters,
                   IF(team=home_team, start_a, start_h) AS opponent_starters
            FROM read_parquet(?)
            WHERE accepted AND valid AND lower(data_set) LIKE '%regular season%'
              AND event_type='turnover' AND team IN (home_team, away_team)
        )
        SELECT * EXCLUDE (opponent_starters),
               5-list_count(list_intersect(string_split(lineup,'|'),string_split(starters,'|'))) AS bench,
               5-list_count(list_intersect(string_split(opponent,'|'),string_split(opponent_starters,'|'))) AS opponent_bench
        FROM events WHERE home_margin IS NOT NULL AND rem IS NOT NULL
    """, [events]).fetchdf()
    turnovers["high_stakes"] = False
    regulation = turnovers.period.le(4)
    if wp["usable"]:
        turnovers.loc[regulation, "high_stakes"] = (
            leverage(turnovers.loc[regulation, "home_margin"], 2880 - turnovers.loc[regulation, "t"])
            >= wp["higher_leverage_threshold"]
        )
    # Persist only aggregate counts by game and matching keys; no event descriptions or exact clocks.
    keys = list(turnovers.columns.difference(["home_margin", "t"]))
    counts = turnovers.groupby(keys, dropna=False, as_index=False).size().rename(columns={"size": "turnovers"})
    counts.to_parquet(output / "reserve_turnovers.parquet", index=False, compression="zstd")


def build_context(root=ROOT, season=DEFAULT_SEASON, training_season="2024-2025", destination=None):
    source = root / "data" / "processed" / season
    output = destination or source
    output.mkdir(parents=True, exist_ok=True)
    events, games = (str(source / f"{name}.parquet") for name in ("events", "games"))
    with duckdb.connect() as con:
        pace, pace_report = build_pace_context(con, events, games)
        leverage, wp = build_win_context(
            con, root / "data" / "raw" / f"{training_season}_combined_stats.csv", events, games, training_season
        )
        context = con.execute("""
            SELECT seq, game_id, period, t, seconds, home_score-away_score AS post_margin,
                   home_score-away_score-dh+da AS pre_margin
            FROM read_parquet(?)
            WHERE accepted AND valid AND lower(data_set) LIKE '%regular season%'
              AND (seconds > 0 OR da <> 0 OR dh <> 0)
        """, [events]).fetchdf()
        build_turnover_context(con, events, leverage, wp, output)
    context = context.merge(pace[["game_id", "period", "possessions_per_second"]],
                            on=["game_id", "period"], how="left", validate="many_to_one")
    for side, time in (("pre", context.t), ("post", context.t + context.seconds / 2)):
        valid = context.period.le(4) & context[f"{side}_margin"].notna()
        context[f"{side}_leverage"] = np.nan
        if wp["usable"]:
            context.loc[valid, f"{side}_leverage"] = leverage(
                context.loc[valid, f"{side}_margin"], 2880 - time[valid]
            )
    if not pace_report["usable"] or context.possessions_per_second.isna().any():
        raise ValueError(f"Estimated pace failed the source coverage checks: {pace_report}")
    context[["game_id", "seq", "possessions_per_second", "pre_leverage", "post_leverage"]].to_parquet(
        output / "reserve_context.parquet", index=False
    )
    report = {"season": season, "pace": pace_report, "win_probability": wp}
    (output / "reserve_validation.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--season", default=DEFAULT_SEASON)
    parser.add_argument("--training-season", default="2024-2025")
    parser.add_argument("--destination", type=Path)
    args = parser.parse_args()
    print(json.dumps(build_context(args.root, args.season, args.training_season, args.destination), indent=2))
