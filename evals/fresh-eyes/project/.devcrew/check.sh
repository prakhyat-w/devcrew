#!/bin/sh
# The project checks: the tests.
set -e
python3 -m unittest discover -s tests -t .
