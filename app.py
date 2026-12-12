"""Swedish shared-screen game and Arena interface."""

import json
import os
from pathlib import Path

import streamlit as st

import match_charts
import stage
from agents import memory_key
from arena import REVIEW_LABELS, Run
from game import Player
from memory import CATEGORIES, Store
from pricing import DEFAULT_OPENAI_MODEL
from providers import JEV_MODEL

ROLES = {"both": "Berättar och gissar", "teller": "Berättar", "guesser": "Gissar"}
PROVIDERS = {"mock": "Offline", "openai": "OpenAI", "openrouter": "OpenRouter"}
ENGINES = {
    "random": "Slump",
    "direct": "Direkt",
    "reasoning": "Resonemang",
    "structured": "Strukturerad",
    "jev": "JEV-beslutsmodell",
}
SCORE_COLUMNS = {
    "player": "Spelare",
    "points": "Poäng",
    "detection": "Rätt gissade",
    "deception": "Lurade",
    "detection_total": "Gissningar",
    "deception_total": "Möjliga att lura",
    "detection_rate": "Andel rätt",
    "deception_rate": "Andel lurade",
}


def setup(store: Store):
    if st.button("JEV mot OpenAI · 4 omgångar"):
        start_run(Run.duel(store))
    st.caption(
        "Använd smeknamn och undvik känsliga uppgifter. Med externa modeller kan "
        "påståenden skickas till den valda API-leverantören."
    )
    mode = st.radio(
        "Spelläge", ["Individuellt", "Familjelag", "AI Arena"], horizontal=True
    )
    arena = mode == "AI Arena"
    controlled = arena and st.checkbox("Kontrollerad jämförelse med samma påståenden")
    humans = (
        0
        if arena
        else 1
        if mode == "Familjelag"
        else int(st.number_input("Människor", 0, 20, 1))
    )
    ais = int(st.number_input("AI-spelare", 2 if arena else 0, 20, 2 if arena else 1))
    players = []
    for i in range(humans):
        default = "Familjen" if mode == "Familjelag" else f"Spelare {i + 1}"
        with st.expander(default):
            name = st.text_input(
                "Smeknamn", default, max_chars=32, key=f"human{i}"
            ).strip()
            role = st.selectbox(
                "Roll", list(ROLES), format_func=ROLES.get, key=f"hr{i}"
            )
            players.append(Player(name, role))
    for i in range(ais):
        default = f"AI {i + 1}"
        with st.expander(default):
            name = st.text_input(
                "Smeknamn", default, max_chars=32, key=f"ai{i}"
            ).strip()
            role = (
                "guesser"
                if controlled
                else st.selectbox(
                    "Roll", list(ROLES), format_func=ROLES.get, key=f"ar{i}"
                )
            )
            provider_choice = st.selectbox(
                "Leverantör",
                [*PROVIDERS, "jev"],
                format_func=lambda value: (
                    "JEV via OpenRouter" if value == "jev" else PROVIDERS[value]
                ),
                key=f"provider{i}",
            )
            if provider_choice == "jev":
                st.code(JEV_MODEL, language=None)
                remember = not controlled and st.checkbox(
                    "Lär av tidigare omgångar", True, key=f"memory{i}"
                )
                players.append(
                    Player(name, role, "openrouter", JEV_MODEL, "jev", remember)
                )
                continue
            provider = provider_choice
            engines = (
                ["random", "structured"]
                if provider == "mock"
                else ["direct", "reasoning", "structured"]
            )
            engine = st.selectbox(
                "Beslutsmotor",
                engines,
                format_func=ENGINES.get,
                key=f"engine{i}-{provider}",
            )
            model = (
                "mock"
                if provider == "mock"
                else st.text_input(
                    "Exakt modell-ID",
                    value=DEFAULT_OPENAI_MODEL if provider == "openai" else "",
                    max_chars=160,
                    key=f"model{i}-{provider}",
                ).strip()
            )
            if provider == "openrouter" and model == JEV_MODEL:
                engine = "jev"
                st.caption("JEV använder OpenRouters Decisions API.")
            remember = not controlled and st.checkbox(
                "Lär av tidigare omgångar", True, key=f"memory{i}"
            )
            players.append(Player(name, role, provider, model, engine, remember))
    if controlled:
        players.insert(0, Player("Faktabanken", "teller", "mock", "mock", memory=False))
    rounds = int(st.number_input("Omgångar", 1, 200, 3 if arena else 5))
    calls = int(
        st.number_input("API-budget (antal anrop, inklusive försök)", 0, 500, 12)
    )
    seed = int(st.number_input("Slumptalsfrö", 0, 2**31 - 1, 42))
    if st.button("Starta spelet", type="primary"):
        try:
            if any(not p.model for p in players if p.provider != "human"):
                raise ValueError("Ange exakt modell-ID för varje extern AI.")
            run = Run(
                players,
                store,
                seed=seed,
                rounds=rounds,
                calls=calls,
                mode="arena" if arena else "table",
                controlled=controlled,
            )
            start_run(run)
        except ValueError as error:
            st.error(str(error))
    saved = store.load()
    if saved:
        with st.expander("Sparade spel och minne"):
            key = st.selectbox(
                "Sparat spel",
                list(reversed(saved)),
                format_func=lambda k: (
                    f"{', '.join(p['name'] for p in saved[k]['players'])} · "
                    f"{len(saved[k]['results'])}/{saved[k]['rounds']} · {k[:6]}"
                ),
            )
            previous = Run.restore(key, saved[key], store)
            if st.button("Öppna sparat spel"):
                st.session_state.run = previous
                st.session_state.paused = True
                st.rerun()
            agents = [
                p for p in previous.game.players.values() if p.provider != "human"
            ]
            if agents:
                agent = st.selectbox(
                    "AI-spelare att nollställa", agents, format_func=lambda p: p.name
                )
                labels = dict(
                    fact="Fakta",
                    opponent="Motståndare",
                    strategy="Strategi",
                    self="Självutvärdering",
                    all="Alla",
                )
                category = st.selectbox(
                    "Minneskategori", ["all", *CATEGORIES], format_func=labels.get
                )
                if st.button("Nollställ valt minne"):
                    store.reset(
                        memory_key(agent), None if category == "all" else category
                    )
                    st.success("Minnet är nollställt.")
            if st.checkbox(
                "Bekräfta att alla sparade spel och allt minne ska raderas"
            ) and st.button("Radera lokala speldata"):
                store.delete_all()
                st.rerun()


