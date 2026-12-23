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

## Quarterly access review

Count accounts that received a new role and have a gap in the current MFA export. Use an independent roster and the same stable identifiers in all three files. The bundled example runs offline from this checkout.

```sh
python3 tool.py examples/quarterly/accounts.csv --expected examples/quarterly/roster.csv --access-diff examples/quarterly/grants.json
```

The report exits 1. The one new grant went to an unenrolled account.

```json
{"accounts": 2, "enrolled": 1, "unenrolled": 1, "grants_added": 1, "grants_removed": 0, "grant_recipients": 1, "recipients_with_mfa_gap": 1}
```

Replace `roster.csv` with `incomplete-roster.csv` to simulate a missing roster entry. Expect exit 2 and no report. New recipients must appear on the roster, while removed grants may refer to former accounts. This check cannot detect people omitted from both the roster and the export unless they received a new grant.

### Generate the diff locally

In a fresh directory, clone [Access Review Diff](https://github.com/prateek121/access-review-diff) alongside this repository. Run the following in Bash with Python 3.9+.

```bash
git clone https://github.com/prateek121/access-review-diff.git
git clone https://github.com/prateek121/mfa-coverage-check.git
cd mfa-coverage-check
set -o pipefail
python3 ../access-review-diff/tool.py ../access-review-diff/examples/{before,after}.csv |
  python3 tool.py examples/quarterly/accounts.csv --expected examples/quarterly/roster.csv --access-diff -
```

The pipe passes the detailed diff directly to the checker. Keep the raw exports and detailed diff private. Use a trusted runner and avoid printing the intermediate JSON. Only aggregate counts reach stdout. The checker expects `added` and `removed` arrays of distinct `[user, role]` pairs, with no pair in both arrays.

Each recipient counts once, even with several new roles. With `--entra-csv`, the MFA gap means the recipient lacks a method allowed by policy. With generic exports, it means missing enrollment. These counts describe the current snapshot and cannot establish whether MFA was required when the role changed.

With `--access-diff`, exit 0 means no grant changes and no MFA gaps. Exit 1 calls for review of any added or removed grant or MFA gap. Exit 2 indicates invalid input. The checker never changes accounts or grants.
