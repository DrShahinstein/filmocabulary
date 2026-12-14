import re
from dataclasses import dataclass
from functools import lru_cache


WORD_RE = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)?", re.UNICODE)
APOSTROPHE_TRANSLATION = str.maketrans(
    {
        "\u2018": "'",
        "\u2019": "'",
        "\u02bc": "'",
        "\uff07": "'",
        "`": "'",
    }
)
DASH_TRANSLATION = str.maketrans(
    {
        "-": " ",
        "\u2010": " ",
        "\u2011": " ",
        "\u2012": " ",
        "\u2013": " ",
        "\u2014": " ",
        "\u2212": " ",
    }
)
_CONTRACTIONS: dict[str, tuple[str, ...]] = {
    "can't": ("can", "not"),
    "shan't": ("shall", "not"),
    "won't": ("will", "not"),
}
IRREGULAR_LEMMAS: dict[str, tuple[str, ...]] = {
    "abode": ("abide",),
    "am": ("be",),
    "analyses": ("analysis",),
    "appendices": ("appendix",),
    "are": ("be",),
    "arisen": ("arise",),
    "arose": ("arise",),
    "ate": ("eat",),
    "awoke": ("awake",),
    "awoken": ("awake",),
    "axes": ("axis", "axe"),
    "bacteria": ("bacterium",),
    "bade": ("bid",),
    "bases": ("basis", "base"),
    "beaten": ("beat",),
    "became": ("become",),
    "been": ("be",),
    "befallen": ("befall",),
    "befell": ("befall",),
    "began": ("begin",),
    "begot": ("beget",),
    "begotten": ("beget",),
    "begun": ("begin",),
    "beheld": ("behold",),
    "bent": ("bend",),
    "bereft": ("bereave",),
    "besought": ("beseech",),
    "bespoke": ("bespeak",),
    "bespoken": ("bespeak",),
    "best": ("good",),
    "better": ("good",),
    "bidden": ("bid",),
    "bit": ("bite",),
    "bitten": ("bite",),
    "bled": ("bleed",),
    "blew": ("blow",),
    "blown": ("blow",),
    "bore": ("bear",),
    "born": ("bear",),
    "borne": ("bear",),
    "bought": ("buy",),
    "bound": ("bind",),
    "bred": ("breed",),
    "broke": ("break",),
    "broken": ("break",),
    "brought": ("bring",),
    "built": ("build",),
    "burnt": ("burn",),
    "cacti": ("cactus",),
    "came": ("come",),
    "caught": ("catch",),
    "children": ("child",),
    "chose": ("choose",),
    "chosen": ("choose",),
    "clung": ("cling",),
    "corpora": ("corpus",),
    "crept": ("creep",),
    "crises": ("crisis",),
    "criteria": ("criterion",),
    "curricula": ("curriculum",),
    "data": ("datum",),
    "dealt": ("deal",),
    "diagnoses": ("diagnosis",),
    "dice": ("die",),
    "did": ("do",),
    "does": ("do",),
    "done": ("do",),
    "drank": ("drink",),
    "drawn": ("draw",),
    "dreamt": ("dream",),
    "drew": ("draw",),
    "driven": ("drive",),
    "drove": ("drive",),
    "drunk": ("drink",),
    "drunken": ("drink",),
    "dug": ("dig",),
    "dwelt": ("dwell",),
    "eaten": ("eat",),
    "elder": ("old",),
    "eldest": ("old",),
    "ellipses": ("ellipsis",),
    "fallen": ("fall",),
    "farther": ("far",),
    "farthest": ("far",),
    "fed": ("feed",),
    "feet": ("foot",),
    "fell": ("fall",),
    "felt": ("feel",),
    "fled": ("flee",),
    "flew": ("fly",),
    "flown": ("fly",),
    "flung": ("fling",),
    "foci": ("focus",),
    "forbad": ("forbid",),
    "forbade": ("forbid",),
    "forbidden": ("forbid",),
    "foregone": ("forego",),
    "foresaw": ("foresee",),
    "foreseen": ("foresee",),
    "foretold": ("foretell",),
    "forewent": ("forego",),
    "forgave": ("forgive",),
    "forgiven": ("forgive",),
    "forgone": ("forgo",),
    "forgot": ("forget",),
    "forgotten": ("forget",),
    "formulae": ("formula",),
    "forsaken": ("forsake",),
    "forsook": ("forsake",),
    "forwent": ("forgo",),
    "fought": ("fight",),
    "found": ("find",),
    "froze": ("freeze",),
    "frozen": ("freeze",),
    "fungi": ("fungus",),
    "further": ("far",),
    "furthest": ("far",),
    "gave": ("give",),
    "geese": ("goose",),
    "genera": ("genus",),
    "gilt": ("gild",),
    "given": ("give",),
    "gone": ("go",),
    "got": ("get",),
    "gotten": ("get",),
    "grew": ("grow",),
    "ground": ("grind",),
    "grown": ("grow",),
    "guerilla": ("guerrilla",),
    "guerrilla": ("guerilla",),
    "had": ("have",),
    "has": ("have",),
    "heard": ("hear",),
    "held": ("hold",),
    "hewn": ("hew",),
    "hid": ("hide",),
    "hidden": ("hide",),
    "hove": ("heave",),
    "hung": ("hang",),
    "hypotheses": ("hypothesis",),
    "indices": ("index",),
    "inlaid": ("inlay",),
    "is": ("be",),
    "kept": ("keep",),
    "knelt": ("kneel",),
    "knew": ("know",),
    "known": ("know",),
    "laid": ("lay",),
    "lain": ("lie",),
    "larvae": ("larva",),
    "lay": ("lie",),
    "leant": ("lean",),
    "leapt": ("leap",),
    "learnt": ("learn",),
    "least": ("little",),
    "led": ("lead",),
    "left": ("leave",),
    "lent": ("lend",),
    "less": ("little",),
    "lice": ("louse",),
    "lit": ("light",),
    "lost": ("lose",),
    "made": ("make",),
    "matrices": ("matrix",),
    "meant": ("mean",),
    "media": ("medium",),
    "memoranda": ("memorandum",),
    "men": ("man",),
    "met": ("meet",),
    "mice": ("mouse",),
    "misdealt": ("misdeal",),
    "misheard": ("mishear",),
    "mislaid": ("mislay",),
    "misled": ("mislead",),
    "misspent": ("misspend",),
    "mistaken": ("mistake",),
    "mistook": ("mistake",),
    "misunderstood": ("misunderstand",),
    "more": ("much",),
    "most": ("much",),
    "mown": ("mow",),
    "nebulae": ("nebula",),
    "nuclei": ("nucleus",),
    "oases": ("oasis",),
    "outdid": ("outdo",),
    "outdone": ("outdo",),
    "outgrew": ("outgrow",),
    "outgrown": ("outgrow",),
    "outran": ("outrun",),
    "outshone": ("outshine",),
    "overbore": ("overbear",),
    "overborne": ("overbear",),
    "overcame": ("overcome",),
    "overdid": ("overdo",),
    "overdone": ("overdo",),
    "overdrawn": ("overdraw",),
    "overdrew": ("overdraw",),
    "overheard": ("overhear",),
    "overlaid": ("overlay",),
    "overpaid": ("overpay",),
    "overran": ("overrun",),
    "overridden": ("override",),
    "overrode": ("override",),
    "oversaw": ("oversee",),
    "overseen": ("oversee",),
    "overshot": ("overshoot",),
    "overslept": ("oversleep",),
    "overtaken": ("overtake",),
    "overthrew": ("overthrow",),
    "overthrown": ("overthrow",),
    "overtook": ("overtake",),
    "oxen": ("ox",),
    "paid": ("pay",),
    "parentheses": ("parenthesis",),
    "people": ("person",),
    "phenomena": ("phenomenon",),
    "pled": ("plead",),
    "prognoses": ("prognosis",),
    "proven": ("prove",),
    "radii": ("radius",),
    "ran": ("run",),
    "rang": ("ring",),
    "read": ("read",),
    "rebuilt": ("rebuild",),
    "referenda": ("referendum",),
    "ridden": ("ride",),
    "risen": ("rise",),
    "rode": ("ride",),
    "rose": ("rise",),
    "rung": ("ring",),
    "said": ("say",),
    "sang": ("sing",),
    "sank": ("sink",),
    "sat": ("sit",),
    "saw": ("see",),
    "sawn": ("saw",),
    "seen": ("see",),
    "sent": ("send",),
    "sewn": ("sew",),
    "shaken": ("shake",),
    "shod": ("shoe",),
    "shone": ("shine",),
    "shook": ("shake",),
    "shorn": ("shear",),
    "shot": ("shoot",),
    "shown": ("show",),
    "shrank": ("shrink",),
    "shrunk": ("shrink",),
    "shrunken": ("shrink",),
    "slain": ("slay",),
    "slept": ("sleep",),
    "slew": ("slay",),
    "slid": ("slide",),
    "slung": ("sling",),
    "slunk": ("slink",),
    "smelt": ("smell",),
    "smitten": ("smite",),
    "smote": ("smite",),
    "sold": ("sell",),
    "sought": ("seek",),
    "sown": ("sow",),
    "spat": ("spit",),
    "sped": ("speed",),
    "spelt": ("spell",),
    "spent": ("spend",),
    "spilt": ("spill",),
    "spoilt": ("spoil",),
    "spoke": ("speak",),
    "spoken": ("speak",),
    "sprang": ("spring",),
    "sprung": ("spring",),
    "spun": ("spin",),
    "stank": ("stink",),
    "stimuli": ("stimulus",),
    "stole": ("steal",),
    "stolen": ("steal",),
    "stood": ("stand",),
    "strata": ("stratum",),
    "strewn": ("strew",),
    "stricken": ("strike",),
    "stridden": ("stride",),
    "striven": ("strive",),
    "strode": ("stride",),
    "strove": ("strive",),
    "struck": ("strike",),
    "strung": ("string",),
    "stuck": ("stick",),
    "stung": ("sting",),
    "stunk": ("stink",),
    "sung": ("sing",),
    "sunk": ("sink",),
    "sunken": ("sink",),
    "swam": ("swim",),
    "swept": ("sweep",),
    "swollen": ("swell",),
    "swore": ("swear",),
    "sworn": ("swear",),
    "swum": ("swim",),
    "swung": ("swing",),
    "syllabi": ("syllabus",),
    "symposia": ("symposium",),
    "synopses": ("synopsis",),
    "syntheses": ("synthesis",),
    "taken": ("take",),
    "taught": ("teach",),
    "teeth": ("tooth",),
    "theses": ("thesis",),
    "thought": ("think",),
    "threw": ("throw",),
    "thriven": ("thrive",),
    "throve": ("thrive",),
    "thrown": ("throw",),
    "told": ("tell",),
    "took": ("take",),
    "tore": ("tear",),
    "torn": ("tear",),
    "trod": ("tread",),
    "trodden": ("tread",),
    "unbent": ("unbend",),
    "unbound": ("unbind",),
    "undergone": ("undergo",),
    "underlaid": ("underlay",),
    "underlain": ("underlie",),
    "underlay": ("underlie",),
    "underpaid": ("underpay",),
    "understood": ("understand",),
    "undertaken": ("undertake",),
    "undertook": ("undertake",),
    "underwent": ("undergo",),
    "underwritten": ("underwrite",),
    "underwrote": ("underwrite",),
    "undid": ("undo",),
    "undone": ("undo",),
    "unwound": ("unwind",),
    "upheld": ("uphold",),
    "vertebrae": ("vertebra",),
    "vortices": ("vortex",),
    "was": ("be",),
    "went": ("go",),
    "wept": ("weep",),
    "were": ("be",),
    "withdrawn": ("withdraw",),
    "withdrew": ("withdraw",),
    "withheld": ("withhold",),
    "withstood": ("withstand",),
    "woke": ("wake",),
    "woken": ("wake",),
    "women": ("woman",),
    "won": ("win",),
    "wore": ("wear",),
    "worn": ("wear",),
    "worse": ("bad",),
    "worst": ("bad",),
    "wound": ("wind",),
    "wove": ("weave",),
    "woven": ("weave",),
    "written": ("write",),
    "wrote": ("write",),
    "wrung": ("wring",),
}
SEPARABLE_PARTICLES = frozenset(
    {
        "about",
        "across",
        "after",
        "along",
        "around",
        "away",
        "back",
        "by",
        "down",
        "forward",
        "in",
        "into",
        "off",
        "on",
        "out",
        "over",
        "through",
        "together",
        "up",
    }
)


