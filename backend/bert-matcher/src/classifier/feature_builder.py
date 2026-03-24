"""
src/classifier/feature_builder.py
──────────────────────────────────────────────────────────────────
Builds feature vectors from two BERT embeddings.

Feature vector = [
  emb1 (768)          ← BERT embedding of lost item
  emb2 (768)          ← BERT embedding of found item
  emb1 * emb2 (768)   ← element-wise product (interaction)
  |emb1 - emb2| (768) ← absolute difference (distance)
  cosine_sim (1)       ← dot product of normalized vectors
]
Total = 768 * 4 + 1 = 3073 features
"""

import numpy as np

EMBEDDING_DIM = 768
FEATURE_SIZE  = EMBEDDING_DIM * 4 + 1  # 3073


def build_feature_vector(emb1: np.ndarray, emb2: np.ndarray) -> np.ndarray:
    """
    Build a single feature vector from two BERT embeddings.
    Both embeddings must be L2-normalized.
    """
    product  = emb1 * emb2
    abs_diff = np.abs(emb1 - emb2)
    cosine   = float(np.dot(emb1, emb2))

    return np.concatenate([
        emb1, emb2, product, abs_diff, [cosine]
    ]).astype(np.float32)


def build_feature_matrix(lost_embs: np.ndarray, found_embs: np.ndarray) -> np.ndarray:
    """
    Build feature matrix for multiple pairs.
    lost_embs:  [N, 768]
    found_embs: [N, 768]
    Returns:    [N, 3073]
    """
    products  = lost_embs * found_embs
    abs_diffs = np.abs(lost_embs - found_embs)
    cosines   = np.sum(lost_embs * found_embs, axis=1, keepdims=True)

    return np.concatenate([
        lost_embs, found_embs, products, abs_diffs, cosines
    ], axis=1).astype(np.float32)
