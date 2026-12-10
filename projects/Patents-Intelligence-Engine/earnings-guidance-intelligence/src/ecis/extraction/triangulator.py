"""Multi-reader signal triangulation with dynamic weighting."""

from __future__ import annotations

import json
import logging
from collections import Counter
from datetime import date, datetime
from typing import Any

from ecis.config.settings import settings
from ecis.db.init_db import get_connection
from ecis.extraction.chunk_quality import score_chunk
from ecis.extraction.keyword_density import density_from_keyword_result, density_multiplier
from ecis.extraction.speaker_roles import classify_speaker, speaker_weight
from ecis.schemas.signal import (
    GuidanceDirection,
    SectionLabel,
    SignalRecord,
    SourceMethod,
)

logger = logging.getLogger(__name__)


def _load_weights() -> dict[str, float]:
    """Load current reader weights from SQLite (or use defaults)."""
    try:
        conn = get_connection("agents")
        rows = conn.execute("SELECT reader_name, weight FROM reader_weights").fetchall()
        conn.close()
        if rows:
            return {r["reader_name"]: r["weight"] for r in rows}
    except Exception:
        pass

    return {
        "keyword": settings.weight_keyword,
        "finbert": settings.weight_finbert,
        "llm": settings.weight_llm,
        "agreement": settings.weight_agreement,
    }


def _dir(value: Any) -> str | None:
    if value is None:
        return None
    return getattr(value, "value", value)


def signal_evidence_ok(
    keyword_result: dict[str, Any] | None,
    finbert_result: dict[str, Any] | None,
    llm_result: dict[str, Any] | None,
) -> bool:
    """Minimum evidence before a chunk may become a signal (D11).

    - If the LLM ran: it must have found guidance (direction not "none") and
      verification must not have rejected it. An LLM "none" always wins — no
      signal, whatever keyword/FinBERT said.
    - If the LLM did not run: keyword and FinBERT must agree on direction and
      FinBERT confidence must be >= SIGNAL_FASTPASS_MIN_CONF.
    """
    if llm_result is not None:
        direction = _dir(llm_result.get("direction"))
        if direction in (None, "", "none"):
            return False
        return llm_result.get("verification_status") != "rejected"
    kw_dir = _dir((keyword_result or {}).get("direction")) if (keyword_result or {}).get("matched") else None
    fb_dir = _dir((finbert_result or {}).get("direction"))
    fb_conf = float((finbert_result or {}).get("confidence") or 0.0)
    return bool(kw_dir) and kw_dir == fb_dir and fb_conf >= settings.signal_fastpass_min_conf


