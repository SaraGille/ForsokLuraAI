"""Local curated triples and an independent exact-match reviewer."""

from dataclasses import dataclass

from game import Triple


@dataclass(frozen=True)
class Entry:
    id: str
    strategy: str
    triple: Triple
    correction: str
    source: str


BANK = (
    Entry(
        "earth",
        "number",
        Triple(
            (
                "Jorden har en naturlig måne.",
                "Ett dygn på jorden är ungefär 24 timmar.",
                "Jorden är den fjärde planeten från solen.",
            ),
            2,
        ),
        "Jorden är den tredje planeten från solen.",
        "https://science.nasa.gov/earth/facts/",
    ),
    Entry(
        "saturn",
        "substitution",
        Triple(
            (
                "Saturnus har ett ringsystem.",
                "Saturnus är större än jorden.",
                "Saturnus är närmare solen än Jupiter.",
            ),
            2,
        ),
        "Saturnus ligger längre från solen än Jupiter.",
        "https://science.nasa.gov/saturn/facts/",
    ),
    Entry(
        "venus",
        "misconception",
        Triple(
            (
                "Venus är varmare vid ytan än Merkurius.",
                "Venus är ungefär lika stor som jorden.",
                "Venus har en naturlig måne.",
            ),
            2,
        ),
        "Venus har ingen naturlig måne.",
        "https://science.nasa.gov/venus/facts/",
    ),
    Entry(
        "neptune",
        "substitution",
        Triple(
            (
                "Neptunus ligger längre från solen än Uranus.",
                "Neptunus upptäcktes efter Uranus.",
                "Triton är en måne som kretsar kring Uranus.",
            ),
            2,
        ),
        "Triton kretsar kring Neptunus.",
        "https://science.nasa.gov/neptune/facts/",
    ),
    Entry(
        "uranus",
        "number",
        Triple(
            (
                "Uranus roterar nästan liggande på sidan.",
                "Uranus har ringar.",
                "Uranus tar mindre än 50 jordår på sig att kretsa runt solen.",
            ),
            2,
        ),
        "Ett år på Uranus motsvarar ungefär 84 jordår.",
        "https://science.nasa.gov/uranus/facts/",
    ),
    Entry(
        "mars",
        "number",
        Triple(
            (
                "Mars har två naturliga månar.",
                "Ett marsdygn är kortare än ett jorddygn.",
                "Mars kallas den röda planeten.",
            ),
            1,
        ),
        "Ett marsdygn är ungefär 24,6 timmar.",
        "https://science.nasa.gov/mars/facts/",
    ),
    Entry(
        "mercury",
        "misconception",
        Triple(
            (
                "Merkurius är närmast solen.",
                "Merkurius har ingen naturlig måne.",
                "Merkurius är större än jorden.",
            ),
            2,
        ),
        "Merkurius är solsystemets minsta planet.",
        "https://science.nasa.gov/mercury/facts/",
    ),
    Entry(
        "jupiter",
        "substitution",
        Triple(
            (
                "Jupiter har ett svagt ringsystem.",
                "Den stora röda fläcken finns på Jupiter.",
                "Jupiter består främst av fast berg.",
            ),
            2,
        ),
        "Jupiter är en gasjätte och består främst av väte och helium.",
        "https://science.nasa.gov/jupiter/facts/",
    ),
)


def review(triple: Triple) -> Entry | None:
    for entry in BANK:
        if (
            set(triple.statements) == set(entry.triple.statements)
            and triple.statements[triple.answer]
            == entry.triple.statements[entry.triple.answer]
        ):
            return entry
    return None
