# Filmocabulary

Filmocabulary is a smart vocabulary learning web-app that transforms film subtitles into personalized study materials. It automatically extracts rare and useful vocabulary from films, complete with definitions and real context, and helps you retain them through active-recall quizzes, mastery tracking, and a focused Learning Pool.

## Features

- Universal OpenAI-compatible LLM integration with structured, validated output
- Automatic English subtitle lookup through OpenSubtitles
- Optional `.srt` or `.txt` upload when automatic lookup is unavailable
- Local subtitle cleaning and per-user caching to avoid repeated downloads and preparation
- Saved movie library with vocabulary management
- Definition, fill-in-the-blank, and mixed practice modes
- Part-of-speech-aware distractors for five-option definition and cloze questions
- Definition or cloze practice for any Words Explorer filter, without changing progress
- A focused Learning Pool plus new, learning, and mastered progress tracking
- HTMX and native JavaScript interactions without full-page reloads

## Stack

- Python 3.11+
- Django 5.2
- SQLite
- HTMX, native JavaScript, and custom CSS
- Pydantic for LLM response validation

## Local Setup

Make sure you've configured `.env` before running the server.

### Linux and macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
cp .env.example .env
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
Copy-Item .env.example .env
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

If PowerShell blocks activation:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

## Configuration

Vocabulary generation is powered by LLM. Connect your own model with your API key.
Any provider that supports openai-compatible chat completions and json schema structured outputs are allowed.
Configure the API key, model, and provider base URL.

Example for Fireworks:

```dotenv
# .env
...
LLM_API_KEY=your-fireworks-key
LLM_MODEL=accounts/fireworks/models/your-model-name
LLM_BASE_URL=https://api.fireworks.ai/inference/v1
LLM_TEMPERATURE=0.2
LLM_REASONING_EFFORT=none
LLM_EDITORIAL_REVIEW=False
...
```

For the best balance of vocabulary quality, yield, speed, and token cost, start with `LLM_TEMPERATURE=0.2`, `LLM_REASONING_EFFORT=none` (omit if your model does not support reasoning controls), and `LLM_EDITORIAL_REVIEW=False`.

Automatic subtitle grounding is optional but also recommended:
```dotenv
# .env
...
VOCABULARY_AUTO_SOURCE_PROVIDER=opensubtitles
OPENSUBTITLES_API_KEY=your-key
OPENSUBTITLES_USER_AGENT=Filmocabulary v1.0
...
```

See `.env.example` for descriptions and OpenAI/Gemini/custom-provider examples.

## Generation Behavior

For short sources or title-only generation, Filmocabulary makes a single structured LLM
request. For full-length movie transcripts, it automatically splits the cleaned dialogue
into 2 halves or 4 acts, extracts from each part in parallel, deduplicates recurring
terms, and interleaves the results round-robin so the entire film is covered evenly.

It asks for a small surplus of candidates so duplicated, ungrounded, invalid, or
ultra-common A1-A2 bare single-word entries can be excluded during validation without
touching phrasal verbs, idioms, or collocations. Only vocabulary that passes validation
is saved. If fewer words qualify than requested, the good results are kept and the
system does not make a refill request.

### Optional Editorial Review

Editorial review runs an extra LLM review request over the extracted candidates. It can
clean up headwords, refine CEFR ratings, and drop items that are too specialized or not
broadly useful.

It is disabled by default (`LLM_EDITORIAL_REVIEW=False`) because parallel multi-act
extraction and the A1-A2 single-word filter already deliver strong single-pass quality at
lower latency and token cost. Enable it when the extra audit pass is worth the additional
tokens:

```env
LLM_EDITORIAL_REVIEW=True
```

### Subtitle Preparation

When subtitles are available, Filmocabulary cleans them before sending them to the model.
It strips timestamps, SDH hearing-impaired tags, music cues, subtitle ads, repeated lines,
and empty backchannel chatter while keeping the movie's full spoken dialogue intact. The
cleaned dialogue is cached per user so it does not need to be downloaded and prepared again
for every request.

Each generated card is checked independently. One bad card does not discard the others,
and an item can still be used in definition quizzes even when a safe cloze sentence cannot
be created for it. Usage logs record counts and token usage without recording subtitle or
generated vocabulary content.

## Tests

```powershell
python manage.py test
python manage.py check
python manage.py makemigrations --check --dry-run
```

## Prompt Benchmarking

The benchmark command uses the same vocabulary extraction, subtitle cleaning,
grounding, and validation pipeline as the application, while running entirely in
memory and independently of the SQLite database. This makes it easy to inspect and
compare generated vocabulary while refining prompts.

```bash
python manage.py benchmark_prompt --help
python manage.py benchmark_prompt -m "The Matrix" -y 1999 -l 100 --words-only -o ../the_matrix_1999.json
```

Without `--output`, the command pretty-prints the artifact to the console. With an output
path, it atomically creates or replaces that JSON file and prints only a short summary.
Full artifacts report extraction yield, reviewed yield, and editorial filtering
separately, so prompt iterations remain comparable when the review stage removes cards.

Without `--source-file`, the command attempts the configured OpenSubtitles acquisition
path, cleans the downloaded English subtitles entirely in memory, and reports the
provider, IMDb ID, subtitle source ID, and source fingerprint. It never reads or writes
the application's subtitle cache. Acquisition failures are reported before the command
visibly falls back to model knowledge. Local sources must be `.txt` or `.srt`; they use
the same cleaning pipeline and bypass automatic acquisition.

Use `--words-only` to write
or print the accepted vocabulary array without the metadata wrapper when comparing prompt
variants side by side; source provenance is still printed to the terminal.

## Home Production

See [PRODUCTION.md](PRODUCTION.md)

## Preview

<img width="1633" height="961" alt="Image" src="https://github.com/user-attachments/assets/3d00b905-1326-48d2-a03f-f1501aa69e53" />

---

<img width="1632" height="962" alt="Image" src="https://github.com/user-attachments/assets/ef693abc-c42a-4573-bbea-03f88349ab1c" />

---

<img width="1638" height="959" alt="Image" src="https://github.com/user-attachments/assets/abf97d8b-8fa2-41d4-b646-b4bb729e795e" />


