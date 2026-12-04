# sentencebuster

An AI text humanizer: paste text in, it busts up run-on sentences, strips
AI-tell words and unusual unicode characters, and scores the result with
an open-source AI-detector before and after -- all with a Sentence-BERT
fidelity check on every rewrite so edits that drift from the original
meaning get flagged instead of silently applied.

## Setup

```
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-...
streamlit run app.py
```

The first line installs the CPU-only build of torch. Skipping it and letting
`requirements.txt` install torch on its own pulls in the CUDA/NVIDIA build by
default, which drags in several GB of GPU libraries you don't need unless
you're actually running on an NVIDIA GPU.

First run downloads two models: Sentence-BERT (~80MB) and the
[desklib/ai-text-detector-v1.01](https://huggingface.co/desklib/ai-text-detector-v1.01)
detector (~1.6GB). One-time cost, cached afterward.

## Pipeline

1. `text_utils.py` -- sentence segmentation, unicode/AI-tell-word/em-dash
   scanning, deterministic substitutions, offset-based edit reconstruction.
   No model calls, runs instantly.
2. `detector.py` -- open-source AI-likelihood scoring (before and after).
3. `llm_rewrite.py` -- one batched Claude call rewrites every flagged long
   sentence at once.
4. `fidelity.py` -- Sentence-BERT similarity check on every rewrite.
5. `pipeline.py` -- orchestrates the above.
6. `app.py` -- the Streamlit UI.

## Status

Proof of concept. Character limit is currently hardcoded (`MAX_CHARS` in
`app.py`).
