"""Unit tests for ui/components/counterfactual_cards.py."""

from __future__ import annotations

import pathlib
import re
import sys

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ui.components.counterfactual_cards import (  # noqa: E402
    build_counterfactual_cards_html,
    format_delta_money,
    format_delta_pp,
    render_counterfactual_cards,
)

COMPONENT_PATH = REPO_ROOT / "ui" / "components" / "counterfactual_cards.py"


class _FakeStreamlit:
    def __init__(self) -> None:
        self.calls: list[tuple[str, bool]] = []

    def markdown(self, body: str, *, unsafe_allow_html: bool = False) -> None:
        self.calls.append((body, unsafe_allow_html))


def _body(markup: str) -> str:
    """Markup with the scoped <style> block removed, so class-name checks hit the DOM."""
    return re.sub(r"<style>.*?</style>", "", markup, flags=re.DOTALL)


def _card(**overrides: object) -> dict[str, object]:
    card: dict[str, object] = {
        "title": "Retire two years later",
        "delta": 120000.0,
        "delta_pp": 4.2,
    }
    card.update(overrides)
    return card


# --- number formatting -------------------------------------------------------


def test_format_delta_money_positive_negative_and_zero() -> None:
    assert format_delta_money(1234.0) == "+$1,234"
    assert format_delta_money(-98765.4) == "-$98,765"
    assert format_delta_money(0.0) == "$0"


def test_format_delta_money_masks_digits_but_keeps_sign() -> None:
    assert format_delta_money(1234.0, hide_amounts=True) == "+$•••"
    assert format_delta_money(-1234.0, hide_amounts=True) == "-$•••"
    assert format_delta_money(0.0, hide_amounts=True) == "$0"


def test_format_delta_pp_always_signed() -> None:
    assert format_delta_pp(2.44) == "+2.4 pp"
    assert format_delta_pp(-1.06) == "-1.1 pp"
    assert format_delta_pp(0.0) == "0.0 pp"


# --- direction and deltas ----------------------------------------------------


@pytest.mark.parametrize(
    ("delta", "delta_pp", "badge"),
    [
        (500.0, 3.0, "Better off"),
        (-500.0, -3.0, "Worse off"),
        (0.0, 0.0, "No change"),
    ],
)
def test_direction_label_matches_sign(delta: float, delta_pp: float, badge: str) -> None:
    markup = build_counterfactual_cards_html([_card(delta=delta, delta_pp=delta_pp)])
    assert badge in markup
    assert re.search(r"cfc-badge cfc-badge--(better|worse|same)", markup) is not None


def test_direction_uses_percentage_points_when_present() -> None:
    # Dollars improve but odds of success fall: the headline signal is the pp drop.
    markup = build_counterfactual_cards_html([_card(delta=5000.0, delta_pp=-2.5)])
    assert "Worse off" in markup
    assert "Better off" not in markup


def test_pp_delta_only_card_renders_without_dollar_row() -> None:
    markup = build_counterfactual_cards_html([{"title": "Save more", "delta_pp": 1.5}])
    assert "+1.5 pp" in markup
    assert "$" not in markup


def test_dollar_only_card_renders_without_pp_row() -> None:
    markup = build_counterfactual_cards_html([{"title": "Spend less", "delta": -2500.0}])
    assert "-$2,500" in markup
    assert "Success chance" not in markup


def test_card_without_numeric_signals_has_no_badge() -> None:
    markup = _body(build_counterfactual_cards_html([{"title": "Just a note"}]))
    assert "cfc-badge" not in markup
    assert "cfc-metrics" not in markup


def test_non_finite_and_boolean_values_are_ignored() -> None:
    markup = _body(
        build_counterfactual_cards_html(
            [{"title": "Bad numbers", "delta": float("nan"), "delta_pp": True}]
        )
    )
    assert "cfc-badge" not in markup
    assert "cfc-metrics" not in markup


def test_numeric_strings_are_accepted() -> None:
    markup = build_counterfactual_cards_html([{"title": "Strings", "delta": "1500"}])
    assert "+$1,500" in markup


# --- optional labels and description ----------------------------------------


def test_end_delta_label_defaults_and_overrides() -> None:
    default_markup = build_counterfactual_cards_html([_card()])
    assert "End balance change" in default_markup

    custom = build_counterfactual_cards_html([_card(end_delta_label="Legacy left")])
    assert "Legacy left" in custom


