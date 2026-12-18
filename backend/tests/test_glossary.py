from pathlib import Path

import pytest

from app.config import GLOSSARY_DIR
from app.glossary import Glossary, Term, normalise

SAMPLE = Path(__file__).resolve().parent.parent / "sample_data" / "chemical_reactions.en.txt"


@pytest.fixture(scope="module")
def glossary():
    return Glossary.load(GLOSSARY_DIR / "hi.csv")


def test_file_loads_with_enough_terms_and_valid_rows(glossary):
    assert len(glossary) >= 120
    assert glossary.get("chemical formulae").hi == "रासायनिक सूत्र"
    assert all(t.status in {"curated", "verified", "unofficial"} for t in glossary.terms)
    assert glossary.get("limiting reagent").hi == "सीमांत अभिकर्मक"
    assert glossary.get("Limiting Reagents").hi == "सीमांत अभिकर्मक"
    assert glossary.get("not a term") is None
    assert glossary.get("reaction") is None, "plain 'reaction' and 'rest' are everyday words and must not be matched"


def test_find_matches_whole_words_plurals_and_longest_first(glossary):
    text = "The reactants form products in a double displacement reaction; a precipitate appears. Displacement reactions differ."
    hits = glossary.find(text)
    ens = [h.term.en for h in hits]
    assert ens == ["reactant", "product", "double displacement reaction", "precipitate", "displacement reaction"]
    assert hits[0].matched == "reactants"


def test_terms_in_is_distinct_and_ordered(glossary):
    terms = glossary.terms_in("Oxidation and reduction together make a redox reaction; oxidation again.")
    assert [t.en for t in terms] == ["oxidation", "reduction", "redox reaction"]
    assert all(t.official for t in terms)


def test_sample_chapter_is_well_covered(glossary):
    text = SAMPLE.read_text(encoding="utf-8")
    ens = {t.en for t in glossary.terms_in(text)}
    assert {"chemical reaction", "reactant", "product", "combination reaction", "decomposition reaction", "displacement reaction", "precipitate", "oxidation", "reduction", "corrosion", "rancidity"} <= ens


def test_unofficial_terms_can_be_added_for_a_run(glossary):
    g = Glossary(terms=list(glossary.terms))
    added = g.add(Term(en="Subscript", hi="पादांक", status="unofficial", source="model"))
    assert not added.official
    assert g.get("subscripts") is added
    assert g.find("the subscript 2")[0].term is added
    assert len(glossary.find("the subscript 2")) == 0, "the shared glossary must not be mutated"


def test_prompt_lines_and_normalise():
    assert normalise("  Limiting   Reagent ") == "limiting reagent"
    assert Glossary.prompt_lines([Term(en="mole", hi="मोल")]) == "- mole = मोल"


def test_loader_rejects_duplicates(tmp_path):
    bad = tmp_path / "x.csv"
    bad.write_text("en,hi,source,status,notes\nmole,मोल,,curated,\nMole,मोल,,curated,\n", encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        Glossary.load(bad)


def test_approved_file_is_loaded_and_appended(tmp_path):
    src = GLOSSARY_DIR / "hi.csv"
    path = tmp_path / "hi.csv"
    path.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    g = Glossary.load(path=path)
    n = len(g)
    term = g.approve("Lattice enthalpy", "जालक एन्थैल्पी", source="test")
    assert term.official and term.status == "approved" and len(g) == n + 1
    assert g.get("lattice enthalpy") is term
    again = Glossary.load(path=path)
    assert again.get("lattice enthalpy").hi == "जालक एन्थैल्पी" and len(again) == n + 1
    with pytest.raises(ValueError):
        g.approve("limiting reagent", "दूसरा रूप")
