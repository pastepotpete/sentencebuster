"""
fidelity.py
-----------
Sentence-BERT meaning-fidelity check. For every LLM-generated rewrite,
scores how semantically similar it is to the original sentence, so
edits that drift too far from the source meaning get flagged instead
of silently applied.

Runs entirely locally after the model downloads once -- no per-call
API cost.
"""

_model = None


def _get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer("all-MiniLM-L6-v2")
    return _model


def score_fidelity(original: str, rewritten: str) -> float:
    """Returns a 0-100 similarity score between original and rewritten text."""
    from sentence_transformers import util

    model = _get_model()
    emb = model.encode([original, rewritten], convert_to_tensor=True)
    similarity = util.cos_sim(emb[0], emb[1]).item()
    return round(similarity * 100, 1)


def score_edits(edits: list, low_fidelity_threshold: float = 80.0):
    """
    For every edit that has a rewritten value but no fidelity score yet,
    compute one and mark low-fidelity edits as needing review. Modifies
    edits in place and returns the list.
    """
    for e in edits:
        if e.get("rewritten") and e.get("fidelity") is None:
            e["fidelity"] = score_fidelity(e["original"], e["rewritten"])
            if e["fidelity"] < low_fidelity_threshold:
                e["status"] = "needs_review"
    return edits
