"""Shared test setup: a fresh database and a frozen clock."""

import unittest
from datetime import datetime, timezone

from ledger import clock
from ledger.db import connect

T0 = datetime(2026, 3, 1, 12, 0, tzinfo=timezone.utc)


class LedgerTest(unittest.TestCase):
    def setUp(self):
        self.conn = connect()
        clock.set_now(T0)
        self.addCleanup(clock.set_now, None)
