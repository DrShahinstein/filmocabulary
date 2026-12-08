import json
from types import SimpleNamespace
from unittest.mock import MagicMock

from django.test import SimpleTestCase

from vocabulary.ingestion import SourceDocument
from vocabulary.providers import (
    CandidateSchemaRejections,
    OpenAICompatibleVocabularyClient,
    ProviderRequestError,
    VocabularyProviderResult,
    _extraction_chunk_count,
    _merge_chunk_results,
    _per_chunk_candidate_limit,
    _split_source_chunks,
)
from vocabulary.schemas import VocabularyItemCandidate


def _candidate(word, vocab_type="verb", cefr="B2"):
    return VocabularyItemCandidate.model_validate(
        {
            "word_or_phrase": word,
            "type": vocab_type,
            "CEFR_level": cefr,
            "definition_en": f"Definition for {word}.",
            "example_sentence": f"This sentence cleanly uses {word} once.",
        }
    )


def _completion_response(movie_title, words):
    payload = {
        "movie_title": movie_title,
        "items": [
            {
                "word_or_phrase": word,
                "type": "verb",
                "CEFR_level": "B2",
                "definition_en": f"Definition for {word}.",
                "example_sentence": f"This sentence cleanly uses {word} once.",
            }
            for word in words
        ],
    }
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                finish_reason="stop",
                message=SimpleNamespace(content=json.dumps(payload)),
            )
        ],
        usage=SimpleNamespace(
            prompt_tokens=400,
            completion_tokens=150,
            total_tokens=550,
            prompt_tokens_details=SimpleNamespace(cached_tokens=100),
        ),
    )


def _make_source(line_count):
    return SourceDocument(
        text="\n".join(f"Dialogue line {i}." for i in range(1, line_count + 1)),
        format="srt",
        filename="sample.srt",
        pre_filtered=True,
    )


class ParallelChunkHelperTests(SimpleTestCase):
    def test_extraction_chunk_count_thresholds(self):
        self.assertEqual(_extraction_chunk_count(None, 50), 1)
        self.assertEqual(_extraction_chunk_count(_make_source(150), 50), 1)
        self.assertEqual(_extraction_chunk_count(_make_source(250), 5), 1)
        self.assertEqual(_extraction_chunk_count(_make_source(250), 6), 2)
        self.assertEqual(_extraction_chunk_count(_make_source(250), 50), 2)
        self.assertEqual(_extraction_chunk_count(_make_source(400), 10), 2)
        self.assertEqual(_extraction_chunk_count(_make_source(400), 12), 4)
        self.assertEqual(_extraction_chunk_count(_make_source(1400), 50), 4)

    def test_split_source_chunks_preserves_all_lines_and_metadata(self):
        source = _make_source(403)
        chunks = _split_source_chunks(source, 4)

        self.assertEqual(len(chunks), 4)
        rejoined = "\n".join(chunk.text for chunk in chunks)
        self.assertEqual(rejoined, source.text)
        for chunk in chunks:
            self.assertEqual(chunk.format, "srt")
            self.assertEqual(chunk.filename, "sample.srt")
            self.assertTrue(chunk.pre_filtered)

    def test_per_chunk_candidate_limit_adds_overlap_buffer(self):
        self.assertEqual(_per_chunk_candidate_limit(50, 4), 15)
        self.assertEqual(_per_chunk_candidate_limit(15, 4), 5)
        self.assertEqual(_per_chunk_candidate_limit(10, 2), 6)
        self.assertEqual(_per_chunk_candidate_limit(4, 4), 2)

    def test_merge_chunk_results_interleaves_deduplicates_and_caps(self):
        chunk_1 = VocabularyProviderResult(
            movie_title="The Matrix",
            items=(
                _candidate("scrutinize"),
                _candidate("corroborate"),
                _candidate("subvert"),
            ),
            returned_count=4,
            schema_rejections=CandidateSchemaRejections(invalid_type=1),
        )
        chunk_2 = VocabularyProviderResult(
            movie_title="The Matrix",
            items=(
                _candidate(" SCRUTINIZE "),
                _candidate("vindicate"),
                _candidate("coerce"),
            ),
            returned_count=3,
            schema_rejections=CandidateSchemaRejections(),
        )
        chunk_3 = VocabularyProviderResult(
            movie_title="The Matrix",
            items=(_candidate("disrupt"), _candidate("behoove")),
            returned_count=3,
            schema_rejections=CandidateSchemaRejections(invalid_cefr=1),
        )

        merged = _merge_chunk_results([chunk_1, chunk_2, chunk_3], candidate_limit=5)

        self.assertEqual(merged.movie_title, "The Matrix")
        # Round 1: scrutinize (c1), vindicate (c2, skipped dup), disrupt (c3)
        # Round 2: corroborate (c1), coerce (c2) -> hits cap of 5
        self.assertEqual(
            [item.word_or_phrase for item in merged.items],
            ["scrutinize", "vindicate", "disrupt", "corroborate", "coerce"],
        )
        self.assertEqual(merged.schema_rejections.invalid_type, 1)
        self.assertEqual(merged.schema_rejections.invalid_cefr, 1)
        self.assertEqual(merged.returned_count, 7)


