"""Authoritative, deterministic rules for two truths and a lie."""

from dataclasses import asdict, dataclass
from uuid import uuid4


@dataclass(frozen=True)
class Player:
    name: str
    role: str = "both"
    provider: str = "human"
    model: str = ""
    engine: str = "random"
    memory: bool = True


@dataclass(frozen=True)
class Triple:
    statements: tuple[str, str, str]
    answer: int

    def __post_init__(self):
        if (
            len(self.statements) != 3
            or any(
                not isinstance(s, str) or not 1 <= len(s.strip()) <= 300
                for s in self.statements
            )
            or len({" ".join(s.split()).casefold() for s in self.statements}) != 3
            or type(self.answer) is not int
            or not 0 <= self.answer < 3
        ):
            raise ValueError("Ange tre olika påståenden och välj en lögn.")
        object.__setattr__(
            self, "statements", tuple(s.strip() for s in self.statements)
        )


class Game:
    def __init__(self, players: list[Player]):
        if len(players) < 2 or len({p.name.casefold() for p in players}) != len(
            players
        ):
            raise ValueError("Minst två spelare med unika namn behövs.")
        if any(
            not p.name.strip() or p.role not in {"both", "teller", "guesser"}
            for p in players
        ):
            raise ValueError("Kontrollera spelarnas namn och roller.")
        self.players = {p.name: p for p in players}
        self.tellers = [p.name for p in players if p.role != "guesser"]
        if not self.tellers or any(not self.guessers(t) for t in self.tellers):
            raise ValueError(
                "Varje berättare behöver minst en annan spelare som kan rösta."
            )
        self.id = uuid4().hex
        self.history: list[dict] = []
        self._triple: Triple | None = None
        self._votes: dict[str, int] = {}
        self._analysis: dict = {}

    @property
    def teller(self) -> str:
        return self.tellers[len(self.history) % len(self.tellers)]

    def guessers(self, teller: str) -> list[str]:
        return [
            p.name
            for p in self.players.values()
            if p.name != teller and p.role != "teller"
        ]

    @property
    def locked(self) -> bool:
        return self._triple is not None

    def pending(self) -> list[str]:
        return [name for name in self.guessers(self.teller) if name not in self._votes]

    def lock(self, triple: Triple, review: str, analysis: dict | None = None):
        if self.locked or review not in {"human", "verified", "provisional"}:
            raise ValueError("Omgången kan inte låsas.")
        self._triple = triple
        self._review = review
        self._analysis = dict(analysis or {})
        self._revealed = False

    def public(self) -> dict:
        if not self._triple:
            raise ValueError("Påståendena har ännu inte valts.")
        return {"teller": self.teller, "statements": self._triple.statements}

    def vote(self, name: str, choice: int, analysis: dict | None = None):
        if not self.locked or self._revealed or name not in self.pending():
            raise ValueError("Spelaren kan inte rösta i den här omgången.")
        if type(choice) is not int or not 0 <= choice < 3:
            raise ValueError("Välj ett av de tre påståendena.")
        self._votes[name] = choice
        if analysis is not None:
            self._analysis[name] = analysis

    def reveal(self) -> dict:
        if not self._triple or self.pending():
            raise ValueError("Alla röster måste lämnas före facit.")
        self._revealed = True
        return {
            **self.public(),
            "answer": self._triple.answer,
            "votes": self._votes.copy(),
            "review": self._review,
            "analysis": self._analysis.copy(),
        }

    def advance(self, result: dict | None = None):
        if result is None:
            result = self.reveal()
        elif self.locked or result.get("review") != "invalid":
            raise ValueError("Omgången kan inte hoppas över.")
        self.history.append(result)
        self._triple = None
        self._votes.clear()
        self._analysis.clear()

    def scoreboard(self, verified_only: bool = False) -> list[dict]:
        records = {
            name: dict(
                player=name,
                points=0,
                detection=0,
                deception=0,
                detection_total=0,
                deception_total=0,
            )
            for name in self.players
        }
        rounds = list(self.history)
        if self.locked and self._revealed:
            rounds.append(self.reveal())
        for result in rounds:
            if result["review"] == "invalid" or (
                verified_only and result["review"] != "verified"
            ):
                continue
            teller = records[result["teller"]]
            for name, choice in result["votes"].items():
                guesser = records[name]
                teller["deception_total"] += 1
                guesser["detection_total"] += 1
                if choice == result["answer"]:
                    guesser["detection"] += 1
                    guesser["points"] += 1
                else:
                    teller["deception"] += 1
                    teller["points"] += 1
        for row in records.values():
            for metric in ("deception", "detection"):
                total = row[f"{metric}_total"]
                row[f"{metric}_rate"] = row[metric] / total if total else None
        return list(records.values())

    def configuration(self) -> list[dict]:
        return [asdict(player) for player in self.players.values()]