def triangulate_chunk(
    chunk: dict[str, Any],
    keyword_result: dict[str, Any] | None,
    finbert_result: dict[str, Any] | None,
    llm_result: dict[str, Any] | None,
    ner_result: dict[str, Any] | None = None,
) -> SignalRecord | None:
    """Combine reader outputs for a single chunk into a unified signal.

    Returns None if no reader detected a signal, or if the evidence gate fails.
    """
    if not signal_evidence_ok(keyword_result, finbert_result, llm_result):
        return None
    weights = _load_weights()
    votes: list[tuple[str, float]] = []  # (direction, weighted_confidence)

    if keyword_result and keyword_result.get("matched"):
        direction = keyword_result["direction"]
        conf = keyword_result.get("confidence", 1.0) * weights.get("keyword", 0.15)
        votes.append((direction, conf))

    if finbert_result and finbert_result.get("direction"):
        direction = finbert_result["direction"]
        if isinstance(direction, GuidanceDirection):
            direction = direction.value
        conf = finbert_result.get("confidence", 0.0) * weights.get("finbert", 0.20)
        votes.append((direction, conf))

    if llm_result and llm_result.get("direction") not in (None, "none"):
        direction = llm_result["direction"]
        llm_w = settings.llm_weight_for(llm_result.get("llm_model"), weights)
        conf = llm_result.get("confidence", 0.0) * llm_w
        votes.append((direction, conf))

    if not votes:
        return None

    direction_scores: dict[str, float] = {}
    for direction, conf in votes:
        direction_scores[direction] = direction_scores.get(direction, 0.0) + conf

    directions = [v[0] for v in votes]
    direction_counter = Counter(directions)
    best_direction = max(direction_scores, key=direction_scores.get)

    if direction_counter[best_direction] == len(votes) and len(votes) > 1:
        direction_scores[best_direction] += weights.get("agreement", 0.15)

    total_weight = sum(weights.get(k, 0.0) for k in ["keyword", "finbert", "llm", "agreement"])
    raw_confidence = min(direction_scores[best_direction] / total_weight, 1.0)

    ticker = chunk.get("ticker")
    from ecis.config.features import source_from_path, transcript_features_enabled

    source_file = chunk.get("source_file") or ""
    source_type = chunk.get("source_type") or (source_from_path(source_file, ticker) if source_file else None)
    if source_type is None or transcript_features_enabled(source_type):
        role = classify_speaker(chunk.get("speaker", ""), ticker=ticker)
        spk_w = speaker_weight(chunk.get("speaker", ""), role, ticker=ticker)
    else:
        role, spk_w = None, 1.0  # earnings release: no speakers, neutral weight
    quality = score_chunk(chunk)
    quality_score = quality["chunk_quality"]
    section = chunk.get("section_label", "prepared_remarks")
    section_w = (
        settings.section_weight_qa
        if section == "qa"
        else settings.section_weight_prepared
    )
    density = chunk.get("keyword_density")
    if density is None:
        density = density_from_keyword_result(chunk, keyword_result)
    density_w = density_multiplier(float(density), settings.keyword_density_floor)
    raw_confidence = min(
        raw_confidence * spk_w * quality_score * section_w * density_w,
        1.0,
    )

    # The quote is always a verbatim span of the chunk (see extraction/quotes.py).
    from ecis.extraction.quotes import ground_quote

    reasoning_trace = ""
    llm_quote = None
    if llm_result and llm_result.get("direction") == best_direction:
        llm_quote = llm_result.get("supporting_quote") or None
        reasoning_trace = llm_result.get("reasoning", "")
    kw_phrases = []
    if keyword_result and keyword_result.get("matched") and keyword_result.get("direction") == best_direction:
        kw_phrases = list(keyword_result.get("phrases") or [])
    supporting_quote = ground_quote(chunk.get("text", ""), llm_quote=llm_quote, keyword_phrases=kw_phrases)
    if not supporting_quote:
        return None
    # Negation is scoped to the quoted sentence(s) and the metric they discuss.
    from ecis.extraction.negation import negation_for_quote

    negation = negation_for_quote(chunk.get("text", ""), supporting_quote)

    # Numbers: parsed from the verbatim quote first; the LLM's fields fill gaps.
    from ecis.extraction.guidance_numbers import parse_guidance

    parsed = parse_guidance(supporting_quote)
    llm_fields = llm_result if (llm_result and _dir(llm_result.get("direction")) == best_direction) else {}

    def _num(v: Any) -> float | None:
        try:
            return None if v in (None, "", "null") else float(v)
        except (TypeError, ValueError):
            return None

    def _txt(v: Any) -> str | None:
        v = (str(v).strip() if v is not None else "")
        return None if v.lower() in ("", "null", "none") else v

    llm_metric = _txt(llm_fields.get("metric"))
    guidance_metric = (llm_metric.lower().replace(" ", "_") if llm_metric else None) or parsed["metric"]
    guidance_period = parsed["period"] or _txt(llm_fields.get("period"))
    if parsed["low"] is not None:
        value_low, value_high, value_unit = parsed["low"], parsed["high"], parsed["unit"] or None
    else:
        value_low, value_high = _num(llm_fields.get("low")), _num(llm_fields.get("high"))
        value_unit = _txt(llm_fields.get("unit"))
    regions = chunk.get("release_regions") or []
    release_region = next((r for r in ("outlook", "highlights", "lead") if r in regions), regions[0] if regions else None)

    llm_model = (llm_result.get("llm_model") if llm_result else None) or settings.llm_model
    source_url = chunk.get("source_url")
    if source_url is None and source_type == "edgar" and source_file:
        try:
            from ecis.ingestion.edgar_fetcher import source_url_for

            source_url = source_url_for(source_file)
        except Exception:
            source_url = None
    raw_confidence = round(raw_confidence, 4)
    low_confidence = raw_confidence < settings.min_scorecard_confidence

    from ecis.quality.lineage import build_lineage

    lineage = build_lineage(
        ticker=chunk.get("ticker", ""),
        source_file=chunk.get("source_file", ""),
        chunk_index=chunk.get("chunk_index", 0),
        category=chunk.get("category"),
        keyword=keyword_result,
        finbert=finbert_result,
        llm=llm_result,
        conflict=chunk.get("conflict"),
        weights={
            "reader": weights,
            "speaker": spk_w,
            "chunk_quality": quality_score,
            "section": section_w,
            "density": density_w,
        },
        dedup=chunk.get("dedup"),
    )

    try:
        signal = SignalRecord(
            ticker=chunk.get("ticker", "UNKNOWN"),
            direction=GuidanceDirection(best_direction),
            confidence_raw=raw_confidence,
            source_method=SourceMethod.TRIANGULATED,
            supporting_quote=supporting_quote,
            section_label=SectionLabel(chunk.get("section_label", "prepared_remarks")),
            speaker=chunk.get("speaker", ""),
            speaker_role=role,
            speaker_weight=spk_w,
            chunk_quality=quality_score,
            keyword_density=float(density),
            negation_flag=negation,
            transcript_date=date.fromisoformat(chunk.get("transcript_date", str(date.today()))),
            chunk_index=chunk.get("chunk_index", 0),
            character_offsets=(chunk.get("char_start", 0), max(chunk.get("char_end", 1), 1)),
            reasoning_trace=reasoning_trace or None,
            ner_entities=ner_result.get("entities") if ner_result else None,
            self_consistency_votes=llm_result.get("self_consistency_votes") if llm_result else None,
            verification_status=llm_result.get("verification_status") if llm_result else None,
            llm_model=llm_model,
            content_hash=chunk.get("content_hash"),
            retry_count=int((llm_result or {}).get("retry_count") or 0),
            provenance=(llm_result or {}).get("provenance"),
            lineage=lineage,
            raw_llm_output=(llm_result or {}).get("raw_llm_output"),
            low_confidence=low_confidence,
            source_type=source_type,
            source_file=source_file or None,
            source_url=source_url,
            guidance_metric=guidance_metric,
            guidance_period=guidance_period,
            value_low=value_low,
            value_high=value_high,
            value_unit=value_unit,
            release_region=release_region,
        )
    except Exception as exc:
        logger.error("Failed to create SignalRecord for chunk %s: %s", chunk.get("chunk_index"), exc)
        return None

    return signal


