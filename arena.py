"""Shared orchestration for table play and repeatable Arena runs."""

import csv
import io
import json
from random import Random

from agents import InvalidProposal, decide, memory_key, propose
from factchecking import review
from game import Game, Player, Triple
from memory import Store
from pricing import DEFAULT_OPENAI_MODEL
from providers import JEV_MODEL, PROMPT_VERSION, Budget

REVIEW_LABELS = {
    "human": "Berättarens eget facit",
    "verified": "Kontrollerad mot faktabanken",
    "invalid": "Underkänd · inga poäng",
    "provisional": "Preliminärt granskad",
}


class Run:
    @classmethod
    def duel(cls, store: Store):
        return cls(
            [
                Player(
                    "JEV",
                    provider="openrouter",
                    model=JEV_MODEL,
                    engine="jev",
                    memory=False,
                ),
                Player(
                    "OpenAI",
                    provider="openai",
                    model=DEFAULT_OPENAI_MODEL,
                    engine="direct",
                    memory=False,
                ),
            ],
            store,
            mode="arena",
            rounds=4,
            calls=8,
        )

    def __init__(
        self,
        players: list[Player],
        store: Store,
        *,
        mode="table",
        seed=42,
        rounds=5,
        calls=12,
        controlled=False,
    ):
        self.game = Game(players)
        self.store = store
        self.seed = seed
        self.mode = mode
        self.rounds = rounds
        self.controlled = controlled
        self.budget = Budget(calls)
        self.identities = [
            {
                "id": i,
                "provider": p.provider,
                "model": p.model,
                "engine": p.engine,
                "role": p.role,
            }
            for i, p in enumerate(players, 1)
        ]

    @property
    def finished(self):
        return len(self.game.history) >= self.rounds

    def snapshot(self):
        return {
            "players": self.game.configuration(),
            "mode": self.mode,
            "seed": self.seed,
            "rounds": self.rounds,
            "controlled": self.controlled,
            "calls": self.budget.limit,
            "spent_calls": self.budget.calls,
            "prompt_version": PROMPT_VERSION,
            "results": self.game.history,
        }

    @classmethod
    def restore(cls, key: str, data: dict, store: Store):
        run = cls(
            [Player(**p) for p in data["players"]],
            store,
            mode=data["mode"],
            seed=data["seed"],
            rounds=data["rounds"],
            calls=data["calls"],
            controlled=data["controlled"],
        )
        run.game.id = key
        run.game.history = data["results"]
        run.budget.calls = data["spent_calls"]
        return run

    def rng(self, purpose: str) -> Random:
        return Random(f"{self.seed}:{len(self.game.history)}:{purpose}")

    def prepare(self):
        player = self.game.players[self.game.teller]
        rng = self.rng("tell")
        seen = {
            result["fact_id"] for result in self.game.history if "fact_id" in result
        }
        try:
            for _ in range(2):
                try:
                    triple, analysis = propose(
                        player,
                        rng,
                        self.budget,
                        self.store,
                        self.identities,
                        len(self.game.history) if self.controlled else None,
                        seen,
                    )
                except InvalidProposal:
                    continue
                entry = review(triple)
                if entry:
                    self.game.lock(triple, "verified", {player.name: analysis})
                    return
            self.game.advance({"teller": player.name, "review": "invalid"})
        finally:
            self.persist()

    def cast_ai(self, name: str):
        public = self.game.public()
        public["teller"] = list(self.game.players).index(public["teller"]) + 1
        try:
            vote, analysis = decide(
                self.game.players[name],
                self.rng(f"guess:{name}"),
                self.budget,
                self.store,
                public,
                self.identities,
                self.controlled,
            )
            self.game.vote(name, vote, analysis)
        finally:
            self.persist()

    def cast_human(self, statements: tuple[str, str, str], answer: int):
        self.game.lock(Triple(statements, answer), "human")

    def persist(self):
        self.store.save(self.game.id, self.snapshot())

    def complete(self) -> dict:
        result = self.game.reveal()
        if result["review"] == "verified":
            entry = review(Triple(tuple(result["statements"]), result["answer"]))
            result.update(
                correction=entry.correction, source=entry.source, fact_id=entry.id
            )
        index = len(self.game.history)
        snapshot = self.snapshot()
        snapshot["results"] = [*self.game.history, result]
        self.store.save(self.game.id, snapshot, self.learning(index, result))
        self.game.advance()
        self.game.history[-1] = result
        return result

    def learning(self, index: int, result: dict):
        if self.controlled or result["review"] != "verified":
            return
        answer = result["answer"]
        votes = result["votes"]
        for name, decision in result["analysis"].items():
            player = self.game.players[name]
            if not player.memory:
                continue
            tell = name == result["teller"]
            reward = (
                sum(choice != answer for choice in votes.values()) / len(votes)
                if tell
                else int(votes[name] == answer)
            )
            categories = {
                "fact": result["correction"],
                "opponent": {
                    "role": "guesser" if tell else "teller",
                    "votes": list(votes.values()) if tell else None,
                    "reward": reward,
                },
                "strategy": {
                    "task": "tell" if tell else "guess",
                    "strategy": decision["strategy"],
                    "reward": reward,
                },
                "self": {"reward": reward, "confidence": decision.get("confidence")},
            }
            for category, data in categories.items():
                yield (
                    self.game.id,
                    index,
                    memory_key(player),
                    category,
                    json.dumps(data),
                )

    def step(self):
        if self.finished:
            return
        if not self.game.locked:
            self.prepare()
        elif self.game.pending():
            self.cast_ai(self.game.pending()[0])
        else:
            self.complete()

    def report(self) -> list[dict]:
        rows = []
        for index, result in enumerate(self.game.history, 1):
            if result["review"] == "invalid":
                rows.append(
                    dict(round=index, teller=result["teller"], review="invalid")
                )
                continue
            for guesser, choice in result["votes"].items():
                rows.append(
                    dict(
                        round=index,
                        teller=result["teller"],
                        guesser=guesser,
                        review=result["review"],
                        correct=int(choice == result["answer"]),
                    )
                )
        return rows

    def csv(self) -> str:
        def safe(value):
            return (
                "'" + value
                if isinstance(value, str)
                and value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r", "\n"))
                else value
            )

        output = io.StringIO()
        writer = csv.DictWriter(
            output, ["round", "teller", "guesser", "review", "correct"]
        )
        writer.writeheader()
        writer.writerows({k: safe(v) for k, v in row.items()} for row in self.report())
        return output.getvalue()
