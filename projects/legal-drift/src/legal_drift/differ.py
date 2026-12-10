"""Align clauses between two document versions and describe what changed.

Alignment is deterministic and needs no API calls:

1. **Identical content** (heading + body, ignoring the section number) is paired first.
2. Remaining clauses are paired by **word-level similarity**, with a bonus for keeping
   the same section key or heading. This pairs correctly even when an inserted section
   renumbers everything after it.
3. Whatever is left is **removed** (old only) or **added** (new only).

Pairs with different content are ``modified``. Pairs with identical content are
reported as ``moved`` only when their relative order changed; a pure renumbering
caused by an insertion elsewhere is not reported, because nothing in the clause changed.
"""

from __future__ import annotations

import bisect
from difflib import SequenceMatcher

from legal_drift.models import ChangeType, Clause, ClauseChange

MIN_SIMILARITY = 0.5  # pair two clauses with different keys at or above this
MIN_SIMILARITY_SAME_KEY = 0.3  # lower bar when they also share a section key
SAME_KEY_BONUS = 0.2
SAME_HEADING_BONUS = 0.1


def diff_clauses(old: list[Clause], new: list[Clause]) -> list[ClauseChange]:
    pairs = _align(old, new)
    matched_old = {o.position for o, _ in pairs}
    matched_new = {n.position for _, n in pairs}
    in_order = _in_order_pairs(pairs)

    changes: list[ClauseChange] = []
    for o, n in pairs:
        if _content(o) == _content(n):
            if (o.position, n.position) in in_order:
                continue  # unchanged, possibly renumbered
            changes.append(_change(ChangeType.MOVED, o, n, sort_key=n.position))
        else:
            changes.append(_change(ChangeType.MODIFIED, o, n, sort_key=n.position))

    # Place each removed clause right after the new counterpart of its nearest
    # preceding matched clause, so the report reads in document order.
    old_to_new = {o.position: n.position for o, n in pairs}
    for o in old:
        if o.position in matched_old:
            continue
        anchor = max((p for p in old_to_new if p < o.position), default=None)
        sort_key = (old_to_new[anchor] if anchor is not None else -1) + 0.5
        changes.append(_change(ChangeType.REMOVED, o, None, sort_key=sort_key))

    for n in new:
        if n.position not in matched_new:
            changes.append(_change(ChangeType.ADDED, None, n, sort_key=n.position))

    changes.sort(key=lambda c: c.sort_key)
    for i, c in enumerate(changes, start=1):
        c.change_id = f"c-{i:03d}"
    return changes


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a.split(), b.split(), autojunk=False).ratio()


def inline_diff(old: str, new: str) -> str:
    """Word-level diff: unchanged words as-is, ``[-removed-]`` and ``{+added+}``."""
    a, b = old.split(), new.split()
    out: list[str] = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            out.append(" ".join(a[i1:i2]))
            continue
        if tag in ("delete", "replace"):
            out.append("[-" + " ".join(a[i1:i2]) + "-]")
        if tag in ("insert", "replace"):
            out.append("{+" + " ".join(b[j1:j2]) + "+}")
    return " ".join(out)


# ------------------------------------------------------------------- internals


def _content(c: Clause) -> str:
    """What a clause says, independent of its number."""
    if c.heading and c.text != c.heading:
        return f"{c.heading}. {c.text}"
    return c.text


def _align(old: list[Clause], new: list[Clause]) -> list[tuple[Clause, Clause]]:
    pairs: list[tuple[Clause, Clause]] = []
    free_new = {n.position: n for n in new}

    # Pass 1: identical content, preferring the same key when there are duplicates.
    by_content: dict[str, list[Clause]] = {}
    for n in new:
        by_content.setdefault(_content(n), []).append(n)
    free_old: list[Clause] = []
    for o in old:
        candidates = [n for n in by_content.get(_content(o), []) if n.position in free_new]
        if not candidates:
            free_old.append(o)
            continue
        n = next((c for c in candidates if c.key == o.key), candidates[0])
        pairs.append((o, n))
        del free_new[n.position]

    # Pass 2: best-scoring similar pairs, greedily.
    scored: list[tuple[float, int, int]] = []
    for o in free_old:
        for n in free_new.values():
            same_key = o.key == n.key
            threshold = MIN_SIMILARITY_SAME_KEY if same_key else MIN_SIMILARITY
            sim = _similarity_if_above(_content(o), _content(n), threshold)
            if sim is None:
                continue
            same_heading = bool(o.heading and n.heading and o.heading.lower() == n.heading.lower())
            score = sim + SAME_KEY_BONUS * same_key + SAME_HEADING_BONUS * same_heading
            scored.append((score, o.position, n.position))

    old_by_pos = {o.position: o for o in old}
    used_old: set[int] = set()
    for _, op, np_ in sorted(scored, key=lambda s: (-s[0], s[1], s[2])):
        if op in used_old or np_ not in free_new:
            continue
        pairs.append((old_by_pos[op], free_new.pop(np_)))
        used_old.add(op)

    return sorted(pairs, key=lambda p: p[0].position)


def _similarity_if_above(a: str, b: str, threshold: float) -> float | None:
    sm = SequenceMatcher(None, a.split(), b.split(), autojunk=False)
    # Cheap upper bounds first; these skip most non-matching pairs.
    if sm.real_quick_ratio() < threshold or sm.quick_ratio() < threshold:
        return None
    ratio = sm.ratio()
    return ratio if ratio >= threshold else None


def _in_order_pairs(pairs: list[tuple[Clause, Clause]]) -> set[tuple[int, int]]:
    """Pairs on a longest increasing subsequence of new positions (by old position).

    Those kept their relative order; any matched pair outside it was moved.
    """
    seq = [(o.position, n.position) for o, n in sorted(pairs, key=lambda p: p[0].position)]
    tails: list[int] = []  # new positions
    tail_idx: list[int] = []  # index into seq for each tail
    prev = [-1] * len(seq)
    for i, (_, npos) in enumerate(seq):
        k = bisect.bisect_left(tails, npos)
        if k == len(tails):
            tails.append(npos)
            tail_idx.append(i)
        else:
            tails[k] = npos
            tail_idx[k] = i
        prev[i] = tail_idx[k - 1] if k > 0 else -1

    keep: set[tuple[int, int]] = set()
    i = tail_idx[-1] if tail_idx else -1
    while i != -1:
        keep.add(seq[i])
        i = prev[i]
    return keep


def _change(
    change_type: ChangeType, old: Clause | None, new: Clause | None, *, sort_key: float
) -> ClauseChange:
    change = ClauseChange(
        change_id="",
        change_type=change_type,
        old_section=old.label if old else None,
        new_section=new.label if new else None,
        old_text=old.text if old else None,
        new_text=new.text if new else None,
        sort_key=sort_key,
    )
    if old and new:
        change.similarity = round(similarity(_content(old), _content(new)), 3)
        if change_type is ChangeType.MODIFIED:
            change.inline_diff = inline_diff(_content(old), _content(new))
    return change
