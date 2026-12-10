"""LLM reader with advanced techniques: few-shot, temporal context, CoT,
self-consistency decoding, and multi-turn verification.

Transport is ``ecis.llm.chat`` (LLM_BACKEND = openai_compat | ollama)."""

from __future__ import annotations

import base64
import gzip
import json
import logging
import re
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from ecis.config.settings import settings
from ecis.llm import chat as llm_chat
from ecis.embedding.embedder import query_similar
from ecis.embedding.exemplar_store import retrieve_exemplars
from ecis.schemas.signal import GuidanceDirection, VerificationStatus

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are a financial analyst specialising in company earnings releases (press releases, CFO commentary, and call transcripts).
Your task is to find the company's forward-looking financial guidance in the passage and classify it.

You MUST respond with valid JSON only. No other text before or after the JSON.

Output format:
{
  "direction": "raised" | "lowered" | "maintained" | "initiated" | "none",
  "confidence": <float 0.0 to 1.0>,
  "supporting_quote": "<exact sentence copied from the passage, verbatim>",
  "metric": "<e.g. revenue, gross_margin, operating_expenses, eps, free_cash_flow, or null>",
  "period": "<e.g. Q4 FY27, FY27, or null>",
  "low": <number or null>,
  "high": <number or null>,
  "unit": "<e.g. USD billion, USD, %, or null>",
  "reasoning": "<step-by-step reasoning>"
}

Rules:
1. Guidance is a forward-looking statement by the company about a financial metric for a future period
   (revenue, margins, expenses, EPS, cash flow, tax rate, ...). Reported results are NOT guidance.
2. NOT guidance: historical results, bookings, backlog, pipeline or order commentary, supply or purchase
   commitments, product launches, customer wins, market-size claims, and accounting footnotes.
3. "raised" / "lowered" / "maintained" ONLY when the SAME metric and the SAME period were guided before and
   the passage (or the PRIOR CONTEXT) shows the comparison: "raises", "now expects", "increases its outlook",
   "lowers", "reaffirms", "maintains", "unchanged".
4. "initiated" when the company gives guidance for a period with no earlier guidance for that metric and
   period - e.g. a next-quarter outlook ("Revenue for the fourth quarter is expected to be $130.0 billion").
5. "none" if there is no forward-looking guidance in the passage.
6. Report ONE guidance item: the most important one (revenue first). Copy its sentence verbatim as
   supporting_quote. low/high are numbers in the stated unit; for "X plus or minus Y%" give X*(1-Y/100) and
   X*(1+Y/100); for a single value give low = high.
7. Be conservative: if unsure whether a statement is guidance at all, prefer "none"."""

_JSON_REMINDER = """
Always emit a complete JSON object. Close every opening brace and bracket.
Do not truncate. Do not wrap the JSON in markdown. End with a final closing brace.
"""

_JSON_REPAIR_USER = (
    "Your previous reply was incomplete or invalid JSON. "
    "Output the complete JSON object only, with all closing braces."
)

_COT_USER_TEMPLATE = """Analyse the following earnings release passage for guidance signals.

{few_shot_section}
{temporal_context_section}

Passage to analyse:
{chunk_text}
END PASSAGE

Think step by step:
1. Is this statement forward-looking or backward-looking?
2. Is it an explicit change, an explicit reaffirmation of prior guidance, or neither?
3. Was the same metric and period guided before (explicit comparison words, or the PRIOR CONTEXT)? If not, it is "initiated".
4. If there is no guidance at all (historical results, bookings, commitments, product news), direction is "none".
5. Which metric, period and numbers (low, high, unit) does it state?
6. What is the direction (raised/lowered/maintained/initiated/none) and your confidence?

Respond with JSON only."""

_VERIFICATION_TEMPLATE = """You previously analysed an earnings release passage and extracted:
- Direction: {direction}
- Confidence: {confidence}
- Supporting quote: "{supporting_quote}"
- Reasoning: {reasoning}

Re-read the original passage below and critically evaluate your extraction.

Original passage:
{chunk_text}
END PASSAGE