def test_description_optional() -> None:
    without = _body(build_counterfactual_cards_html([_card()]))
    assert "cfc-desc" not in without

    with_desc = build_counterfactual_cards_html([_card(description="Retire at 64 instead")])
    assert "Retire at 64 instead" in with_desc


# --- empty and malformed input ----------------------------------------------


def test_empty_list_renders_empty_message() -> None:
    markup = build_counterfactual_cards_html([])
    assert "No comparisons to show yet" in markup
    assert "<li" not in markup


def test_none_renders_empty_message() -> None:
    markup = build_counterfactual_cards_html(None, empty_message="Nothing here")
    assert "Nothing here" in markup


def test_entries_without_title_are_skipped() -> None:
    markup = build_counterfactual_cards_html([_card(), {"delta": 10.0}, "not-a-mapping"])
    assert markup.count('class="cfc-card"') == 1


# --- escaping ----------------------------------------------------------------


def test_html_is_escaped_everywhere() -> None:
    payload = '<script>alert("x")</script>'
    markup = build_counterfactual_cards_html(
        [
            _card(
                title=payload,
                description=payload,
                end_delta_label=payload,
            )
        ],
        title=payload,
        empty_message=payload,
    )
    assert "<script>" not in markup
    assert "&lt;script&gt;" in markup
    assert "alert(&quot;x&quot;)" in markup


def test_empty_message_is_escaped() -> None:
    markup = build_counterfactual_cards_html(None, empty_message="<b>none</b>")
    assert "<b>" not in markup
    assert "&lt;b&gt;" in markup


# --- hide amounts ------------------------------------------------------------


def test_hide_amounts_masks_dollars_but_keeps_percentage_points() -> None:
    markup = build_counterfactual_cards_html(
        [_card(delta=-42000.0, delta_pp=-3.1)], hide_amounts=True
    )
    assert "-$•••" in markup
    assert "-3.1 pp" in markup
    assert "42,000" not in markup
    assert "42000" not in markup
    assert "$-" not in markup


def test_hide_amounts_still_states_direction_in_words() -> None:
    markup = build_counterfactual_cards_html([_card()], hide_amounts=True)
    assert "Better off" in markup


# --- structure and accessibility --------------------------------------------


def test_structure_is_list_based_and_labelled() -> None:
    markup = build_counterfactual_cards_html([_card(), _card(title="Second")], title="Ideas")
    assert 'aria-label="Ideas"' in markup
    assert 'role="list"' in markup
    assert markup.count("<li") == 2
    assert '<h3 class="cfc-title">Ideas</h3>' in markup
    assert markup.count("<h4") == 2


def test_meaning_is_not_conveyed_by_color_alone() -> None:
    markup = build_counterfactual_cards_html([_card()])
    assert "Better off" in markup
    assert 'class="cfc-badge cfc-badge--better"' in markup


def test_component_css_is_scoped_and_responsive() -> None:
    markup = build_counterfactual_cards_html([_card()])
    assert markup.count("<style>") == 1
    assert "prefers-reduced-motion" in markup
    assert "@media (max-width: 480px)" in markup
    assert "min-height: 44px" in markup
    assert "overflow-wrap: anywhere" in markup


def test_source_lines_stay_within_100_chars() -> None:
    lines = COMPONENT_PATH.read_text(encoding="utf-8").splitlines()
    too_long = [f"{number}: {len(line)}" for number, line in enumerate(lines, 1) if len(line) > 100]
    assert too_long == []


# --- streamlit wrapper -------------------------------------------------------


def test_render_counterfactual_cards_uses_lazy_streamlit() -> None:
    fake = _FakeStreamlit()
    markup = render_counterfactual_cards([_card()], st_module=fake)
    assert fake.calls == [(markup, True)]
    assert "Retire two years later" in markup


def test_render_counterfactual_cards_forwards_options() -> None:
    fake = _FakeStreamlit()
    markup = render_counterfactual_cards(
        [_card(delta=1000.0)],
        hide_amounts=True,
        title="Choices",
        empty_message="None",
        st_module=fake,
    )
    assert 'aria-label="Choices"' in markup
    assert "+$•••" in markup
    assert "1,000" not in markup
