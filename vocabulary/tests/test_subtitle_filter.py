from django.test import SimpleTestCase

from vocabulary.ingestion import SourceDocument
from vocabulary.subtitle_filter import (
    DEFAULT_MAX_CHARACTERS,
    FILTER_VERSION,
    filter_subtitle,
    filter_subtitle_document,
    filter_subtitle_text,
)


class SubtitleCleaningTests(SimpleTestCase):
    def test_filter_version_identifies_clean_dialogue_pipeline(self):
        self.assertEqual(FILTER_VERSION, "clean-dialogue:1")
        self.assertGreaterEqual(DEFAULT_MAX_CHARACTERS, 100_000)

    def test_drops_micro_filler_and_keeps_substantive_dialogue_intact(self):
        source = (
            "Yeah.\n"
            "Uh, okay.\n"
            "We must scrutinize every detail before deciding.\n"
            "They pulled off an audacious coup in broad daylight.\n"
            "Wait, what?"
        )

        result = filter_subtitle(source)

        self.assertEqual(
            result.text,
            "We must scrutinize every detail before deciding.\n"
            "They pulled off an audacious coup in broad daylight.",
        )
        self.assertEqual(result.source_unit_count, 5)
        self.assertEqual(result.kept_unit_count, 2)
        self.assertFalse(result.truncated)

    def test_preserves_single_word_substantive_exclamations_and_phrasal_verbs(self):
        source = (
            "Oh!\n"
            "Treason!\n"
            "You can't just brush it off.\n"
            "He is completely oblivious to the coup."
        )

        cleaned = filter_subtitle_text(source)

        self.assertEqual(
            cleaned,
            "Treason!\n"
            "You can't just brush it off.\n"
            "He is completely oblivious to the coup.",
        )

    def test_deduplicates_repeated_lines_case_and_punctuation_insensitively(self):
        source = (
            "We must scrutinize every detail.\n"
            "we must scrutinize every detail!\n"
            "WE MUST SCRUTINIZE EVERY DETAIL."
        )

        result = filter_subtitle(source)

        self.assertEqual(result.text, "We must scrutinize every detail.")
        self.assertEqual(result.kept_unit_count, 1)

    def test_evenly_samples_whole_lines_across_script_when_exceeding_max_characters(self):
        lines = [
            f"Scene {index:03d} reveals another subtle clue in the archive."
            for index in range(100)
        ]

        result = filter_subtitle("\n".join(lines), max_characters=1_200)

        kept_lines = result.text.splitlines()
        self.assertTrue(result.truncated)
        self.assertLessEqual(len(result.text), 1_200)
        self.assertTrue(all(line in lines for line in kept_lines))
        # Sampling should span from the opening scene through the final act.
        self.assertEqual(kept_lines[0], lines[0])
        self.assertTrue(any("Scene 09" in line for line in kept_lines))

    def test_rejects_invalid_max_characters_and_non_string_input(self):
        with self.assertRaisesRegex(ValueError, "max_characters"):
            filter_subtitle("We must scrutinize it.", max_characters=0)
        with self.assertRaisesRegex(ValueError, "max_characters"):
            filter_subtitle("We must scrutinize it.", max_characters=True)
        with self.assertRaises(TypeError):
            filter_subtitle(None)


class SubtitleDocumentFilteringTests(SimpleTestCase):
    def test_returns_document_with_cleaned_text_and_original_metadata(self):
        document = SourceDocument(
            text="Yeah, right.\nWe must scrutinize the evidence.",
            format="srt",
            filename="movie.en.srt",
        )

        cleaned = filter_subtitle_document(document)

        self.assertEqual(cleaned.text, "We must scrutinize the evidence.")
        self.assertEqual(cleaned.format, "srt")
        self.assertEqual(cleaned.filename, "movie.en.srt")
        self.assertTrue(cleaned.pre_filtered)
        self.assertIsNot(cleaned, document)

    def test_allows_empty_cleaned_document_for_prompt_only_fallback(self):
        document = SourceDocument(
            text="Yeah.\nOkay.\nUh huh.",
            format="srt",
            filename="movie.en.srt",
        )

        cleaned = filter_subtitle_document(document)

        self.assertEqual(cleaned.text, "")

    def test_rejects_non_document_input(self):
        with self.assertRaises(TypeError):
            filter_subtitle_document("raw text")