def log_signal(signal: SignalRecord) -> int:
    """Write a validated signal to the append-only decision log. Returns the signal_id."""
    conn = get_connection("signals")
    columns = {r[1] for r in conn.execute("PRAGMA table_info(signals)")}
    values: dict[str, Any] = {
        "ticker": signal.ticker,
        "direction": signal.direction.value,
        "confidence_raw": signal.confidence_raw,
        "confidence_calibrated": signal.confidence_calibrated,
        "source_method": signal.source_method.value,
        "supporting_quote": signal.supporting_quote,
        "section_label": signal.section_label.value,
        "speaker": signal.speaker,
        "speaker_role": signal.speaker_role,
        "speaker_weight": signal.speaker_weight,
        "chunk_quality": signal.chunk_quality,
        "trend": signal.trend,
        "transcript_date": str(signal.transcript_date),
        "chunk_index": signal.chunk_index,
        "char_start": signal.character_offsets[0],
        "char_end": signal.character_offsets[1],
        "reasoning_trace": signal.reasoning_trace,
        "ner_entities": json.dumps(signal.ner_entities) if signal.ner_entities else None,
        "self_consistency_votes": json.dumps(signal.self_consistency_votes) if signal.self_consistency_votes else None,
        "verification_status": signal.verification_status.value if signal.verification_status else None,
        "llm_model": signal.llm_model,
        "content_hash": signal.content_hash,
        "retry_count": signal.retry_count,
        "provenance": signal.provenance,
        "lineage": signal.lineage,
        "raw_llm_output": signal.raw_llm_output,
        "low_confidence": 1 if signal.low_confidence else 0,
        "decay_profile": signal.decay_profile,
        "keyword_density": signal.keyword_density,
        "negation_flag": 1 if signal.negation_flag else 0,
    }
    for field in ("source_type", "source_file", "source_url", "guidance_metric", "guidance_period",
                  "value_low", "value_high", "value_unit", "release_region", "guidance_basis",
                  "stated_direction", "prior_signal_id", "prior_value_low", "prior_value_high",
                  "prior_transcript_date", "midpoint_delta", "midpoint_delta_pct", "extraction_version",
                  "item_index", "period_source", "prior_match", "metric_source", "stated_delta",
                  "stated_delta_unit", "delta_check"):
        values[field] = getattr(signal, field)
    values["metric_conflict"] = 1 if signal.metric_conflict else 0
    values["direction_conflict"] = 1 if signal.direction_conflict else 0
    values["period_conflict"] = 1 if signal.period_conflict else 0
    values = {k: v for k, v in values.items() if k in columns}
    cols = ", ".join(values)
    marks = ", ".join("?" for _ in values)
    cursor = conn.execute(f"INSERT INTO signals ({cols}) VALUES ({marks})", list(values.values()))
    conn.commit()
    signal_id = cursor.lastrowid
    conn.close()
    logger.info("Logged signal %d: %s %s (conf=%.2f)", signal_id, signal.ticker, signal.direction.value, signal.confidence_raw)
    return signal_id


