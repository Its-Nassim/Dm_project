"""Small helpers shared by the M5 tests (kept out of conftest.py: several conftest files coexist)."""
import pandas as pd


def csv_bytes(frame: pd.DataFrame, sep: str = ",") -> bytes:
    """Serialise a DataFrame the way a user's CSV file would be uploaded."""
    return frame.to_csv(index=False, sep=sep).encode("utf-8")
