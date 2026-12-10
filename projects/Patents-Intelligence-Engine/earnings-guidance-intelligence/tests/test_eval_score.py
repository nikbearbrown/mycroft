"""Scoring rules for the test-set evaluation (no LLM, no databases)."""

from ecis.eval import score as S


def it(doc="d1", metric="revenue", basis="unspecified", period="Q4-FY2027", low=126.1, high=133.9, unit="USD billion", **kw):
    return S._item(doc, metric, basis, period, low, high, unit, direction=kw.pop("direction", "initiated"),
                   confidence=kw.pop("confidence", 0.9), **kw)


class TestValues:
    def test_tolerance_is_half_a_percent_after_unit_scaling(self):
        assert S._values_close(it(low=126.1, high=133.9), it(low=126.6, high=134.5))
        assert not S._values_close(it(low=126.1, high=133.9), it(low=127.0, high=133.9))
        assert S._values_close(it(low=1300, high=1300, unit="USD million"), it(low=1.3, high=1.3, unit="USD billion"))
        assert not S._values_close(it(low=5, high=5, unit="percent"), it(low=5, high=5, unit="USD"))

    def test_metric_aliases_normalise(self):
        assert S.norm_metric("Sales") == S.norm_metric("revenue") == "revenue"


class TestMatching:
    def test_levels(self):
        ref = [it()]
        assert len(S.match([it()], ref, "headline")) == 1
        assert len(S.match([it(basis="non_gaap")], ref, "headline")) == 1
        assert len(S.match([it(basis="non_gaap")], ref, "strict")) == 0
        assert len(S.match([it(metric="gross_margin")], ref, "headline")) == 0
        assert len(S.match([it(metric="gross_margin")], ref, "lenient")) == 1
        assert len(S.match([it(period="FY2027")], ref, "lenient")) == 0
        assert len(S.match([it(period="FY2027")], ref, "value")) == 1
        assert len(S.match([it(doc="d2")], ref, "value")) == 0

    def test_one_to_one_closest_first(self):
        ref = [it(low=100, high=100), it(low=100.3, high=100.3)]
        sys_ = [it(low=100.3, high=100.3)]
        pairs = S.match(sys_, ref, "headline")
        assert len(pairs) == 1 and pairs[0][1]["low"] == 100.3
        assert len(S.match([it(low=100, high=100)] * 1, [it(low=100, high=100)] * 2, "headline")) == 1

    def test_prf(self):
        assert S.prf(2, 4, 8) == {"precision": 0.5, "recall": 0.25, "f1": 2 * 0.5 * 0.25 / 0.75}
        assert S.prf(0, 3, 3)["f1"] == 0.0
        assert S.prf(0, 0, 3)["precision"] is None

    def test_bootstrap_is_seeded_and_brackets_the_point(self):
        comps = {f"d{i}": f"C{i % 4}" for i in range(8)}
        ref = [it(doc=f"d{i}", low=i + 1, high=i + 1) for i in range(8)]
        sys_ = [it(doc=f"d{i}", low=i + 1, high=i + 1) for i in range(0, 8, 2)] + [it(doc="d1", low=99, high=99)]
        a = S.bootstrap(sys_, ref, "headline", comps)
        b = S.bootstrap(sys_, ref, "headline", comps)
        assert a == b
        assert a["matched"] == 4 and a["recall"] == 0.5 and a["precision"] == 0.8
        lo, hi = a["ci95"]["recall"]
        assert lo <= 0.5 <= hi


class TestDirectionAndFields:
    def test_direction_skips_unknown_reference(self):
        pairs = [(it(direction="raised"), it(direction="raised")), (it(direction="initiated"), it(direction="maintained")),
                 (it(direction="raised"), it(direction="unknown"))]
        d = S.direction_accuracy(pairs)
        assert d["n"] == 2 and d["correct"] == 1 and d["excluded_reference_unknown"] == 1
        assert d["confusion_reference_to_system"] == {"maintained→initiated": 1, "raised→raised": 1}

    def test_field_accuracy(self):
        pairs = [(it(), it()), (it(period="FY2027", basis="gaap"), it())]
        f = S.field_accuracy(pairs)
        assert f["n"] == 2 and f["period"] == 0.5 and f["basis"] == 0.5 and f["unit"] == 1.0 and f["metric"] == 1.0


class TestErrorCategories:
    def test_false_positive_categories(self):
        ref = [it()]
        assert S.categorise_false_positive(it(metric="sales_growth"), ref, [], set()) == "metric differs from reference"
        assert S.categorise_false_positive(it(period="FY2027"), ref, [], set()) == "period differs from reference"
        assert S.categorise_false_positive(it(low=1, high=2), ref, [], set()) == "same metric+period, different values"
        assert S.categorise_false_positive(it(metric="eps", period="FY2028", low=3, high=3), ref,
                                           [it(metric="eps", period="FY2028", low=3, high=3)], set()) == \
            "matches a reference item rejected by the checks"
        assert S.categorise_false_positive(it(metric="eps", period="FY2028", low=3, high=3), ref, [], set()) == "no reference counterpart"

    def test_miss_categories(self):
        r = it()
        assert S.categorise_miss(r, [it(metric="gross_margin")], {}) == "found with a different metric"
        assert S.categorise_miss(r, [it(period="FY2027")], {}) == "found with a different period"
        assert S.categorise_miss(r, [it(doc="d9")], {}) == "document produced no system items"
        assert S.categorise_miss(r, [it(doc="d1", metric="eps", period="FY2030", low=9, high=9)], {}) == \
            "routed to the LLM, no matching item extracted"
        info = {"d1": {"chunks": [{"chunk_index": 0, "text": "xx Revenue is expected to be $130 billion yy"}], "categories": {0: "D"}}}
        assert S.categorise_miss(it(quote="Revenue is expected to be $130 billion"), [], info) == "chunk not routed to the LLM"