class ParallelClientExtractionTests(SimpleTestCase):
    def test_long_transcript_runs_four_parallel_chunks_and_interleaves(self):
        part_words = {
            "PART 1 OF 4": ["scrutinize", "corroborate", "coerce", "subvert"],
            "PART 2 OF 4": ["vindicate", "scrutinize", "disrupt", "fabricate"],
            "PART 3 OF 4": ["reclaim", "detain", "solicit", "behoove"],
            "PART 4 OF 4": ["conspire", "liquefy", "prophesy", "unplug"],
        }

        def fake_create(**kwargs):
            user_prompt = kwargs["messages"][1]["content"]
            self.assertNotIn("=== PART 1 OF 4 ===", user_prompt)
            for marker, words in part_words.items():
                if marker in user_prompt:
                    return _completion_response("The Matrix", words)
            raise AssertionError(f"Unexpected prompt without chunk marker: {user_prompt}")

        raw_client = MagicMock()
        raw_client.chat.completions.create.side_effect = fake_create
        provider = OpenAICompatibleVocabularyClient(
            client=raw_client,
            model="gpt-5.4-mini",
            token_parameter="max_completion_tokens",
            editorial_review=False,
        )

        result = provider.generate(
            movie_title="The Matrix",
            movie_reference="The Matrix (1999)",
            candidate_limit=12,
            source=_make_source(440),
        )

        self.assertEqual(raw_client.chat.completions.create.call_count, 4)
        self.assertEqual(len(result.items), 12)
        terms = [item.word_or_phrase for item in result.items]
        # First 4 items come one from each act in deterministic order.
        self.assertEqual(terms[:4], ["scrutinize", "vindicate", "reclaim", "conspire"])
        # All 12 items are unique even though chunk 2 repeated "scrutinize".
        self.assertEqual(len(set(terms)), 12)

    def test_medium_transcript_runs_two_parallel_chunks(self):
        def fake_create(**kwargs):
            user_prompt = kwargs["messages"][1]["content"]
            if "PART 1 OF 2" in user_prompt:
                return _completion_response("Zodiac", ["scrutinize", "corroborate"])
            if "PART 2 OF 2" in user_prompt:
                return _completion_response("Zodiac", ["vindicate", "coerce"])
            raise AssertionError("Expected 2-part prompt")

        raw_client = MagicMock()
        raw_client.chat.completions.create.side_effect = fake_create
        provider = OpenAICompatibleVocabularyClient(
            client=raw_client,
            model="gpt-5.4-mini",
            token_parameter="max_completion_tokens",
            editorial_review=False,
        )

        result = provider.generate(
            movie_title="Zodiac",
            movie_reference="Zodiac (2007)",
            candidate_limit=8,
            source=_make_source(240),
        )

        self.assertEqual(raw_client.chat.completions.create.call_count, 2)
        self.assertEqual(
            [item.word_or_phrase for item in result.items],
            ["scrutinize", "vindicate", "corroborate", "coerce"],
        )

    def test_survives_single_chunk_failure_and_raises_when_all_chunks_fail(self):
        def partial_failure(**kwargs):
            user_prompt = kwargs["messages"][1]["content"]
            if "PART 2 OF 2" in user_prompt:
                raise RuntimeError("transient network timeout")
            return _completion_response("Zodiac", ["scrutinize", "corroborate"])

        raw_client = MagicMock()
        raw_client.chat.completions.create.side_effect = partial_failure
        provider = OpenAICompatibleVocabularyClient(
            client=raw_client,
            model="gpt-5.4-mini",
            token_parameter="max_completion_tokens",
            editorial_review=False,
        )

        result = provider.generate(
            movie_title="Zodiac",
            movie_reference="Zodiac (2007)",
            candidate_limit=8,
            source=_make_source(240),
        )
        self.assertEqual(
            [item.word_or_phrase for item in result.items],
            ["scrutinize", "corroborate"],
        )

        raw_client.chat.completions.create.side_effect = RuntimeError("total outage")
        with self.assertRaises(ProviderRequestError):
            provider.generate(
                movie_title="Zodiac",
                movie_reference="Zodiac (2007)",
                candidate_limit=8,
                source=_make_source(240),
            )

    def test_editorial_review_runs_once_over_merged_parallel_candidates(self):
        def fake_create(**kwargs):
            user_prompt = kwargs["messages"][1]["content"]
            if "PROPOSED_CARDS_START" in user_prompt:
                return _completion_response("Zodiac", ["scrutinize", "vindicate"])
            if "PART 1 OF 2" in user_prompt:
                return _completion_response("Zodiac", ["scrutinize", "corroborate"])
            if "PART 2 OF 2" in user_prompt:
                return _completion_response("Zodiac", ["vindicate", "coerce"])
            raise AssertionError("Unexpected prompt")

        raw_client = MagicMock()
        raw_client.chat.completions.create.side_effect = fake_create
        provider = OpenAICompatibleVocabularyClient(
            client=raw_client,
            model="gpt-5.4-mini",
            token_parameter="max_completion_tokens",
            editorial_review=True,
        )

        result = provider.generate(
            movie_title="Zodiac",
            movie_reference="Zodiac (2007)",
            candidate_limit=8,
            source=_make_source(240),
        )

        # 2 parallel extraction calls + 1 editorial review call = 3 total.
        self.assertEqual(raw_client.chat.completions.create.call_count, 3)
        self.assertEqual(
            [item.word_or_phrase for item in result.items],
            ["scrutinize", "vindicate"],
        )
        self.assertEqual(result.editorial_filtered_count, 2)
