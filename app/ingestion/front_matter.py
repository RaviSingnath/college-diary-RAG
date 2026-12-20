"""Front matter schema, parsing and corpus validation for the RAG docs.

Implements the rules in "RAG doc front matter and validation rules":
a front matter problem blocks the build, a style problem only warns.

Run from the project root:

    python -m app.ingestion.front_matter corpus/

Exit code is 0 when there are no errors, 1 when any error is found.
Needs Python 3.11+, pydantic v2 and PyYAML.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from datetime import date
from enum import Enum
from pathlib import Path
from typing import Literal

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    ValidationError,
    field_validator,
    model_validator,
)

FENCE = "---"
UTF8_BOM = b"\xef\xbb\xbf"
DOC_ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
FILE_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*\.md$")
HEADING_RE = re.compile(r"^#{1,6}\s+\S", re.MULTILINE)


# --------------------------------------------------------------------------
# Schema
# --------------------------------------------------------------------------


class Status(str, Enum):
    DRAFT = "draft"  # not indexed
    PUBLISHED = "published"  # indexed, every rule applies
    RETIRED = "retired"  # not indexed, kept in git for one release


class Topic(str, Enum):
    OVERVIEW = "overview"
    ROLES = "roles"
    FEATURES = "features"
    PRICING = "pricing"
    ONBOARDING = "onboarding"
    SECURITY = "security"
    PRIVACY = "privacy"
    SUPPORT = "support"
    FAQ = "faq"


class FrontMatter(BaseModel):
    """Metadata block at the top of every corpus doc. Unknown fields are rejected."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    doc_id: str = Field(max_length=60)
    title: str = Field(min_length=1, max_length=120)
    status: Status
    topic: Topic
    summary: str = Field(min_length=1, max_length=300)
    last_updated: date
    time_sensitive: StrictBool = False
    review_by: date | None = None
    retired_reason: str | None = Field(default=None, min_length=1, max_length=200)

    @field_validator("doc_id")
    @classmethod
    def _doc_id_format(cls, value: str) -> str:
        if not DOC_ID_RE.fullmatch(value):
            raise ValueError(
                "must use lowercase letters, digits and single hyphens, e.g. 'pricing'"
            )
        return value

    @field_validator("last_updated", "review_by", mode="before")
    @classmethod
    def _date_must_be_iso_text(cls, value: object) -> object:
        # Only a plain YYYY-MM-DD string is accepted. This blocks timestamps,
        # numbers and other date formats that pydantic would otherwise coerce.
        if value is None:
            return value
        if not isinstance(value, str) or not DATE_RE.fullmatch(value):
            raise ValueError("must be a date written as YYYY-MM-DD")
        return value

    @model_validator(mode="after")
    def _cross_field_rules(self) -> FrontMatter:
        if self.time_sensitive and self.review_by is None:
            raise ValueError("review_by is required when time_sensitive is true")
        if self.review_by is not None and self.review_by < self.last_updated:
            raise ValueError("review_by must not be earlier than last_updated")
        if self.status is Status.RETIRED and not self.retired_reason:
            raise ValueError("retired_reason is required when status is retired")
        return self


# --------------------------------------------------------------------------
# Parsing
# --------------------------------------------------------------------------


class FrontMatterError(ValueError):
    """A doc's front matter cannot be read or breaks a rule."""


class _FrontMatterLoader(yaml.SafeLoader):
    """SafeLoader that keeps YYYY-MM-DD as text and rejects duplicate keys."""


# Drop the timestamp resolver so an unquoted 2026-12-04 stays a string.
_FrontMatterLoader.yaml_implicit_resolvers = {
    first_char: [
        (tag, pattern)
        for tag, pattern in resolvers
        if tag != "tag:yaml.org,2002:timestamp"
    ]
    for first_char, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def _construct_unique_mapping(
    loader: yaml.SafeLoader, node: yaml.MappingNode, deep: bool = False
) -> dict:
    mapping: dict = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if not isinstance(key, str):
            raise yaml.constructor.ConstructorError(
                None, None, "field names must be plain text", key_node.start_mark
            )
        if key in mapping:
            raise yaml.constructor.ConstructorError(
                None, None, f"duplicate key {key!r}", key_node.start_mark
            )
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


_FrontMatterLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_unique_mapping
)


def split_front_matter(text: str) -> tuple[str, str]:
    """Split a file into (front matter YAML, body).

    The file must open with a '---' line. The first later '---' line closes
    the block, so horizontal rules in the body are left alone.
    """
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != FENCE:
        raise FrontMatterError(
            "file must start with a front matter block opened by '---'"
        )
    for index in range(1, len(lines)):
        if lines[index].strip() == FENCE:
            return "".join(lines[1:index]), "".join(lines[index + 1 :])
    raise FrontMatterError("front matter block is not closed with '---'")


