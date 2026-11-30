"""
Kaggle Real GPU Dataset Importer (Phase 3)
------------------------------------------
Reads real historical GPU price CSVs from `data/kaggle/`, cleans invalid ($0)
snapshots, joins hardware metadata (VRAM, TDP, 3DMark), and idempotently
inserts the richest GPU price histories into SQLite for ML forecasting.
"""

from pathlib import Path
import sys

import pandas as pd
from sqlalchemy import func, select

# Allow running directly as `python data/import_kaggle.py` from the project root
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.database import Base, SessionLocal, engine
from app.models.hardware import HardwareProduct, PriceHistory

KAGGLE_DIR = ROOT_DIR / "data" / "kaggle"
META_CSV = KAGGLE_DIR / "gpu_metadata.csv"
HISTORY_CSV = KAGGLE_DIR / "gpu_price_history.csv"
# Cap import to top 8 GPUs that have enough snapshots for a valid ML train/test split
TOP_GPU_COUNT = 8
MIN_VALID_POINTS = 7


def _clean_price(series: pd.Series) -> pd.Series:
    """Strip currency symbols/commas and safely coerce price strings into floats."""
    cleaned = series.astype(str).str.replace(r"[^0-9.]", "", regex=True)
    return pd.to_numeric(cleaned, errors="coerce")


def _parse_kaggle_dates(series: pd.Series) -> pd.Series:
    """Detect DD-MM-YY vs MM-DD-YY automatically to preserve true chronological order."""
    parts = series.astype(str).str.strip().str.split("-", expand=True)
    first_num = pd.to_numeric(parts[0], errors="coerce")
    second_num = pd.to_numeric(parts[1], errors="coerce")

    # If the first field is always '01' or exceeds 12, format is DD-MM-YY
    dayfirst = bool(first_num.max() > 12 or (first_num.nunique() == 1 and second_num.nunique() > 1))
    return pd.to_datetime(series, dayfirst=dayfirst, format="mixed", errors="coerce")


def _detect_brand(gpu_name: str) -> tuple[str, str]:
    """Assign a normalized brand slug and display label based on GPU model tokens."""
    upper = gpu_name.upper()
    if any(token in upper for token in ("GEFORCE", "RTX", "GTX", "NVIDIA")):
        return "nvidia_kaggle", "NVIDIA (Kaggle Real Data)"
    return "amd_kaggle", "AMD Radeon (Kaggle Real Data)"


def import_kaggle_gpus() -> None:
    """Clean Kaggle GPU CSVs and seed the top real GPU histories into SQLite."""
    if not META_CSV.exists() or not HISTORY_CSV.exists():
        raise FileNotFoundError("Kaggle CSV files not found inside data/kaggle/.")

    Base.metadata.create_all(bind=engine)

    meta_df = pd.read_csv(META_CSV)
    hist_df = pd.read_csv(HISTORY_CSV)

    # Map GPU model names to formatted hardware specs from gpu_metadata.csv
    meta_map = {
        str(row["Name"]).strip(): (
            f"VRAM: {row['VRAM']} | TDP: {row['Wattage']} | 3DMark: {row['3DMARK']} (Real Kaggle Dataset)"
        )
        for _, row in meta_df.iterrows()
    }

    hist_df["Name"] = hist_df["Name"].astype(str).str.strip()
    hist_df["parsed_date"] = _parse_kaggle_dates(hist_df["Date"])
    hist_df["retail_clean"] = _clean_price(hist_df["Retail Price"])
    hist_df["used_clean"] = _clean_price(hist_df["Used Price"])

    total_raw_rows = len(hist_df)
    hist_df = hist_df.dropna(subset=["parsed_date"])

    candidates: list[tuple[str, pd.DataFrame, str]] = []
    for gpu_name, group in hist_df.groupby("Name"):
        # Exclude $0 entries (missing snapshots) that would skew regression training
        retail_valid = group[group["retail_clean"] > 0].copy()
        if len(retail_valid) >= MIN_VALID_POINTS:
            retail_valid["final_price"] = retail_valid["retail_clean"]
            source_label = "kaggle_gpu_retail"
            chosen = retail_valid
        else:
            # Fall back to Used Market prices only when Retail history is too sparse
            used_valid = group[group["used_clean"] > 0].copy()
            if len(used_valid) < MIN_VALID_POINTS:
                continue
            used_valid["final_price"] = used_valid["used_clean"]
            source_label = "kaggle_gpu_used"
            chosen = used_valid

        # Keep chronological order with at most one price snapshot per calendar date
        chosen = (
            chosen.sort_values("parsed_date")
            .drop_duplicates(subset=["parsed_date"], keep="last")
        )
        if len(chosen) >= MIN_VALID_POINTS:
            candidates.append((str(gpu_name), chosen, source_label))

    # Prioritize GPUs with real Retail prices and the richest history
    candidates.sort(
        key=lambda item: (item[2] == "kaggle_gpu_retail", len(item[1]), item[1]["final_price"].iloc[-1]),
        reverse=True,
    )
    selected = candidates[:TOP_GPU_COUNT]

    imported_products: list[tuple[int, str, int, str]] = []
    skipped = 0

    with SessionLocal() as db:
        for gpu_name, df_gpu, source_label in selected:
            # Idempotency check: avoid duplicating products already imported earlier
            existing = db.scalar(
                select(HardwareProduct).where(func.lower(HardwareProduct.name) == gpu_name.lower())
            )
            if existing:
                skipped += 1
                continue

            prices = df_gpu["final_price"].tolist()
            brand_slug, brand_name = _detect_brand(gpu_name)

            product = HardwareProduct(
                name=gpu_name,
                brand_slug=brand_slug,
                brand_name=brand_name,
                category="GPU",
                normal_price_usd=round(float(max(prices)), 2),
                current_price_usd=round(float(prices[-1]), 2),
                specs=meta_map.get(gpu_name, "Real historical GPU dataset from Kaggle"),
            )
            db.add(product)
            db.flush()  # Populate product.id before attaching child PriceHistory rows

            history_entries = [
                PriceHistory(
                    product_id=product.id,
                    recorded_date=row["parsed_date"].date(),
                    price_usd=round(float(row["final_price"]), 2),
                    source=source_label,
                )
                for _, row in df_gpu.iterrows()
            ]
            db.add_all(history_entries)
            imported_products.append((product.id, gpu_name, len(history_entries), source_label))

        db.commit()

    valid_rows_imported = sum(item[2] for item in imported_products)
    print(f"Raw Kaggle rows scanned: {total_raw_rows}")
    print(f"Imported {len(imported_products)} real Kaggle GPUs ({valid_rows_imported} cleaned price points). Skipped existing: {skipped}")
    for pid, name, count, src in imported_products:
        print(f"  -> product_id={pid} | {name} | {count} points ({src})")


if __name__ == "__main__":
    import_kaggle_gpus()