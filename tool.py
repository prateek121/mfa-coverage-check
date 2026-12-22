"""Check an offline CSV export of account MFA enrollment."""
import argparse
import csv
import json
import sys


def summarize(source, entra=False):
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
    args = parser.parse_args()
    try:
        with open(args.csv_file, encoding="utf-8-sig", newline="") as source:
            result = summarize(source, args.entra_csv)
    except (OSError, ValueError, csv.Error):
        print("Unreadable CSV or invalid enrollment data.", file=sys.stderr)
        return 2
    print(json.dumps(result))
    if args.entra_csv:
        return int(result["capable"] < result["accounts"])
    return int(result["unenrolled"] > 0)


if __name__ == "__main__":
    sys.exit(main())
