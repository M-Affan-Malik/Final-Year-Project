"""
Objective, deterministic metrics for evaluating generated interview questions.

These run locally with sentence-transformers and don't depend on any LLM judge,
which makes the evaluation reproducible and defensible — combining this with an
LLM-as-judge score gives a multi-signal evaluation framework.

Metrics computed per model:
  - context_relevance: mean cosine similarity between each question and the
    combined (job_description + resume_text). 0-100.
  - diversity: 1 - mean intra-question pairwise cosine similarity.
    Higher = the model produced more varied questions. 0-100.
  - type_coverage: fraction of expected question types present
    (behavioral / technical / screening / custom). 0-100.
  - duplicate_count: number of question pairs with cosine > 0.9 (near-dupes).
  - composite_objective_score: weighted blend of the above. 0-100.
"""
from typing import Any

import numpy as np
from sentence_transformers import SentenceTransformer

_EMBEDDER: SentenceTransformer | None = None
_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
_DUPLICATE_THRESHOLD = 0.9
_EXPECTED_TYPES = {"behavioral", "technical", "screening", "custom"}


def _get_embedder() -> SentenceTransformer:
    global _EMBEDDER
    if _EMBEDDER is None:
        _EMBEDDER = SentenceTransformer(_MODEL_NAME)
    return _EMBEDDER


def _empty_metrics() -> dict[str, Any]:
    return {
        "context_relevance": 0.0,
        "diversity": 0.0,
        "type_coverage": 0.0,
        "duplicate_count": 0,
        "composite_objective_score": 0.0,
    }


def compute_objective_metrics(
    questions: list[dict[str, Any]],
    job_description: str,
    resume_text: str,
) -> dict[str, Any]:
    if not questions:
        return _empty_metrics()

    prompts = [str(q.get("prompt", "")).strip() for q in questions]
    prompts = [p for p in prompts if p]
    if not prompts:
        return _empty_metrics()

    types = [str(q.get("type", "custom")).lower().strip() for q in questions]

    embedder = _get_embedder()
    context = (job_description or "") + "\n\n" + (resume_text or "")
    context_emb = embedder.encode(context, normalize_embeddings=True)
    q_embs = np.asarray(embedder.encode(prompts, normalize_embeddings=True))

    # Embeddings are L2-normalised, so dot product == cosine similarity.
    relevance_scores = q_embs @ context_emb
    context_relevance = float(np.mean(relevance_scores))

    if len(prompts) > 1:
        sim_matrix = q_embs @ q_embs.T
        upper = sim_matrix[np.triu_indices(len(prompts), k=1)]
        diversity = 1.0 - float(np.mean(upper))
        duplicate_count = int(np.sum(upper > _DUPLICATE_THRESHOLD))
    else:
        diversity = 0.0
        duplicate_count = 0

    present_types = {t for t in types if t in _EXPECTED_TYPES}
    type_coverage = len(present_types) / len(_EXPECTED_TYPES)

    rel_pct = max(0.0, context_relevance) * 100
    div_pct = max(0.0, diversity) * 100
    cov_pct = type_coverage * 100

    composite = rel_pct * 0.45 + div_pct * 0.35 + cov_pct * 0.20
    # Penalty: -10% per duplicate pair, capped at -50%.
    composite *= max(0.5, 1.0 - 0.1 * duplicate_count)

    return {
        "context_relevance": round(rel_pct, 2),
        "diversity": round(div_pct, 2),
        "type_coverage": round(cov_pct, 2),
        "duplicate_count": duplicate_count,
        "composite_objective_score": round(composite, 2),
    }
