"""Every lesson 'See it' spec has a real diagram with matching shape."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "ui"))

from education import content_mvp, content_mvp2  # noqa: E402
from education.diagrams import DIAGRAMS, build_figure  # noqa: E402


def _all_visualizations():
    for content in (content_mvp, content_mvp2):
        for module in content.MODULES:
            for lesson in module["lessons"]:
                yield lesson["id"], lesson["visualization"]


def test_every_lesson_visualization_has_a_diagram():
    missing = [lid for lid, viz in _all_visualizations()
               if viz["title"] not in DIAGRAMS]
    assert missing == []


def test_no_orphan_diagrams():
    titles = {viz["title"] for _, viz in _all_visualizations()}
    assert set(DIAGRAMS) <= titles


def test_diagram_specs_are_well_formed():
    for title, spec in DIAGRAMS.items():
        kind = spec["kind"]
        if kind == "bar":
            assert len(spec["labels"]) == len(spec["values"]), title
            assert all(v >= 0 for v in spec["values"]), title
        elif kind == "stacked":
            for name, values in spec["segments"]:
                assert len(values) == len(spec["categories"]), (title, name)
        elif kind == "line":
            for name, values in spec["series"]:
                assert len(values) == len(spec["x"]), (title, name)
        elif kind == "scale":
            assert spec["lo"] < spec["hi"], title
            for value, _ in spec["markers"]:
                assert spec["lo"] <= value <= spec["hi"], title
        elif kind == "boxes":
            assert spec["boxes"], title
        elif kind == "table":
            for row in spec["rows"]:
                assert len(row) == len(spec["columns"]), title
        else:
            raise AssertionError(f"{title}: unknown kind {kind}")


def test_chart_diagrams_build_figures():
    for title, spec in DIAGRAMS.items():
        if spec["kind"] in ("boxes", "table"):
            continue
        fig = build_figure(spec)
        assert fig is not None and len(fig.data) >= 1, title
        assert fig.layout.height <= 320, title  # phone fit


def test_phone_layout_no_clipping_or_overlap():
    """Phone render pins (390px screenshots, Dec 25 2026): outside bar
    labels clipped at the top, the wrapping legend overlapped stacked
    bars, inside labels rotated vertical, scale marker labels collided."""
    for title, spec in DIAGRAMS.items():
        if spec["kind"] in ("boxes", "table"):
            continue
        fig = build_figure(spec)
        entries = sum(1 for tr in fig.data
                      if tr.showlegend is not False and tr.name)
        if entries > 2:  # legend wraps to 2+ rows on a phone
            assert fig.layout.margin.t >= 56, title
        if spec["kind"] == "bar":
            assert fig.layout.yaxis.range[1] > max(spec["values"]), title
        if spec["kind"] == "stacked":
            totals = [sum(vals[i] for _, vals in spec["segments"])
                      for i in range(len(spec["categories"]))]
            assert fig.layout.yaxis.range[1] > max(totals), title
            assert all(tr.textangle == 0 for tr in fig.data), title
        if spec["kind"] == "scale":
            positions = [tr.textposition for tr in fig.data
                         if getattr(tr, "mode", None) == "markers+text"]
            assert all(not tr.showlegend for tr in fig.data
                       if getattr(tr, "mode", None) == "markers+text"), title
            assert positions == [
                "top center" if i % 2 == 0 else "bottom center"
                for i in range(len(positions))], title
