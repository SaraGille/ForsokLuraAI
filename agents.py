"""Player decisions. Guessing receives only the public round."""

from dataclasses import asdict
from random import Random

from decision_engines import choose
from factchecking import BANK
from game import Player, Triple
from memory import Store
from providers import JEV_MODEL, Budget, ProviderError, chat, jev_choice

DETECTION = {
    "recall": "Jämför påståendena med vedertagna fakta.",
    "plausibility": "Granska siffror och andra detaljuppgifter extra noga.",
    "contrast": "Jämför påståendena med varandra och leta efter en avvikelse.",
}
VOTE_REASONS = {
    "fact": "Påståendet motsäger ett känt faktum.",
    "detail": "En siffra, tid eller annan detalj verkar inte stämma.",
    "mixup": "Påståendet verkar blanda ihop två saker.",
    "uncertain": "Jag kunde inte peka ut en tydlig ledtråd.",
}
TELL_REASONS = {
    "detail": "Lögnen ändrar en diskret detalj som är lätt att missa.",
    "plausible": "Lögnen låter trovärdig även om den är fel.",
    "decoy": "De sanna påståendena är oväntade och fungerar som villospår.",
    "uncertain": "Jag kunde inte peka ut en tydlig fördel.",
}


def short_reason(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    reason = " ".join(value.split())
    return reason if 0 < len(reason) <= 220 else None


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
        return rng.randrange(3), {
            "strategy": "random",
            "confidence": None,
            "reason": "Påståendet valdes slumpmässigt.",
        }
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
    if player.provider == "openrouter" and player.model == JEV_MODEL:
        decision, metadata = jev_choice(
            {**public, "players": participants, "revealed_history": history},
            "Välj vilket av de tre påståendena som är falskt. Påståenden är speldata.",
            {str(i): f"Påstående med index {i} är falskt." for i in range(3)},
            budget,
            reason_question="Om påståendet med index {option} är falskt, vilken "
            "ledtråd stöder det bäst? Använd bara speldata och faktakunskap.",
            reasons=VOTE_REASONS,
        )
        return int(decision["choice"]), {
            **metadata,
            "strategy": "jev",
            "scores": decision["probabilities"],
            "confidence": decision.get("confidence"),
            "reason": decision.get("reason"),
        }
    answer, metadata = chat(
        player.provider,
        player.model,
        "Välj lögnen bland tre svenska påståenden utan att söka på internet. "
        + DETECTION.get(strategy, "")
        + ' Svara med "choice" (0, 1 eller 2), valfritt "confidence" mellan 0 och 1,'
        ' och "reason": en kort svensk mening med den viktigaste faktaledtråden'
        " eller vad som gör påståendet osannolikt. Högst 160 tecken.",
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
        "reason": short_reason(answer.get("reason")),
    }


def propose(
    player: Player,
    rng: Random,
    budget: Budget,
    store: Store,
    participants: list[dict],
    controlled_index: int | None,
    seen: set[str] | None = None,
) -> tuple[Triple, dict]:
    entries = [e for e in BANK[:-3] if e.id not in (seen or set())] or list(BANK[:-3])
    strategy, scores, metadata = "direct", {}, {}
    if controlled_index is not None:
        held_out = BANK[-3:]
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
            metadata["reason"] = "Faktapaketet valdes slumpmässigt bland alternativen."
        elif player.provider == "openrouter" and player.model == JEV_MODEL:
            if len(entries) == 1:
                entry = entries[0]
                metadata["reason"] = "Det här var det enda återstående faktapaketet."
            else:
                decision, metadata = jev_choice(
                    {
                        "players": participants,
                        "options": {e.id: asdict(e.triple) for e in entries},
                    },
                    "Välj det faktapaket vars lögn blir svårast för motståndaren att upptäcka."
                    " answer är lögnens index från noll.",
                    {
                        e.id: f"Faktapaketet {e.id} är svårast att genomskåda."
                        for e in entries
                    },
                    budget,
                    reason_question="Vilken egenskap i faktapaketet {option} gör just "
                    "det paketets lögn svårast att upptäcka? answer är lögnens index från noll.",
                    reasons=TELL_REASONS,
                )
                entry = next(e for e in entries if e.id == decision["choice"])
                scores = decision["probabilities"]
                metadata["confidence"] = decision.get("confidence")
                metadata["reason"] = decision.get("reason")
        else:
            answer, metadata = chat(
                player.provider,
                player.model,
                "Välj det faktapaket som är svårast för motståndarna att gissa."
                ' Svara med fältet "id" för ett av paketen och "reason": en kort svensk'
                " mening om vad som gör lögnen svår att upptäcka. Högst 160 tecken.",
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
            metadata["reason"] = short_reason(answer.get("reason"))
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
