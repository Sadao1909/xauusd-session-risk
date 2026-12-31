"""Read the source HistData Generic ASCII XAUUSD M1 ZIP archives locally."""

from datetime import timedelta, timezone
from hashlib import file_digest
from pathlib import Path
import re
from zipfile import ZipFile

import pandas as pd

BASE_URL = (
    "https://www.histdata.com/download-free-forex-data/"
    "?/ascii/1-minute-bar-quotes/xauusd"
)
FIELDS = ["time", "open", "high", "low", "close", "volume"]
PRICE = FIELDS[1:5]
FIXED_EST = timezone(timedelta(hours=-5), "Fixed EST")
YEAR_NAME = re.compile(r"XAUUSD_M1_?(20\d{2})\.zip$", re.IGNORECASE)


def read_archives(folder: Path, years: tuple[int, ...]) -> tuple[pd.DataFrame, list[dict]]:
    paths: dict[int, Path] = {}
    for file in folder.glob("*.zip"):
        match = YEAR_NAME.search(file.name)
        if not match or int(match[1]) not in years:
            continue
        year = int(match[1])
        if year in paths:
            raise ValueError(f"Multiple annual source archives for {year}: {paths[year].name}, {file.name}")
        paths[year] = file
    missing = sorted(set(years) - paths.keys())
    if missing:
        raise FileNotFoundError(f"Missing official annual XAUUSD M1 archives for {missing} in {folder}.")

    frames: list[pd.DataFrame] = []
    manifest: list[dict] = []
    for year, file in sorted(paths.items()):
        with file.open("rb") as source:
            sha = file_digest(source, "sha256").hexdigest()
        with ZipFile(file) as archive:
            names = [
                entry.filename for entry in archive.infolist()
                if not entry.is_dir() and re.search(r"XAUUSD_M1_?\d+\.csv$", entry.filename, re.IGNORECASE)
            ]
            if not names:
                raise ValueError(f"No Generic ASCII XAUUSD M1 CSV in {file.name}.")
            chunks = []
            for name in sorted(names):
                with archive.open(name) as csv:
                    chunks.append(pd.read_csv(csv, header=None, sep=";", names=FIELDS, dtype={"time": "str"}))
        frame = pd.concat(chunks, ignore_index=True)
        stamp = pd.to_datetime(frame.pop("time"), format="%Y%m%d %H%M%S", errors="raise")
        if frame.isna().any().any() or stamp.isna().any() or (stamp.dt.second != 0).any():
            raise ValueError(f"Missing values or non-minute-aligned timestamps in {file.name}.")
        if not stamp.dt.year.eq(year).all():
            raise ValueError(f"Archive contents span years outside {year}: {file.name}.")
        frame["utc"] = stamp.dt.tz_localize(FIXED_EST).dt.tz_convert("UTC")
        manifest.append({
            "est_year": year, "source_page": f"{BASE_URL}/{year}", "filename": file.name,
            "sha256": sha, "raw_rows": len(frame),
            "min_utc": frame["utc"].min().isoformat(), "max_utc": frame["utc"].max().isoformat(),
        })
        frames.append(frame)
    return pd.concat(frames, ignore_index=True), manifest
