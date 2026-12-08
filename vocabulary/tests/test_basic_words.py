from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase

from vocabulary.basic_words import BASIC_WORDS, is_basic_single_word
from vocabulary.ingestion import SourceDocument
from vocabulary.management.commands.benchmark_prompt import _benchmark_payload
from vocabulary.providers import CandidateSchemaRejections, VocabularyProviderResult
from vocabulary.schemas import VocabularyItemCandidate, VocabularyType
from vocabulary.services import (
    CandidateRejections,
    VocabularyYieldReason,
    benchmark_vocabulary_prompt,
    generate_and_save_vocabulary,
)
from vocabulary.views import _yield_message


def _candidate(word, vocab_type="verb", cefr="B2", example=None):
    return VocabularyItemCandidate.model_validate(
        {
            "word_or_phrase": word,
            "type": vocab_type,
            "CEFR_level": cefr,
            "definition_en": f"Definition for {word}.",
            "example_sentence": example or f"This sentence clearly uses {word} once.",
        }
    )


class _StubProvider:
    name = "stub"

    def __init__(self, items):
        self._items = tuple(items)

    def generate(self, *, movie_title, movie_reference, candidate_limit, source=None):
        return VocabularyProviderResult(
            movie_title=movie_title,
            items=self._items,
            returned_count=len(self._items),
            schema_rejections=CandidateSchemaRejections(),
        )

    def close(self):
        return None


class BasicWordBlocklistTests(SimpleTestCase):
    def test_blocks_everyday_a1_a2_single_words(self):
        for word, vocab_type in (
            ("warn", VocabularyType.VERB),
            ("drive", VocabularyType.VERB),
            ("apply", VocabularyType.VERB),
            ("bend", VocabularyType.VERB),
            ("prepare", VocabularyType.VERB),
            ("obvious", VocabularyType.ADJECTIVE),
            ("sudden", VocabularyType.ADJECTIVE),
            ("grateful", VocabularyType.ADJECTIVE),
            ("mistake", VocabularyType.NOUN),
            ("damage", VocabularyType.NOUN),
            ("authority", VocabularyType.NOUN),
            ("house", VocabularyType.NOUN),
            ("WALK", "verb"),
            ("  Drive  ", "verb"),
        ):
            with self.subTest(word=word, vocab_type=vocab_type):
                self.assertTrue(is_basic_single_word(word, vocab_type))

    def test_never_blocks_phrasal_verbs_idioms_or_collocations(self):
        for phrase, vocab_type in (
            ("put off", VocabularyType.PHRASAL_VERB),
            ("pull off", VocabularyType.PHRASAL_VERB),
            ("get stood up", VocabularyType.PHRASAL_VERB),
            ("stand up", VocabularyType.PHRASAL_VERB),
            ("out of your mind", VocabularyType.IDIOM),
            ("wipe the slate clean", VocabularyType.IDIOM),
            ("hold accountable", VocabularyType.COLLOCATION),
            ("go", VocabularyType.PHRASAL_VERB),
            ("time", VocabularyType.IDIOM),
        ):
            with self.subTest(phrase=phrase, vocab_type=vocab_type):
                self.assertFalse(is_basic_single_word(phrase, vocab_type))

    def test_never_blocks_hyphenated_or_multiword_entries(self):
        for term in ("over-the-counter", "Johnny-on-the-spot", "dark room", "won't"):
            with self.subTest(term=term):
                self.assertFalse(is_basic_single_word(term, VocabularyType.ADJECTIVE))

    def test_never_blocks_expressive_polysemes_or_b2_c2_vocabulary(self):
        for word, vocab_type in (
            ("bug", VocabularyType.VERB),
            ("trace", VocabularyType.VERB),
            ("crack", VocabularyType.VERB),
            ("hail", VocabularyType.VERB),
            ("dodge", VocabularyType.VERB),
            ("sweep", VocabularyType.VERB),
            ("span", VocabularyType.VERB),
            ("fate", VocabularyType.NOUN),
            ("brief", VocabularyType.ADJECTIVE),
            ("sensible", VocabularyType.ADJECTIVE),
            ("bold", VocabularyType.ADJECTIVE),
            ("plunge", VocabularyType.VERB),
            ("intern", VocabularyType.VERB),
            ("demagogue", VocabularyType.NOUN),
            ("oblivious", VocabularyType.ADJECTIVE),
            ("vicissitude", VocabularyType.NOUN),
            ("behoove", VocabularyType.VERB),
        ):
            with self.subTest(word=word, vocab_type=vocab_type):
                self.assertFalse(is_basic_single_word(word, vocab_type))

    def test_blocklist_entries_are_lowercase_bare_single_words(self):
        self.assertGreater(len(BASIC_WORDS), 1000)
        for word in BASIC_WORDS:
            self.assertEqual(word, word.strip().casefold())
            self.assertNotIn(" ", word)
            self.assertNotIn("-", word)


class BasicWordValidationIntegrationTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="blocklist-user",
            password="test-password-123",
        )
        self.source = SourceDocument(
            text=(
                "I warned you not to drive into town and put off the meeting. "
                "The demagogue remained oblivious to the crackdown."
            ),
            filename="sample.srt",
            format="srt",
        )

    def test_benchmark_filters_basic_single_words_and_keeps_phrasal_verbs(self):
        provider = _StubProvider(
            [
                _candidate("warn", "verb", "B1"),
                _candidate("drive", "verb", "B1"),
                _candidate("put off", "phrasal_verb", "B2"),
                _candidate("demagogue", "noun", "C2"),
            ]
        )
        with patch(
            "vocabulary.services.build_vocabulary_llm_client",
            return_value=provider,
        ):
            result = benchmark_vocabulary_prompt(
                movie_title="Sample Film",
                release_year=2020,
                candidate_limit=10,
                source=self.source,
            )

        self.assertEqual(
            [item.word_or_phrase for item in result.items],
            ["put off", "demagogue"],
        )
        self.assertEqual(result.rejections, CandidateRejections(too_basic=2))
        self.assertEqual(result.rejections.total, 2)
        self.assertEqual(result.rejected_count, 2)

        payload = _benchmark_payload(result, source=None)
        self.assertEqual(payload["rejections"]["too_basic"], 2)
        self.assertEqual(payload["counts"]["rejected"], 2)

    def test_generation_reports_too_basic_yield_reason_and_message(self):
        provider = _StubProvider(
            [
                _candidate("warn", "verb", "B1"),
                _candidate("drive", "verb", "B1"),
                _candidate("put off", "phrasal_verb", "B2"),
                _candidate("demagogue", "noun", "C2"),
            ]
        )
        with patch(
            "vocabulary.services.build_vocabulary_llm_client",
            return_value=provider,
        ):
            result = generate_and_save_vocabulary(
                user=self.user,
                title="Sample Film",
                release_year=2020,
                item_count=4,
                source=self.source,
            )

        self.assertEqual(result.created_count, 2)
        self.assertEqual(result.candidate_rejections.too_basic, 2)
        self.assertIn(VocabularyYieldReason.TOO_BASIC, result.yield_reasons)

        message = _yield_message(result)
        self.assertIsNotNone(message)
        self.assertIn(
            "2 generated candidates are basic everyday vocabulary and were excluded.",
            message,
        )

    def test_singular_too_basic_yield_message(self):
        fake_result = SimpleNamespace(
            has_shortfall=True,
            requested_count=3,
            created_count=2,
            skipped_count=0,
            yield_reasons=(VocabularyYieldReason.TOO_BASIC,),
            candidate_rejections=CandidateRejections(too_basic=1),
        )
        message = _yield_message(fake_result)
        self.assertIn(
            "1 generated candidate is basic everyday vocabulary and was excluded.",
            message,
        )
