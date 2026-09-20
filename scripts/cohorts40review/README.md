# Cohort 40 evidence consistency

Run `python3 scripts/cohorts40review/validate.py` after reconciling the cohort.
Use repeated `--site RegistryID` arguments for a completed review subset.
Run the guard's tests with
`python3 -m unittest discover -s scripts/cohorts40review -p 'test_*.py'`.

Accepted records must name their current evidence through
`fresh.authoritative_evidence`. Earlier contradictory probes belong under
`fresh.historical_probes`; adding a newer successful report does not erase an
active failure. The guard rejects explicit failed retention assertions and
unproven expected clutter removal. Access exceptions remain distinct from fresh
acceptance.

This is an assertion-consistency guard, not proof of article selection,
metadata correctness or capture provenance. Independent source review and
executable conformance remain required.
