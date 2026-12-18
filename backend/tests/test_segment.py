from app.pipeline.extract import clean_text, guess_title
from app.pipeline.segment import is_heading, segment

SAMPLE = (Path := __import__("pathlib").Path)(__file__).resolve().parent.parent / "sample_data" / "chemical_reactions.en.txt"


def test_is_heading():
    assert is_heading("Writing Chemical Equations")
    assert is_heading("1.2 Balancing a Chemical Equation")
    assert not is_heading("This is a full sentence that ends with a period.")
    assert not is_heading("A very long line " * 10)


def test_segment_sample_chapter():
    text = SAMPLE.read_text(encoding="utf-8")
    sections = segment(text, max_words=350, max_sections=12)
    assert 4 <= len(sections) <= 12
    headings = [s.heading_en for s in sections]
    assert any(h.startswith("Types of Chemical Reactions") for h in headings)
    assert all(s.paragraphs for s in sections)
    assert all(s.words <= 400 for s in sections)


def test_segment_respects_max_sections():
    text = "\n\n".join(f"Heading {i}\n\nParagraph {i} with enough words to count as content here." for i in range(30))
    sections = segment(text, max_words=350, max_sections=5)
    assert len(sections) == 5


def test_clean_text_rebuilds_pdf_style_lines():
    pdf_like = "Chemical Reactions\nMilk left out on a warm day turns sour. An iron gate slowly\ndevelops a brown coating.\nSuch a change is called a chemical reac-\ntion.\n12\n"
    cleaned = clean_text(pdf_like)
    assert "reaction" in cleaned
    assert "\n12" not in cleaned
    assert cleaned.startswith("Chemical Reactions")


def test_guess_title():
    assert guess_title("Motion\n\nDescribing Motion\n\n...") == "Motion"