Does your extraction hold? Could it be interpreted differently? Is it really forward-looking guidance
(not results, bookings or commitments)?
Respond with JSON:
{{
  "verdict": "CONFIRM" | "REVISE" | "REJECT",
  "direction": "raised" | "lowered" | "maintained" | "initiated" | "none",
  "confidence": <float>,
  "reasoning": "<why you confirm/revise/reject>"
}}"""


def _build_few_shot_section(chunk_text: str) -> str:
    try:
        exemplars = retrieve_exemplars(chunk_text, n_results=3)
    except Exception:
        logger.debug("Exemplar retrieval failed, proceeding without few-shot")
        return ""

    if not exemplars:
        return ""

    lines = ["Few-shot examples:"]
    for i, ex in enumerate(exemplars, 1):
        meta = ex["metadata"]
        lines.append(f"\nExample {i}:")
        lines.append(f"Passage: {ex['text'][:300]}...")
        has_guidance = meta.get("direction") not in (None, "none") and not meta.get("is_negative")
        lines.append(f"Contains guidance: {'yes' if has_guidance else 'no'}")
        lines.append(f"Notes: {meta.get('reasoning_trace', 'N/A')[:300]}")
    lines.append("END EXAMPLES\n")
    return "\n".join(lines)


def _build_temporal_context(
    chunk_text: str,
    ticker: str,
    transcript_date: str | None = None,
) -> str:
    date_range = None
    if transcript_date:
        try:
            from datetime import date, timedelta

            end = date.fromisoformat(transcript_date[:10]) - timedelta(days=1)
            start = end - timedelta(days=140)
            date_range = (str(start), str(end))
        except ValueError:
            date_range = None
    try:
        prior = query_similar(
            chunk_text,
            n_results=3,
            ticker=ticker,
            date_range=date_range,
        )
    except Exception:
        logger.debug("Temporal retrieval failed, proceeding without context")
        return ""

    if not prior:
        return ""

    lines = ["Prior quarter context:"]
    for i, p in enumerate(prior, 1):
        meta = p["metadata"]
        lines.append(f"\nPrior {i} (date: {meta.get('transcript_date', 'N/A')}):")
        lines.append(p["text"][:300])
    lines.append("END PRIOR CONTEXT\n")
    return "\n".join(lines)


def _needs_json_reminder(model: str) -> bool:
    name = (model or "").lower()
    return "mistral" in name or "qwen" in name


def _system_prompt(model: str) -> str:
    if _needs_json_reminder(model):
        return _SYSTEM_PROMPT + _JSON_REMINDER
    return _SYSTEM_PROMPT


def _looks_truncated(raw: str) -> bool:
    if not raw:
        return True
    return raw.count("{") != raw.count("}")


def encode_provenance(payload: dict[str, Any]) -> str:
    blob = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return base64.b64encode(gzip.compress(blob)).decode("ascii")


def _chat_once(
    model_name: str,
    messages: list[dict],
    temperature: float,
    purpose: str = "extraction",
    ticker: str | None = None,
    json_mode: bool = False,
) -> str:
    return llm_chat(messages, model=model_name, temperature=temperature, purpose=purpose, ticker=ticker,
                    json_mode=json_mode).content


def _call_llm(
    messages: list[dict],
    temperature: float = 0.0,
    model: str | None = None,
    *,
    purpose: str = "extraction",
    ticker: str | None = None,
    json_mode: bool = False,
) -> tuple[str, int]:
    """Return (content, retry_count). Retries malformed JSON up to llm_json_max_retries."""
    model_name = model or settings.llm_model
    last = ""
    retries = 0
    max_retries = settings.llm_json_max_retries
    delay = settings.llm_json_retry_base_delay

    for attempt in range(max_retries + 1):
        temp = temperature if attempt == 0 else 0.0
        try:
            call_purpose = purpose if attempt == 0 else f"{purpose}_retry"
            last = _chat_once(model_name, messages, temp, purpose=call_purpose, ticker=ticker, json_mode=json_mode)
        except Exception as exc:
            logger.warning("LLM call failed (attempt %d): %s", attempt, exc)
            last = ""
        parsed = _parse_llm_json(last) if last else {}
        truncated = _looks_truncated(last)
        parse_failed = parsed.get("reasoning") == "Parse error" or not last
        if last and not truncated and not parse_failed:
            return last, retries
        if attempt < max_retries:
            retries += 1
            if truncated and last:
                messages = messages + [
                    {"role": "assistant", "content": last},
                    {"role": "user", "content": _JSON_REPAIR_USER},
                ]
            time.sleep(delay * (2 ** attempt))
    return last, retries


_call_ollama = _call_llm  # backward-compatible name


def _parse_llm_json(raw: str) -> dict[str, Any]:
    raw = raw.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    import re
    match = re.search(r"```(?:json)?\s*\n?(.*?)\n?\s*```", raw, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    start = raw.find("{")
    end = raw.rfind("}") + 1
    if start >= 0 and end > start:
        try:
            return json.loads(raw[start:end])
        except json.JSONDecodeError:
            pass

    logger.warning("Could not parse LLM JSON output: %s", raw[:200])
    return {"direction": "none", "confidence": 0.0, "supporting_quote": "", "reasoning": "Parse error"}


# Embedding + ChromaDB retrieval is CPU-bound and not guaranteed thread-safe; only
# the HTTP LLM calls run in parallel.
_RETRIEVAL_LOCK = threading.Lock()


def _build_context(chunk_text: str, ticker: str, transcript_date: str | None) -> tuple[str, str]:
    with _RETRIEVAL_LOCK:
        return (
            _build_few_shot_section(chunk_text),
            _build_temporal_context(chunk_text, ticker, transcript_date=transcript_date),
        )


def _single_extraction(
    chunk_text: str,
    ticker: str,
    temperature: float,
    model: str | None = None,
    transcript_date: str | None = None,
    context: tuple[str, str] | None = None,
) -> dict[str, Any]:
    model_name = model or settings.llm_model
    few_shot, temporal = context if context is not None else _build_context(chunk_text, ticker, transcript_date)
    system = _system_prompt(model_name)

    user_msg = _COT_USER_TEMPLATE.format(
        few_shot_section=few_shot,
        temporal_context_section=temporal,
        chunk_text=chunk_text,
    )

    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user_msg},
    ]

    raw_output, retries = _call_llm(
        messages, temperature=temperature, model=model_name, purpose="extraction", ticker=ticker
    )
    result = _parse_llm_json(raw_output)
    result["llm_model"] = model_name
    result["retry_count"] = retries
    result["raw_llm_output"] = raw_output
    result["provenance"] = encode_provenance({
        "system_prompt": system,
        "user_template": user_msg,
        "few_shot": few_shot,
        "temporal_context": temporal,
        "chunk_text": chunk_text,
        "model": model_name,
        "temperature": temperature,
    })
    return result


def _self_consistency_decode(
    chunk_text: str,
    ticker: str,
    model: str | None = None,
    transcript_date: str | None = None,
) -> dict[str, Any]:
    model_name = model or settings.llm_model
    temps = settings.self_consistency_temps
    context = _build_context(chunk_text, ticker, transcript_date)  # same few-shot / prior context for every pass

    def _one(temp: float) -> dict[str, Any]:
        try:
            return _single_extraction(
                chunk_text, ticker, temp, model=model_name, transcript_date=transcript_date, context=context,
            )
        except Exception as exc:
            logger.error("Extraction pass at temp %.1f failed: %s", temp, exc)
            return {"direction": "none", "confidence": 0.0, "llm_model": model_name}

    if settings.llm_parallel_self_consistency and len(temps) > 1:
        with ThreadPoolExecutor(max_workers=len(temps), thread_name_prefix="ecis-sc") as pool:
            results = list(pool.map(_one, temps))  # order preserved
    else:
        results = [_one(t) for t in temps]

    directions = [r.get("direction", "none") for r in results]
    counter = Counter(directions)
    most_common, count = counter.most_common(1)[0]

    if count >= 2:
        winning_results = [r for r in results if r.get("direction") == most_common]
        best = max(winning_results, key=lambda r: r.get("confidence", 0.0))

        if count < len(temps):
            best["confidence"] = max(0.0, best.get("confidence", 0.0) - settings.confidence_agreement_threshold)

        out = dict(best)
        out["self_consistency_votes"] = [dict(r) for r in results]
        out["llm_model"] = model_name
        out["retry_count"] = sum(int(r.get("retry_count") or 0) for r in results)
        out["provenance"] = best.get("provenance")
        out["raw_llm_output"] = best.get("raw_llm_output")
        return out

    return {
        "direction": "none",
        "confidence": 0.0,
        "supporting_quote": "",
        "reasoning": "Self-consistency: all passes disagreed, abstaining",
        "self_consistency_votes": results,
        "llm_model": model_name,
    }


def _verify_extraction(
    chunk_text: str,
    extraction: dict[str, Any],
    model: str | None = None,
) -> dict[str, Any]:
    model_name = model or extraction.get("llm_model") or settings.llm_model
    if extraction.get("direction") == "none":
        extraction["verification_status"] = VerificationStatus.REJECTED.value
        extraction["llm_model"] = model_name
        return extraction

    prompt = _VERIFICATION_TEMPLATE.format(
        direction=extraction.get("direction", ""),
        confidence=extraction.get("confidence", 0.0),
        supporting_quote=extraction.get("supporting_quote", ""),
        reasoning=extraction.get("reasoning", ""),
        chunk_text=chunk_text,
    )

    messages = [
        {"role": "system", "content": _system_prompt(model_name)},
        {"role": "user", "content": prompt},
    ]

    try:
        raw, retries = _call_llm(messages, temperature=0.0, model=model_name, purpose="verification")
        verdict = _parse_llm_json(raw)
        extraction["retry_count"] = extraction.get("retry_count", 0) + retries
    except Exception as exc:
        logger.error("Verification call failed: %s", exc)
        extraction["verification_status"] = VerificationStatus.CONFIRMED.value
        extraction["llm_model"] = model_name
        return extraction

    action = verdict.get("verdict", "CONFIRM").upper()

    if action == "CONFIRM":
        extraction["verification_status"] = VerificationStatus.CONFIRMED.value
    elif action == "REVISE":
        extraction["direction"] = verdict.get("direction", extraction["direction"])
        extraction["confidence"] = verdict.get("confidence", extraction["confidence"])
        extraction["reasoning"] = (
            extraction.get("reasoning", "")
            + f"\n[REVISED] {verdict.get('reasoning', '')}"
        )
        extraction["verification_status"] = VerificationStatus.REVISED.value
    elif action == "REJECT":
        extraction["direction"] = "none"
        extraction["confidence"] = 0.0
        extraction["reasoning"] = (
            extraction.get("reasoning", "")
            + f"\n[REJECTED] {verdict.get('reasoning', '')}"
        )
        extraction["verification_status"] = VerificationStatus.REJECTED.value

    extraction["llm_model"] = model_name
    return extraction


def read_chunk(
    chunk_text: str,
    ticker: str,
    *,
    use_self_consistency: bool = True,
    use_verification: bool = True,
    model: str | None = None,
    transcript_date: str | None = None,
) -> dict[str, Any]:
    model_name = model or settings.llm_model

    if use_self_consistency:
        extraction = _self_consistency_decode(
            chunk_text, ticker, model=model_name, transcript_date=transcript_date,
        )
    else:
        extraction = _single_extraction(
            chunk_text, ticker, temperature=0.0, model=model_name, transcript_date=transcript_date,
        )

    if use_verification and extraction.get("direction") != "none":
        extraction = _verify_extraction(chunk_text, extraction, model=model_name)

    extraction["llm_model"] = model_name
    return extraction


def read_chunks(
    chunks: list[dict[str, Any]],
    ticker: str,
    *,
    use_self_consistency: bool = True,
    use_verification: bool = True,
    model: str | None = None,
    normalizer_for=None,
) -> list[dict[str, Any]]:
    """Run the LLM over chunks concurrently.

    With ``normalizer_for(chunk) -> normalize`` (guidance-item mode) each result holds
    a list of items; without it, the legacy single-direction extraction is used.
    """
    model_name = model or settings.llm_model

    def _one(chunk: dict[str, Any]) -> dict[str, Any]:
        try:
            if normalizer_for is not None:
                result = read_chunk_items(
                    chunk["text"], ticker, normalizer_for(chunk), model=model_name,
                    transcript_date=chunk.get("transcript_date"), use_verification=use_verification,
                )
                result["chunk_index"] = chunk.get("chunk_index", 0)
                return result
            result = read_chunk(
                chunk["text"],
                ticker,
                use_self_consistency=use_self_consistency,
                use_verification=use_verification,
                model=model_name,
                transcript_date=chunk.get("transcript_date"),
            )
            result["chunk_index"] = chunk.get("chunk_index", 0)
            result["llm_model"] = model_name
            return result
        except Exception as exc:
            logger.error("LLM extraction failed for chunk %s: %s", chunk.get("chunk_index"), exc)
            return {
                "chunk_index": chunk.get("chunk_index", 0),
                "direction": "none",
                "confidence": 0.0,
                "reasoning": f"Error: {exc}",
                "verification_status": "rejected",
                "llm_model": model_name,
            }

    workers = max(1, int(settings.llm_chunk_concurrency))
    if workers == 1 or len(chunks) <= 1:
        results = [_one(c) for c in chunks]
    else:
        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="ecis-chunk") as pool:
            results = list(pool.map(_one, chunks))  # order preserved
    return results



# =============================================================================
# Guidance-item extraction (D15/D16): the LLM lists items; direction is computed
# in code (extraction/guidance_items.py). The LLM never chooses raised/lowered/
# maintained/initiated — it only records explicit wording as stated_direction.
# =============================================================================

_ITEMS_SYSTEM_PROMPT = """You extract forward-looking financial guidance from company earnings releases.

