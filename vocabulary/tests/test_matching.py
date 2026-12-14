from unittest.mock import patch

from django.test import SimpleTestCase

from vocabulary import matching
from vocabulary.matching import SourceTextIndex, find_term_matches, source_contains_term
from vocabulary.text import derive_blank_sentence


class SourceTermMatchingTests(SimpleTestCase):
    def test_matches_inflected_verb_to_lemma(self):
        self.assertTrue(
            source_contains_term(
                "The reporter scrutinized every detail.",
                "scrutinize",
            )
        )

    def test_matches_irregular_shrink_forms(self):
        self.assertTrue(source_contains_term("The sweater shrank.", "shrink"))
        self.assertTrue(source_contains_term("The fabric has shrunk.", "shrink"))

    def test_matches_guerrilla_spelling_variant(self):
        self.assertTrue(source_contains_term("They used guerrilla tactics.", "guerilla"))

    def test_matches_plural_to_singular(self):
        self.assertTrue(source_contains_term("Pack the utensils.", "utensil"))

    def test_matches_inflections_across_a_phrase(self):
        self.assertTrue(
            source_contains_term(
                "The doctor ruled out surgeries.",
                "rule out surgery",
            )
        )

    def test_matches_case_hyphen_and_unicode_apostrophe_variations(self):
        self.assertTrue(source_contains_term("A CUTTING-EDGE method.", "cutting edge"))
        self.assertTrue(source_contains_term("They wouldn\u2019t back down.", "wouldn't"))

    def test_matches_expanded_contractions(self):
        self.assertTrue(source_contains_term("They won't back down.", "will not"))
        self.assertTrue(source_contains_term("We've ruled it out.", "we have"))

    def test_matches_possessive_and_irregular_forms(self):
        self.assertTrue(source_contains_term("The scientist's warning was heard.", "scientist"))
        self.assertTrue(source_contains_term("The proposal was better.", "good"))
        self.assertTrue(source_contains_term("Several people were waiting.", "person"))

    def test_matches_comparative_and_adverbial_forms(self):
        self.assertTrue(source_contains_term("A subtler approach was needed.", "subtle"))
        self.assertTrue(source_contains_term("They worked systematically.", "systematic"))

    def test_matches_separable_phrasal_verb(self):
        self.assertTrue(source_contains_term("She backed her colleague up.", "back up"))
        self.assertTrue(source_contains_term("She brought her friend along.", "bring along"))
        self.assertTrue(source_contains_term("They put the proposal forward.", "put forward"))

    def test_matches_additional_irregular_verbs(self):
        cases = (
            ("The council forbade entry.", "forbid"),
            ("He forsook the old alliance.", "forsake"),
            ("Investigators sought a clearer motive.", "seek"),
            ("The witness withdrew the claim.", "withdraw"),
            ("She overcame every obstacle.", "overcome"),
            ("The report misled the committee.", "mislead"),
            ("They undertook a risky mission.", "undertake"),
            ("The bridge has borne heavy loads.", "bear"),
            ("Someone stole the ledger.", "steal"),
            ("The storm struck at midnight.", "strike"),
            ("He swore to tell the truth.", "swear"),
            ("The pipes froze overnight.", "freeze"),
        )
        for sentence, lemma in cases:
            with self.subTest(sentence=sentence, lemma=lemma):
                self.assertTrue(source_contains_term(sentence, lemma))

    def test_does_not_match_inside_a_larger_word(self):
        self.assertFalse(source_contains_term("They overscrutinized it.", "scrutinize"))

    def test_does_not_match_unrelated_term(self):
        self.assertFalse(source_contains_term("They examined it.", "scrutinize"))

    def test_source_text_index_matches_and_tokenizes_source_once(self):
        transcript = (
            "The reporter scrutinized every detail and backed her colleague up. "
            "Several people were waiting."
        )
        with patch.object(
            matching,
            "_tokens_with_spans",
            wraps=matching._tokens_with_spans,
        ) as tokenize:
            index = SourceTextIndex.from_text(transcript)
            self.assertTrue(index.contains_term("scrutinize"))
            self.assertTrue(index.contains_term("back up"))
            self.assertTrue(index.contains_term("person"))
            self.assertFalse(index.contains_term("alibi"))

        source_calls = [
            call for call in tokenize.call_args_list if call.args == (transcript,)
        ]
        self.assertEqual(len(source_calls), 1)
        self.assertEqual(
            index.find_matches("back up"),
            find_term_matches(transcript, "back up"),
        )

    def test_matches_expanded_irregular_verbs_plurals_and_cloze(self):
        cases = (
            ("The rescue team stood by during the search.", "stand by"),
            ("The fortress withstood the siege.", "withstand"),
            ("Rebels overthrew the regime.", "overthrow"),
            ("The court upheld the ruling.", "uphold"),
            ("She underwent a lengthy recovery.", "undergo"),
            ("They tore down the old warehouse.", "tear down"),
            ("He clung to the railing.", "cling"),
            ("They strove for perfection.", "strive"),
            ("The city faced multiple crises.", "crisis"),
            ("Scientists studied rare phenomena.", "phenomenon"),
            ("Their hypotheses were confirmed.", "hypothesis"),
            ("The criteria were strict.", "criterion"),
            ("That was the worst outcome.", "bad"),
        )
        for sentence, lemma in cases:
            with self.subTest(sentence=sentence, lemma=lemma):
                self.assertTrue(source_contains_term(sentence, lemma))

        self.assertEqual(
            derive_blank_sentence(
                "stand by",
                "The rescue team stood by while the divers searched the river.",
            ),
            "The rescue team ___ while the divers searched the river.",
        )