@dataclass(frozen=True, slots=True)
class TermMatch:
    """One source occurrence represented by the surface spans it matched."""

    spans: tuple[tuple[int, int], ...]


@dataclass(frozen=True, slots=True)
class _Token:
    value: str
    start: int
    end: int


def _expand_token(token: str) -> tuple[str, ...]:
    if token in _CONTRACTIONS:
        return _CONTRACTIONS[token]
    if token.endswith("n't") and len(token) > 3:
        return token[:-3], "not"
    if token.endswith("'re") and len(token) > 3:
        return token[:-3], "are"
    if token.endswith("'ve") and len(token) > 3:
        return token[:-3], "have"
    if token.endswith("'ll") and len(token) > 3:
        return token[:-3], "will"
    if token.endswith("'m") and len(token) > 2:
        return token[:-2], "am"
    return (token,)


def _tokens_with_spans(value: str) -> tuple[_Token, ...]:
    # Both translations are one-character substitutions, so match offsets still
    # refer to the original string.
    normalised = value.translate(APOSTROPHE_TRANSLATION)
    normalised = normalised.translate(DASH_TRANSLATION)
    expanded: list[_Token] = []
    for match in WORD_RE.finditer(normalised):
        token = match.group(0).casefold()
        for value_part in _expand_token(token):
            expanded.append(_Token(value_part, match.start(), match.end()))
    return tuple(expanded)


