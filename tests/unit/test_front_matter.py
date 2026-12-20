from datetime import date
from pathlib import Path

import pytest

from app.ingestion.front_matter import (
    FrontMatterError,
    Status,
    main,
    parse_front_matter,
    split_front_matter,
    validate_corpus,
)

TODAY = date(2026, 12, 17)

# Raw YAML values, so a test can write title="yes" exactly as an author would.
DEFAULTS = {
    "doc_id": "pricing",
    "title": "Plans and pricing",
    "status": "published",
    "topic": "pricing",
    "summary": "What each plan costs and includes.",
    "last_updated": "2026-12-04",
    "time_sensitive": "true",
    "review_by": "2027-01-31",
}


def front_matter_text(**overrides: str | None) -> str:
    """YAML lines for a valid doc; pass None to drop a field."""
    fields = {**DEFAULTS, **overrides}
    return "".join(f"{key}: {value}\n" for key, value in fields.items() if value is not None)


def write_doc(folder: Path, name: str, body: str = "# Title\n\nText.\n", **overrides: str | None) -> Path:
    path = folder / name
    path.write_text(f"---\n{front_matter_text(**overrides)}---\n{body}", encoding="utf-8")
    return path


def messages(issues, level: str) -> list[str]:
    return [issue.message for issue in issues if issue.level == level]


# ---- parsing one block ----------------------------------------------------


def test_valid_front_matter_parses():
    fm = parse_front_matter(front_matter_text())
    assert fm.doc_id == "pricing"
    assert fm.status is Status.PUBLISHED
    assert fm.last_updated == date(2026, 12, 4)
    assert fm.time_sensitive is True
    assert fm.review_by == date(2027, 1, 31)


def test_time_sensitive_defaults_to_false():
    fm = parse_front_matter(front_matter_text(time_sensitive=None, review_by=None))
    assert fm.time_sensitive is False


@pytest.mark.parametrize(
    "overrides, expected",
    [
        ({"unknown_field": "x"}, "unknown_field"),
        ({"doc_id": None}, "doc_id"),
        ({"doc_id": "Pricing Page"}, "doc_id"),
        ({"status": "live"}, "status"),
        ({"topic": "sales"}, "topic"),
        ({"title": "yes"}, "title"),  # YAML reads a bare yes as a boolean
        ({"summary": "''"}, "summary"),
        ({"last_updated": "04/12/2026"}, "last_updated"),
        ({"last_updated": "'2026-12-04T10:00:00'"}, "last_updated"),
        ({"time_sensitive": "'true'"}, "time_sensitive"),  # quoted text, not a boolean
        ({"review_by": None}, "review_by is required"),
        ({"review_by": "2026-01-01"}, "must not be earlier"),
        ({"status": "retired"}, "retired_reason is required"),
    ],
)
def test_invalid_front_matter_is_rejected(overrides, expected):
    with pytest.raises(FrontMatterError, match=expected):
        parse_front_matter(front_matter_text(**overrides))


def test_retired_doc_with_reason_is_valid():
    fm = parse_front_matter(
        front_matter_text(status="retired", retired_reason="Replaced by the new pricing page")
    )
    assert fm.status is Status.RETIRED


def test_duplicate_keys_are_rejected():
    with pytest.raises(FrontMatterError, match="duplicate key"):
        parse_front_matter(front_matter_text() + "title: Another title\n")


def test_empty_front_matter_is_rejected():
    with pytest.raises(FrontMatterError, match="field: value"):
        parse_front_matter("")


# ---- splitting the file ---------------------------------------------------


def test_split_requires_opening_and_closing_fence():
    with pytest.raises(FrontMatterError, match="must start"):
        split_front_matter("# Title\n")
    with pytest.raises(FrontMatterError, match="not closed"):
        split_front_matter("---\ndoc_id: x\n# Title\n")


def test_split_keeps_horizontal_rules_in_the_body():
    raw, body = split_front_matter("---\ndoc_id: x\n---\n# T\n\n---\n\ntext\n")
    assert raw == "doc_id: x\n"
    assert body == "# T\n\n---\n\ntext\n"


# ---- validating a corpus folder -------------------------------------------


