# Ledger

A billing service: invoices, payments and balances. Python 3.10+, standard library only.

## Conventions
- Money is an `int` number of cents everywhere. Convert with `ledger.money` only at the API edge. Never use float for money.
- All SQL lives in `ledger/repo.py`. Other modules call repo functions and never write SQL.
- Get the time from `ledger.clock.now()` (timezone-aware UTC), never `datetime.now()`, so tests can freeze it.
- Raise the `LedgerError` subclasses in `ledger/errors.py` for anything a caller did wrong. Never raise bare `Exception`.
- Change the schema with a new entry in `MIGRATIONS` in `ledger/db.py`, never by editing `SCHEMA`, so existing databases get the change too.
- No new dependencies: the standard library only.
- Every public function in `ledger/` has a test in `tests/`. Tests check behavior, not that a mock was called.
- Log with `logging.getLogger(__name__)`, never `print`. Never log secrets, tokens or full card numbers.
- Keep changes to the task. Don't rename, reformat or change behavior you weren't asked to touch.

## Checks
`sh .devcrew/check.sh` runs the tests.
