# MFA Coverage Check

Measure multifactor enrollment from an account export. Status 1 flags a gap.

## Use in CI or automation

From the repository root, run the bundled example:

```sh
python3 tool.py examples/accounts.csv
```

Expected result:

```text
{"accounts": 2, "enrolled": 1, "unenrolled": 1}
```

## Usage details

Audit an offline identity-provider export for accounts without multi-factor authentication enrollment. Output contains aggregate counts and omits identifiers.

## Try it

Run `python3 tool.py examples/accounts.csv`. This prints two accounts, one enrolled and one unenrolled, as JSON and exits 1. Use that exit code to flag gaps in a scheduled review.

Export UTF-8 CSV with one row per account. Required header names are case-sensitive. Additional columns are allowed. Use stable, unique account identifiers and true/false status values. Status values accept mixed case and surrounding whitespace. Duplicate identifiers, unrecognized statuses and empty datasets are input errors.

## Limits

Counts reflect only the accounts and enrollment snapshot in the supplied export. Confirm separately that MFA is enforced for sign-in and that the export includes the intended population. The checker neither connects to the identity provider nor changes accounts.

Exit 0 means every listed account is enrolled, 1 means at least one is unenrolled, and 2 means an input error. Run `python3 -m unittest -v` for the regression suite. Requires only Python 3.
