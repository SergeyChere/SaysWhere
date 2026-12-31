# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Who may ask next."""

import threading
import time
import unittest

from sayswhere.net.gate import RANK, Gate


class GateTests(unittest.TestCase):
    def test_a_rank_that_changes_while_waiting(self):
        gate, order, ranks = Gate(0.05), [], {n: float(n) for n in range(4)}

        def go(n: int) -> None:
            RANK.of = lambda: ranks[n]
            with gate():
                order.append(n)

        with gate():
            threads = [threading.Thread(target=go, args=(n,)) for n in ranks]
            for thread in threads:
                thread.start()
            time.sleep(0.1)
            ranks[3] = -1.0  # the person has just clicked on it
        for thread in threads:
            thread.join(10)
        self.assertEqual(order, [3, 0, 1, 2])


if __name__ == "__main__":
    unittest.main()