def start_run(run: Run):
    run.persist()
    st.session_state.run = run
    st.session_state.paused = True
    st.rerun()


def show_result(result: dict):
    st.caption(REVIEW_LABELS[result["review"]])
    if result["review"] == "invalid":
        return
    st.write("**Lögnen**")
    st.text(result["statements"][result["answer"]])
    st.write(result.get("correction", "Berättaren markerade detta som sin lögn."))
    if result.get("source"):
        st.link_button("Faktakälla", result["source"])
    for name, choice in result["votes"].items():
        outcome = "rätt" if choice == result["answer"] else "fel"
        st.text(f"{name} · valde {choice + 1} · {outcome}")
    if result["analysis"]:
        with st.expander("AI-spelarnas beslut"):
            labels = {
                "strategy": "Strategi",
                "scores": "Strategipoäng",
                "confidence": "Självskattad säkerhet",
                "ms": "Tid (ms)",
                "tokens": "Token",
                "cost_usd": "Kostnad (USD)",
                "cost_source": "Kostnadstyp",
                "model": "Modell",
                "resolved_model": "Svarande modell",
                "provider": "Leverantör",
                "reasoning_effort": "Resonemangsnivå",
            }
            for name, details in result["analysis"].items():
                st.text(name)
                st.json(
                    {
                        labels.get(key, key): (
                            match_charts.cost_label(details)
                            if key == "cost_source"
                            else value
                            if value is not None
                            else "Okänt"
                        )
                        for key, value in details.items()
                    }
                )


def table_turn(run: Run):
    game = run.game
    count = len(game.history)
    if count and st.session_state.get("shown") != (game.id, count):
        show_result(game.history[-1])
        if st.button(
            "Nästa omgång" if not run.finished else "Visa slutresultat", type="primary"
        ):
            st.session_state.shown = (game.id, count)
            st.rerun()
        return
    if run.finished:
        st.success("Spelet är klart.")
        return
    st.subheader(f"Omgång {count + 1} av {run.rounds}")
    safe_key = f"{game.id}-{count}"
    if not game.locked:
        st.text(f"Berättare: {game.teller}")
        if game.players[game.teller].provider == "human":
            with st.form("secret-" + safe_key, clear_on_submit=True):
                st.caption("Bara berättaren tittar på skärmen.")
                claims = tuple(
                    st.text_input(f"Påstående {i}", max_chars=300) for i in range(1, 4)
                )
                answer = st.radio(
                    "Vilket är lögnen?", [1, 2, 3], index=None, horizontal=True
                )
                if st.form_submit_button("Lås påståendena"):
                    if answer is None:
                        st.error("Välj vilket påstående som är lögnen.")
                    else:
                        run.cast_human(claims, answer - 1)
                        st.rerun()
        elif st.button("Låt AI välja påståenden", type="primary"):
            run.prepare()
            st.rerun()
        return
    pending = game.pending()
    if not pending:
        run.complete()
        st.rerun()
    name = pending[0]
    key = f"{safe_key}-{len(pending)}"
    if st.session_state.get("ready") != key:
        st.text(f"Lämna skärmen till {name}.")
        if st.button("Jag är redo", type="primary"):
            st.session_state.ready = key
            st.rerun()
        return
    stage.claims(game.public()["statements"])
    if game.players[name].provider == "human":
        with st.form("vote-" + key, clear_on_submit=True):
            choice = st.radio(
                "Vilket påstående är lögnen?", [1, 2, 3], index=None, horizontal=True
            )
            if st.form_submit_button("Lås min röst"):
                if choice is None:
                    st.error("Välj ett påstående.")
                else:
                    game.vote(name, choice - 1)
                    st.rerun()
    elif st.button("Låt AI rösta", type="primary"):
        run.cast_ai(name)
        st.rerun()


