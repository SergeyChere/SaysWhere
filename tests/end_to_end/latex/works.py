# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The made-up manuscript: the works that it cites, its phrases with the works of each, and its tables."""

# the key, the authors as "Family, Given", the title, the journal, the year with its letter, the volume, the pages
WORKS = [
    (
        "peto",
        ["Peto, Richard", "Lee, Ann", "Kim, Bo"],
        "Aspirin and the risk of a second stroke in adults who have had a first one: a trial in twelve towns",
        "J Neurol",
        "2018",
        5,
        "1--9",
    ),
    ("doe", ["Doe, John P."], "Low doses in older patients", "Lancet", "2020", 395, "497--506"),
    (
        "smitha",
        ["Smith, Jane"],
        "Bleeding during a long treatment, and what the family doctor can do about it before the next visit",
        "BMJ",
        "2020a",
        368,
        "123--131",
    ),
    ("smithb", ["Smith, Jane"], "Costs of a preventive programme", "Health Policy", "2020b", 124, "77--85"),
    (
        "berg",
        ["van der Berg, Pieter", "Roe, Eve"],
        "Sleep and the recovery of speech in the first year after an ischaemic stroke of the left hemisphere",
        "Brain",
        "2017",
        140,
        "33--41",
    ),
    ("muller", ['M{\\"u}ller, Karl'], "Walking after a stroke at home", "Stroke", "2019", 50, "210--219"),
    ("who", ["{World Health Organization}"], "Guidelines on physical activity", "Geneva", "2021", 1, "1--60"),
    (
        "okafor",
        ["Okafor, Ngozi", "Ray, Fay"],
        "Home training for the arm without a therapist, compared with visits to a day hospital in a small town",
        "Clin Rehabil",
        "2015",
        29,
        "601--611",
    ),
    ("virtanen", ["Virtanen, Mika"], "Cold winters and blood pressure", "Hypertension", "2016", 68, "12--20"),
    ("roe", ["Roe, Eve", "van der Berg, Pieter"], "Reading aloud as therapy", "Aphasiology", "2014", 28, "5--19"),
    (
        "fox",
        ["Fox, Emil", "Lind, Per", "Moe, Ida", "Aas, Ola", "Dahl, Siri"],
        "Older drivers after a stroke, their relatives, and the decision to return to the wheel or to give up "
        "the car for good",
        "Accid Anal Prev",
        "2013",
        59,
        "88--97",
    ),
    ("kim", ["Kim, Dae"], "Diet and the size of vessels", "Nutrients", "2012", 4, "300--312"),
]
# a phrase with a word that no other has, and the keys it cites: {p:keys} in brackets, {t:keys} in the sentence
PHRASES = [
    ("Daily aspirin lowers the hazard of a second event {p:peto}.", ["peto"]),
    ("The effect is smaller in frail people {p:doe,smitha}, and it fades with time.", ["doe", "smitha"]),
    ("A programme for a whole county costs little per person {p:smithb}.", ["smithb"]),
    (
        "According to {t:berg}, patients who sleep well regain their vocabulary sooner than those who do not, "
        "and the difference is still seen a year later.",
        ["berg"],
    ),
    ("Walking outdoors was studied by {t:muller} in a small town.", ["muller"]),
    ("Adults should be active for at least 150 minutes a week {p:who}.", ["who"]),
    (
        "Several trials looked at training without a therapist {p:okafor,virtanen,roe}, though none of them was "
        "large enough to show a change in the number of deaths.",
        ["okafor", "virtanen", "roe"],
    ),
    ("Drivers return to the wheel after six months on average {p:fox}.", ["fox"]),
    ("The diameter of the carotid artery shrinks by 10 percent {p:kim,peto}.", ["kim", "peto"]),
    ("We followed every volunteer until the summer.", []),
    ("Pressure rises in January {p:virtanen} and falls in spring.", ["virtanen"]),
    ("{t:doe} found the same in rural clinics.", ["doe"]),
]
# the rows of a table: the key of a work, a few words, a cell of several lines, a number
ROWS = [
    (
        "peto",
        "Twelve towns",
        "Daily aspirin lowered the risk of a second stroke by a fifth in all of the towns",
        "12.40",
    ),
    ("doe", "Older patients", "Low doses did as much", "3.75"),
    (
        "berg",
        "Sleep and speech",
        "Those who slept well regained their words sooner, and kept them for a year",
        "108.00",
    ),
    ("okafor", "Home training", "No difference was seen between the two groups in the first year of it", "2.90"),
]
# how a table is set: its beginning, its head, a row of the four, its end
TABLES = {
    "words and numbers": (
        "\\begin{tabular}{lcr}",
        "Work & Field & Change \\\\ \\hline",
        "CITET & {1} & {3} \\\\",
        "\\end{tabular}",
    ),
    "the source last": (
        "\\begin{tabular}{lll}",
        "Field & Change & Work \\\\ \\hline",
        "{1} & {3} & CITEP \\\\",
        "\\end{tabular}",
    ),
    "cells of several lines": (
        "\\begin{tabular}{p{.2\\linewidth}p{.2\\linewidth}p{.4\\linewidth}}\\toprule",
        "Work & Field & What was found \\\\ \\midrule",
        "CITET & {1} & {2} \\\\",
        "\\bottomrule\\end{tabular}",
    ),
    "small and justified": (
        "\\small\\begin{tabularx}{\\linewidth}{lXr}\\toprule",
        "Work & What was found & Change \\\\ \\midrule",
        "CITET & {2} & {3} \\\\",
        "\\bottomrule\\end{tabularx}",
    ),
    "a head of two lines": (
        "\\begin{tabular}{lcc}\\toprule",
        "& \\multicolumn{2}{c}{Patients} \\\\ Work & Field & Change \\\\ \\midrule",
        "CITET & {1} & {3} \\\\",
        "\\bottomrule\\end{tabular}",
    ),
}
