Let `ledger.money.parse_amount` accept a leading `$` and commas as thousands separators, like `$1,234.56`, so every route that takes an amount accepts them.

- Surrounding whitespace is ignored. Commas must separate groups of three digits.
- It must still return int cents and still reject negative amounts, more than two decimal places, and anything that isn't an amount, with `Invalid`.