def normalise_tokens(value: str) -> tuple[str, ...]:
    return tuple(token.value for token in _tokens_with_spans(value))


@lru_cache(maxsize=16_384)
def lemma_candidates(token: str) -> frozenset[str]:
    forms = {token}
    forms.update(IRREGULAR_LEMMAS.get(token, ()))

    if token.endswith("'s") and len(token) > 3:
        forms.add(token[:-2])
    if len(token) > 4 and token.endswith("ies"):
        forms.add(token[:-3] + "y")
    elif len(token) > 4 and token.endswith("ves"):
        forms.add(token[:-3] + "f")
        forms.add(token[:-3] + "fe")
    elif len(token) > 4 and token.endswith(("ches", "shes", "sses", "xes", "zes")):
        forms.add(token[:-2])
    elif len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
        forms.add(token[:-1])

    if len(token) > 4 and token.endswith("ied"):
        forms.add(token[:-3] + "y")
    elif len(token) > 4 and token.endswith("ed"):
        stem = token[:-2]
        forms.add(stem)
        forms.add(stem + "e")
        if len(stem) > 2 and stem[-1] == stem[-2]:
            forms.add(stem[:-1])

    if len(token) > 5 and token.endswith("ing"):
        stem = token[:-3]
        forms.add(stem)
        forms.add(stem + "e")
        if len(stem) > 2 and stem[-1] == stem[-2]:
            forms.add(stem[:-1])

    if len(token) > 4 and token.endswith("ier"):
        forms.add(token[:-3] + "y")
    elif len(token) > 4 and token.endswith("er"):
        stem = token[:-2]
        forms.add(stem)
        forms.add(stem + "e")
        if len(stem) > 2 and stem[-1] == stem[-2]:
            forms.add(stem[:-1])

    if len(token) > 5 and token.endswith("iest"):
        forms.add(token[:-4] + "y")
    elif len(token) > 5 and token.endswith("est"):
        stem = token[:-3]
        forms.add(stem)
        forms.add(stem + "e")
        if len(stem) > 2 and stem[-1] == stem[-2]:
            forms.add(stem[:-1])

    if len(token) > 5 and token.endswith("ily"):
        forms.add(token[:-3] + "y")
    elif len(token) > 5 and token.endswith("ly"):
        stem = token[:-2]
        forms.add(stem)
        if stem.endswith("ical"):
            forms.add(stem[:-2])

    return frozenset(forms)


