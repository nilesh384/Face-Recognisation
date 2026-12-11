"""Face clustering: group a batch of images by identity using agglomerative clustering."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage  # type: ignore[import-untyped]


@dataclass
class ClusterResult:
    image_index: int
    face_index: int
    cluster_id: int
    embedding: np.ndarray


def cluster_faces(
    embeddings: list[tuple[int, int, np.ndarray]],  # (image_idx, face_idx, embedding)
    threshold: float = 0.55,
) -> list[ClusterResult]:
    """Group face embeddings into clusters using agglomerative clustering.

    Args:
        embeddings: list of (image_index, face_index, L2-normalised 512-d vector)
        threshold: cosine distance threshold (1 - similarity) for merging clusters

    Returns:
        List of ClusterResult with cluster_id assigned to each face.
    """
    if not embeddings:
        return []

    if len(embeddings) == 1:
        img_idx, face_idx, emb = embeddings[0]
        return [ClusterResult(img_idx, face_idx, 1, emb)]

    matrix = np.stack([e for _, _, e in embeddings])  # (N, 512)

    # Cosine distance = 1 - cosine_similarity (embeddings are L2-normalised)
    # Use average linkage for balanced clusters
    Z = linkage(matrix, method="average", metric="cosine")
    distance_threshold = 1.0 - threshold  # convert similarity → distance
    labels = fcluster(Z, t=distance_threshold, criterion="distance")

    return [
        ClusterResult(
            image_index=img_idx,
            face_index=face_idx,
            cluster_id=int(label),
            embedding=emb,
        )
        for (img_idx, face_idx, emb), label in zip(embeddings, labels)
    ]


def summarise_clusters(results: list[ClusterResult]) -> dict[int, list[ClusterResult]]:
    """Group ClusterResult list by cluster_id."""
    groups: dict[int, list[ClusterResult]] = {}
    for r in results:
        groups.setdefault(r.cluster_id, []).append(r)
    return groups
