"""Check an offline CSV export of account MFA enrollment."""
import argparse
import csv
import json
import sys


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


def summarize(source, entra=False, expected=None):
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
    for row in reader:
        if not row:
            continue
        if len(row) != len(header):
            raise ValueError
        account = row[account_index].strip()
        status = row[status_index].strip().lower()
        if not account or account in accounts or status not in {"true", "false"}:
            raise ValueError
        if entra:
            readiness = row[capable_index].strip().lower()
            if readiness not in {"true", "false"} or (readiness == "true" and status == "false"):
                raise ValueError
            capable += readiness == "true"
        accounts.add(account)
        enrolled += status == "true"
    if not accounts:
        raise ValueError
    if expected is not None and accounts != expected:
        raise PopulationMismatch
    if entra:
        return {"accounts": len(accounts), "registered": enrolled, "capable": capable,
                "registered_not_capable": enrolled - capable, "unregistered": len(accounts) - enrolled}
    return {"accounts": len(accounts), "enrolled": enrolled,
            "unenrolled": len(accounts) - enrolled}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file")
    parser.add_argument("--entra-csv", action="store_true",
                        help="compare Microsoft Graph MFA registration and capability")
    parser.add_argument("--expected", metavar="CSV",
                        help="require the same account IDs as an independent roster")
    args = parser.parse_args()
    try:
        expected = expected_accounts(args.expected, args.entra_csv) if args.expected is not None else None
        with open(args.csv_file, encoding="utf-8-sig", newline="") as source:
            result = summarize(source, args.entra_csv, expected)
    except PopulationMismatch:
        print("Account IDs differ from the expected roster.", file=sys.stderr)
        return 2
    except (OSError, ValueError, csv.Error):
        print("Unreadable CSV or invalid enrollment data.", file=sys.stderr)
        return 2
    print(json.dumps(result))
    if args.entra_csv:
        return int(result["capable"] < result["accounts"])
    return int(result["unenrolled"] > 0)


if __name__ == "__main__":
    sys.exit(main())
