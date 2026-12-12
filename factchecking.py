"""Local curated triples and an independent exact-match reviewer."""

from collections import Counter
from dataclasses import dataclass
from random import Random

from game import Triple


@dataclass(frozen=True)
class Entry:
    id: str
    topic: str
    strategy: str
    triple: Triple
    correction: str
    source: str


BANK = (
    Entry(
        "japan-islands",
        "Japan",
        "substitution",
        Triple(
            (
                "Japan består av tusentals öar.",
                "Hokkaido är en av Japans fyra huvudöar.",
                "Okinawa är en av Japans fyra huvudöar.",
            ),
            2,
        ),
        "De fyra huvudöarna är Hokkaido, Honshu, Shikoku och Kyushu.",
        "https://www.mlit.go.jp/river/basic_info/english/land.html",
    ),
    Entry(
        "japan-fuji",
        "Japan",
        "number",
        Triple(
            (
                "Fuji är en stratovulkan.",
                "Katsushika Hokusai gjorde en serie träsnitt med vyer av Fuji.",
                "Fuji reser sig ungefär 4 800 meter över havet.",
            ),
            2,
        ),
        "Fuji är 3 776 meter högt.",
        "https://whc.unesco.org/en/list/1418/",
    ),
    Entry(
        "mariefred-gripsholm",
        "Mariefreds historia",
        "substitution",
        Triple(
            (
                "Gripsholms slott ligger vid Mälaren.",
                "Bygget av dagens slott påbörjades 1537.",
                "Det var Gustav III som lät påbörja bygget 1537.",
            ),
            2,
        ),
        "Det var Gustav Vasa som lät börja bygga det nuvarande slottet.",
        "https://www.sfv.se/vara-fastigheter/sverige/sodermanlands-lan/gripsholms-slott",
    ),
    Entry(
        "mariefred-kloster",
        "Mariefreds historia",
        "number",
        Triple(
            (
                "Mariefred fick sitt namn efter klostret Pax Mariae.",
                "Gripsholm kom i Gustav Vasas ägo på 1500-talet.",
                "Mariefred fick stadsprivilegier 1505.",
            ),
            2,
        ),
        "Mariefred fick stadsprivilegier 1605.",
        "https://arkeologgruppen.se/wp-content/uploads/2019/01/2019-04-Mariefred_web.pdf#page=9",
    ),
    Entry(
        "rome-augustus",
        "Romarriket",
        "number",
        Triple(
            (
                "Octavianus fick titeln Augustus.",
                "Tiberius efterträdde Augustus som kejsare.",
                "Augustus dog år 14 före Kristus.",
            ),
            2,
        ),
        "Augustus dog år 14 efter Kristus.",
        "https://www.britishmuseum.org/sites/default/files/2019-09/Visit_Imperial_Rome_KS2b.pdf#page=5",
    ),
    Entry(
        "rome-colosseum",
        "Romarriket",
        "substitution",
        Triple(
            (
                "Colosseum kallas också den flaviska amfiteatern.",
                "Colosseum blev färdigt under kejsar Titus.",
                "Det var kejsar Nero som beställde bygget av Colosseum.",
            ),
            2,
        ),
        "Kejsar Vespasianus beställde bygget. Colosseum byggdes där Neros konstgjorda sjö hade legat.",
        "https://www.turismoroma.it/en/node/1155",
    ),
    Entry(
        "roblox-studio",
        "Roblox",
        "misconception",
        Triple(
            (
                "Spelen på Roblox kallas ofta upplevelser.",
                "Robux är den valuta som används på Roblox.",
                "Du måste betala för en licens för att kunna använda Roblox Studio.",
            ),
            2,
        ),
        "Roblox Studio är gratis att använda och kräver ingen betald licens.",
        "https://create.roblox.com/docs/education/resources/frequently-asked-questions-education",
    ),
    Entry(
        "roblox-places",
        "Roblox",
        "misconception",
        Triple(
            (
                "En plats i Roblox kan innehålla både 3D-objekt och skript.",
                "Roblox sparar startplatsens data i molnet när du publicerar ett spel.",
                "En upplevelse på Roblox kan bara innehålla en enda plats.",
            ),
            2,
        ),
        "En upplevelse kan innehålla flera platser, till exempel olika världar.",
        "https://create.roblox.com/docs/production/publishing/publish-games-and-places",
    ),
)

# Separate material for controlled comparisons.
HELD_OUT = (
    Entry(
        "japan-mountains",
        "Japan",
        "substitution",
        Triple(
            (
                "Den största av Japans huvudöar är Honshu.",
                "De japanska alperna ligger på Honshu.",
                "Ingen topp i de japanska alperna når över 2 000 meter.",
            ),
            2,
        ),
        "De japanska alperna har flera toppar kring 3 000 meter.",
        "https://www.mlit.go.jp/river/basic_info/english/land.html",
    ),
    Entry(
        "mariefred-portraits",
        "Mariefreds historia",
        "substitution",
        Triple(
            (
                "Gripsholms slott är hem för Svenska statens porträttsamling.",
                "Karl IX beställde porträtt av samtida furstar till Gripsholm.",
                "Nordiska museet tog över ansvaret för porträttsamlingen på 1860-talet.",
            ),
            2,
        ),
        "Det var Nationalmuseum som tog över ansvaret på 1860-talet.",
        "https://www.kungligaslotten.se/vara-besoksmal/gripsholms-slott/portrattsamlingen.html",
    ),
    Entry(
        "rome-trajan",
        "Romarriket",
        "number",
        Triple(
            (
                "Romarriket var som störst under Trajanus.",
                "Romarriket omfattade då områden i Europa, Afrika och Asien.",
                "Trajanus började regera år 198 efter Kristus.",
            ),
            2,
        ),
        "Trajanus började regera år 98 efter Kristus.",
        "https://www.britishmuseum.org/sites/default/files/2019-09/Visit_Imperial_Rome_KS2b.pdf#page=5",
    ),
    Entry(
        "roblox-luau",
        "Roblox",
        "substitution",
        Triple(
            (
                "Luau används för att skriva skript i Roblox Studio.",
                "Studios skriptredigerare kan föreslå kod medan man skriver.",
                "Luau bygger på Python.",
            ),
            2,
        ),
        "Luau bygger på Lua 5.1.",
        "https://create.roblox.com/docs/luau",
    ),
)


def candidates(rng: Random, previous: list[str]) -> list[Entry]:
    """Draw among least-played topics, then prefer unseen packs within the topic."""
    ids = {entry.id: entry.topic for entry in BANK}
    counts = Counter(ids[key] for key in previous if key in ids)
    topics = sorted(set(ids.values()))
    fewest = min(counts[topic] for topic in topics)
    topic = rng.choice([topic for topic in topics if counts[topic] == fewest])
    pool = [entry for entry in BANK if entry.topic == topic]
    return [entry for entry in pool if entry.id not in previous] or pool


def review(triple: Triple) -> Entry | None:
    for entry in (*BANK, *HELD_OUT):
        if (
            set(triple.statements) == set(entry.triple.statements)
            and triple.statements[triple.answer]
            == entry.triple.statements[entry.triple.answer]
        ):
            return entry
    return None
