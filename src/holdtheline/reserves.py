"""Compare a named reserve's on/off lineups in shared game situations."""

import duckdb
import numpy as np
import pandas as pd

from .evidence import select_atoms


def reserve_catalog(atoms):
    played = atoms.loc[atoms.seconds.gt(0), ["lineup", "starters", "seconds"]]
    exposure = {}
    for lineup, starters, seconds in played.itertuples(index=False, name=None):
        for player in set(lineup.split("|")) - set(starters.split("|")):
            exposure[player] = exposure.get(player, 0) + seconds
    return sorted(exposure, key=lambda name: (-exposure[name], name))


def add_context(atoms, context_path):
    with duckdb.connect() as con:
        con.register("selected_events", atoms[["game_id", "seq"]].drop_duplicates())
        context = con.execute("""
            SELECT c.* FROM read_parquet(?) c SEMI JOIN selected_events USING (game_id, seq)
        """, [str(context_path)]).fetchdf()
    data = atoms.merge(context, on=["game_id", "seq"], how="left", validate="many_to_one")
    if data.possessions_per_second.isna().any():
        raise ValueError("Reserve context and the selected season's lineup ledger do not match.")
    return data


def most_played_fives(atoms, field):
    minutes = atoms.groupby(field).seconds.sum() / 60
    return minutes[minutes.gt(0)].nlargest(2).to_dict()


def load_turnovers(path, team, anchor):
    with duckdb.connect() as con:
        return con.execute("""
            SELECT * FROM read_parquet(?)
            WHERE team=? AND list_contains(string_split(starters,'|'),?)
                AND NOT list_contains(string_split(lineup,'|'),?)
        """, [str(path), team, anchor, anchor]).fetchdf()


MATCH_KEYS = ["clock_band", "score_band", "rotation", "opponent_context"]


