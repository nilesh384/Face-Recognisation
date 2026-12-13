"""Phase 5 tests: evaluation metrics."""
from __future__ import annotations

import numpy as np
import pytest

from app.services.metrics import (
    accuracy_at_threshold,
    compute_roc,
    cosine_similarity,
    find_best_threshold,
    tar_at_far,
    top_k_accuracy,
)


def test_cosine_similarity_identical() -> None:
    v = np.array([1.0, 0.0, 0.0])
    assert cosine_similarity(v, v) == pytest.approx(1.0)


def test_cosine_similarity_orthogonal() -> None:
    a = np.array([1.0, 0.0])
    b = np.array([0.0, 1.0])
    assert cosine_similarity(a, b) == pytest.approx(0.0)


def test_cosine_similarity_opposite() -> None:
    v = np.array([1.0, 0.0])
    assert cosine_similarity(v, -v) == pytest.approx(-1.0)


def test_accuracy_at_threshold_perfect() -> None:
    labels = np.array([1, 1, 0, 0])
    scores = np.array([0.9, 0.8, 0.2, 0.1])
    assert accuracy_at_threshold(labels, scores, 0.5) == pytest.approx(1.0)


def test_accuracy_at_threshold_all_wrong() -> None:
    labels = np.array([1, 1, 0, 0])
    scores = np.array([0.2, 0.1, 0.9, 0.8])
    assert accuracy_at_threshold(labels, scores, 0.5) == pytest.approx(0.0)


def test_compute_roc_shape() -> None:
    labels = np.array([1, 1, 0, 0])
    scores = np.array([0.9, 0.8, 0.2, 0.1])
    fprs, tprs, thresholds = compute_roc(labels, scores)
    assert len(fprs) == len(tprs) == len(thresholds)
    assert len(fprs) == 1000


def test_compute_roc_perfect_classifier() -> None:
    labels = np.array([1, 1, 0, 0])
    scores = np.array([0.9, 0.8, 0.2, 0.1])
    fprs, tprs, _ = compute_roc(labels, scores)
    # At threshold=0.5, TPR=1.0 and FPR=0.0
    idx = 500  # threshold ~0.5
    assert tprs[idx] == pytest.approx(1.0)
    assert fprs[idx] == pytest.approx(0.0)


def test_tar_at_far_returns_tuple() -> None:
    labels = np.array([1, 1, 0, 0])
    scores = np.array([0.9, 0.8, 0.2, 0.1])
    tar, threshold = tar_at_far(labels, scores, target_far=0.0)
    assert 0.0 <= tar <= 1.0
    assert 0.0 <= threshold <= 1.0


def test_find_best_threshold_perfect_data() -> None:
    labels = np.array([1, 1, 0, 0])
    scores = np.array([0.9, 0.8, 0.2, 0.1])
    t, acc = find_best_threshold(labels, scores)
    assert acc == pytest.approx(1.0)
    assert 0.2 < t < 0.9


def test_top_k_accuracy_perfect() -> None:
    # 4 identities, 1 query each, gallery has same embeddings
    rng = np.random.default_rng(0)
    embs = rng.standard_normal((4, 512)).astype(np.float32)
    embs /= np.linalg.norm(embs, axis=1, keepdims=True)
    labels = np.array([0, 1, 2, 3])

    acc = top_k_accuracy(embs, labels, embs, labels, k=5)
    assert acc["top1"] == pytest.approx(1.0)
    assert acc["top5"] == pytest.approx(1.0)


def test_top_k_accuracy_random_chance() -> None:
    # With random embeddings and many identities, top-1 should be low
    rng = np.random.default_rng(42)
    n = 100
    embs = rng.standard_normal((n, 512)).astype(np.float32)
    embs /= np.linalg.norm(embs, axis=1, keepdims=True)
    labels = np.arange(n)

    # Query embeddings slightly perturbed from gallery
    query_embs = embs + rng.standard_normal((n, 512)).astype(np.float32) * 0.5
    query_embs /= np.linalg.norm(query_embs, axis=1, keepdims=True)

    acc = top_k_accuracy(query_embs, labels, embs, labels, k=5)
    # top-5 should be better than top-1
    assert acc["top5"] >= acc["top1"]
