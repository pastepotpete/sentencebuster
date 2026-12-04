"""
text_utils.py
-------------
Deterministic building blocks for the humanizer pipeline: sentence
segmentation with offsets, the unusual-unicode scan, the AI-tell wordlist
scan, deterministic substitutions, and edit application/reconstruction.

Nothing in this file calls a model or an API. It's the free, instant part
of the pipeline.
"""

import re

try:
    import pysbd
except ImportError:
    pysbd = None

DEFAULT_THRESHOLD = 28
SAFE_FLOOR = 25

WORD_RE = re.compile(r"\b[\w'-]+\b")

# ---------------------------------------------------------------------------
# Unusual unicode characters. These are the single highest-leverage AI-tells:
# almost nobody types them by hand, and detectors weight them heavily.
# Each maps to a plain-ASCII replacement.
# ---------------------------------------------------------------------------
UNICODE_REPLACEMENTS = {
    "—": ", ",       # em dash —
    "–": "-",        # en dash –
    "→": " to ",     # rightwards arrow →
    "←": " from ",   # leftwards arrow ←
    "‘": "'",        # left single quote '
    "’": "'",        # right single quote '
    "“": '"',        # left double quote "
    "”": '"',        # right double quote "
    "…": "...",      # ellipsis …
    " ": " ",        # non-breaking space
    "•": "-",        # bullet •
    " ": "\n",       # line separator
    "​": "",         # zero-width space
}

# ---------------------------------------------------------------------------
# AI-tell wordlist. Deterministic, context-free swaps. Not exhaustive --
# meant to be edited/extended freely.
# ---------------------------------------------------------------------------
AI_TELL_WORDS = {
    "delve": "look into",
    "delve into": "look into",
    "boast": "have",
    "boasts": "has",
    "tapestry": "mix",
    "underscore": "highlight",
    "underscores": "highlights",
    "testament to": "proof of",
    "navigate": "handle",
    "realm": "area",
    "elevate": "improve",
    "elevates": "improves",
    "in today's fast-paced world": "these days",
    "it's important to note that": "",
    "it is important to note that": "",
}


def count_words(sentence: str) -> int:
    return len(WORD_RE.findall(sentence))


def segment_with_offsets(text: str):
    """
    Split text into sentences and return (sentence, start, end) tuples with
    character offsets into the original text. Uses pysbd for boundaries,
    then locates each sentence in the source text sequentially so offsets
    stay accurate even if pysbd trims whitespace.
    """
    if pysbd is None:
        raise ImportError("pip install pysbd")
    seg = pysbd.Segmenter(language="en", clean=False)
    sentences = seg.segment(text)

    spans = []
    cursor = 0
    for s in sentences:
        stripped = s.strip()
        if not stripped:
            continue
        idx = text.find(stripped, cursor)
        if idx == -1:
            # Fallback: search from the start if something upstream
            # normalized whitespace in a way that broke the sequential scan.
            idx = text.find(stripped)
            if idx == -1:
                continue
        start = idx
        end = idx + len(stripped)
        spans.append((stripped, start, end))
        cursor = end
    return spans


def scan_unicode(text: str):
    """Find unusual unicode characters. Returns list of (char, start, end, replacement)."""
    hits = []
    for ch, repl in UNICODE_REPLACEMENTS.items():
        start = 0
        while True:
            idx = text.find(ch, start)
            if idx == -1:
                break
            hits.append((ch, idx, idx + len(ch), repl))
            start = idx + len(ch)
    return sorted(hits, key=lambda h: h[1])


def scan_ai_tell_words(text: str):
    """Find AI-tell words/phrases. Returns list of (matched_text, start, end, replacement)."""
    hits = []
    lowered = text.lower()
    # Longest phrase first, so "delve into" wins over the "delve" it contains.
    for phrase, repl in sorted(AI_TELL_WORDS.items(), key=lambda kv: -len(kv[0])):
        start = 0
        while True:
            idx = lowered.find(phrase, start)
            if idx == -1:
                break
            end = idx + len(phrase)
            if any(not (end <= h_start or idx >= h_end) for _, h_start, h_end, _ in hits):
                start = end
                continue  # overlaps a longer phrase already matched here
            hits.append((text[idx:end], idx, end, repl))
            start = end
    return sorted(hits, key=lambda h: h[1])


def normalize_whitespace(text: str) -> str:
    """Clean up spacing artifacts left behind by substitutions."""
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r" +([,.;:!?])", r"\1", text)
    text = re.sub(r"([,.;:!?]){2,}", r"\1", text)
    return text


def build_edits(text: str, threshold: int = DEFAULT_THRESHOLD):
    """
    Scan the full text and produce a list of candidate edits. Each edit is
    a dict with: id, category, start, end, original, rewritten (None if it
    needs an LLM), fidelity (None until scored), status ("pending").

    Long sentences (>= threshold words) become a single "long_sentence" edit
    spanning the whole sentence, flagged for the LLM. Unicode and AI-tell
    hits *inside* a long sentence are folded into that same edit (the LLM
    prompt is instructed to fix them too) rather than double-edited.
    Everything else gets a small deterministic edit with no LLM call.
    """
    edits = []
    next_id = [0]

    def new_id():
        next_id[0] += 1
        return f"e{next_id[0]}"

    sentences = segment_with_offsets(text)
    long_spans = []  # (start, end) of sentences flagged for LLM rewrite

    for sentence, start, end in sentences:
        wc = count_words(sentence)
        if wc >= threshold:
            edits.append({
                "id": new_id(),
                "category": "long_sentence",
                "start": start,
                "end": end,
                "original": sentence,
                "rewritten": None,
                "fidelity": None,
                "status": "pending",
                "needs_llm": True,
                "word_count": wc,
            })
            long_spans.append((start, end))

    def inside_long_span(pos):
        return any(s <= pos < e for s, e in long_spans)

    for ch, s, e, repl in scan_unicode(text):
        if inside_long_span(s):
            continue
        edits.append({
            "id": new_id(),
            "category": "unicode",
            "start": s,
            "end": e,
            "original": ch,
            "rewritten": repl,
            "fidelity": 100.0,
            "status": "pending",
            "needs_llm": False,
            "word_count": None,
        })

    for matched, s, e, repl in scan_ai_tell_words(text):
        if inside_long_span(s):
            continue
        edits.append({
            "id": new_id(),
            "category": "ai_tell_word",
            "start": s,
            "end": e,
            "original": matched,
            "rewritten": repl,
            "fidelity": 100.0,
            "status": "pending",
            "needs_llm": False,
            "word_count": None,
        })

    edits.sort(key=lambda ed: ed["start"])
    return edits


def apply_edits(text: str, edits: list, decisions: dict = None):
    """
    Reconstruct the final text given a list of edit dicts and an optional
    decisions map: {edit_id: "accept" | "reject" | "<custom text>"}.
    Defaults to "accept" for any edit not present in decisions.
    Edits are applied by offset, right to left, so earlier offsets stay valid.
    """
    decisions = decisions or {}
    ordered = sorted(edits, key=lambda ed: ed["start"], reverse=True)
    out = text
    for ed in ordered:
        decision = decisions.get(ed["id"], "accept")
        if decision == "reject":
            continue
        if decision == "accept":
            replacement = ed["rewritten"]
            if replacement is None:
                continue  # never scored/rewritten yet, leave untouched
        else:
            replacement = decision  # custom user-edited text
        out = out[:ed["start"]] + replacement + out[ed["end"]:]
    return normalize_whitespace(out)
