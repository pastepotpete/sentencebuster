"""
llm_rewrite.py
---------------
Batches every flagged long sentence into ONE Claude call and gets back
structured JSON rewrites, rather than one API call per sentence. This is
the only step in the pipeline that costs real money, so minimizing round
trips here is what keeps per-document cost to a fraction of a cent.
"""

import json
import re

SYSTEM_PROMPT = (
    "You rewrite overly long sentences as two or more shorter sentences. "
    "Rules: preserve every fact and the original meaning exactly; do not "
    "add, remove, or soften any information; keep the same tone and "
    "register. While rewriting, also: replace any em dashes or unusual "
    "unicode characters with plain punctuation or words, and avoid "
    "AI-cliche words such as delve, tapestry, boast, underscore, "
    "testament, navigate, realm, elevate. "
    "Return ONLY a JSON object mapping each id to its rewritten text, "
    "e.g. {\"e1\": \"Rewritten sentence one. Rewritten sentence two.\"}. "
    "No markdown fences, no commentary, no extra keys."
)


def _extract_json(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-zA-Z]*\n?", "", raw)
        raw = re.sub(r"```$", "", raw).strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise


def batch_rewrite(edits: list, api_key: str, model: str = "claude-sonnet-5", max_tokens: int = 2000):
    """
    Takes the full edit list, finds every edit with needs_llm=True, sends
    them all in a single prompt, and fills in each edit's "rewritten" field
    in place. Returns the same list for convenience.
    """
    import anthropic

    targets = [e for e in edits if e.get("needs_llm")]
    if not targets:
        return edits

    numbered = "\n".join(f'{e["id"]}: {e["original"]}' for e in targets)
    user_prompt = f"Sentences to rewrite:\n{numbered}"

    client = anthropic.Anthropic(api_key=api_key)
    resp = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )
    raw_text = resp.content[0].text
    rewrites = _extract_json(raw_text)

    by_id = {e["id"]: e for e in targets}
    for edit_id, rewritten in rewrites.items():
        if edit_id in by_id:
            by_id[edit_id]["rewritten"] = rewritten.strip()

    return edits
