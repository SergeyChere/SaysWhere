# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Manuscripts that are made up, and how they are read."""

from sayswhere import files, manuscript
from tests.support.files import column, make_pdf
from tests.support.stand_ins.records import record

NUMBERED = "\n\nReferences\n" + "\n".join(
    f"{i}. Author{i} A. Title number {i} of a work. J Test {2000 + i};{i}:1-9." for i in range(1, 21)
)
NAMED = """

References
Smith J. Aspirin and the first year. Lancet 2018;5:1-9.
Smith J. Costs of a programme. BMJ 2020a;6:1-9.
Smith J. Costs of another programme. BMJ 2020b;7:1-9.
Jones P, Lee K. Walking and sleeping. Brain 2018;8:1-9.
van der Berg P, Roe E. Sleep and speech. Brain 2017;9:1-9.
Müller K. Walking at home. Stroke 2019;50:210-219.
World Health Organization. Guidelines on activity. Geneva; 2021.
Иванов И. И. Сон и речь. Вопросы психологии. 2017. \u2116 5. С. 1\u20139.
Петров П. П., Сидоров С. С. Память. М., 2016.
Peto R, Kim B, Lee A, et al. Aspirin again. J Neurol 2015;1:2-3.
Doe J. A thing. Nature 2001;1:1.
Brown A. Bones. Bone 2014;1:1.
Brown B. Stones. Stone 2014;2:2.
"""
HEAD = "Journal of Made-up Studies 12 (2026)"
ARTICLE = make_pdf(
    [
        [
            (54, 760, 8, HEAD),
            (300, 30, 8, "1021"),
            (54, 730, 14, "Soul food on screen: a made-up study of films and families"),
        ]
        + column(
            [
                "Soul Food is a 1997 film that was directed by George",
                "Tillman Jr.^{1} The film drew on the family of its direc-",
                "tor, as accounts of the time agree.^{2,3} The air holds",
                "CO_{2} at 420 parts in a million, as Smith et al. (2020)",
            ],
            54,
            700,
        )
        + column(
            [
                "measured over many years of patient observation.",
                "Telemundo is an American television network that",
                "broadcasts in Spanish [2].",
            ],
            320,
            700,
        ),
        [(54, 760, 8, HEAD), (300, 30, 8, "1022")]
        + column(["Roman Atwood is known for his videos (Lee, 2019)."], 54, 700)
        + [(54, 660, 12, "References")]
        + column(
            [
                "1. Tillman G. Soul Food and its making. Journal of",
                ">Film 1998;12:1-",
                ">9. doi:10.1000/film.1",
                "2. Lee A. Families on screen. Screen Studies 2001.",
                "3. Kim B, Park C. Television in two languages. Media",
                ">2010;7:5-18.",
            ],
            54,
            640,
        ),
        [(54, 760, 8, HEAD), (300, 30, 8, "1023")]
        + column(
            [
                "Lee, D. (2019). A third rater. Methods Journal, 5, 100.",
                "Smith, J., Doe, K., & Roe, L. (2020). Videos and their",
                ">makers. Online Culture, 3, 40-55.",
            ],
            54,
            700,
        ),
    ]
)
BOATS = [  # a list of references
    "Lindqvist M. Glass boats on a frozen pond. J Ponds 1998;3:4-9. doi:10.1000/boats",
    "Brandt Y, Fernsby O. What the ducks have seen in winter. J Ponds 2001;4:14-19.",
    "Quist P. The people of the lake: a history. Oslo Press; 1987.",
    "Zoega R. Boats of paper. J Ponds 2004;7:88-91.",
]
BEHIND = {  # what may stand behind it: the text again
    "thanks": "Acknowledgements\nWe thank Otto Holm of the Hospital of the Bay for the boats.\nM.R. was paid by the Bay.",
    "methods": "Methods\nForty boats were let go in 2019 on a pond of the park.\nThey are at https://boats.example.org.",
    "addresses": "1 Department of Boats, Hospital of the Bay, 0150 Oslo\n* Corresponding author: mira@bay.example.org",
    "a sentence": "The boats of the second winter were built by hand. In 2021 we began once more.",
    "questions": "What we have asked the nurses\n1. How many boats have you seen?\n2. Did any of them sink in 2020?",
    "a heading with a number": "5. Outlook\nIn the winter of 2027 we shall try wood.",
    "a life": "Mira Roe was born in Oslo in 1980. She has been with the Hospital of the Bay since 2010.",
    "Russian": "Благодарности\nАвторы благодарят Отто Холма за лодки, которые он одолжил в 2021 году.",
}
TWO_ENTRIES = [(54, 640, 12, "References")] + column(
    ["1. Doe J. Lamps in a row. Journal of Lamps 2001.", "2. Roe A. Bounds. Journal of Bounds 2002."], 54, 620
)