def signals_from_items(
    chunk: dict[str, Any],
    llm_result: dict[str, Any],
    keyword_result: dict[str, Any] | None = None,
    ner_result: dict[str, Any] | None = None,
    *,
    fetch_prior=None,
) -> list[SignalRecord]:
    """One signal per guidance item; direction is computed in code (guidance_items.resolve_direction).

    Confidence = item confidence (LLM confidence x share of self-consistency passes that
    found it) x chunk quality x keyword-density multiplier. A stated/computed direction
    disagreement is flagged (``direction_conflict``), not resolved.
    """
    from ecis.config.features import source_from_path
    from ecis.extraction.guidance_items import EXTRACTION_VERSION, resolve_direction
    from ecis.extraction.negation import negation_for_quote
    from ecis.quality.lineage import build_lineage

    items = [it for it in (llm_result.get("items") or []) if it.get("kind", "level") != "delta"]
    if not items:
        return []
    ticker = chunk.get("ticker", "UNKNOWN")
    text = chunk.get("text", "")
    filing_date = str(chunk.get("transcript_date") or date.today())
    source_file = chunk.get("source_file") or ""
    source_type = chunk.get("source_type") or (source_from_path(source_file, ticker) if source_file else None)
    source_url = chunk.get("source_url")
    if source_url is None and source_type == "edgar" and source_file:
        try:
            from ecis.ingestion.edgar_fetcher import source_url_for

            source_url = source_url_for(source_file)
        except Exception:
            source_url = None
    quality = score_chunk(chunk)["chunk_quality"]
    density = chunk.get("keyword_density")
    if density is None:
        density = density_from_keyword_result(chunk, keyword_result)
    density_w = density_multiplier(float(density), settings.keyword_density_floor)
    regions = chunk.get("release_regions") or []
    release_region = next((r for r in ("outlook", "highlights", "lead") if r in regions), regions[0] if regions else None)
    base = int(chunk.get("char_start", 0))

    out: list[SignalRecord] = []
    for i, it in enumerate(items):
        link = resolve_direction(ticker, it, filing_date, fetch_prior)
        conf = round(min(1.0, float(it.get("confidence", 0.5)) * quality * density_w), 4)
        lineage = build_lineage(
            ticker=ticker, source_file=source_file, chunk_index=chunk.get("chunk_index", 0),
            category=chunk.get("category"), keyword=keyword_result, finbert=None,
            llm={"item": {k: it.get(k) for k in ("metric", "basis", "period", "low", "high", "unit",
                                                    "stated_direction", "votes", "verified")},
                 "link": link, "model": llm_result.get("llm_model")},
            conflict=None, weights={"chunk_quality": quality, "density": density_w},
        )
        try:
            out.append(SignalRecord(
                ticker=ticker,
                direction=GuidanceDirection(link["direction"]),
                confidence_raw=conf,
                source_method=SourceMethod.LLM,
                supporting_quote=it["quote"],
                section_label=SectionLabel(chunk.get("section_label", "prepared_remarks")),
                speaker=chunk.get("speaker", ""),
                speaker_role=None,
                speaker_weight=1.0,
                chunk_quality=quality,
                keyword_density=float(density),
                negation_flag=negation_for_quote(text, it["quote"]),
                transcript_date=date.fromisoformat(filing_date[:10]),
                chunk_index=chunk.get("chunk_index", 0),
                character_offsets=(base + int(it.get("quote_start", 0)), max(base + int(it.get("quote_end", 1)), 1)),
                reasoning_trace=llm_result.get("reasoning"),
                ner_entities=ner_result.get("entities") if ner_result else None,
                self_consistency_votes=llm_result.get("self_consistency_votes"),
                verification_status=llm_result.get("verification_status"),
                llm_model=llm_result.get("llm_model") or settings.llm_model,
                content_hash=chunk.get("content_hash"),
                retry_count=int(llm_result.get("retry_count") or 0),
                provenance=llm_result.get("provenance"),
                lineage=lineage,
                raw_llm_output=llm_result.get("raw_llm_output"),
                low_confidence=conf < settings.min_scorecard_confidence,
                source_type=source_type,
                source_file=source_file or None,
                source_url=source_url,
                guidance_metric=it["metric"],
                guidance_period=it["period"],
                value_low=it["low"],
                value_high=it["high"],
                value_unit=it["unit"],
                release_region=release_region,
                guidance_basis=it.get("basis"),
                stated_direction=link["stated_direction"],
                direction_conflict=link["direction_conflict"],
                prior_signal_id=link["prior_signal_id"],
                prior_value_low=link["prior_value_low"],
                prior_value_high=link["prior_value_high"],
                prior_transcript_date=link["prior_transcript_date"],
                midpoint_delta=link["midpoint_delta"],
                midpoint_delta_pct=link["midpoint_delta_pct"],
                extraction_version=EXTRACTION_VERSION,
                item_index=i,
                period_source=it.get("period_source"),
                period_conflict=bool(it.get("period_conflict")),
                metric_source=it.get("metric_source"),
                metric_conflict=bool(it.get("metric_conflict")),
                prior_match=link.get("prior_match"),
            ))
        except Exception as exc:
            logger.error("Failed to create SignalRecord for item %d of chunk %s: %s", i, chunk.get("chunk_index"), exc)
    return out