def scoreboard(run: Run):
    st.subheader("Poängtavla")
    rows = run.game.scoreboard(verified_only=run.mode == "arena")
    st.dataframe(
        [{SCORE_COLUMNS[key]: value for key, value in row.items()} for row in rows],
        hide_index=True,
    )


def arena_report(run: Run):
    rows = run.report()
    valid = [row for row in rows if row["review"] == "verified"]
    invalid = sum(row["review"] == "invalid" for row in rows)
    st.caption(
        f"{invalid} underkända omgångar · Slumpnivå 1 av 3 · Små urval är vägledande"
    )
    if valid:
        with st.expander("Jämför deltagarna"):
            matrix = {}
            for row in valid:
                key = (row["teller"], row["guesser"])
                matrix.setdefault(key, []).append(row["correct"])
            st.dataframe(
                [
                    {
                        "Berättare": t,
                        "Gissare": g,
                        "Rätt": sum(hits),
                        "Gissningar": len(hits),
                    }
                    for (t, g), hits in matrix.items()
                ],
                hide_index=True,
            )
            st.dataframe(
                [
                    {
                        "Omgång": row["round"],
                        "Gissare": row["guesser"],
                        "Rätt": row["correct"],
                    }
                    for row in valid
                ],
                hide_index=True,
            )
    st.download_button("Hämta CSV", run.csv(), "arena.csv", "text/csv")
    st.download_button(
        "Hämta JSON",
        json.dumps(run.snapshot(), ensure_ascii=False, indent=2),
        "arena.json",
        "application/json",
    )


def arena_turn(run: Run):
    @st.fragment(run_every=None if st.session_state.paused or run.finished else 0.6)
    def control():
        stage.cast(run.game)
        if run.finished:
            st.success("Arena är klar.")
        elif st.session_state.paused:
            if st.button("Kör Arena", type="primary"):
                st.session_state.paused = False
                st.rerun()
        elif st.button("Pausa Arena"):
            st.session_state.paused = True
            st.rerun()
        st.progress(
            len(run.game.history) / run.rounds,
            text=f"{len(run.game.history)} av {run.rounds} omgångar",
        )
        st.caption(f"API-anrop: {run.budget.calls} av {run.budget.limit}")
        message = st.session_state.get("arena_error")
        if message:
            st.error(message)
        if run.game.history:
            with st.expander("Facit och röster"):
                round_index = st.selectbox(
                    "Omgång",
                    list(range(len(run.game.history))),
                    format_func=lambda i: f"Omgång {i + 1}",
                )
                show_result(run.game.history[round_index])
        scoreboard(run)
        if run.finished:
            match_charts.render(run.game.history)
        if run.game.history:
            arena_report(run)
        if not st.session_state.paused and not run.finished:
            try:
                run.step()
                st.session_state.pop("arena_error", None)
            except ValueError as error:
                st.session_state.arena_error = str(error)
                st.session_state.paused = True
                st.rerun()

    control()


def main():
    st.set_page_config(page_title="Försök lura AI:n", layout="centered")
    stage.heading()
    db_file = os.environ.get(
        "FORSOKLURAAI_DB", Path(__file__).with_name("game.local.sqlite3")
    )
    if "run" not in st.session_state:
        stage.cast()
        setup(Store(db_file))
        return
    run = st.session_state.run
    if st.sidebar.button("Till spelmenyn"):
        st.session_state.pop("run")
        st.session_state.pop("arena_error", None)
        st.session_state.pop("shown", None)
        st.session_state.pop("ready", None)
        st.rerun()
    for p in run.game.players.values():
        provider = PROVIDERS.get(p.provider, "Människa")
        details = f" · {p.model} · {ENGINES[p.engine]}" if p.model else ""
        st.sidebar.text(f"{p.name}\n{ROLES[p.role]} · {provider}{details}")
    if run.mode == "arena":
        arena_turn(run)
    else:
        stage.cast(run.game)
        try:
            table_turn(run)
        except ValueError as error:
            st.error(str(error))
        scoreboard(run)
        if run.finished:
            match_charts.render(run.game.history)


main()
