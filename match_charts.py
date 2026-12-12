"""Post-match charts from recorded decision times, costs and votes."""

import altair as alt
import streamlit as st

from pricing import OPENAI_PRICE_URL

COST_LABELS = {"reported": "Rapporterad", "estimated": "Uppskattad", "unknown": "Okänd"}


def cost_label(details: dict) -> str:
    fallback = "reported" if details.get("cost_usd") is not None else "unknown"
    return COST_LABELS.get(details.get("cost_source", fallback), "Okänd")


def metrics(history: list[dict]) -> tuple[list[dict], list[dict]]:
    votes, decisions = [], []
    for number, result in enumerate(history, 1):
        if result.get("review") == "invalid":
            continue
        analysis = result.get("analysis", {})
        for player, decision in analysis.items():
            if decision.get("provider"):
                decisions.append({**decision, "player": player})
        for player, choice in result.get("votes", {}).items():
            if player not in analysis:
                continue
            decision = analysis[player]
            ms = decision.get("ms")
            votes.append(
                {
                    "Rad": f"{number} · {player}",
                    "Omgång": number,
                    "Spelare": player,
                    "Sekunder": ms / 1e3 if ms is not None else None,
                    "Kostnad": decision.get("cost_usd"),
                    "Kostnadstyp": cost_label(decision),
                    "Svar": "Rätt" if choice == result["answer"] else "Fel",
                }
            )
    return votes, decisions


def render(history: list[dict]):
    votes, decisions = metrics(history)
    if not votes and not decisions:
        return
    st.subheader("Julduellens matchrapport")
    priced = [row["cost_usd"] for row in decisions if row.get("cost_usd") is not None]
    unknown = len(decisions) - len(priced)
    if priced:
        st.metric(
            "API-kostnad för registrerade beslut",
            f"{sum(priced):.6f} USD",
            delta=f"{unknown} beslut saknar pris" if unknown else None,
            delta_color="off",
            help="Summan omfattar prissatta berättarval och gissningar.",
        )
    if decisions:
        per_player = []
        for player in dict.fromkeys(row["player"] for row in decisions):
            entries = [row for row in decisions if row["player"] == player]
            known = [row for row in entries if row.get("cost_usd") is not None]
            per_player.append(
                {
                    "AI-spelare": player,
                    "Kostnad (USD)": f"{sum(row['cost_usd'] for row in known):.6f}"
                    if known
                    else "Okänd",
                    "Kostnadstyp": ", ".join(sorted({cost_label(row) for row in known}))
                    or "Okänd",
                    "Beslut utan pris": len(entries) - len(known),
                }
            )
        st.dataframe(per_player, hide_index=True)
        st.caption(
            "Rapporterad kostnad kommer från leverantören. OpenAI-estimatet bygger "
            "på uppmätt tokenförbrukning och modellens standardpris. "
            "Äldre matcher och beslut utan prisunderlag visas som okända. "
            "Misslyckade anrop ingår inte i summan."
        )
        st.markdown(f"[OpenAI:s prislista]({OPENAI_PRICE_URL})")
    if not votes:
        return
    st.caption(
        "Varje rad är en AI-gissning. Tiden gäller modellens anrop. "
        "Tomma staplar betyder att mätvärdet saknas."
    )
    if len(votes) > 24:
        count = (len(votes) + 23) // 24
        page = st.selectbox(
            "Gissningar per sida",
            range(count),
            format_func=lambda i: f"{i * 24 + 1}–{min((i + 1) * 24, len(votes))}",
        )
        votes = votes[page * 24 : (page + 1) * 24]
    data = alt.Data(values=votes)
    y = alt.Y("Rad:N", sort=[row["Rad"] for row in votes], title=None)
    color = alt.Color(
        "Svar:N", scale=alt.Scale(domain=["Rätt", "Fel"], range=["#226854", "#aa3656"])
    )
    tooltip = [
        "Omgång:Q",
        "Spelare:N",
        "Svar:N",
        alt.Tooltip("Sekunder:Q", format=".3f"),
        alt.Tooltip("Kostnad:Q", title="Kostnad (USD)", format=".7f"),
        "Kostnadstyp:N",
    ]
    base = alt.Chart(data).encode(y=y, color=color, tooltip=tooltip)
    height = max(80, 26 * len(votes))
    result = (
        base.mark_point(filled=True, size=94)
        .encode(
            x=alt.X("Svar:N", sort=["Rätt", "Fel"], title=None),
            shape=alt.Shape(
                "Svar:N",
                scale=alt.Scale(domain=["Rätt", "Fel"], range=["circle", "cross"]),
                legend=None,
            ),
        )
        .properties(title="Rätt eller fel", height=height)
    )
    chart = result
    if any(row["Sekunder"] is not None for row in votes):
        chart &= (
            base.mark_bar(cornerRadiusEnd=4)
            .encode(
                x=alt.X("Sekunder:Q", title="Sekunder"),
            )
            .properties(title="Svarstid", height=height)
        )
    if any(row["Kostnad"] is not None for row in votes):
        chart &= (
            base.mark_bar(cornerRadiusEnd=4)
            .encode(
                x=alt.X(
                    "Kostnad:Q", title="USD", axis=alt.Axis(format=".6f", tickCount=4)
                ),
            )
            .properties(title="Kostnad per gissning", height=height)
        )
    st.altair_chart(chart.configure_view(stroke=None), width="stretch")
