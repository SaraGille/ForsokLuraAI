"""Explicit UCB strategy selection for the adaptive baseline."""

from math import log, sqrt


def choose(actions: list[str], history: list[dict]) -> tuple[str, dict]:
    scores = {}
    for action in actions:
        results = [r["reward"] for r in history if r["strategy"] == action]
        scores[action] = (
            sum(results) / len(results) + sqrt(2 * log(1 + len(history)) / len(results))
            if results
            else None
        )
    unseen = [action for action in actions if scores[action] is None]
    return (unseen[0] if unseen else max(actions, key=scores.get)), scores