Respond with one compact JSON object only:
{"items":[{"q":"...","m":"...","p":"...","lo":0,"hi":0,"u":"...","pm":"...","sd":"..."}]}

Keys (omit "pm" and "sd" when they do not apply):
  q   first 12 words of the sentence or table row that states the value, copied verbatim
  m   metric: revenue | revenue_growth | gross_margin | operating_margin | operating_expenses | eps |
      free_cash_flow | operating_cash_flow | tax_rate | other_income | capex | subscription_and_support_revenue | other
  p   the period exactly as written, e.g. "fourth quarter of fiscal 2027", "Q3 FY27", "full year FY27"
  lo  low value, hi  high value: plain numbers copied from the text (never arithmetic); a single value gives lo = hi
  u   unit: USD billion | USD million | USD | % | other
  pm  for "X plus or minus Y": lo = hi = X and pm = Y as written, e.g. "2%" or "50 basis points"
  sd  only if the quote says so explicitly: "raised" (raises/increases), "lowered" (lowers/reduces/cuts),
      "maintained" (maintains/reaffirms/reiterates)

Rules:
1. An item is the company's expected value of a financial metric for a future period. Do NOT include reported
   results, bookings, backlog, commitments, product or customer news, market-size claims, definitions or footnotes.
2. One item per metric and period and per stated value. If a sentence gives several values ("$11.0 billion and
   $10.7 billion, respectively"), give one item per value.
3. If the passage contains no guidance, return {"items":[]}."""

_ITEMS_USER_TEMPLATE = """{few_shot_section}
{temporal_context_section}

Passage:
{chunk_text}
END PASSAGE

List the guidance items. Respond with JSON only."""

_ITEMS_VERIFICATION_TEMPLATE = """Here is a passage from an earnings release and items extracted from it.

Passage:
{chunk_text}
END PASSAGE

Extracted items (JSON):
{items_json}

Keys: q quote, m metric, p period, lo/hi values, u unit. Check each item against the passage only:
- "keep" if its quote is in the passage, it is a forward-looking statement by the company about a future
  period, and m, p, lo, hi and u match the passage;
- "fix" if it is guidance but a field is wrong (give corrected fields using the same short keys);
- "drop" if it is not guidance or is not in the passage.
Respond with compact JSON (index is 0-based, omit "fields" unless fixing):
{{"checks":[{{"i":0,"a":"keep"}},{{"i":1,"a":"fix","fields":{{"lo":1.0}}}},{{"i":2,"a":"drop"}}]}}"""


_SHORT_KEYS = {"q": "quote", "m": "metric", "p": "period_text", "lo": "low", "hi": "high", "u": "unit",
               "pm": "plus_minus", "sd": "stated_direction", "c": "confidence", "b": "basis"}


def _parse_items(raw: str) -> list[dict[str, Any]]:
    """Parse the compact item JSON (short keys); long keys are accepted too."""
    data = _parse_llm_json(raw) if raw else {}
    items = data.get("items") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return []
    out = []
    for it in items:
        if isinstance(it, dict):
            out.append({_SHORT_KEYS.get(k, k): v for k, v in it.items()})
    return out


def _items_pass(chunk_text: str, ticker: str, temperature: float, model_name: str,
                context: tuple[str, str]) -> tuple[list[dict[str, Any]], str, int]:
    few_shot, temporal = context
    system = _ITEMS_SYSTEM_PROMPT + (_JSON_REMINDER if _needs_json_reminder(model_name) else "")
    user = _ITEMS_USER_TEMPLATE.format(few_shot_section=few_shot, temporal_context_section=temporal,
                                       chunk_text=chunk_text)
    raw, retries = _call_llm([{"role": "system", "content": system}, {"role": "user", "content": user}],
                             temperature=temperature, model=model_name, purpose="extraction", ticker=ticker,
                             json_mode=True)
    return _parse_items(raw), raw, retries


_TABLE_ROW = re.compile(r"^[^:\n]{1,120}(?: \| [^:\n]*)*: \S|.+ \| .+")


def split_for_llm(text: str, max_rows: int | None = None) -> list[str]:
    """Split chunk text into parts with at most ``max_rows`` table rows each (D21).

    Prose lines stay with the rows that follow them; table header lines are repeated
    at the start of each continuation so every part keeps its column context.
    """
    max_rows = max_rows or settings.llm_max_table_rows_per_call
    lines = text.split("\n")
    def _row(l: str) -> bool:
        l = l.strip()
        return bool(_TABLE_ROW.match(l)) and bool(re.search(r"\$\s?\d|\d\s?%|\d+\.\d+|\d{1,3}(?:,\d{3})+", l))

    if sum(1 for l in lines if _row(l)) <= max_rows:
        return [text]
    parts, cur, rows, header = [], [], 0, []
    for line in lines:
        s_ = line.strip()
        is_row = _row(s_)
        if " | " in s_ and not re.search(r"\$\s?\d|\d\s?%", s_):
            header = [line]                      # header row: remember for continuations
        if is_row and rows >= max_rows:
            parts.append("\n".join(cur))
            cur, rows = list(header), 0
        cur.append(line)
        rows += 1 if is_row else 0
    if any(x.strip() for x in cur):
        parts.append("\n".join(cur))
    return parts


def read_chunk_items(
    chunk_text: str,
    ticker: str,
    normalize,
    *,
    model: str | None = None,
    transcript_date: str | None = None,
    use_verification: bool = True,
) -> dict[str, Any]:
    """Extract guidance items with self-consistency and neutral verification.

    ``normalize(raw_item) -> (item | None, reason | None)`` comes from the caller
    (fiscal calendar, filing date, chunk text). Returns
    {"items", "rejected_items", "direction", "self_consistency_votes", ...};
    "direction" is "guidance" when items survive, else "none" (used by the gate).
    """
    from ecis.extraction.guidance_items import consensus

    model_name = model or settings.llm_model
    temps = settings.self_consistency_temps
    context = _build_context(chunk_text, ticker, transcript_date)

    parts = split_for_llm(chunk_text)

    def _one(job: tuple[float, str]):
        temp, part = job
        try:
            return _items_pass(part, ticker, temp, model_name, context)
        except Exception as exc:
            logger.error("Item extraction pass at temp %.1f failed: %s", temp, exc)
            return [], "", 0

    jobs = [(t, part) for t in temps for part in parts]
    if settings.llm_parallel_self_consistency and len(jobs) > 1:
        with ThreadPoolExecutor(max_workers=min(len(jobs), max(len(temps), 3)), thread_name_prefix="ecis-sc") as pool:
            results = list(pool.map(_one, jobs))
    else:
        results = [_one(j) for j in jobs]
    # one pass per temperature = the items from all parts at that temperature
    passes = []
    for ti, _ in enumerate(temps):
        chunk_results = results[ti * len(parts):(ti + 1) * len(parts)]
        passes.append(([it for r in chunk_results for it in r[0]],
                       next((r[1] for r in chunk_results if r[1]), ""), sum(r[2] for r in chunk_results)))

    rejected: list[dict[str, Any]] = []
    normalized_passes: list[list[dict[str, Any]]] = []
    for raw_items, _, _ in passes:
        good = []
        for raw in raw_items:
            got, reason = normalize(raw)
            got = got if isinstance(got, list) else ([got] if got else [])
            if got:
                good.extend(got)
            else:
                rejected.append({"reason": reason, "quote": str(raw.get("quote", ""))[:160],
                                 "period_text": raw.get("period_text"), "metric": raw.get("metric")})
        normalized_passes.append(good)
    items = consensus(normalized_passes)
    verification_status = None

    if use_verification and items:
        payload = [{"q": it["quote"][:200], "m": it["metric"], "p": it["period"], "lo": it["low"], "hi": it["high"],
                    "u": it["unit"]} for it in items]
        prompt = _ITEMS_VERIFICATION_TEMPLATE.format(chunk_text=chunk_text, items_json=json.dumps(payload, indent=1))
        try:
            raw, _ = _call_llm([{"role": "system", "content": "You check extracted data against a source text. JSON only."},
                                {"role": "user", "content": prompt}], temperature=0.0, model=model_name,
                               purpose="verification", ticker=ticker, json_mode=True)
            checks = (_parse_llm_json(raw) or {}).get("checks") or []
        except Exception as exc:
            logger.warning("Item verification failed: %s", exc)
            checks = []
        by_index = {}
        for c in checks:
            if not isinstance(c, dict):
                continue
            idx_raw = c.get("i", c.get("index"))
            if str(idx_raw).lstrip("-").isdigit():
                c = {"action": c.get("a", c.get("action", "keep")), "reason": c.get("r", c.get("reason")),
                     "fields": {_SHORT_KEYS.get(k, k): v for k, v in (c.get("fields") or {}).items()}}
                by_index[int(idx_raw)] = c
        kept = []
        for idx, it in enumerate(items):
            check = by_index.get(idx) or by_index.get(idx + 1 if 0 not in by_index and idx + 1 in by_index else -99) or {}
            action = str(check.get("action", "keep")).lower()
            if action == "drop":
                rejected.append({"reason": "verification_drop", "quote": it["quote"][:160], "detail": check.get("reason")})
                continue
            if action == "fix" and isinstance(check.get("fields"), dict):
                merged = {**{k: it.get(k) for k in ("quote", "metric", "basis", "low", "high", "unit",
                                                    "stated_direction", "confidence")},
                          "period_text": it["period"], **check["fields"]}
                fixed, reason = normalize(merged)
                fixed = fixed if isinstance(fixed, list) else ([fixed] if fixed else [])
                if not fixed:
                    rejected.append({"reason": f"verification_fix_{reason}", "quote": it["quote"][:160]})
                    continue
                for f in fixed:
                    f["votes"], f["confidence"], f["verified"] = it.get("votes"), it["confidence"], "fixed"
                kept.extend(fixed)
                continue
            it["verified"] = "kept" if check else "unchecked"
            kept.append(it)
        items = kept
        verification_status = "confirmed" if items else "rejected"

    best_raw = next((raw for _, raw, _ in passes if raw), "")
    return {
        "items": items,
        "rejected_items": rejected,
        "direction": "guidance" if items else "none",
        "verification_status": verification_status,
        "self_consistency_votes": [{"temperature": t, "n_items": len(p)} for t, p in zip(temps, normalized_passes)],
        "llm_parts": len(parts),
        "llm_model": model_name,
        "retry_count": sum(r for _, _, r in passes),
        "raw_llm_output": best_raw,
        "provenance": encode_provenance({
            "system_prompt": _ITEMS_SYSTEM_PROMPT, "few_shot": context[0], "temporal_context": context[1],
            "chunk_text": chunk_text, "model": model_name, "temperatures": temps,
        }),
    }