def add_match_keys(view, seconds_at_state, exact_opponent):
    view["clock_band"] = np.where(view.period.gt(4), 4, (view.period - 1) // 2 * 2 + seconds_at_state.le(360))
    view["score_band"] = np.select([view.margin.lt(-5), view.margin.gt(5)], [-1, 1], default=0)
    view["opponent_context"] = view.opponent if exact_opponent else view.opponent_bench.ge(3)
    view["rotation"] = view.bench.clip(upper=3)


def matched_turnover_rates(turnovers, reserve, games, exposure, weights, period, margin,
                           opponent, exact_opponent, higher_only):
    was_starter = turnovers.starters.str.split("|", regex=False).map(lambda names: reserve in names)
    eligible = turnovers.game_id.isin(games) & ~was_starter & turnovers.bench.gt(0)
    if higher_only:
        eligible &= turnovers.high_stakes
    view = select_atoms(turnovers.loc[eligible], period, margin, opponent)
    view["on"] = view.lineup.str.split("|", regex=False).map(lambda names: reserve in names)
    add_match_keys(view, view.rem, exact_opponent)
    if view.empty:
        return {"on_turnover_rate": 0.0, "off_turnover_rate": 0.0}
    counts = view.groupby([*MATCH_KEYS, "on"]).turnovers.sum().unstack(fill_value=0)
    counts = counts.reindex(index=exposure.index, columns=exposure.columns, fill_value=0)
    rates = (100 * counts / exposure).mul(weights, axis=0).sum()
    return {"on_turnover_rate": float(rates[True]), "off_turnover_rate": float(rates[False])}


def compare_reserve(atoms, reserve, period, margin, opponent, threshold=None,
                    exact_opponent=False, reps=2000, *, higher_only=False, support_only=False,
                    turnovers=None):
    """Standardize to shared clock, score, reserve count and opposition contexts.

    support_only applies the same gates and returns exposure or a failure reason,
    without computing performance rates or bootstrap intervals.
    """
    on_court = atoms.lineup.str.split("|", regex=False).map(lambda names: reserve in names)
    starter = atoms.starters.str.split("|", regex=False).map(lambda names: reserve in names)
    active_games = atoms.loc[on_court & ~starter & atoms.seconds.gt(0), "game_id"].unique()
    eligible = atoms.loc[atoms.game_id.isin(active_games) & ~starter & atoms.bench.gt(0)].copy()
    eligible["on"] = on_court.loc[eligible.index]
    eligible["leverage"] = eligible.post_leverage.where(eligible.seconds.gt(0), eligible.pre_leverage)
    view = select_atoms(eligible, period, margin, opponent)
    deployment = {}
    if threshold is not None:
        higher = view.leverage.ge(threshold)
        high_time = view.loc[higher].groupby("on").seconds.sum().reindex([False, True], fill_value=0)
        deployment = {"high_on_minutes": float(high_time[True] / 60), "high_off_minutes": float(high_time[False] / 60)}
        if higher_only:
            view = view[higher].copy()
    if view.empty:
        return {**deployment, "reason": "No eligible playing time under these filters."}

    seconds_at_state = view.rem - view.seconds / 2
    add_match_keys(view, seconds_at_state, exact_opponent)
    view["possessions"] = view.seconds * view.possessions_per_second
    view["net"] = view.pf - view.pa
    groups = MATCH_KEYS
    game_time = view.groupby(["game_id", "on"]).seconds.sum().unstack("on", fill_value=0)
    game_time = game_time.reindex(columns=[False, True], fill_value=0)
    both_games = game_time.index[game_time.gt(0).all(axis=1)]
    view = view[view.game_id.isin(both_games)]
    totals = view.groupby("on").seconds.sum().reindex([False, True], fill_value=0)
    if view.empty:
        return {**deployment, "reason": "No game had playing time for both options under these filters."}
    cell_games = view.groupby(groups + ["on", "game_id"])[["seconds", "possessions", "net", "pf", "pa"]].sum()
    observed = cell_games.groupby(level=groups + ["on"]).sum().unstack("on", fill_value=0)
    game_counts = cell_games.seconds.gt(0).groupby(level=groups + ["on"]).sum().unstack("on", fill_value=0)
    shared = observed.seconds.ge(180).all(axis=1) & game_counts.ge(3).all(axis=1)
    matched = observed.loc[shared]
    detail = view[pd.MultiIndex.from_frame(view[groups]).isin(matched.index)]
    seconds = matched.seconds.sum()
    time_rows = detail[detail.seconds.gt(0)]
    side_games = time_rows.groupby("on").game_id.nunique().reindex([False, True], fill_value=0)
    coverage = (seconds / totals.replace(0, np.nan)).fillna(0)
    exposure = matched.possessions
    side_possessions = exposure.sum()
    result = {
        **deployment, "games": time_rows.game_id.nunique(),
        "eligible_on_minutes": float(totals[True] / 60), "eligible_off_minutes": float(totals[False] / 60),
        "on_minutes": float(seconds[True] / 60), "off_minutes": float(seconds[False] / 60),
        "on_games": int(side_games[True]), "off_games": int(side_games[False]),
        "on_possessions": float(side_possessions[True]), "off_possessions": float(side_possessions[False]),
        "on_coverage": float(coverage[True]),
        "off_coverage": float(coverage[False]),
    }
    if matched.empty:
        return {**result, "reason": "No game situations met the matching rules for both options."}
    if seconds.min() < 40 * 60:
        return {**result, "reason": "One option fell short of the 40 matched minutes required."}
    if side_games.min() < 10:
        return {**result, "reason": "One option had matched playing time in fewer than 10 games."}
    if coverage.min() < 0.20:
        return {**result, "reason": "Less than 20% of one option’s eligible playing time had a match."}

    if support_only:
        return result

    before_matching = observed[["possessions", "net"]].sum()
    raw_rates = 100 * before_matching["net"] / before_matching["possessions"]

    # The harmonic mean limits the influence of cells with short comparison exposure.
    weights = 2 * exposure[True] * exposure[False] / exposure.sum(axis=1)
    weights /= weights.sum()
    if turnovers is not None:
        result.update(matched_turnover_rates(
            turnovers, reserve, both_games, exposure, weights, period, margin,
            opponent, exact_opponent, higher_only,
        ))
    weighted_rates = (100 * matched.net / exposure).mul(weights, axis=0).sum()
    points_scored = (100 * matched.pf / exposure).mul(weights, axis=0).sum()
    points_allowed = (100 * matched.pa / exposure).mul(weights, axis=0).sum()
    by_game = detail.groupby(["game_id", *groups, "on"])[["possessions", "net"]].sum()
    grid = by_game.unstack([*groups, "on"], fill_value=0)
    columns = [(name, *cell, on) for name in ["possessions", "net"]
               for cell in matched.index for on in [False, True]]
    grid = grid.reindex(columns=columns, fill_value=0)
    rng = np.random.default_rng(20261127)
    # Positive Bayesian bootstrap weights preserve shared cells on every draw.
    # One random weight per game travels with both options and every cell.
    boot = rng.exponential(size=(reps, len(grid)))
    denominators, outcomes = (boot @ grid.to_numpy()).reshape(reps, 2, len(matched), 2).transpose(1, 0, 2, 3)
    draws = 100 * (outcomes / denominators * weights.to_numpy()[None, :, None]).sum(axis=1)
    lo, hi = np.quantile(draws[:, 1] - draws[:, 0], [0.025, 0.975])
    with_player, without_player = time_rows[time_rows.on], time_rows[~time_rows.on]
    return {
        **result, "difference": float(weighted_rates[True] - weighted_rates[False]),
        "raw_difference": float(raw_rates[True] - raw_rates[False]),
        "lo": float(lo), "hi": float(hi), "on_rate": float(weighted_rates[True]),
        "off_rate": float(weighted_rates[False]),
        "on_points_scored": float(points_scored[True]),
        "off_points_scored": float(points_scored[False]),
        "on_points_allowed": float(points_allowed[True]),
        "off_points_allowed": float(points_allowed[False]),
        "on_fives": most_played_fives(with_player, "lineup"),
        "off_fives": most_played_fives(without_player, "lineup"),
        "opposing_on": most_played_fives(with_player, "opponent"),
        "opposing_off": most_played_fives(without_player, "opponent"),
    }
