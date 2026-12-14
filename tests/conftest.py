"""Rend le paquet ``housing`` (complements/) importable et partage les objets lents à charger."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "complements"))


@pytest.fixture(scope="session")
def predictor():
    from housing.predictor import Predictor

    return Predictor.load()


@pytest.fixture(scope="session")
def peers():
    from housing.peers import PeerReference

    return PeerReference.load()


@pytest.fixture(scope="session")
def houses():
    from housing.datasets import load_houses

    return load_houses()


@pytest.fixture()
def house():
    """Premier logement d'exemple du module M2."""
    from housing.datasets import load_examples

    return load_examples().drop(columns="price_category").iloc[0].to_dict()
