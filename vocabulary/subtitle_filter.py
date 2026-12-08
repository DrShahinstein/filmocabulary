import re
from dataclasses import dataclass

from .ingestion import SourceDocument
from .matching import (
    APOSTROPHE_TRANSLATION as _APOSTROPHE_TRANSLATION,
    DASH_TRANSLATION as _DASH_TRANSLATION,
    WORD_RE as _WORD_RE,
)


FILTER_VERSION = "clean-dialogue:1"
DEFAULT_MAX_CHARACTERS = 120_000
_DEDUP_TOKEN_RE = re.compile(r"[a-z0-9]+(?:'[a-z0-9]+)*")

# Only lines made up exclusively of <=3 tokens from this tiny backchannel list
# are dropped; any substantive word (including single-word exclamations like
# "Treason!" or "Inconceivable!") is preserved verbatim.
_FILLER_TOKENS = frozenset(
    {
        "ah",
        "all",
        "alright",
        "bye",
        "come",
        "don't",
        "go",
        "god",
        "goodbye",
        "ha",
        "haha",
        "hahaha",
        "hello",
        "here",
        "hey",
        "hi",
        "hm",
        "hmm",
        "how",
        "huh",
        "i",
        "i'm",
        "is",
        "it",
        "it's",
        "jesus",
        "just",
        "me",
        "mhm",
        "mm",
        "my",
        "nah",
        "no",
        "nope",
        "not",
        "now",
        "oh",
        "ok",
        "okay",
        "on",
        "ouch",
        "ow",
        "please",
        "really",
        "right",
        "shh",
        "so",
        "sorry",
        "stop",
        "sure",
        "thank",
        "thanks",
        "that",
        "there",
        "this",
        "uh",
        "um",
        "wait",
        "we",
        "well",
        "what",
        "when",
        "where",
        "who",
        "whoa",
        "why",
        "wow",
        "yeah",
        "yep",
        "yes",
        "you",
        "yup",
    }
)
_MAX_FILLER_TOKENS = 3


class SubtitleFilterConfigurationError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class SubtitleFilterResult:
    text: str
    source_unit_count: int
    kept_unit_count: int
    word_count: int
    truncated: bool


def _normalise_text(value: str) -> str:
    value = value.translate(_APOSTROPHE_TRANSLATION)
    return value.translate(_DASH_TRANSLATION).casefold()


def _is_micro_filler(tokens: list[str]) -> bool:
    return (
        1 <= len(tokens) <= _MAX_FILLER_TOKENS
        and all(token in _FILLER_TOKENS for token in tokens)
    )


def _validate_max_characters(value: int) -> None:
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ValueError("max_characters must be a positive integer")


def _sample_lines_within_limit(
    lines: list[str],
    *,
    max_characters: int,
) -> list[str]:
    """Select whole lines evenly across the full script within max_characters."""
    total_characters = sum(len(line) for line in lines) + max(0, len(lines) - 1)
    if total_characters <= max_characters:
        return lines

    ratio = max_characters / total_characters
    selected: list[str] = []
    used_characters = 0
    accumulator = 1.0  # Favor including the opening dialogue line.

    for line in lines:
        accumulator += ratio
        if accumulator < 1.0:
            continue
        separator = 1 if selected else 0
        needed = separator + len(line)
        if used_characters + needed <= max_characters:
            selected.append(line)
            used_characters += needed
            accumulator -= 1.0

    return selected


def filter_subtitle(
    text: str,
    *,
    max_characters: int = DEFAULT_MAX_CHARACTERS,
) -> SubtitleFilterResult:
    """Clean and deduplicate dialogue while preserving full vocabulary coverage."""
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    _validate_max_characters(max_characters)

    raw_lines = [line.strip() for line in text.splitlines() if line.strip()]
    cleaned_lines: list[str] = []
    seen_lines: set[str] = set()

    for line in raw_lines:
        normalised_text = _normalise_text(line)
        if not _WORD_RE.search(normalised_text):
            continue
        tokens = _DEDUP_TOKEN_RE.findall(normalised_text)
        if _is_micro_filler(tokens):
            continue
        dedup_key = " ".join(tokens)
        if dedup_key in seen_lines:
            continue
        seen_lines.add(dedup_key)
        cleaned_lines.append(line)

    selected_lines = _sample_lines_within_limit(
        cleaned_lines,
        max_characters=max_characters,
    )
    cleaned_text = "\n".join(selected_lines)
    word_count = sum(len(_WORD_RE.findall(line)) for line in selected_lines)

    return SubtitleFilterResult(
        text=cleaned_text,
        source_unit_count=len(raw_lines),
        kept_unit_count=len(selected_lines),
        word_count=word_count,
        truncated=len(selected_lines) < len(cleaned_lines),
    )


def filter_subtitle_text(
    text: str,
    *,
    max_characters: int = DEFAULT_MAX_CHARACTERS,
) -> str:
    return filter_subtitle(
        text,
        max_characters=max_characters,
    ).text


def filter_subtitle_document(
    document: SourceDocument,
    *,
    max_characters: int | None = None,
) -> SourceDocument:
    """Return a source document containing cleaned, deduplicated dialogue."""
    if not isinstance(document, SourceDocument):
        raise TypeError("document must be a SourceDocument")
    cleaned_text = filter_subtitle_text(
        document.text,
        max_characters=(
            DEFAULT_MAX_CHARACTERS
            if max_characters is None
            else max_characters
        ),
    )
    return SourceDocument(
        text=cleaned_text,
        format=document.format,
        filename=document.filename,
        pre_filtered=True,
    )
