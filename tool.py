"""Check an offline CSV export of account MFA enrollment."""
import argparse
import csv
import json
import sys


def summarize(source):
    reader = csv.reader(source, strict=True)
    header = next(reader, [])
    if header.count("account") != 1 or header.count("mfa_enrolled") != 1:
        raise ValueError
    account_index = header.index("account")
    status_index = header.index("mfa_enrolled")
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
        accounts.add(account)
        enrolled += status == "true"
    if not accounts:
        raise ValueError
    return {"accounts": len(accounts), "enrolled": enrolled,
            "unenrolled": len(accounts) - enrolled}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file")
    args = parser.parse_args()
    try:
        with open(args.csv_file, encoding="utf-8-sig", newline="") as source:
            result = summarize(source)
    except (OSError, ValueError, csv.Error):
        print("Unreadable CSV or invalid enrollment data.", file=sys.stderr)
        return 2
    print(json.dumps(result))
    return int(result["unenrolled"] > 0)


if __name__ == "__main__":
    sys.exit(main())
