"""
app.py
------
Single-page Streamlit proof of concept for the AI humanizer.

Run with:
    pip install -r requirements.txt
    export ANTHROPIC_API_KEY=sk-...
    streamlit run app.py

First run downloads two models (Sentence-BERT ~80MB, the desklib
AI-detector ~1.6GB) -- that's a one-time cost, cached afterward.
"""

import streamlit as st
import pipeline
import text_utils

MAX_CHARS = 6000  # ~1000 words -- enforced proof-of-concept input limit

st.set_page_config(page_title="AI humanizer", layout="centered")
st.title("AI humanizer")
st.caption("Single document")

if "result" not in st.session_state:
    st.session_state.result = None
if "decisions" not in st.session_state:
    st.session_state.decisions = {}

with st.sidebar:
    api_key = st.text_input("Anthropic API key", type="password",
                             value=st.session_state.get("api_key", ""))
    st.session_state.api_key = api_key
    threshold = st.slider("Sentence-length threshold (words)", 25, 35,
                           value=text_utils.DEFAULT_THRESHOLD)
    if threshold < text_utils.SAFE_FLOOR:
        st.warning(f"Below {text_utils.SAFE_FLOOR} words, you'll start flagging normal sentences.")
    low_fidelity_threshold = st.slider("Fidelity review threshold (%)", 50, 95, value=80)

text = st.text_area(
    "Paste your text here",
    height=220,
    max_chars=MAX_CHARS,
    key="input_text",
)
st.caption(f"{len(text)} / {MAX_CHARS} characters &nbsp;·&nbsp; checks: sentence length, "
           f"AI-tell words, em dashes, unusual unicode", unsafe_allow_html=True)

if st.button("Humanize text", type="primary", use_container_width=True):
    if not api_key:
        st.error("Add your Anthropic API key in the sidebar first.")
    elif not text.strip():
        st.error("Paste some text first.")
    else:
        with st.spinner("Scanning, rewriting, and scoring..."):
            st.session_state.result = pipeline.analyze(
                text, api_key=api_key, threshold=threshold,
                low_fidelity_threshold=low_fidelity_threshold,
            )
            st.session_state.decisions = {}

result = st.session_state.result

if result:
    edits = result["edits"]

    preview = pipeline.preview_after(result["original_text"], edits, st.session_state.decisions)

    col1, col2 = st.columns(2)
    col1.metric("Before", f"{result['before_score']:.0f}% AI-likely")
    col2.metric("After", f"{preview['after_score']:.0f}% AI-likely")

    st.markdown("")
    if st.button("Accept all / bust 'em all", use_container_width=True):
        st.session_state.decisions = {e["id"]: "accept" for e in edits}
        st.rerun()
    st.caption("*Applies every edit below at once. You can still open any card after and revert it individually.*")

    st.markdown(f"**{len(edits)} edits proposed**")

    CATEGORY_LABELS = {
        "long_sentence": "Long sentence",
        "unicode": "Unusual unicode",
        "ai_tell_word": "AI-tell word",
    }

    for e in edits:
        label = CATEGORY_LABELS.get(e["category"], e["category"])
        extra = f" · {e['word_count']} words" if e.get("word_count") else ""
        fidelity_txt = f"{e['fidelity']:.0f}% meaning match" if e["fidelity"] is not None else "not scored"
        needs_review = e.get("status") == "needs_review"

        with st.container(border=True):
            head = f"**{label}{extra}** &nbsp; `{fidelity_txt}`"
            if needs_review:
                head += " :red[low fidelity, review needed]"
            st.markdown(head, unsafe_allow_html=True)
            st.markdown(f"~~{e['original']}~~")
            if e["rewritten"]:
                st.markdown(e["rewritten"])
            else:
                st.caption("No rewrite yet (LLM call may have skipped this id).")

            current = st.session_state.decisions.get(e["id"], "accept")
            choice = st.radio(
                "Decision", ["accept", "reject", "edit"],
                index=["accept", "reject", "edit"].index(current if current in ("accept", "reject") else "edit"),
                horizontal=True, key=f"choice_{e['id']}", label_visibility="collapsed",
            )
            if choice == "edit":
                custom = st.text_input("Custom rewrite", value=e["rewritten"] or e["original"],
                                        key=f"custom_{e['id']}")
                st.session_state.decisions[e["id"]] = custom
            else:
                st.session_state.decisions[e["id"]] = choice

    st.markdown("---")
    final_text = preview["final_text"]
    st.text_area("Humanized text", value=final_text, height=200, key="final_output")
    colc, cold = st.columns(2)
    colc.download_button("Download .txt", data=final_text, file_name="humanized.txt",
                          use_container_width=True)
    cold.button("Copy humanized text", use_container_width=True,
                help="Select the text above and copy -- Streamlit has no native clipboard write.")