def parse_front_matter(raw_yaml: str) -> FrontMatter:
    """Parse and validate the text between the '---' fences."""
    try:
        data = yaml.load(raw_yaml, Loader=_FrontMatterLoader)  # SafeLoader subclass
    except yaml.YAMLError as exc:
        raise FrontMatterError(f"invalid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise FrontMatterError("front matter must be a list of 'field: value' lines")
    try:
        return FrontMatter.model_validate(data)
    except ValidationError as exc:
        raise FrontMatterError(_describe(exc)) from exc


def _describe(exc: ValidationError) -> str:
    parts = []
    for error in exc.errors():
        field = ".".join(str(part) for part in error["loc"]) or "front matter"
        message = error["msg"].removeprefix("Value error, ")
        parts.append(f"{field}: {message}")
    return "; ".join(parts)


# --------------------------------------------------------------------------
# Corpus validation
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Issue:
    path: Path
    level: Literal["error", "warning"]
    message: str


@dataclass(frozen=True)
class Doc:
    path: Path
    front_matter: FrontMatter
    body: str


def _read_text(path: Path, issues: list[Issue]) -> str | None:
    raw = path.read_bytes()
    if raw.startswith(UTF8_BOM):
        issues.append(
            Issue(path, "warning", "file has a byte-order mark; it is ignored, but remove it")
        )
        raw = raw[len(UTF8_BOM) :]
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        issues.append(
            Issue(path, "error", f"file is not valid UTF-8 ({exc.reason} at byte {exc.start})")
        )
        return None
    if "\r\n" in text:
        issues.append(Issue(path, "warning", "file uses CRLF line endings; converted to LF"))
        text = text.replace("\r\n", "\n")
    return text


def _check_doc(doc: Doc, today: date) -> list[Issue]:
    fm = doc.front_matter
    found: list[Issue] = []
    if fm.last_updated > today:
        found.append(Issue(doc.path, "error", f"last_updated {fm.last_updated} is in the future"))
    if fm.status is Status.PUBLISHED:
        if not doc.body.strip():
            found.append(Issue(doc.path, "error", "published doc has an empty body"))
        elif not HEADING_RE.search(doc.body):
            found.append(Issue(doc.path, "error", "published doc has no headings"))
        if fm.time_sensitive and fm.review_by is not None and fm.review_by < today:
            found.append(
                Issue(doc.path, "warning", f"review_by {fm.review_by} has passed; re-read this doc")
            )
    return found


def validate_corpus(
    corpus_dir: Path, today: date | None = None
) -> tuple[list[Doc], list[Issue]]:
    """Check every doc in corpus_dir. Returns the docs that parsed and all issues.

    Files starting with '_' or '.' are never indexed and are skipped.
    """
    today = today or date.today()
    docs: list[Doc] = []
    issues: list[Issue] = []
    ids_seen: dict[str, Path] = {}

    for path in sorted(corpus_dir.iterdir()):
        if path.name.startswith((".", "_")):
            continue
        if path.is_dir():
            issues.append(Issue(path, "warning", "sub-folders are not indexed"))
            continue
        if path.suffix != ".md":
            issues.append(Issue(path, "error", "only .md files are allowed in corpus/"))
            continue
        if not FILE_NAME_RE.fullmatch(path.name):
            issues.append(
                Issue(
                    path,
                    "error",
                    "file name must use lowercase letters, digits and hyphens, e.g. 'pricing.md'",
                )
            )

        text = _read_text(path, issues)
        if text is None:
            continue
        try:
            raw_yaml, body = split_front_matter(text)
            front_matter = parse_front_matter(raw_yaml)
        except FrontMatterError as exc:
            issues.append(Issue(path, "error", str(exc)))
            continue

        doc = Doc(path, front_matter, body)
        docs.append(doc)
        issues.extend(_check_doc(doc, today))

        first_path = ids_seen.setdefault(front_matter.doc_id, path)
        if first_path != path:
            issues.append(
                Issue(
                    path,
                    "error",
                    f"doc_id '{front_matter.doc_id}' is already used by {first_path.name}",
                )
            )

    return docs, issues


# --------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate front matter in the corpus folder.")
    parser.add_argument("corpus_dir", nargs="?", default="corpus", type=Path)
    args = parser.parse_args(argv)

    if not args.corpus_dir.is_dir():
        print(f"error: {args.corpus_dir} is not a folder", file=sys.stderr)
        return 2

    docs, issues = validate_corpus(args.corpus_dir)
    for issue in issues:
        print(f"{issue.level.upper():8}{issue.path.name}: {issue.message}")

    errors = sum(1 for issue in issues if issue.level == "error")
    warnings = len(issues) - errors
    published = sum(1 for doc in docs if doc.front_matter.status is Status.PUBLISHED)
    print(f"\n{len(docs)} docs read ({published} published), {errors} errors, {warnings} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
