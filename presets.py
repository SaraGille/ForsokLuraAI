"""Ready-to-play AI configurations shared by the lobby and Arena."""

from dataclasses import dataclass

from game import Player
from pricing import DEFAULT_OPENAI_MODEL
from providers import JEV_MODEL


@dataclass(frozen=True)
class Preset:
    label: str
    provider: str
    model: str
    engine: str

    def player(self, name: str | None = None, role="both", memory=True) -> Player:
        return Player(
            name or self.label, role, self.provider, self.model, self.engine, memory
        )


AI_PRESETS = {
    "openai": Preset("OpenAI", "openai", DEFAULT_OPENAI_MODEL, "direct"),
    "jev": Preset("JEV", "openrouter", JEV_MODEL, "jev"),
    "offline": Preset("Offline", "mock", "mock", "random"),
}
