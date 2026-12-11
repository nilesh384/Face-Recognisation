#!/usr/bin/env python
"""Evaluate face recognition accuracy on LFW.

Usage:
    # Verification (LFW pairs):
    python scripts/evaluate.py verify \\
        --dataset-dir data/gallery/lfw \\
        --pairs-file data/gallery/lfw/pairs.txt \\
        --output results/eval_verify.json

    # Closed-set identification:
    python scripts/evaluate.py identify \\
        --dataset-dir data/gallery/lfw \\
        --output results/eval_identify.json

    # Robustness (augmentation stress test):
    python scripts/evaluate.py robustness \\
        --dataset-dir data/gallery/lfw \\
        --output results/eval_robustness.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import io
import random
from typing import Any

import cv2
import numpy as np
from PIL import Image as PILImage
from tqdm import tqdm

from app.core.logging import setup_logging
from app.services.face_engine import FaceEngine, NoFaceError
from app.services.image_utils import validate_and_decode
from app.services.metrics import (
    accuracy_at_threshold,
    compute_roc,
    find_best_threshold,
    tar_at_far,
    top_k_accuracy,
)

setup_logging()
SUPPORTED_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load_embed(engine: FaceEngine, path: Path) -> np.ndarray | None:
    try:
        data = path.read_bytes()
        img = validate_and_decode(data)
        embs = engine.embed(img)
        return embs[0]
    except Exception:
        return None


def _flip_embed(engine: FaceEngine, path: Path) -> np.ndarray | None:
    """Test-time augmentation: average original + horizontally flipped embedding."""
    try:
        data = path.read_bytes()
        img = validate_and_decode(data)
        flipped = img[:, ::-1, :].copy()
        e1 = engine.embed(img)[0]
        e2 = engine.embed(flipped)[0]
        avg = e1 + e2
        norm = np.linalg.norm(avg)
        return avg / norm if norm > 0 else avg
    except Exception:
        return None


def _augment(img: np.ndarray, mode: str) -> np.ndarray:
    """Apply a robustness augmentation to an RGB image."""
    if mode == "blur":
        bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
        bgr = cv2.GaussianBlur(bgr, (15, 15), 0)
        return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    if mode == "low_light":
        return np.clip(img.astype(np.float32) * 0.3, 0, 255).astype(np.uint8)
    if mode == "rotate":
        pil = PILImage.fromarray(img).rotate(30, expand=False)
        return np.array(pil)
    if mode == "occlude":
        out = img.copy()
        h, w = out.shape[:2]
        out[: h // 3, :] = 0  # black bar over top third
        return out
    return img


# ---------------------------------------------------------------------------
# Verification (LFW pairs.txt)
# ---------------------------------------------------------------------------

def _parse_pairs(pairs_file: Path, dataset_dir: Path) -> list[tuple[Path, Path, int]]:
    """Parse LFW pairs.txt → list of (path_a, path_b, label)."""
    pairs: list[tuple[Path, Path, int]] = []
    lines = pairs_file.read_text().splitlines()
    # First line is header: "N\t<num_pairs>"
    for line in lines[1:]:
        parts = line.strip().split("\t")
        if len(parts) == 3:
            name, n1, n2 = parts
            p1 = dataset_dir / name / f"{name}_{int(n1):04d}.jpg"
            p2 = dataset_dir / name / f"{name}_{int(n2):04d}.jpg"
            if p1.exists() and p2.exists():
                pairs.append((p1, p2, 1))
        elif len(parts) == 4:
            name1, n1, name2, n2 = parts
            p1 = dataset_dir / name1 / f"{name1}_{int(n1):04d}.jpg"
            p2 = dataset_dir / name2 / f"{name2}_{int(n2):04d}.jpg"
            if p1.exists() and p2.exists():
                pairs.append((p1, p2, 0))
    return pairs


def cmd_verify(args: argparse.Namespace) -> None:
    engine = FaceEngine.get()
    pairs_file = Path(args.pairs_file)
    dataset_dir = Path(args.dataset_dir)

    if not pairs_file.exists():
        print(f"❌ pairs.txt not found at {pairs_file}")
        print("   Download from: http://vis-www.cs.umass.edu/lfw/pairs.txt")
        sys.exit(1)

    pairs = _parse_pairs(pairs_file, dataset_dir)
    print(f"📋 {len(pairs)} valid pairs loaded")

    labels, scores = [], []
    skipped = 0

    for p1, p2, label in tqdm(pairs, desc="Verifying pairs"):
        e1 = _load_embed(engine, p1)
        e2 = _load_embed(engine, p2)
        if e1 is None or e2 is None:
            skipped += 1
            continue
        score = float(np.dot(e1, e2))
        labels.append(label)
        scores.append(score)

    labels_arr = np.array(labels)
    scores_arr = np.array(scores)

    best_t, best_acc = find_best_threshold(labels_arr, scores_arr)
    tar_1e3, t_1e3 = tar_at_far(labels_arr, scores_arr, 1e-3)
    tar_1e4, t_1e4 = tar_at_far(labels_arr, scores_arr, 1e-4)
    fprs, tprs, thresholds = compute_roc(labels_arr, scores_arr)
    auc = float(np.trapz(tprs, fprs))

    results: dict[str, Any] = {
        "pairs_evaluated": len(labels),
        "pairs_skipped": skipped,
        "accuracy": round(best_acc, 4),
        "best_threshold": round(best_t, 4),
        "TAR@FAR=1e-3": round(tar_1e3, 4),
        "threshold@FAR=1e-3": round(t_1e3, 4),
        "TAR@FAR=1e-4": round(tar_1e4, 4),
        "threshold@FAR=1e-4": round(t_1e4, 4),
        "AUC": round(auc, 4),
    }

    _save_and_print(results, args.output)

    # Save ROC curve data
    roc_path = Path(args.output).with_suffix(".roc.npz")
    np.savez(roc_path, fpr=fprs, tpr=tprs, thresholds=thresholds)
    print(f"📈 ROC curve saved to {roc_path}")


# ---------------------------------------------------------------------------
# Closed-set identification
# ---------------------------------------------------------------------------

def cmd_identify(args: argparse.Namespace) -> None:
    engine = FaceEngine.get()
    dataset_dir = Path(args.dataset_dir)
    test_split = getattr(args, "test_split", 0.2)
    random.seed(42)

    identity_dirs = [d for d in sorted(dataset_dir.iterdir()) if d.is_dir()]
    # Only use identities with >= 2 images
    identity_dirs = [
        d for d in identity_dirs
        if sum(1 for f in d.iterdir() if f.suffix.lower() in SUPPORTED_EXTS) >= getattr(args, "min_images", 10)
    ]
    if getattr(args, "max_identities", None):
        identity_dirs = identity_dirs[:args.max_identities]

    gallery_embs, gallery_labels = [], []
    query_embs, query_labels = [], []
    label_map: dict[str, int] = {}

    for id_dir in tqdm(identity_dirs, desc="Building gallery/query split"):
        images = sorted([f for f in id_dir.iterdir() if f.suffix.lower() in SUPPORTED_EXTS])
        random.shuffle(images)
        split = max(1, int(len(images) * (1 - test_split)))
        gallery_imgs = images[:split]
        query_imgs = images[split:]

        if not query_imgs:
            continue

        label = label_map.setdefault(id_dir.name, len(label_map))

        for img_path in gallery_imgs:
            emb = _load_embed(engine, img_path)
            if emb is not None:
                gallery_embs.append(emb)
                gallery_labels.append(label)

        for img_path in query_imgs:
            emb = _load_embed(engine, img_path)
            if emb is not None:
                query_embs.append(emb)
                query_labels.append(label)

    if not query_embs or not gallery_embs:
        print("❌ Not enough embeddings for evaluation.")
        sys.exit(1)

    q_arr = np.stack(query_embs)
    g_arr = np.stack(gallery_embs)
    q_labels = np.array(query_labels)
    g_labels = np.array(gallery_labels)

    acc = top_k_accuracy(q_arr, q_labels, g_arr, g_labels, k=5)
    results: dict[str, Any] = {
        "identities": len(label_map),
        "gallery_embeddings": len(gallery_embs),
        "query_embeddings": len(query_embs),
        "top1_accuracy": round(acc["top1"], 4),
        "top5_accuracy": round(acc["top5"], 4),
    }
    _save_and_print(results, args.output)


# ---------------------------------------------------------------------------
# Robustness
# ---------------------------------------------------------------------------

def cmd_robustness(args: argparse.Namespace) -> None:
    engine = FaceEngine.get()
    dataset_dir = Path(args.dataset_dir)
    n_samples = getattr(args, "n_samples", 200)
    random.seed(42)

    # Collect sample images
    all_images = [
        f
        for d in dataset_dir.iterdir() if d.is_dir()
        for f in d.iterdir() if f.suffix.lower() in SUPPORTED_EXTS
    ]
    random.shuffle(all_images)
    samples = all_images[:n_samples]

    augmentations = ["none", "blur", "low_light", "rotate", "occlude"]
    results: dict[str, Any] = {}

    for aug in augmentations:
        success, total = 0, 0
        scores_same: list[float] = []

        for img_path in tqdm(samples, desc=f"Robustness [{aug}]"):
            try:
                data = img_path.read_bytes()
                img = validate_and_decode(data)
                base_emb = engine.embed(img)[0]

                aug_img = _augment(img, aug)
                aug_emb = engine.embed(aug_img)[0]

                score = float(np.dot(base_emb, aug_emb))
                scores_same.append(score)
                success += 1
            except NoFaceError:
                pass
            except Exception:
                pass
            total += 1

        results[aug] = {
            "detection_rate": round(success / total, 4) if total > 0 else 0.0,
            "mean_similarity": round(float(np.mean(scores_same)), 4) if scores_same else 0.0,
            "std_similarity": round(float(np.std(scores_same)), 4) if scores_same else 0.0,
        }

    _save_and_print(results, args.output)


# ---------------------------------------------------------------------------
# Shared
# ---------------------------------------------------------------------------

def _save_and_print(results: dict[str, Any], output: str) -> None:
    out_path = Path(output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, indent=2))
    print("\n📊 Results:")
    print(json.dumps(results, indent=2))
    print(f"\n✅ Saved to {out_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate face recognition accuracy.")
    sub = parser.add_subparsers(dest="command", required=True)

    # verify
    p_verify = sub.add_parser("verify", help="LFW verification pairs")
    p_verify.add_argument("--dataset-dir", required=True)
    p_verify.add_argument("--pairs-file", required=True)
    p_verify.add_argument("--output", default="results/eval_verify.json")

    # identify
    p_id = sub.add_parser("identify", help="Closed-set identification")
    p_id.add_argument("--dataset-dir", required=True)
    p_id.add_argument("--test-split", type=float, default=0.2)
    p_id.add_argument("--min-images", type=int, default=10,
                     help="Only evaluate identities with at least this many images")
    p_id.add_argument("--max-identities", type=int, default=None)
    p_id.add_argument("--output", default="results/eval_identify.json")

    # robustness
    p_rob = sub.add_parser("robustness", help="Robustness under augmentation")
    p_rob.add_argument("--dataset-dir", required=True)
    p_rob.add_argument("--n-samples", type=int, default=200)
    p_rob.add_argument("--output", default="results/eval_robustness.json")

    args = parser.parse_args()
    {"verify": cmd_verify, "identify": cmd_identify, "robustness": cmd_robustness}[
        args.command
    ](args)


if __name__ == "__main__":
    main()
