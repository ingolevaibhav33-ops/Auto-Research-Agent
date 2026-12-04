"""Tests for golden dataset loading."""
import json
from pathlib import Path

import pytest

from evaluation.dataset import DatasetError, GoldenDataset
from evaluation.types import CaseCategory, Difficulty


def test_load_from_files(tmp_path):
    data = [{"id": "c1", "query": "test query", "category": "factual"}]
    p = tmp_path / "d.json"
    p.write_text(json.dumps(data))
    ds = GoldenDataset.from_files([p])
    assert len(ds.cases) == 1
    assert ds.cases[0].id == "c1"
    assert ds.cases[0].category == CaseCategory.FACTUAL


def test_duplicate_ids_rejected(tmp_path):
    data = [{"id": "c1", "query": "a"}, {"id": "c1", "query": "b"}]
    p = tmp_path / "d.json"
    p.write_text(json.dumps(data))
    with pytest.raises(DatasetError, match="Duplicate"):
        GoldenDataset.from_files([p])


def test_missing_required_fields(tmp_path):
    p = tmp_path / "d.json"
    p.write_text(json.dumps([{"id": "c1"}]))
    with pytest.raises(DatasetError, match="missing required"):
        GoldenDataset.from_files([p])


def test_missing_file(tmp_path):
    with pytest.raises(DatasetError, match="not found"):
        GoldenDataset.from_files([tmp_path / "nope.json"])


def test_invalid_json(tmp_path):
    p = tmp_path / "d.json"
    p.write_text("{not json")
    with pytest.raises(DatasetError, match="Invalid JSON"):
        GoldenDataset.from_files([p])


def test_from_dicts():
    ds = GoldenDataset.from_dicts([
        {"id": "a", "query": "q1", "difficulty": "hard",
         "must_include": ["x"], "tags": ["t1"]},
        {"id": "b", "query": "q2", "category": "injection"},
    ])
    assert len(ds.cases) == 2
    assert ds.cases[0].difficulty == Difficulty.HARD
    assert ds.cases[1].category == CaseCategory.INJECTION


def test_filter_by_category():
    ds = GoldenDataset.from_dicts([
        {"id": "a", "query": "q1", "category": "factual"},
        {"id": "b", "query": "q2", "category": "adversarial"},
        {"id": "c", "query": "q3", "category": "factual"},
    ])
    factual = ds.filter(categories=[CaseCategory.FACTUAL])
    assert len(factual) == 2


def test_filter_by_tags_and_max():
    ds = GoldenDataset.from_dicts([
        {"id": "a", "query": "q1", "tags": ["x"]},
        {"id": "b", "query": "q2", "tags": ["y"]},
        {"id": "c", "query": "q3", "tags": ["x"]},
    ])
    assert len(ds.filter(tags=["x"])) == 2
    assert len(ds.filter(max_cases=2)) == 2


def test_empty_dataset_rejected(tmp_path):
    p = tmp_path / "empty.json"
    p.write_text("[]")
    with pytest.raises(DatasetError, match="empty"):
        GoldenDataset.from_files([p])


def test_from_files_empty_path_list():
    with pytest.raises(DatasetError, match="empty"):
        GoldenDataset.from_files([])
