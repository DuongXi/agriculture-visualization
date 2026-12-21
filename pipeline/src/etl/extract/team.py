"""Read-only download inventory and byte-preserving raw messages."""
import base64
import csv
import hashlib
from datetime import datetime, timezone
from pathlib import Path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inventory(root):
    with (root / "Economic/MANIFEST.csv").open(encoding="utf-8-sig") as stream:
        metadata = {"Economic/" + r["file"]: r for r in csv.DictReader(stream)}
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        name = path.relative_to(root).as_posix()
        info = metadata.get(name, {})
        monthly = "nasa_power" in name and name.endswith(".csv")
        daily = "cache_open_meteo" in name
        yield dict(
            file=name,
            sha256=digest(path.read_bytes()),
            owner="unknown",
            provider=info.get("source") or ("NASA POWER" if monthly else "Open-Meteo" if daily else "unknown"),
            provenance=info.get("url") or "manual team download",
            permission="unknown",
            retrieved=info.get("downloaded") or "unknown",
            update="manual snapshot",
            format=path.suffix[1:],
            units="unknown",
            grain="province month" if monthly else "province day" if daily else "unknown",
            coverage=info.get("coverage")
            or (
                "1994-11 through 2024-12"
                if daily
                else "1995-2024"
                if monthly and "monthly" in name
                else "1995-2026"
                if monthly
                else "unknown"
            ),
        )


def message(source, version, filename, data, inline=True):
    record = dict(
        source=source,
        version=version,
        filename=filename,
        size=len(data),
        retrieved=datetime.now(timezone.utc).isoformat(),
        sha256=digest(data),
    )
    if inline:
        record["body"] = base64.b64encode(data).decode()
    return record


def resolve(record, root):
    if "body" in record:
        data = base64.b64decode(record["body"], validate=True)
    else:
        path = (root / record["filename"]).resolve()
        path.relative_to(root.resolve())
        data = path.read_bytes()
    if digest(data) != record["sha256"] or len(data) != record["size"]:
        raise ValueError("input integrity failure")
    return data


if __name__ == "__main__":
    import sys

    rows = list(inventory(Path("dataset/Bronze")))
    writer = csv.DictWriter(sys.stdout, fieldnames=rows[0])
    writer.writeheader()
    writer.writerows(rows)