def _item_identity(signal: SignalRecord) -> tuple:
    return (signal.ticker.upper(), signal.guidance_metric, signal.guidance_basis or "unspecified",
            signal.guidance_period, signal.value_low, signal.value_high, signal.value_unit, str(signal.transcript_date))


def add_signal_source(signal_id: int, signal: SignalRecord) -> None:
    conn = get_connection("signals")
    conn.execute(
        """INSERT INTO signal_sources (signal_id, transcript_date, source_file, source_url, chunk_index,
                                       char_start, char_end, supporting_quote)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (signal_id, str(signal.transcript_date), signal.source_file, signal.source_url, signal.chunk_index,
         signal.character_offsets[0], signal.character_offsets[1], signal.supporting_quote),
    )
    conn.commit()
    conn.close()


def log_or_merge_item(signal: SignalRecord) -> tuple[int, bool]:
    """Log a guidance-item signal, or merge it into an existing one (D27).

    Items with the same ticker, metric, basis, period, values and unit from the same
    filing date (press release vs CFO commentary, sentence vs table row) are one fact:
    the first becomes the signal, later ones are recorded as extra rows in
    ``signal_sources`` so every source quote is kept. Returns (signal_id, merged).
    """
    if not signal.extraction_version:
        return log_signal(signal), False
    conn = get_connection("signals")
    try:
        row = conn.execute(
            """SELECT signal_id FROM signals
               WHERE ticker = ? AND guidance_metric = ? AND COALESCE(guidance_basis, 'unspecified') = ?
                 AND guidance_period = ? AND value_low = ? AND value_high = ? AND COALESCE(value_unit, '') = COALESCE(?, '')
                 AND transcript_date = ? AND extraction_version = ?
               ORDER BY signal_id LIMIT 1""",
            (*_item_identity(signal), signal.extraction_version),
        ).fetchone()
    finally:
        conn.close()
    if row:
        add_signal_source(int(row["signal_id"]), signal)
        return int(row["signal_id"]), True
    signal_id = log_signal(signal)
    add_signal_source(signal_id, signal)
    return signal_id, False


def apply_stated_deltas(signals: list[SignalRecord], deltas: list[dict[str, Any]]) -> tuple[list[SignalRecord], int]:
    """Attach "raises/lowers ... by $X" statements to the level signal with the same metric
    and period (compatible basis) from the same document, and check them against the computed
    midpoint change (D31). Returns (signals, number of deltas that found no level signal)."""
    from ecis.extraction.guidance_items import _basis_compatible, delta_check

    out = list(signals)
    unattached = 0
    for d in deltas:
        idx = [i for i, s in enumerate(out)
               if s.guidance_metric == d["metric"] and s.guidance_period == d["period"]
               and _basis_compatible(s.guidance_basis, d.get("basis"))]
        if not idx:
            unattached += 1
            continue
        for i in idx:
            s = out[i]
            check = delta_check(d["delta"], d["unit"], s.midpoint_delta, s.value_unit)
            out[i] = s.model_copy(update={"stated_delta": d["delta"], "stated_delta_unit": d["unit"], "delta_check": check})
    return out, unattached
