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

## Microsoft Entra registration and capability

A registered method can be disallowed by the authentication methods policy. To check that distinction offline, export the [Microsoft Graph registration report](https://learn.microsoft.com/en-us/graph/api/resources/userregistrationdetails?view=graph-rest-1.0) to CSV with `id`, `isMfaRegistered` and `isMfaCapable`. Include all pages for the intended population. This mode accepts case-insensitive headings, including PowerShell capitalization.

```sh
python3 tool.py --entra-csv examples/entra.csv
```

Both example accounts registered a method. Only one is capable under policy, so the command exits 1. The JSON count `registered_not_capable` is a subset of `registered`. Keep the source CSV private.

In this mode, exit 0 means all listed accounts are capable. Exit 1 means at least one is unregistered or lacks an allowed method. Exit 2 means invalid input, including a row marked capable but unregistered. Review inconsistent data before relying on the report. Capability alone cannot establish whether sign-in requires MFA.

## Check the account population

A partial export can show 100% coverage. [Microsoft Graph](https://learn.microsoft.com/en-us/graph/paging) returns some results in pages. Collect every page, then compare the export with an independent roster for the same scope and date.

```sh
python3 tool.py --entra-csv examples/entra.csv --expected examples/roster.csv
```

The example matches both IDs and exits 1 for the capability gap. Use an `id` column for Entra or `account` for generic exports. IDs are case-sensitive after trimming whitespace. Missing, additional or duplicate IDs invalidate the comparison, even when row counts match. The command exits 2 without printing a coverage summary or identifiers. Keep both files private. A roster derived from the same incomplete export cannot detect omissions.
