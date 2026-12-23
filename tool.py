"""Check an offline CSV export of account MFA enrollment."""
import argparse
import csv
import json
import sys
from collections import namedtuple


GrantChanges = namedtuple("GrantChanges", ("added", "removed", "recipients"))


def expected_accounts(path, entra):
    with open(path, encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        header = next(reader, [])
        if entra:
            header = [field.lower() for field in header]
        field = "id" if entra else "account"
        if header.count(field) != 1:
            raise ValueError
        index = header.index(field)
        expected = set()
        for row in reader:
            if not row:
                continue
            if len(row) != len(header):
                raise ValueError
            account = row[index].strip()
            if not account or account in expected:
                raise ValueError
            expected.add(account)
        if not expected:
            raise ValueError
        return expected


class PopulationMismatch(ValueError):
    pass


def unique_keys(items):
    fields = dict(items)
    if len(fields) != len(items):
        raise ValueError
    return fields


def grant_changes(source, expected):
    """Validate Access Review Diff output without including IDs in diagnostics."""
    diff = json.load(source, object_pairs_hook=unique_keys)
    if not isinstance(diff, dict) or diff.keys() != {"added", "removed"}:
        raise ValueError
    seen = set()
    for pairs in diff.values():
        if not isinstance(pairs, list):
            raise ValueError
        for pair in pairs:
            if (not isinstance(pair, list) or len(pair) != 2
                    or any(not isinstance(s, str) or not s or s != s.strip() for s in pair)
                    or tuple(pair) in seen):
                raise ValueError
            seen.add(tuple(pair))
    grantees = {user for user, _ in diff["added"]}
    # Removed grants can belong to people who already left the organization.
    if not grantees.issubset(expected):
        raise PopulationMismatch
    return GrantChanges(len(diff["added"]), len(diff["removed"]), grantees)


def summarize(source, entra=False, expected=None, changes=None):
    reader = csv.reader(source, strict=True)
    header = next(reader, [])
    if entra:
        header = [field.lower() for field in header]
        required = ("id", "ismfaregistered", "ismfacapable")
    else:
        required = ("account", "mfa_enrolled")
    if any(header.count(field) != 1 for field in required):
        raise ValueError
    account_index, status_index = (header.index(field) for field in required[:2])
    if entra:
        capable_index = header.index("ismfacapable")
        capable = 0
    accounts = set()
    enrolled = 0
    grantee_gaps = 0
    for row in reader:
        if not row:
            continue
        if len(row) != len(header):
            raise ValueError
        account = row[account_index].strip()
        status = row[status_index].strip().lower()
        if not account or account in accounts or status not in {"true", "false"}:
            raise ValueError
        readiness = status
        if entra:
            readiness = row[capable_index].strip().lower()
            if readiness not in {"true", "false"} or (readiness == "true" and status == "false"):
                raise ValueError
            capable += readiness == "true"
        if changes is not None and account in changes.recipients:
            grantee_gaps += readiness == "false"
        accounts.add(account)
        enrolled += status == "true"
    if not accounts:
        raise ValueError
    if expected is not None and accounts != expected:
        raise PopulationMismatch
    if entra:
        result = {"accounts": len(accounts), "registered": enrolled, "capable": capable,
                  "registered_not_capable": enrolled - capable, "unregistered": len(accounts) - enrolled}
    else:
        result = {"accounts": len(accounts), "enrolled": enrolled,
                  "unenrolled": len(accounts) - enrolled}
    if changes is not None:
        result.update(grants_added=changes.added, grants_removed=changes.removed,
                      grant_recipients=len(changes.recipients),
                      recipients_with_mfa_gap=grantee_gaps)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file")
    parser.add_argument("--entra-csv", action="store_true",
                        help="compare Microsoft Graph MFA registration and capability")
    parser.add_argument("--expected", metavar="CSV",
                        help="require the same account IDs as an independent roster")
    parser.add_argument("--access-diff", metavar="JSON",
                        help="review added roles from Access Review Diff (use - for stdin, requires --expected)")
    args = parser.parse_args()
    if args.access_diff is not None and args.expected is None:
        parser.error("--access-diff requires --expected")
    try:
        expected = expected_accounts(args.expected, args.entra_csv) if args.expected is not None else None
        changes = None
        if args.access_diff == "-":
            changes = grant_changes(sys.stdin, expected)
        elif args.access_diff is not None:
            with open(args.access_diff, encoding="utf-8-sig") as source:
                changes = grant_changes(source, expected)
        with open(args.csv_file, encoding="utf-8-sig", newline="") as source:
            result = summarize(source, args.entra_csv, expected, changes)
    except PopulationMismatch:
        print("Account IDs differ from the expected roster.", file=sys.stderr)
        return 2
    except (OSError, ValueError, csv.Error, RecursionError):
        message = ("Unreadable or invalid review input." if args.access_diff is not None
                   else "Unreadable CSV or invalid enrollment data.")
        print(message, file=sys.stderr)
        return 2
    print(json.dumps(result))
    if changes is not None and (result["grants_added"] or result["grants_removed"]):
        return 1
    if args.entra_csv:
        return int(result["capable"] < result["accounts"])
    return int(result["unenrolled"] > 0)


if __name__ == "__main__":
    sys.exit(main())
