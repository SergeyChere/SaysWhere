# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The sources of a manuscript, read ahead: in which order, again where nothing came, and what is not looked up
unasked."""

import threading
import time
import unittest
from unittest import mock

from sayswhere.references.reading.numbers import identifiers
from sayswhere.sources.reader import Reader
from tests.support.cases import ReaderCase, until
from tests.support.files import column, make_pdf
from tests.support.sites import CONTACT, near_web


class ReaderTests(ReaderCase):
    def test_only_the_list_is_looked_up_unasked(self):
        """An entry of the list, or of a reference manager. Of anything else that reads like a reference the person sees
        the words that would go out; a number in it goes alone, and to agree to an address sends no words."""
        said = "Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9."
        for more in ({"listed": False}, {"listed": False, "titled": True}):
            item = self.look(said, **more)
            self.assertEqual((item, self.services.hits), ({"outcome": "unasked", "query": said}, []))
        for more in ({"listed": True}, {"listed": False, "managed": True}, {"listed": False, "agreed": True}):
            self.assertEqual(
                (self.look(said, **more)["ids"]["doi"], self.services.asked()[0]),
                ("10.1000/good", "works " + said),
                more,
            )
            self.services.hits.clear()
        self.assertEqual(self.look(said + " doi:10.1000/good", listed=False)["part"], "full text")
        self.assertFalse([words for words in self.services.asked() if "Peto" in words or "trial" in words])
        self.services.hits.clear()
        page = "Interview with A. Brown, Lyon, 3 June 2023. " + self.site.base + "/news"
        self.assertEqual(
            [self.look(page, listed=False, agreed=agreed)["outcome"] for agreed in (False, True)], ["address", "read"]
        )
        self.assertEqual(self.services.hits, [])

    def test_a_disk_that_is_full(self):
        """What was read cannot be kept, so it will be read again at the next start. It is known until then, and the
        sources behind it have their turn."""

        def full(key: str, item: dict) -> None:
            raise OSError(28, "No space left on device")

        reader = Reader(CONTACT, works=self.services.works(), web=near_web(), keep=full)
        entry = "Peto R. Aspirin and stroke: a trial. J Neurol 2018. doi:10.1000/good"
        with mock.patch("sayswhere.sources.reader.AT_ONCE", 2):
            for n in range(6):
                reader.want(f"source {n}", {"text": entry, "ids": identifiers(entry), "listed": True}, n)
            until = time.monotonic() + 5
            while time.monotonic() < until and (
                reader.workers or any(reader.known(f"source {n}")["state"] != "done" for n in range(6))
            ):
                time.sleep(0.01)
        self.assertEqual(
            [(reader.known(f"source {n}")["state"], reader.known(f"source {n}").get("part")) for n in range(6)],
            [("done", "full text")] * 6,
        )
        self.assertEqual(reader.workers, 0)

    def test_what_was_not_answered_is_asked_again(self):
        """By itself, a little later, three times at most; what is known so far stays on the screen until then."""
        self.services.failing = {"/crossref/": [403] * 2}
        reader = Reader(
            CONTACT,
            works=self.services.works(),
            web=near_web(),
            keep=lambda key, item: seen.append((key, item)),
            patience=0.1,
        )
        seen, good = [], "Peto R. Aspirin and stroke: a trial. J Neurol 2018. doi:10.1000/good"
        reader.want("k", {"text": good, "ids": identifiers(good)}, 0.0)
        until(lambda: len(seen) == 1)
        self.assertEqual(
            (reader.known("k")["state"], reader.known("k")["part"], reader.known("k")["unreached"][:8]),
            ("done", "full text", "Crossref"),
        )
        until(lambda: len(seen) == 3)
        self.assertEqual([bool(item.get("unreached")) for _, item in seen], [True, True, False])
        self.services.failing = {"/crossref/": [403] * 99}
        nothing = "Ghost D. Aspirin and stroke in outer space: a randomised trial. Radiology 2023;301:12-19."
        reader.want("lost", {"text": nothing, "ids": {}, "listed": True}, 0.0)
        until(lambda: len(seen) == 7)
        time.sleep(0.3)
        self.assertEqual(
            ([item["outcome"] for _, item in seen[3:]], seen[-1][1]["note"][:8]), (["error"] * 4, "Crossref")
        )
        reader.want("mine", {"text": nothing, "ids": {}, "listed": True}, 0.0)
        until(lambda: len(seen) == 8)
        reader.take("mine", {"state": "done", "outcome": "read"})  # given by hand meanwhile
        time.sleep(0.3)
        self.assertEqual((len(seen), reader.known("mine")["outcome"]), (8, "read"))

    def test_a_text_that_did_not_come_is_asked_for_again(self):
        """The site of an open copy asks to come later, or does not answer: that says nothing of the copy, and may go
        better soon. What is known until then, the abstract, is there meanwhile."""
        seen, entry = [], "Kim. A study whose open copy is a file. doi:10.1000/pdf"
        page = column(
            [
                "A study whose open copy is a file",
                "We asked fifty adults who walk every day.",
                *["Nobody was asked twice, and nobody was paid for it."] * 20,
            ],
            72,
            720,
        )
        self.services.known = {
            **self.services.known,
            "10.1000/pdf": {
                **self.services.known["10.1000/pdf"],
                "abstract": "<jats:p>Fifty adults were asked how they walk.</jats:p>",
            },
        }
        self.site.routes["/open.pdf"] = (503, {}, b"")
        reader = Reader(
            CONTACT,
            works=self.services.works(),
            web=near_web(interval=0.0),
            keep=lambda key, item: seen.append(item),
            patience=0.1,
        )
        with mock.patch.object(reader.finder, "web", near_web(interval=0.0)):
            reader.want("k", {"text": entry, "ids": identifiers(entry), "listed": True}, 0.0)
            until(lambda: len(seen) == 1)
            self.assertEqual(
                [seen[0].get(k) for k in ("outcome", "part", "without", "barred")],
                ["read", "abstract", "site-busy", None],
            )
            self.site.routes["/open.pdf"], reader.finder.web = (
                (200, {"Content-Type": "application/pdf"}, make_pdf([page])),
                near_web(interval=0.0),
            )
            until(lambda: len(seen) == 2)
        self.assertEqual([seen[1].get(k) for k in ("outcome", "part", "without")], ["read", "full text", None])

    def test_a_service_that_was_left_alone(self):
        """One that failed three times in a row is left alone for a minute; the second try asks it all the same, as the
        button does."""
        self.services.failing = {"/europepmc/": [403] * 99}
        reader = Reader(CONTACT, works=self.services.works(pause=0.001), web=near_web(), patience=1.0)
        good, many = "Peto R. Aspirin and stroke: a trial. J Neurol 2018. doi:10.1000/good", "abcd"
        for key in many:
            reader.want(key, {"text": good, "ids": identifiers(good)}, 0.0)
        until(lambda: all(reader.known(key)["state"] == "done" for key in many))
        self.assertEqual([reader.known(key)["unreached"][:10] for key in many], ["Europe PMC"] * 4)
        self.services.failing = {}
        until(lambda: all(not reader.known(key).get("unreached") or reader.tries[key] > 1 for key in many))
        self.assertEqual(
            [(reader.known(key).get("unreached"), reader.known(key).get("part")) for key in many],
            [(None, "full text")] * 4,
        )

    def test_read_ahead_in_order_and_out_of_turn(self):
        """The sources are read in the order of the manuscript; the one that the person has clicked on goes first."""
        started, going = [], threading.Event()

        def slow(source: dict, tell=None) -> dict:
            started.append(source["text"])
            going.wait(5)
            return {"outcome": "read", "found": True}

        self.reader.look = slow
        from sayswhere.sources import reader

        was, reader.AT_ONCE = reader.AT_ONCE, 2
        self.addCleanup(setattr, reader, "AT_ONCE", was)
        for n in range(8):
            self.reader.want(f"k{n}", {"text": f"source {n}"}, float(n))
        self.reader.want("k0", {"text": "source 0"}, 5.0)  # known already
        time.sleep(0.1)
        self.assertEqual(sorted(started), ["source 0", "source 1"])
        self.reader.first("k6")
        time.sleep(0.1)
        self.assertEqual(started[2:], ["source 6"])  # though everybody is busy
        self.reader.forget("k7")
        self.reader.take("k5", {"state": "done", "outcome": "read"})  # given by hand meanwhile
        self.reader.take("k1", {"state": "done", "outcome": "read", "where": "by hand"})  # though it is being read
        going.set()
        for _ in range(100):
            if len(self.kept) == 5:
                break
            time.sleep(0.02)
        self.assertEqual(started[3:], ["source 2", "source 3", "source 4"])
        self.assertEqual(
            (sorted(self.kept), self.reader.known("k1")["where"]), (["k0", "k2", "k3", "k4", "k6"], "by hand")
        )
        self.assertEqual((self.reader.known("k0")["state"], self.reader.known("k7")["state"]), ("done", "none"))

    def test_one_source_that_breaks(self):
        def broken(source: dict, tell=None) -> dict:
            raise ValueError("oh")

        self.reader.look = broken
        self.reader.want("k", {"text": "x"}, 0)
        for _ in range(100):
            if self.kept:
                break
            time.sleep(0.02)
        self.assertEqual((self.kept["k"]["outcome"], self.kept["k"]["note"]), ("error", "ValueError: oh"))


if __name__ == "__main__":
    unittest.main()