def _tokens_match(left: str, right: str) -> bool:
    return bool(lemma_candidates(left) & lemma_candidates(right))


def _find_term_matches(
    source_text: str,
    source_tokens: tuple[_Token, ...],
    term: str,
) -> tuple[TermMatch, ...]:
    target = term.strip()
    if not target:
        return ()

    exact_pattern = re.compile(rf"(?<!\w){re.escape(target)}(?!\w)", re.IGNORECASE)
    exact_spans = tuple(match.span() for match in exact_pattern.finditer(source_text))
    matches: set[tuple[tuple[int, int], ...]] = {
        (span,) for span in exact_spans
    }

    def overlaps_exact(spans: tuple[tuple[int, int], ...]) -> bool:
        return any(
            span_start < exact_end and exact_start < span_end
            for span_start, span_end in spans
            for exact_start, exact_end in exact_spans
        )

    term_tokens = normalise_tokens(target)
    if not source_tokens or not term_tokens:
        return tuple(TermMatch(spans) for spans in sorted(matches))

    term_length = len(term_tokens)
    for start in range(len(source_tokens) - term_length + 1):
        if all(
            _tokens_match(source_tokens[start + offset].value, expected)
            for offset, expected in enumerate(term_tokens)
        ):
            first = source_tokens[start]
            last = source_tokens[start + term_length - 1]
            spans = ((first.start, last.end),)
            if not overlaps_exact(spans):
                matches.add(spans)

    if len(term_tokens) == 2 and term_tokens[1] in SEPARABLE_PARTICLES:
        verb, particle = term_tokens
        for start, source_token in enumerate(source_tokens):
            if not _tokens_match(source_token.value, verb):
                continue
            for offset, following in enumerate(
                source_tokens[start + 1 : start + 5],
                start=1,
            ):
                if not _tokens_match(following.value, particle):
                    continue
                # The contiguous pass already recorded the adjacent form as one
                # blankable span. Only add genuinely separated phrasal verbs here.
                if offset == 1:
                    continue
                spans = (
                    (source_token.start, source_token.end),
                    (following.start, following.end),
                )
                if not overlaps_exact(spans):
                    matches.add(spans)

    return tuple(TermMatch(spans) for spans in sorted(matches))


@dataclass(frozen=True, slots=True)
class SourceTextIndex:
    """Pre-tokenized source text for repeated morphological term matching."""

    text: str
    tokens: tuple[_Token, ...]

    @classmethod
    def from_text(cls, source_text: str) -> "SourceTextIndex":
        return cls(text=source_text, tokens=_tokens_with_spans(source_text))

    def find_matches(self, term: str) -> tuple[TermMatch, ...]:
        return _find_term_matches(self.text, self.tokens, term)

    def contains_term(self, term: str) -> bool:
        return bool(self.find_matches(term))


def find_term_matches(source_text: str, term: str) -> tuple[TermMatch, ...]:
    """Return morphological term matches with their original surface spans."""
    if not term.strip():
        return ()
    return _find_term_matches(source_text, _tokens_with_spans(source_text), term)


def source_contains_term(source_text: str, term: str) -> bool:
    return bool(find_term_matches(source_text, term))
