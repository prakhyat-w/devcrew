import unittest

from ledger.errors import Invalid
from ledger.money import format_cents, parse_amount


class MoneyTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_amount("19.99"), 1999)
        self.assertEqual(parse_amount("5"), 500)
        self.assertEqual(parse_amount("0.10"), 10)

    def test_parse_rejects_bad_amounts(self):
        for text in ("-1", "1.005", "abc", "", "NaN"):
            with self.assertRaises(Invalid):
                parse_amount(text)

    def test_format(self):
        self.assertEqual(format_cents(1999), "19.99")
        self.assertEqual(format_cents(5), "0.05")
        self.assertEqual(format_cents(123456), "1234.56")
        self.assertEqual(format_cents(-250), "-2.50")


if __name__ == "__main__":
    unittest.main()
