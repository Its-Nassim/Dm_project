"""Le jeu n'utilise que des logements de test, et compte les points correctement."""
import pytest

from housing import datasets, quiz
from housing.predictor import FEATURE_ORDER


@pytest.fixture(scope="module")
def test_set():
    return datasets.load_test_houses()


def test_archived_answers_belong_to_these_houses(predictor, test_set):
    sample = test_set.sample(50, random_state=0)
    answers = [predictor.predict(h[FEATURE_ORDER].to_dict()).class_id for _, h in sample.iterrows()]
    assert answers == sample["y_pred"].tolist()


def test_draw_is_repeatable_and_without_duplicates(test_set):
    first, again = quiz.draw(test_set, seed=3), quiz.draw(test_set, seed=3)
    assert first.equals(again)
    assert len(first) == quiz.ROUNDS
    assert not first.duplicated().any()
    assert not first.equals(quiz.draw(test_set, seed=4))


def test_scores(test_set):
    houses = quiz.draw(test_set, seed=3)
    assert quiz.scores(houses, []) == {quiz.PLAYER: 0, "SVM": 0, "Zero-R": 0}
    perfect = quiz.scores(houses, houses["y_true"].tolist())
    assert perfect[quiz.PLAYER] == quiz.ROUNDS
    assert perfect["SVM"] == (houses["y_true"] == houses["y_pred"]).sum()
    assert perfect["Zero-R"] == (houses["y_true"] == 1).sum()
    assert quiz.scores(houses, [int(houses["y_true"][0])])[quiz.PLAYER] == 1
