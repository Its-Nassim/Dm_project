"""Shared pytest fixtures for the M4 test-suite.

The tests import ``m3_tools`` (the shared M3/M4 contract) and ``m4_core``
directly from the source tree so they run without installing the project.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
M3_SRC = ROOT / "m3-preprocessing" / "src"
M4_SRC = ROOT / "m4-decision-tree" / "src"
for path in (str(M3_SRC), str(M4_SRC)):
    if path not in sys.path:
        sys.path.insert(0, path)


@pytest.fixture(scope="session")
def m4():
    import m4_core

    return m4_core


@pytest.fixture(scope="session")
def split(m4):
    return m4.load_split()


@pytest.fixture(scope="session")
def small_split(split):
    """A stratified 900-row subsample of the train set (fast pipeline tests)."""
    import pandas as pd

    _, X_train, _, y_train, _ = split
    frame = X_train.copy()
    frame["__target__"] = y_train.values
    sample = (
        frame.groupby("__target__", group_keys=False)
        .sample(n=225, random_state=42)
        .reset_index(drop=True)
    )
    y = sample.pop("__target__").astype(int)
    return sample, y
