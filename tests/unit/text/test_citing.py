# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What in a sentence of a source is the number of a reference, and which sentences pass on what another work found."""

import unittest

from sayswhere.files.web import parse_html
from sayswhere.files.xml import paper_text
from sayswhere.sources.cutting import as_text, cut
from sayswhere.sources.places import places
from sayswhere.text.citing import relays
from sayswhere.text.marks import GAP, REF


class CitingTests(unittest.TestCase):
    def test_a_place_that_passes_on_what_another_work_found(self):
        """A sentence that carries a reference of its own, in the forms that journals print; also where the reader left
        the number out."""
        for sentence in (
            "Mitochondria are both generators of and targets for reactive species [16].",
            "NDI1 oxidizes NADH without proton pumping (Seo et al., 1998).",
            "Complex III also produces ROS (Muller et al., 2004; Chen 2003a).",
            "As Seo et al. (1998) showed, NDI1 oxidizes NADH.",
            "It fell in both groups [3, 5\u20137].",
            "Glycosylation shapes viral tropism (9).",
            "Diabetes is common after 65 (1), and rising.",
            "It binds the ACE2 receptor (2, 3).",
            "Elevated IL-17 is seen in both (refs 1,6).",
            "Scores were recorded each day.12,13",
            "It was identified early,5-8 and tried in vitro.9",
            "They refill the reservoir and traffic to lymphoid tissue18.",
            "It lowers the risk of cancer4 and of stroke.",
            "A divergence is shared (CI 1.18 to 3.17).23",
            f"It fell by a fifth{GAP}[12{GAP}].",
        ):
            self.assertTrue(relays(sentence), sentence)
        for sentence in (
            "We followed 1,204 adults for ten years (median 9.1).",
            "The risk fell by a third (P < 0.001).",
            "In 2004 the cohort was enlarged (see Methods).",
            "",
            "Seo and colleagues were the first.",
            "We aimed to (1) assess the risk and (2) measure it.",
            "The loss is shown in Fig.1 and Fig.2.",
            "It grew, F(1, 97) = 1.80, and F[1, 2] = 6.",
            "Both p53 and cxcr6 were expressed, as were Igfbp4 and TMPRSS2.",
            "IL-17 scored 0.926.",
            "It rose to 12.5 in group 2, and to 14 by day 28.",
        ):
            self.assertFalse(relays(sentence), sentence)
        self.assertFalse(relays("Patients were enrolled at two centres (January 2015 to December 2019)."))
        page = parse_html(
            "<p>Aspirin lowers the risk.<sup><a href='#r'>4</a></sup> We gave aspirin to 10<sup>3</sup> adults. "
            "Aspirin helps <button>copy</button> many."
            " The risk of a stroke fell.<sup>1,2</sup></p><p><sup>1</sup>The aspirin unit of Lyon.</p>"
        ).text
        found = places("aspirin and the risk of a stroke", cut(page))
        self.assertEqual(
            {one["text"].split(".")[0]: one.get("relays", False) for one in found},
            {
                "Aspirin lowers the risk": True,
                "The risk of a stroke fell": True,
                "We gave aspirin to 10^3 adults": False,
                "Aspirin helps many": False,
                "The aspirin unit of Lyon": False,
            },
        )

    def test_numbers_that_are_no_references(self):
        """A paper that marks its references, by its file or by the way it writes most of them, has no others: a range
        of ages or the number of a formula is none. In one that writes "(9)" for a reference, "(9)" is one."""
        own = [
            "The median age was 54 years (45-63).",
            "Median follow-up was 12 months (6\u201324), and no patient was lost.",
            "The number of patients was small (45).",
            "Solving equation (3), we obtain the bound.",
            "The density is positive on the interval (0, 1).",
            "Cells were treated with interleukin6 for 24 hours.",
            "The alpha1 receptor was blocked in every animal.",
            "Patients were enrolled at two centres (January 2015 to December 2019).",
            "The trial was run in one hospital (Kyiv, 2019).",
        ]
        paper = (
            "<article><front/><body><sec><p>Aspirin lowers mortality<xref ref-type='bibr' rid='b1'>12</xref>. "
            "Walking helps (Seo et al., 1998). " + " ".join(own) + "</p></sec></body></article>"
        ).encode()
        text = paper_text(paper)[1]

        def said(sentences):
            return [one["text"].replace(GAP, "") for one in sentences if one.get("relays")]

        self.assertEqual(
            said(
                as_text({"outcome": "read", "text": text, "url": "", "marked": REF in text}, "full text")["sentences"]
            ),
            ["Aspirin lowers mortality.", "Walking helps (Seo et al., 1998).", own[-1]],
        )
        # an abstract cites nothing
        self.assertEqual(
            said(as_text({"outcome": "read", "text": " ".join(own[:7]), "url": ""}, "abstract")["sentences"]), []
        )
        square = " ".join(f"It was shown in town {n} [{n}]." for n in range(1, 9))
        self.assertEqual(len(said(cut(square + " " + own[0]))), 8)
        self.assertEqual(
            len(said(cut(square.replace("[", "(").replace("]", ")") + " It is known (Seo et al., 1998)."))), 9
        )


if __name__ == "__main__":
    unittest.main()
