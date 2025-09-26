#!/bin/python3
"""
Sum 'Citable documents' for every file in ./data and group by year.

Usage:
    python sum_citable_by_year.py [data_dir] [--plot]

Options:
    data_dir  Directory with data files (.xlsx, .xls, .csv). Defaults to ./data
    --plot    Show a bar chart of citable documents by year.

- Infers the year from any 4-digit number in the filename.
- Expects a column named "Citable documents" (case-insensitive; spaces/underscores ignored).
"""
import sys, re, json
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

def normalize(col: str) -> str:
    return re.sub(r'[ _]+', '', col.strip().lower())

def find_citable_column(columns) -> str:
    normalized_map = {normalize(c): c for c in columns}
    if "citabledocuments" in normalized_map:
        return normalized_map["citabledocuments"]
    for c in columns:
        lc = c.lower()
        if "citable" in lc and "document" in lc:
            return c
    raise KeyError("Could not find a 'Citable documents' column")

def infer_year_from_name(name: str) -> int:
    m = re.search(r'(?<!\d)(19|20)\d{2}(?!\d)', name)
    if not m:
        raise ValueError(f"Could not infer year from '{name}'")
    return int(m.group(0))

def read_any(path: Path) -> pd.DataFrame:
    if path.suffix.lower() in (".xlsx", ".xls"):
        return pd.read_excel(path)
    elif path.suffix.lower() == ".csv":
        return pd.read_csv(path)
    else:
        raise ValueError(f"Unsupported file type: {path.suffix}")

def main():
    args = sys.argv[1:]
    data_dir = Path("./data/paper_data")
    do_plot = False
    for arg in args:
        if arg == "--plot":
            do_plot = True
        else:
            data_dir = Path(arg)

    if not data_dir.exists():
        raise SystemExit(f"Data directory not found: {data_dir}")

    totals = []
    files = sorted([p for p in data_dir.iterdir() if p.is_file() and p.suffix.lower() in (".xlsx", ".xls", ".csv")])
    if not files:
        raise SystemExit(f"No data files found in {data_dir}")

    for path in files:
        try:
            year = infer_year_from_name(path.name)
            df = read_any(path)
            citable_col = find_citable_column(df.columns)
            total = pd.to_numeric(df[citable_col], errors="coerce").fillna(0).sum()
            totals.append({"year": year, "citable_documents": int(total)})
        except Exception as e:
            print(f"[WARN] Skipping {path.name}: {e}")

    if not totals:
        raise SystemExit("No usable files were processed.")

    out_df = pd.DataFrame(totals).groupby("year", as_index=False)["citable_documents"].sum().sort_values("year")
    print("=== Citable documents by year ===")
    print(out_df.to_string(index=False))
    print("\n=== As JSON array ===")
    print(out_df.to_dict(orient="records"))

    if do_plot:
        out_df.plot(x="year", y="citable_documents", kind="bar", legend=False)
        plt.ylabel("Published Papers")
        plt.tight_layout()
        plt.show()

if __name__ == "__main__":
    main()
