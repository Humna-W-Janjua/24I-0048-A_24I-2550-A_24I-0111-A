import hashlib
import os
import pandas as pd

EXPECTED_SHEETS = [
    "cases", "crates", "locations", "roads", "waves",
    "radio_log", "radio_patterns", "radio_reports", "windows",
    "incidents", "sites", "tour", "pipeline_dims", "drum_prices",
    "sensor_edges", "sensor_cover", "safety_rules", "safety_planted",
    "rations", "claims"
]


def compute_sha256(filepath: str) -> str:
    sha = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            sha.update(chunk)
    return sha.hexdigest()


def verify_master_checksums(dataset_dir: str = "data/master/dataset") -> dict:
    """Verifies SHA-256 checksums against CHECKSUMS.txt if present."""
    checksum_path = os.path.join(dataset_dir, "CHECKSUMS.txt")
    results = {"verified": False, "checked_files": 0, "mismatches": []}
    if not os.path.exists(checksum_path):
        return results

    with open(checksum_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) >= 2:
                expected_hash = parts[0].lower()
                rel_name = parts[-1].lstrip("*")
                target_path = os.path.join(dataset_dir, os.path.basename(rel_name))
                if os.path.exists(target_path):
                    actual_hash = compute_sha256(target_path).lower()
                    results["checked_files"] += 1
                    if actual_hash != expected_hash:
                        results["mismatches"].append(rel_name)

    results["verified"] = len(results["mismatches"]) == 0 and results["checked_files"] > 0
    return results


def get_master_version(dataset_dir: str = "data/master/dataset") -> str:
    """Reads version string from data/master/dataset/README.md."""
    readme_path = os.path.join(dataset_dir, "README.md")
    if not os.path.exists(readme_path):
        return "unknown"
    with open(readme_path, "r", encoding="utf-8") as f:
        for line in f:
            if "version" in line.lower():
                return line.strip()
    return "v1.0 (see data/master/dataset/README.md)"


class MasterDataset:
    def __init__(self, dataset_dir: str = "data/master/dataset"):
        self.dataset_dir = dataset_dir
        self.version = get_master_version(dataset_dir)
        self.checksum_status = verify_master_checksums(dataset_dir)
        if self.checksum_status["mismatches"]:
            raise ValueError(f"Checksum mismatch in: {self.checksum_status['mismatches']}")
        self.tables = self._load_all_tables()
        self.cases_index = self._build_case_index()

    def _load_all_tables(self) -> dict:
        tables = {}
        for sheet in EXPECTED_SHEETS:
            path = os.path.join(self.dataset_dir, f"{sheet}.csv")
            if not os.path.exists(path):
                raise FileNotFoundError(f"Missing required master sheet: {path}")
            tables[sheet] = pd.read_csv(path, low_memory=False)
        return tables

    def _build_case_index(self) -> dict:
        """Groups all table rows by case_id for O(1) case lookup."""
        cases_df = self.tables["cases"]
        index = {}
        for _, row in cases_df.iterrows():
            cid = row["case_id"]
            index[cid] = {"meta": row.to_dict()}

        for sheet, df in self.tables.items():
            if sheet == "cases" or "case_id" not in df.columns:
                continue
            for cid, group in df.groupby("case_id", sort=False):
                if cid in index:
                    index[cid][sheet] = group.to_dict(orient="records")

        # Ensure every case has a list key even if empty for that sheet
        for cid in index:
            for sheet in EXPECTED_SHEETS:
                if sheet != "cases" and sheet not in index[cid]:
                    index[cid][sheet] = []
        return index

    def get_case(self, case_id: str) -> dict:
        if case_id not in self.cases_index:
            raise KeyError(f"Case ID '{case_id}' not found in master dataset.")
        return self.cases_index[case_id]

    def list_case_ids_by_tier(self, tier: str) -> list:
        """Returns case_ids in master order matching tier ('S', 'M', 'L', or 'X')."""
        tier = tier.upper()
        cases_df = self.tables["cases"]
        if "tier" in cases_df.columns:
            return cases_df[cases_df["tier"].str.upper() == tier]["case_id"].tolist()
        # Fallback by numeric suffix if tier column is named differently
        matched = []
        for cid in cases_df["case_id"].tolist():
            num = int(str(cid).split("_")[-1])
            if tier == "S" and 0 <= num <= 19:
                matched.append(cid)
            elif tier == "M" and 20 <= num <= 39:
                matched.append(cid)
            elif tier == "L" and 40 <= num <= 45:
                matched.append(cid)
            elif tier == "X" and 46 <= num <= 49:
                matched.append(cid)
        return matched