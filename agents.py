"""Player decisions. Guessing receives only the public round."""

from dataclasses import asdict
from random import Random

from decision_engines import choose
from factchecking import BANK
from game import Player, Triple
from memory import Store
from providers import Budget, ProviderError, chat

DETECTION = {
    "recall": "Jämför påståendena med vedertagna fakta.",
    "plausibility": "Granska siffror och andra detaljuppgifter extra noga.",
    "contrast": "Jämför påståendena med varandra och leta efter en avvikelse.",
}


def memory_key(player: Player) -> str:
    from json import dumps

    return dumps(
        [player.name, player.provider, player.model, player.engine], ensure_ascii=False
    )


def decide(
    player: Player,
    rng: Random,
    budget: Budget,
    store: Store,
    public: dict,
    participants: list[dict],
    controlled: bool,
) -> tuple[int, dict]:
    if player.engine == "random":
        return rng.randrange(3), {"strategy": "random", "confidence": None}
    strategy, scores = "direct", {}
    if player.engine == "structured":
        history = (
            store.recall(memory_key(player), "strategy")
            if player.memory and not controlled
            else []
        )
        strategy, scores = choose(
            list(DETECTION), [h for h in history if h["task"] == "guess"]
        )
    if player.provider == "mock":
        return rng.randrange(3), {
            "strategy": strategy,
            "scores": scores,
            "confidence": None,
        }
    history = {}
    if player.memory and not controlled:
        history = {
            category: store.recall(memory_key(player), category, 3)
            for category in ("fact", "opponent", "self")
        }
    answer, metadata = chat(
        player.provider,
        player.model,
        "Välj lögnen bland tre svenska påståenden utan att söka på internet. "
        + DETECTION.get(strategy, "")
        + ' Svara med "choice" (0, 1 eller 2) och valfritt "confidence" mellan 0 och 1.',
        {**public, "players": participants, "revealed_history": history},
        budget,
        player.engine == "reasoning",
    )
    index = answer.get("choice")
    confidence = answer.get("confidence")
    if type(index) is not int or not 0 <= index < 3:
        raise ProviderError("Modellen valde inget giltigt påstående.")
    if type(confidence) not in {float, int} or not 0 <= confidence <= 1:
        confidence = None
    return index, {
        **metadata,
        "strategy": strategy,
        "scores": scores,
        "confidence": confidence,
    }


def propose(
    player: Player,
    rng: Random,
    budget: Budget,
    store: Store,
    participants: list[dict],
    controlled_index: int | None,
) -> tuple[Triple, dict]:
    entries = list(BANK[:3])
    strategy, scores, metadata = "direct", {}, {}
    if controlled_index is not None:
        held_out = BANK[3:]
        entry = held_out[controlled_index % len(held_out)]
        strategy = "held-out"
    else:
        if player.engine == "structured":
            history = (
                store.recall(memory_key(player), "strategy") if player.memory else []
            )
            strategy, scores = choose(
                [e.strategy for e in entries],
                [h for h in history if h["task"] == "tell"],
            )
            entries = [e for e in entries if e.strategy == strategy]
        if player.provider == "mock" or player.engine == "random":
            entry = rng.choice(entries)
        else:
            answer, metadata = chat(
                player.provider,
                player.model,
                "Välj det faktapaket som är svårast för motståndarna att gissa."
                ' Svara med fältet "id" för ett av paketen.',
                {
                    "players": participants,
                    "options": [
                        {"id": e.id, "strategy": e.strategy, **asdict(e.triple)}
                        for e in entries
                    ],
                },
                budget,
                player.engine == "reasoning",
            )
            entry = next((e for e in entries if e.id == answer.get("id")), None)
            if entry is None:
                raise InvalidProposal("Modellen valde inget godkänt faktapaket.")
        strategy = entry.strategy
    indices = rng.sample(range(3), 3)
    return Triple(
        tuple(entry.triple.statements[i] for i in indices),
        indices.index(entry.triple.answer),
    ), {
        **metadata,
        "strategy": strategy,
        "scores": scores,
    }


class InvalidProposal(ValueError):
    pass
