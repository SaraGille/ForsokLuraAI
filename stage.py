"""Presentation for the shared-screen stage."""

from base64 import b64encode
from functools import lru_cache
from html import escape
from pathlib import Path

import streamlit as st

from game import Game
from providers import JEV_MODEL

ASSETS = Path(__file__).with_name("assets")


@lru_cache
def portrait_sheet():
    return b64encode((ASSETS / "avatars.png").read_bytes()).decode("ascii")


def heading():
    st.html(ASSETS / "stage.css")
    st.title("Försök lura AI:n")
    st.html(
        '<div class="stage-season"><span aria-hidden="true">❄</span>'
        '<p class="stage-tagline">Två sanningar. En lögn.</p>'
        '<span aria-hidden="true">✦</span></div>'
    )


def cast(game: Game | None = None):
    cards = []
    if game is None:
        lineup = [
            (0, "Människa", "Vid spelbordet", ""),
            (3, "JEV", "Listig robotdetektiv", ""),
            (4, "OpenAI", "Nyfiken rymdrobot", ""),
        ]
    else:
        human_index = 0
        lineup = []
        scores = {row["player"]: row["points"] for row in game.scoreboard()}
        for player in game.players.values():
            portrait = 5
            if player.provider == "human":
                portrait = human_index % 3
                human_index += 1
            elif player.provider == "openai":
                portrait = 4
            elif player.model == JEV_MODEL:
                portrait = 3
            points = scores[player.name]
            role = {
                "human": "Människa",
                "mock": "Offline",
                "openai": "OpenAI",
                "openrouter": "OpenRouter",
            }.get(player.provider, "AI")
            lineup.append((portrait, player.name, role, f"{points} p"))
    for portrait, name, role, score in lineup:
        x, y = -100 * (portrait % 3), -100 * (portrait // 3)
        cards.append(
            f'<article class="cast-card cast-{portrait}">'
            f'<div class="cast-avatar"><img alt="" src="data:image/png;base64,'
            f'{portrait_sheet()}" style="left:{x}%;top:{y}%"></div>'
            f'<div class="cast-copy"><strong>{escape(name)}</strong>'
            f"<span>{escape(role)}</span></div>"
            f'<span class="cast-points">{escape(score)}</span></article>'
        )
    st.html(
        '<section class="cast-lineup" aria-label="Spelare">'
        + "".join(cards)
        + "</section>"
    )


def claims(statements: tuple[str, ...]):
    cards = "".join(
        f"<li><span>{i}</span>{escape(claim)}</li>"
        for i, claim in enumerate(statements, 1)
    )
    st.html(f'<ol class="stage-claims" aria-label="Påståenden">{cards}</ol>')