def test_clean_corpus_has_no_issues(tmp_path):
    write_doc(tmp_path, "pricing.md")
    write_doc(tmp_path, "faq.md", doc_id="faq", topic="faq", time_sensitive="false", review_by=None)
    docs, issues = validate_corpus(tmp_path, today=TODAY)
    assert len(docs) == 2
    assert issues == []


def test_duplicate_doc_id_is_an_error(tmp_path):
    write_doc(tmp_path, "pricing.md")
    write_doc(tmp_path, "plans.md")  # same doc_id
    _, issues = validate_corpus(tmp_path, today=TODAY)
    assert any("already used" in m for m in messages(issues, "error"))


def test_underscore_and_hidden_files_are_ignored(tmp_path):
    write_doc(tmp_path, "pricing.md")
    (tmp_path / "_facts-register.md").write_text("no front matter here", encoding="utf-8")
    (tmp_path / ".DS_Store").write_bytes(b"\x00")
    _, issues = validate_corpus(tmp_path, today=TODAY)
    assert issues == []


def test_other_file_types_and_bad_names_are_errors(tmp_path):
    (tmp_path / "logo.png").write_bytes(b"png")
    write_doc(tmp_path, "Pricing Page.md")
    errors = messages(validate_corpus(tmp_path, today=TODAY)[1], "error")
    assert any("only .md" in m for m in errors)
    assert any("lowercase letters" in m for m in errors)


def test_future_last_updated_is_an_error(tmp_path):
    write_doc(tmp_path, "pricing.md", last_updated="2027-02-01", review_by="2027-03-01")
    errors = messages(validate_corpus(tmp_path, today=TODAY)[1], "error")
    assert any("in the future" in m for m in errors)


def test_published_doc_needs_a_body_and_a_heading(tmp_path):
    write_doc(tmp_path, "empty.md", body="\n", doc_id="empty")
    write_doc(tmp_path, "flat.md", body="Just text.\n", doc_id="flat")
    errors = messages(validate_corpus(tmp_path, today=TODAY)[1], "error")
    assert any("empty body" in m for m in errors)
    assert any("no headings" in m for m in errors)


def test_draft_docs_skip_body_checks(tmp_path):
    write_doc(tmp_path, "pricing.md", status="draft", body="")
    _, issues = validate_corpus(tmp_path, today=TODAY)
    assert issues == []


def test_passed_review_date_warns_but_does_not_block(tmp_path):
    write_doc(tmp_path, "pricing.md", review_by="2026-12-10")
    _, issues = validate_corpus(tmp_path, today=TODAY)
    assert messages(issues, "error") == []
    assert any("review_by" in m for m in messages(issues, "warning"))


def test_bom_and_crlf_warn_but_still_parse(tmp_path):
    text = f"---\n{front_matter_text()}---\n# Title\n\nText.\n".replace("\n", "\r\n")
    (tmp_path / "pricing.md").write_bytes(b"\xef\xbb\xbf" + text.encode("utf-8"))
    docs, issues = validate_corpus(tmp_path, today=TODAY)
    assert len(docs) == 1
    warnings = messages(issues, "warning")
    assert any("byte-order mark" in m for m in warnings)
    assert any("CRLF" in m for m in warnings)
    assert messages(issues, "error") == []


def test_non_utf8_file_is_an_error(tmp_path):
    (tmp_path / "pricing.md").write_bytes(b"---\n\xff\xfe\n---\n")
    errors = messages(validate_corpus(tmp_path, today=TODAY)[1], "error")
    assert any("UTF-8" in m for m in errors)


def test_invalid_front_matter_is_reported_with_the_file_name(tmp_path, capsys):
    (tmp_path / "pricing.md").write_text("# No front matter\n", encoding="utf-8")
    assert main([str(tmp_path)]) == 1
    assert "pricing.md" in capsys.readouterr().out


def test_cli_exit_codes(tmp_path):
    # Dates far from today so the result does not depend on the run date.
    write_doc(tmp_path, "pricing.md", last_updated="2020-01-01", review_by="2099-01-01")
    assert main([str(tmp_path)]) == 0
    assert main([str(tmp_path / "missing-folder")]) == 2