def read(text: str, name: str = "m.txt", data: bytes | None = None) -> tuple[files.Reading, dict]:
    reading = files.read(name, data if data is not None else text.encode("utf-8"))
    return reading, manuscript.parse(reading)


def found(text: str, name: str = "m.txt", data: bytes | None = None) -> list[tuple]:
    """Each citation: (the first words of the entries it may mean, the page the author names, its state)."""
    _, parsed = read(text, name, data)
    return [
        (
            "|".join(parsed["sources"][n]["text"].split(" ")[0].rstrip(",.") for n in c["found"]),
            c["page"],
            manuscript.state_of(c),
        )
        for c in parsed["cites"]
    ]


def names(text: str, **more) -> list[str]:
    return [name if state == "found" else f"{state}: {name}" for name, _, state in found(text, **more)]


def cited(name: str, data: bytes) -> list[tuple[str, list[str]]]:
    """The phrases of a file that cite something, each with the beginnings of the entries it cites."""
    reading = files.read(name, data)
    parsed = manuscript.parse(reading)
    return [
        (
            reading.text[slice(*p["at"])],
            ["|".join(parsed["sources"][n]["text"][:3] for n in parsed["cites"][c]["found"]) for c in p["cites"]],
        )
        for p in parsed["phrases"]
        if p["cites"]
    ]


IN_RUSSIAN = """Аспирин после инсульта

Многие взрослые принимают аспирин каждый день, и это не новость для врачей, как и то, что он помогает не всем.
Аспирин снижает риск инсульта на одну шестую [1]. Никто не знает, почему это так.

Литература

1. Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9. doi:10.1000/good
"""


IN_ARABIC = """تطفو قوارب الورق ساعة في الماء البارد [1].

المراجع

1. Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9. doi:10.1000/good
"""


def on_ponds(known: dict[str, dict]) -> str:
    """A text and the works that it cites, which go to those that are `known` at Crossref: four on boats and ponds, whose
    own lists have a work that the text does not cite, "Glass boats on a frozen pond"; and a DOI that leads to another
    work, whose list has it as well. The first two cite "Boats of the north", which nobody has."""
    names, both = ("Quist", "Roe", "Holm", "Zoega", "Poe"), ("glass", "ducks")
    entries = [
        f"{n}. {name} A. Boats on pond number {n} in winter. J Ponds 200{n};{n}:1-9. doi:10.1000/pond{n}"
        for n, name in enumerate(names, 1)
    ]
    lists = ((*both, "pond2"), (*both, "frost"), ("GLASS", "ducks", "frost"), ("glass",), ("glass", "glass"))
    for n, (name, cites) in enumerate(zip(names, lists, strict=True), 1):
        reference = [{"DOI": f"10.1000/{one}"} for one in cites] + [{"unstructured": "A book without a DOI"}]
        title, volume = f"Boats on pond number {n} in winter", str(n)
        if n == 5:
            title, name, volume = "What nurses say of their patients", "Fernsby", "77"
        known[f"10.1000/pond{n}"] = record(title, name, 2000 + n, volume=volume, reference=reference)
    known["10.1000/pond1"]["reference"].append({"unstructured": "Berg H (1950) <i>Boats of the north</i>. Oslo."})
    known["10.1000/pond2"]["reference"].append({"author": "Berg", "year": "1950", "volume-title": "Boats of the north"})
    known["10.1000/glass"] = record("Glass boats on a frozen pond", "Lindqvist", 1998, "Journal of Ponds")
    known["10.1000/ducks"] = record("What the ducks have seen in winter", "Fernsby", 1990)
    known["10.1000/frost"] = record("Frost and its flowers", "Berg", 1991)
    text = "Boats sink [1, 2]. Ducks sleep [3, 4]. Ponds freeze [5]. Ducks see much [6].\n\nReferences\n\n"
    return text + "\n".join([*entries, "6. Brandt Y. What the ducks have seen in winter. Duck Lett 1987;2:4-5."]) + "\n"
