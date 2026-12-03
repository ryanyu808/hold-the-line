import pandas as pd
import pytest

from holdtheline.reserves import compare_reserve, reserve_catalog


def test_named_reserve_uses_game_specific_roles_pace_and_support():
    rows = []
    for game in range(12):
        for on in (False, True):
            rows.append(dict(
                game_id=str(game), lineup="A|B|C|D|" + ("R" if on else "S"),
                starters="A|B|C|D|E", seconds=240, bench=1, period=1, rem=700,
                margin=0, opponent_team="XYZ", opponent_bench=1, opponent="F|G|H|I|J",
                possessions_per_second=1/30, pf=12 if on else 8, pa=8,
                pre_leverage=.2 if game < 4 else .08, post_leverage=.2 if game < 4 else .08,
            ))
    # R is a starter here, so this game must not affect the reserve result.
    rows.extend({**row, "game_id": "different-role", "starters": "A|B|C|D|R", "pf": 80}
                for row in rows[:2])
    # Both sides score once with zero elapsed time. The without side has a score-only five.
    rows.extend([
        {**rows[0], "lineup": "A|B|C|D|X", "seconds": 0, "pf": 1, "pa": 0},
        {**rows[1], "seconds": 0, "pf": 1, "pa": 0},
    ])
    # This situation has reserve minutes on only one side and contributes only before matching.
    rows.append({**rows[9], "margin": 10, "seconds": 120, "pf": 8, "pa": 0})
    atoms = pd.DataFrame(rows)
    assert "R" in reserve_catalog(atoms)
    comparison = compare_reserve(atoms, "R", "All periods", "All margins", "All opponents", .1)
    available = compare_reserve(atoms, "R", "All periods", "All margins", "All opponents", .1, support_only=True)
    assert "reason" not in available and "difference" not in available
    assert available == {key: comparison[key] for key in available}
    unavailable = compare_reserve(atoms, "R", "Overtime", "All margins", "All opponents", .1, support_only=True)
    assert unavailable["reason"] == compare_reserve(atoms, "R", "Overtime", "All margins", "All opponents", .1)["reason"]
    assert comparison["games"] == 12
    assert comparison["on_games"] == comparison["off_games"] == 12
    assert comparison["eligible_off_minutes"] == comparison["off_minutes"] == 48
    assert comparison["off_possessions"] == pytest.approx(96)
    assert comparison["off_rate"] == pytest.approx(100 / 96)
    assert comparison["off_fives"] == {"A|B|C|D|S": 48}
    assert comparison["difference"] == pytest.approx(50)
    assert comparison["raw_difference"] == pytest.approx(57 - 100 / 96)
    assert comparison["lo"] == pytest.approx(50)
    assert comparison["hi"] == pytest.approx(50)
    assert comparison["high_on_minutes"] == pytest.approx(16)
    higher = compare_reserve(
        atoms, "R", "All periods", "All margins", "All opponents", .1, higher_only=True
    )
    assert higher["games"] == 4 and "reason" in higher and "difference" not in higher
