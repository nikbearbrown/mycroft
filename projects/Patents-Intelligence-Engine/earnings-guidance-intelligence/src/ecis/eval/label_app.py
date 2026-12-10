"""Gold-set tool (local Streamlit page).

    streamlit run src/ecis/eval/label_app.py        # or: python -m ecis.main --label

Two modes:
- Verify reference labels (default): one sampled reference label at a time with its
  sentence highlighted; three yes/no/not-sure questions; plus unlabelled sentences
  ("is this guidance?"). Answers and seconds per item → data/gold/verification.jsonl.
- Hand-label (optional): one document at a time with candidate numbers highlighted;
  add items by hand → data/gold/labels.jsonl.

It never reads the extraction system's database or outputs, so answers are not
anchored on the system being evaluated. Everything is append-only; stop and resume
any time.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import streamlit as st  # noqa: E402

from ecis.eval import labels as L  # noqa: E402
from ecis.preprocessing.cleaner import clean_file  # noqa: E402
from ecis.preprocessing.units import unit_spans  # noqa: E402

st.set_page_config(page_title="ECIS gold labelling", layout="wide")


@st.cache_data(show_spinner=False)
def doc_text(raw_path: str) -> str:
    return clean_file(ROOT / raw_path)


def doc_label(m: dict, state: dict) -> str:
    s = state.get(m["doc_id"])
    mark = {"done": "✅", "in_progress": "✏️"}.get(s.status if s else "", "⬜")
    n = len(s.items) if s else 0
    return f"{mark} {m['ticker']} {m['filing_date']} {m['exhibit_type']} ({n})"


manifest = L.load_manifest()
if not manifest:
    st.error("No data/gold/manifest.jsonl yet. Run: python -m ecis.eval.build_dataset")
    st.stop()

MODE = st.sidebar.radio("Mode", ["Verify reference labels", "Hand-label (optional)"], key="mode")
if MODE.startswith("Verify"):
    import html as _html
    import time as _time

    from ecis.eval import verification as V

    sample = V.load_sample()
    if not sample:
        st.info("No verification sample yet.\n\n1. `python -m ecis.eval.reference_labels --run --max-cost 5`\n"
                "2. `python -m ecis.eval.verification --sample`\n\nthen reload this page.")
        st.stop()
    answers = V.load_answers()
    docs_by_id = {m["doc_id"]: m for m in manifest}
    with st.sidebar:
        st.header("Verify reference labels")
        verifier = st.text_input("Your initials", key="verifier")
        n_done = sum(1 for x in sample if x["sample_id"] in answers)
        st.progress(n_done / len(sample), text=f"{n_done}/{len(sample)} answered")
        ids = [x["sample_id"] for x in sample]           # stable order; navigation is by ID
        open_only = st.checkbox("Start at the first unanswered item", value=True)
        if "v_sid" not in st.session_state or st.session_state.v_sid not in ids:
            first_open = V.next_unanswered(ids, set(answers), None) if open_only else None
            st.session_state.v_sid = first_open or ids[0]
        jump = st.selectbox("Go to item", ids, index=ids.index(st.session_state.v_sid),
                            format_func=lambda i: f"{i} {'✓' if i in answers else '·'}", key="v_jump")
        if jump != st.session_state.v_sid and jump != st.session_state.get("v_last_jump"):
            st.session_state.v_sid = jump
        st.session_state.v_last_jump = jump
        st.caption("Labels come from a reference model, not from the system being evaluated.")
    cur = sample[ids.index(st.session_state.v_sid)]
    sid = cur["sample_id"]
    if f"t_{sid}" not in st.session_state:
        st.session_state[f"t_{sid}"] = _time.monotonic()
    m = docs_by_id[cur["doc_id"]]
    text = doc_text(m["raw_path"])

    def context_html(start: int, end: int, pad: int = 700) -> str:
        a0, b0 = max(0, start - pad), min(len(text), end + pad)
        before, mid, after = text[a0:start], text[start:end], text[end:b0]
        return ("<div style='white-space:pre-wrap;font-family:Georgia,serif;font-size:15px;line-height:1.5;"
                "border:1px solid #ddd;padding:12px;max-height:55vh;overflow:auto'>"
                f"{'…' if a0 else ''}{_html.escape(before)}"
                f"<mark style='background:#ffe066;padding:2px'>{_html.escape(mid)}</mark>"
                f"{_html.escape(after)}{'…' if b0 < len(text) else ''}</div>")

    st.subheader(f"{m['ticker']} · {m['exhibit_type']} filed {m['filing_date']}")
    st.caption(f"[{m['source_url']}]({m['source_url']}) · item {sid} · {'answered' if sid in answers else 'not answered yet'}")
    prev = answers.get(sid, {}).get("answers", {})
    opts = ["yes", "no", "unsure"]
    fmt = {"yes": "Yes", "no": "No", "unsure": "Not sure"}.get

    if cur["type"] == "label":
        it = cur["item"]
        start = it.get("quote_start") if it.get("quote_start") is not None else max(0, text.find(it["quote"]))
        end = it.get("quote_end") or start + len(it["quote"])
        rng = f"{it['low']:g}" + (f" to {it['high']:g}" if it["high"] != it["low"] else "")
        extra = f" (stated as ± {it['plus_minus']})" if it.get("plus_minus") else ""
        st.markdown("#### The reference label says")
        st.markdown(
            f"- **What:** {it['metric'].replace('_', ' ')}"
            + (f" ({it['basis'].replace('_', '-').replace('gaap', 'GAAP')})" if it.get("basis") not in (None, "unspecified") else "")
            + (" — *a change*" if it.get("kind") == "delta" else "")
            + f"\n- **Value:** {rng} {it['unit']}{extra}\n- **Period:** {it['period']}")
        st.markdown("#### In the document (highlighted)")
        st.markdown(context_html(start, end), unsafe_allow_html=True)
        st.markdown("#### Your answers")
        q1 = st.radio("1. Is this about the **future** (a forecast or plan, not a reported result)?", opts,
                      index=opts.index(prev["future"]) if prev.get("future") else None, format_func=fmt, horizontal=True, key=f"q1_{sid}")
        q2 = st.radio("2. Do the **numbers** above match the highlighted sentence?", opts,
                      index=opts.index(prev["numbers"]) if prev.get("numbers") else None, format_func=fmt, horizontal=True, key=f"q2_{sid}")
        q3 = st.radio("3. Is the **period** right?", opts,
                      index=opts.index(prev["period"]) if prev.get("period") else None, format_func=fmt, horizontal=True, key=f"q3_{sid}")
        ready = all(x is not None for x in (q1, q2, q3))
        payload = {"future": q1, "numbers": q2, "period": q3}
    else:
        st.markdown("#### Is this sentence guidance?")
        st.caption("The reference model did not label this sentence. Guidance = the company's expected value of a "
                   "financial metric for a future period (see docs/eval/labelling-guide.md).")
        st.markdown(context_html(cur["start"], cur["end"], pad=400), unsafe_allow_html=True)
        q = st.radio("Does the highlighted sentence state guidance with a number?", opts,
                     index=opts.index(prev["is_guidance"]) if prev.get("is_guidance") else None, format_func=fmt,
                     horizontal=True, key=f"qn_{sid}")
        ready = q is not None
        payload = {"is_guidance": q}

    c1, c2, c3 = st.columns([2, 1, 1])
    if c1.button("Save and next", type="primary", disabled=not (ready and verifier.strip())):
        V.record_answer(sid, payload, _time.monotonic() - st.session_state[f"t_{sid}"], verifier.strip())
        nxt = V.next_unanswered(ids, set(answers) | {sid}, sid)
        if nxt is None:
            st.session_state.v_done = True
        st.session_state.v_sid = nxt or sid
        st.session_state.pop("v_jump", None)
        st.rerun()
    k = ids.index(sid)
    if c2.button("◀ Previous", disabled=k == 0):
        st.session_state.v_sid = ids[k - 1]
        st.session_state.pop("v_jump", None)
        st.rerun()
    if c3.button("Skip ▶", disabled=k == len(ids) - 1):
        st.session_state.v_sid = ids[k + 1]
        st.session_state.pop("v_jump", None)
        st.rerun()
    if st.session_state.get("v_done") and len(answers) >= len(ids):
        st.success("All items answered. Run: python -m ecis.eval.verification --summary")
    if not verifier.strip():
        st.caption("Enter your initials in the sidebar to save.")
    st.stop()

state = L.load_state()

# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.header("Gold labelling")
    labeler = st.text_input("Your initials", value=st.session_state.get("labeler", ""), key="labeler")
    split = st.radio("Split", ["dev", "test", "all"], horizontal=True)
    docs = [m for m in manifest if split == "all" or m["split"] == split]
    docs.sort(key=lambda m: (m["ticker"], m["filing_date"], m["exhibit_type"]))
    done = sum(1 for m in docs if state.get(m["doc_id"]) and state[m["doc_id"]].status == "done")
    st.progress(done / max(len(docs), 1), text=f"{done}/{len(docs)} documents done")
    only_open = st.checkbox("Hide finished documents", value=False)
    if only_open:
        docs = [m for m in docs if not (state.get(m["doc_id"]) and state[m["doc_id"]].status == "done")]
    if not docs:
        st.success("Nothing left in this view.")
        st.stop()
    idx = st.selectbox("Document", range(len(docs)), format_func=lambda i: doc_label(docs[i], state))
    m = docs[idx]
    st.caption(f"[{m['source_url']}]({m['source_url']})")
    st.caption(f"{m['sector']} · {m['split']} · period of report {m.get('period_of_report')}")
    st.markdown("Guide: `docs/eval/labelling-guide.md`")

text = doc_text(m["raw_path"])
if m.get("text_sha256"):
    import hashlib

    if hashlib.sha256(text.encode("utf-8")).hexdigest() != m["text_sha256"]:
        st.warning("The cleaned text differs from the manifest hash (the cleaner changed). Quotes may not match later.")
doc_state = state.get(m["doc_id"], L.DocState())

left, right = st.columns([3, 2], gap="large")

# ------------------------------------------------------------------ document
with left:
    st.subheader(f"{m['ticker']} — {m['exhibit_type']} filed {m['filing_date']}")
    find = st.text_input("Filter lines (e.g. outlook, guidance, expects)", "")
    lines = text.split("\n")
    shown = [(i, l) for i, l in enumerate(lines) if l.strip() and (not find or find.lower() in l.lower())]
    html_lines = "".join(
        f"<div style='font-family:monospace;font-size:13px;white-space:pre-wrap;margin:1px 0'>"
        f"<span style='color:#999'>{i + 1:>4}</span>  {L.highlight_html(l)}</div>"
        for i, l in shown
    )
    st.markdown(f"<div style='max-height:72vh;overflow:auto;border:1px solid #ddd;padding:8px'>{html_lines}</div>",
                unsafe_allow_html=True)

# ------------------------------------------------------------------ labelling form
with right:
    st.subheader("Add a guidance item")
    units = [(a, b) for a, b in unit_spans(text) if L.CANDIDATE_RE.search(text[a:b])]
    qfilter = st.text_input("Find the sentence / table row", "", key=f"qf_{m['doc_id']}")
    options = [(a, b) for a, b in units if not qfilter or qfilter.lower() in text[a:b].lower()][:300]
    pick = st.selectbox("Quote source (sentences and rows with numbers)", range(len(options)),
                        format_func=lambda i: text[options[i][0]:options[i][1]][:150], key=f"qs_{m['doc_id']}") if options else None
    default_quote = text[options[pick][0]:options[pick][1]] if pick is not None else ""
    with st.form(f"item_{m['doc_id']}", clear_on_submit=False):
        quote = st.text_area("Quote (trim to the exact sentence/row; must stay verbatim)", default_quote, height=90)
        c1, c2 = st.columns(2)
        kind = c1.radio("Kind", ["level", "delta"], horizontal=True,
                        help="delta = 'raises/lowers … by $X' (a change, not a level)")
        metric = c2.selectbox("Metric", L.METRICS)
        c3, c4 = st.columns(2)
        basis = c3.selectbox("Basis", L.BASES)
        period = c4.text_input("Period (FY2027 / Q3-FY2027 / H2-FY2027)", "")
        c5, c6, c7 = st.columns(3)
        low = c5.text_input("Low", "")
        high = c6.text_input("High", "")
        unit = c7.selectbox("Unit", L.UNITS)
        plus_minus = st.text_input("Plus or minus as written (optional, e.g. 2% or 50 basis points)", "")
        c8, c9 = st.columns(2)
        direction = c8.selectbox("Direction vs prior guidance", L.DIRECTIONS)
        stated = c9.selectbox("Wording in the quote", L.STATED)
        notes = st.text_input("Notes (optional)", "")
        submitted = st.form_submit_button("Save item", type="primary")
    if submitted:
        def _f(x: str):
            try:
                return float(x.replace(",", "").replace("$", "").strip())
            except ValueError:
                return None
        item = {"kind": kind, "quote": quote.strip(), "metric": metric, "basis": basis, "period": period.strip(),
                "low": _f(low), "high": _f(high), "unit": unit, "plus_minus": plus_minus.strip() or None,
                "direction": direction, "stated_direction": None if stated == "none" else stated,
                "notes": notes.strip() or None, "quote_start": text.find(quote.strip())}
        problems = L.validate_item(item, text)
        if not labeler.strip():
            problems.insert(0, "enter your initials in the sidebar")
        if problems:
            st.error("Not saved:\n- " + "\n- ".join(problems))
        else:
            L.add_item(m["doc_id"], item, labeler.strip())
            st.success("Saved.")
            st.rerun()

    st.divider()
    st.subheader(f"Items in this document ({len(doc_state.items)})")
    for item_id, it in list(doc_state.items.items()):
        rng = f"{it['low']:g}" + (f"–{it['high']:g}" if it["high"] != it["low"] else "")
        st.markdown(f"**{it['metric']}** · {it['basis']} · {it['period']} · {rng} {it['unit']} · "
                    f"_{it['direction']}_{' · Δ' if it['kind'] == 'delta' else ''}")
        st.caption(it["quote"][:220])
        if st.button("Delete", key=f"del_{item_id}"):
            L.delete_item(m["doc_id"], item_id, labeler.strip() or "?")
            st.rerun()

    st.divider()
    c10, c11 = st.columns(2)
    if c10.button("Mark document done", type="primary", disabled=not labeler.strip()):
        L.set_status(m["doc_id"], "done", labeler.strip())
        st.rerun()
    if c11.button("Reopen", disabled=doc_state.status != "done"):
        L.set_status(m["doc_id"], "in_progress", labeler.strip() or "?")
        st.rerun()
    st.caption("A document with no guidance is still marked done (with zero items).")

    prior = [p for p in manifest if p["ticker"] == m["ticker"] and p["filing_date"] < m["filing_date"]]
    if prior:
        with st.expander("Your labels for this company's earlier quarter (for direction)"):
            for p in prior:
                ps = state.get(p["doc_id"])
                st.markdown(f"**{p['filing_date']} {p['exhibit_type']}** — {len(ps.items) if ps else 0} items")
                for it in (ps.items.values() if ps else []):
                    st.caption(f"{it['metric']} · {it['basis']} · {it['period']} · {it['low']:g}–{it['high']:g} {it['unit']}")
