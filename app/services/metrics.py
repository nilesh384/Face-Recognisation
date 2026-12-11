"""Evaluation metrics for face verification and identification.

Used by scripts/evaluate.py — kept separate so it can be unit-tested
without running the full script.
"""
from __future__ import annotations

import numpy as np


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Cosine similarity between two L2-normalised vectors."""
    return float(np.clip(np.dot(a, b), -1.0, 1.0))


def compute_roc(
    labels: np.ndarray,  # 1 = genuine pair, 0 = impostor
    scores: np.ndarray,  # cosine similarity scores
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (fpr, tpr, thresholds) arrays for ROC curve."""
    thresholds = np.linspace(0.0, 1.0, 1000)
    fprs, tprs = [], []
    for t in thresholds:
        preds = (scores >= t).astype(int)
        tp = int(((preds == 1) & (labels == 1)).sum())
        fp = int(((preds == 1) & (labels == 0)).sum())
        tn = int(((preds == 0) & (labels == 0)).sum())
        fn = int(((preds == 0) & (labels == 1)).sum())
        tpr = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0
        tprs.append(tpr)
        fprs.append(fpr)
    return np.array(fprs), np.array(tprs), thresholds


def tar_at_far(
    labels: np.ndarray,
    scores: np.ndarray,
    target_far: float,
) -> tuple[float, float]:
    """Return (TAR, threshold) at the given FAR operating point."""
    fprs, tprs, thresholds = compute_roc(labels, scores)
    # Find threshold where FAR is closest to target
    idx = np.argmin(np.abs(fprs - target_far))
    return float(tprs[idx]), float(thresholds[idx])


def accuracy_at_threshold(
    labels: np.ndarray,
    scores: np.ndarray,
    threshold: float,
) -> float:
    preds = (scores >= threshold).astype(int)
    return float((preds == labels).mean())


def find_best_threshold(
    labels: np.ndarray,
    scores: np.ndarray,
    step: float = 0.001,
) -> tuple[float, float]:
    """Grid-search the threshold that maximises verification accuracy."""
    best_acc, best_t = 0.0, 0.5
    for t in np.arange(0.0, 1.0, step):
        acc = accuracy_at_threshold(labels, scores, t)
        if acc > best_acc:
            best_acc, best_t = acc, float(t)
    return best_t, best_acc


def top_k_accuracy(
    query_embeddings: np.ndarray,   # (N, 512)
    query_labels: np.ndarray,       # (N,) int identity ids
    gallery_embeddings: np.ndarray, # (M, 512)
    gallery_labels: np.ndarray,     # (M,) int identity ids
    k: int = 5,
) -> dict[str, float]:
    """Closed-set identification: top-1 and top-k accuracy."""
    # Cosine similarity matrix (N x M)
    sim = query_embeddings @ gallery_embeddings.T
    top1, topk = 0, 0
    for i in range(len(query_embeddings)):
        ranked = np.argsort(sim[i])[::-1]
        if gallery_labels[ranked[0]] == query_labels[i]:
            top1 += 1
        if query_labels[i] in gallery_labels[ranked[:k]]:
            topk += 1
    n = len(query_embeddings)
    return {"top1": top1 / n, f"top{k}": topk / n}
