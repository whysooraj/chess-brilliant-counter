"""Pure helpers for the held-out evaluation: player filtering and run comparison."""
import chess

USERNAME = "whysooraj"
SCORE_FIELDS = ("prediction", "best_uci", "eval_before", "eval_after", "acceptance_eval", "notes")


def own_color(white: str, black: str, username: str = USERNAME) -> chess.Color:
    """Side played by `username`. Raises if the user is not exactly one of the players."""
    w = (white or "").lower() == username.lower()
    b = (black or "").lower() == username.lower()
    if w == b:
        raise ValueError(f"{username!r} is not exactly one player of {white!r} vs {black!r}")
    return chess.WHITE if w else chess.BLACK


def split_moves(rows, white, black, username: str = USERNAME):
    """Return (own_moves, opponent_move_count). Side to move comes from fen_before."""
    color = own_color(white, black, username)
    own, opp = [], 0
    for r in rows:
        if chess.Board(r["fen_before"]).turn == color:
            own.append(r)
        else:
            opp += 1
    return own, opp


def compare_runs(runs):
    """runs: list of {candidate_id: result_dict}. Report per-field disagreement."""
    ids = sorted(runs[0])
    assert all(sorted(r) == ids for r in runs), "runs cover different candidates"
    varying = {f: [] for f in SCORE_FIELDS}
    for cid in ids:
        for f in SCORE_FIELDS:
            if len({repr(r[cid].get(f)) for r in runs}) > 1:
                varying[f].append(cid)
    return {
        "runs": len(runs),
        "candidates": len(ids),
        "prediction_varies": varying["prediction"],
        "all_fields_identical": not any(varying.values()),
        "varying_by_field": {f: v for f, v in varying.items() if v},
    }
