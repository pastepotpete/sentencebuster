"""
pipeline.py
-----------
Orchestrates the full humanizer flow:

  analyze()       -> parse & segment, rule-based scan, before-score,
                      batch LLM rewrite, Sentence-BERT fidelity check
  preview_after()  -> apply current accept/reject/edit decisions,
                      re-score the resulting text

Kept as two separate calls so a UI can render the edit list once from
analyze() and then cheaply recompute the after-score any time the user
changes a decision, without re-running the LLM or the rule-based scan.
"""

import text_utils
import llm_rewrite
import fidelity
import detector


def analyze(text: str, api_key: str, threshold: int = text_utils.DEFAULT_THRESHOLD,
            model: str = "claude-sonnet-5", low_fidelity_threshold: float = 80.0):
    edits = text_utils.build_edits(text, threshold=threshold)
    before_score = detector.score_ai_likelihood(text)
    edits = llm_rewrite.batch_rewrite(edits, api_key=api_key, model=model)
    edits = fidelity.score_edits(edits, low_fidelity_threshold=low_fidelity_threshold)
    return {
        "original_text": text,
        "before_score": before_score,
        "edits": edits,
    }


def preview_after(text: str, edits: list, decisions: dict = None):
    final_text = text_utils.apply_edits(text, edits, decisions=decisions)
    after_score = detector.score_ai_likelihood(final_text)
    return {
        "final_text": final_text,
        "after_score": after_score,
    }
