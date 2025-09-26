"""
Sum 'Citable documents' for every file in ./data/paper_data and group by year.
Optionally divide by population to show percentage of population.

Usage:
    python create_chart.py [--plot] [--percent]

Options:
    --plot      Show a bar chart (counts by default, % if --percent is used).
    --percent   Output and plot the percentage of citable_documents to population.

Notes:
- Infers the year from any 4-digit number in the filename.
- Expects a column named "Citable documents" (case-insensitive; spaces/underscores ignored).
- Population CSV expected at: data/population_data/population_data.csv
  with columns: year,population (population as integer).
"""

import sys, re, json
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

PAPER_DATA_DIR = Path("./data/paper_data")
POP_PATH = Path("./data/population_data/population_data.csv")


def normalize(col: str) -> str:
    return re.sub(r"[ _]+", "", col.strip().lower())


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
    m = re.search(r"(?<!\d)(19|20)\d{2}(?!\d)", name)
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


def load_population(pop_path: Path) -> pd.DataFrame:
    if not pop_path.exists():
        raise FileNotFoundError(f"Population file not found at {pop_path}")
    pop_df = pd.read_csv(pop_path)
    # normalize headers
    pop_df.columns = [normalize(c) for c in pop_df.columns]
    # expect 'year' and 'population'
    if "year" not in pop_df.columns or "population" not in pop_df.columns:
        raise KeyError("Population CSV must have 'year' and 'population' headers.")
    # coerce types
    pop_df["year"] = pd.to_numeric(pop_df["year"], errors="coerce").astype("Int64")
    pop_df["population"] = pd.to_numeric(
        pop_df["population"].astype(str).str.replace(",", "", regex=False),
        errors="coerce",
    ).astype("Int64")
    pop_df = pop_df.dropna(subset=["year", "population"]).astype(
        {"year": int, "population": int}
    )
    return pop_df[["year", "population"]]


def main():
    args = sys.argv[1:]
    do_plot = "--plot" in args
    as_percent = "--percent" in args

    totals = []
    files = sorted(
        [
            p
            for p in PAPER_DATA_DIR.iterdir()
            if p.is_file() and p.suffix.lower() in (".xlsx", ".xls", ".csv")
        ]
    )
    if not files:
        raise SystemExit(f"No data files found in {PAPER_DATA_DIR}")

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

    out_df = (
        pd.DataFrame(totals)
        .groupby("year", as_index=False)["citable_documents"]
        .sum()
        .sort_values("year")
    )

    if as_percent:
        try:
            pop_df = load_population(POP_PATH)
        except Exception as e:
            raise SystemExit(f"Failed to load population data: {e}")

        merged = out_df.merge(pop_df, on="year", how="left")
        missing = merged[merged["population"].isna()]
        if not missing.empty:
            miss_years = ", ".join(map(str, missing["year"].tolist()))
            print(
                f"[WARN] Missing population for years: {miss_years}. These rows will be dropped."
            )
        merged = merged.dropna(subset=["population"])
        merged["population"] = merged["population"].astype(int)

        # per million = (citable_documents / population) * 1,000,000
        merged["citable_percent_of_population"] = (
            merged["citable_documents"] / merged["population"] * 1_000_000
        )

        # round for display; keep a non-rounded copy if you want by removing the round
        merged["citable_percent_of_population"] = merged[
            "citable_percent_of_population"
        ].round(2)

        out_df = merged[
            ["year", "citable_documents", "population", "citable_percent_of_population"]
        ]

    print("=== Citable documents by year ===")
    print(out_df.to_string(index=False))

    print("\n=== As JSON array ===")
    print(out_df.to_dict(orient="records"))

    file_name = ""
    if do_plot:
        if as_percent:
            ax = out_df.plot(
                x="year", y="citable_percent_of_population", kind="bar", legend=False
            )
            ax.set_ylabel("Citable Documents per Million People")
            file_name = "citeable_documents_per_year_per_million_people.png"
        else:
            ax = out_df.plot(x="year", y="citable_documents", kind="bar", legend=False)
            ax.set_ylabel("Citable Documents")
            file_name = "citeable_documents_per_year.png"
        plt.tight_layout()
        plt.savefig(file_name, dpi=600, bbox_inches="tight")

if __name__ == "__main__":
    main()
