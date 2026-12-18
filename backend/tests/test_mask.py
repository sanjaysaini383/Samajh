import pytest

from app.pipeline.mask import apply_spans, find_spans, mask, token_counts, unmask

ROUND_TRIP = [
    "Mg + O2 → MgO",
    "2Mg + O2 → 2MgO",
    "Zn(s) + H2SO4(aq) → ZnSO4(aq) + H2(g)",
    "CaO(s) + H2O(l) → Ca(OH)2(aq)",
    "Na2SO4(aq) + BaCl2(aq) → BaSO4(s) + 2NaCl(aq)",
    "N2 + 3H2 → 2NH3",
    "N2(g) + 3H2(g) ⇌ 2NH3(g)",
    "2H2 + O2 -> 2H2O",
    "CuO + H2 → Cu + H2O",
    "Fe(s) + CuSO4(aq) → FeSO4(aq) + Cu(s)",
    "H2O",
    "CO2",
    "Ca(OH)2",
    "H2SO4",
    "NaCl",
    "KMnO4",
    "6.022 × 10^23",
    "6.022 x 10^23 mol-1",
    "9.8 m/s²",
    "100 m",
    "5 s",
    "20 m/s",
    "2 km",
    "50.0 kg",
    "28 g/mol",
    "44 g",
    "0.5 mol",
    "298 K",
    "25 °C",
    "1 atm",
    "v = u + at",
    "F = ma",
    "speed = distance / time",
    "s = ut + ½at²",
    "p = mv",
    "ΔH",
]


@pytest.mark.parametrize("span", ROUND_TRIP)
def test_span_is_masked_and_restored(span):
    text = f"The textbook writes {span} in the margin, and the student copies {span} again."
    masked, spans = mask(text)
    assert span not in masked, f"{span!r} survived masking: {masked!r}"
    assert len(spans) == 2
    assert all(sp.text == span for sp in spans)
    assert unmask(masked, spans) == text


def test_tokens_are_numbered_in_document_order_and_unique():
    text = "When 2Mg + O2 → 2MgO happens, 48 g of Mg gives 80 g of MgO at 25 °C."
    masked, spans = mask(text)
    assert [sp.token for sp in spans] == [f"[[K{i}]]" for i in range(1, len(spans) + 1)]
    assert spans[0].kind == "equation" and spans[0].text == "2Mg + O2 → 2MgO"
    assert {sp.text for sp in spans} >= {"48 g", "80 g", "25 °C", "MgO"}
    assert token_counts(masked) == {sp.token: 1 for sp in spans}
    assert unmask(masked, spans) == text


def test_equation_owns_its_formulas():
    masked, spans = mask("Balance Mg + O2 → MgO before you go on.")
    assert [sp.kind for sp in spans] == ["equation"]
    assert masked == "Balance [[K1]] before you go on."


def test_english_words_are_not_formulas():
    text = "In India, He said No. As a rule, Be careful At the gate. SI units are used in NCERT books."
    masked, spans = mask(text)
    assert spans == []
    assert masked == text


def test_prose_numbers_without_units_are_left_for_the_number_check():
    masked, spans = mask("There are two oxygen atoms on the left and only one on the right, so Class 10 students balance it.")
    assert spans == []


def test_apply_spans_masks_a_hand_written_rung_with_the_same_map():
    source = "Zinc reacts: Zn(s) + H2SO4(aq) → ZnSO4(aq) + H2(g), giving 1 mol of gas."
    _, spans = mask(source)
    hindi = "ज़िंक अभिक्रिया करता है: Zn(s) + H2SO4(aq) → ZnSO4(aq) + H2(g), जिससे 1 mol गैस बनती है।"
    masked_hi = apply_spans(hindi, spans)
    assert token_counts(masked_hi) == {sp.token: 1 for sp in spans}
    assert unmask(masked_hi, spans) == hindi


def test_unmask_leaves_unknown_tokens_for_the_checker():
    assert unmask("x [[K9]] y", []) == "x [[K9]] y"


def test_find_spans_is_sorted_and_non_overlapping():
    text = "At 298 K and 1 atm, 22.4 L of N2 contains 6.022 × 10^23 molecules; F = ma still holds."
    spans = find_spans(text)
    for (s1, e1, _), (s2, e2, _) in zip(spans, spans[1:]):
        assert e1 <= s2
    kinds = [k for _, _, k in spans]
    assert "sci" in kinds and "physics" in kinds and "formula" in kinds and "quantity" in kinds
