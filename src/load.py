"""Load a Sentinel CSV export into a table in the local Kusto emulator."""

import csv
import io
import json
import sys
import urllib.request
from datetime import datetime
from urllib.error import HTTPError

EMULATOR = "http://localhost:8080"
DB = "NetDefaultDB"


def kusto(command, mgmt=False):
    path = "/v1/rest/mgmt" if mgmt else "/v1/rest/query"
    req = urllib.request.Request(
        EMULATOR + path,
        json.dumps({"db": DB, "csl": command}).encode(),
        {"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req) as resp:
            table = json.load(resp)["Tables"][0]
    except HTTPError as e:
        # Kusto puts the real reason (e.g. an unknown column) in the response body.
        detail = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Kusto returned HTTP {e.code}: {detail}") from None
    names = [c["ColumnName"] for c in table["Columns"]]
    return [dict(zip(names, row)) for row in table["Rows"]]


def parse_portal_time(value):
    # The portal exports times as "17/12/2026, 21:15:07.423", in UTC.
    if not value:
        return ""
    fmt = "%d/%m/%Y, %H:%M:%S.%f" if "." in value else "%d/%m/%Y, %H:%M:%S"
    return datetime.strptime(value, fmt).isoformat() + "Z"


def read_export(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        rows = list(reader)

    names = [h.removesuffix(" [UTC]") for h in header]
    is_time = [h.endswith(" [UTC]") for h in header]

    # The export has empty duplicates of some columns that differ only in
    # case (DvcHostName next to DvcHostname). Drop the empty copy.
    keep = []
    for i, name in enumerate(names):
        twins = [j for j, n in enumerate(names) if n.lower() == name.lower()]
        empty = not any(r[i].strip() for r in rows)
        if len(twins) > 1 and empty:
            continue
        keep.append(i)

    columns = [(names[i], "datetime" if is_time[i] else "string") for i in keep]
    data = [
        [parse_portal_time(r[i]) if is_time[i] else r[i] for i in keep]
        for r in rows
    ]
    return columns, data


def load(path, table):
    columns, data = read_export(path)
    schema = ", ".join(f"['{name}']:{kind}" for name, kind in columns)
    kusto(f".drop table {table} ifexists", mgmt=True)
    kusto(f".create table {table} ({schema})", mgmt=True)

    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(data)
    kusto(f".ingest inline into table {table} <|\n{buf.getvalue()}", mgmt=True)
    return len(data)


if __name__ == "__main__":
    path, table = sys.argv[1], sys.argv[2]
    print(f"Loaded {load(path, table)} rows into {table}")