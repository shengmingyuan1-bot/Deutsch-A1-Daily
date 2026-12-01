# Deutsch A1 Daily

[简体中文](README.zh-CN.md) · [Content sources](CONTENT_SOURCES.md) · [Content license status](CONTENT_LICENSE.md) · [Speech review](docs/SPEECH_REVIEW.md)

**v0.1.0 — public source preview. No open-source or teaching-content license has been granted. All applicable rights are reserved; see CONTENT_LICENSE.md.** The interface is Simplified Chinese. This directory is separate from the owner's personal learning app.

## What this edition contains

The reusable study interface, 28-day plan component, vocabulary/grammar/listening/reading/speaking/writing views, SQLite progress, timers and conflict handling are retained for technical testing. The existing private course is **not included**. This candidate contains only **one newly written demo topic (six vocabulary entries) and one email sample**. Plan days repeat this demo; this is not a full A1 curriculum, an official exam bank or an official publisher product.

There are no personal records, imported databases, generated MP3 files, official teaching media or copied Git history. New learner data is created locally, not shipped with source.

Architecture: plain HTML/CSS/JavaScript in `web/`; Python's local HTTP server in `main.py`; SQLite initialization in `database.py`; revisioned storage in `study_storage.py`; provider boundary in `voice_service.py`. No front-end framework, external CDN, third-party font or JavaScript runtime package is bundled.

## Run

Python 3.10+ with SQLite is sufficient. There are **no third-party runtime requirements** in this candidate.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

Open `http://127.0.0.1:8766/`. The private edition normally uses port 8765. This edition uses its own database, browser storage key, question-pack ID and `A1_DAILY_PUBLIC_*` environment variables. Do not copy private databases, browser exports or audio into it. Imports without the public demo pack ID are rejected.

| Variable | Default |
| --- | --- |
| Host (fixed, not an environment option) | `127.0.0.1` |
| `A1_DAILY_PUBLIC_PORT` | `8766` |
| `A1_DAILY_PUBLIC_DB_PATH` | `data/public-study.db` |
| `A1_DAILY_PUBLIC_AUDIO_CACHE` | `audio_cache` (unused while speech is disabled) |

`--port`, `--no-browser`, `--init-db` and `--version` are supported. `--host` accepts loopback names only; LAN/public listening is removed. Mobile remote access is unavailable in this edition. No firewall or cloud changes happen automatically.

## Speech is intentionally disabled

The personal edition's working Edge TTS is unchanged. This candidate **does not install or include an Edge adapter, call an online endpoint, ship a voice model, or read an audio cache by default**. Playback controls explain that speech is disabled. Listening comprehension can be reviewed as a text-based technical demo, but actual listening training is not available until an authorized provider is integrated.

`voice_service.py` defines `SpeechRequest`, `SpeechProvider` and a disabled default provider. Future system speech, Piper or Azure adapters must be separately reviewed. Those adapters are plans, not implemented services. A library license, service-use right, model license and output-redistribution right are separate questions. See [the review](docs/SPEECH_REVIEW.md).

## Privacy, copyright and release gate

Official resources are links only. The former private learning content and all audio are excluded because provenance/redistribution rights remain unconfirmed; exclusion is not an accusation that the old material is infringing. The new demo was written for this review from general beginner-language skills, without rewriting or extracting an official exercise. Language/editorial review and expansion remain future work. Public availability is not a grant of reuse rights.

Review `CONTENT_SOURCES.md`, `CONTENT_LICENSE.md`, `THIRD_PARTY_NOTICES.md` and `RELEASE_FILES.txt`. No root `LICENSE` is added. Code, authored content, third-party notices and service/model rights are not conflated. Older source-review ZIP files from the private project are **not substitutes for this separated candidate**.

This is a public source preview, not yet an open-source-licensed release. See [license options and commercial implications](docs/LICENSE_OPTIONS.md); the owner must explicitly choose a license before reuse rights are granted.

```powershell
python -X utf8 -m unittest discover -s tests -v
node tests/test_sync.cjs
node tests/test_metrics.cjs
node tests/test_demo.cjs
python tools/audit_release.py
```

Tests use temporary databases and a test-only provider stub. They do not call Edge or other online services. Real iPhone Safari, optional providers, full-course content, PWA and cloud deployment remain unverified/unimplemented as applicable. Read `CONTRIBUTING.md` and `SECURITY.md` before contributing; share only files in RELEASE_FILES.txt; keep runtime data and private audit materials outside the repository.

## Screenshots and roadmap

No screenshots are bundled yet. Follow the [screenshot guide](docs/screenshots/README.md) using the isolated demo, fictional progress and no personal browser chrome. Missing screenshots are not represented as completed verification.

Future work: choose an explicit code/content license, independently expand and review the course, select an authorized optional speech provider, then validate accessibility and real mobile devices. PWA/offline installation and authenticated hosting are future work.
