# 📞 College AI Calling Agent — Project Documentation

> An AI-powered voice assistant that automatically handles college inquiry calls using Twilio, NLP, and optional Google Cloud Speech services, with graceful fallback to human staff.

---

## Table of Contents

1. [Project Idea](#1-project-idea)
2. [How It Works — Big Picture](#2-how-it-works--big-picture)
3. [Tech Stack](#3-tech-stack)
4. [Repository Structure](#4-repository-structure)
5. [Architecture Overview](#5-architecture-overview)
6. [Call Flow — Step by Step](#6-call-flow--step-by-step)
7. [Data Models](#7-data-models)
8. [API Endpoints](#8-api-endpoints)
9. [Core Services](#9-core-services)
10. [NLU — Intent Detection](#10-nlu--intent-detection)
11. [Configuration & Environment Variables](#11-configuration--environment-variables)
12. [Setup & Running Locally](#12-setup--running-locally)
13. [Testing](#13-testing)
14. [Known Limitations & Future Improvements](#14-known-limitations--future-improvements)

---

## 1. Project Idea

Colleges receive a high volume of repetitive phone inquiries every day — "What are admission requirements?", "What are your fees?", "Where is the campus located?". Answering these manually ties up staff and leads to long wait times.

**The College AI Calling Agent** solves this by:

- Automatically answering a caller's question using a built-in FAQ database
- Supporting **multilingual interactions** (English, Hindi, Marathi)
- Logging all call activity for analytics and reporting
- **Transferring to a human staff member** if the question is too complex or unrecognized

This is a **production-intent MVP backend** — all the core plumbing is in place for a real telephony deployment using Twilio.

---

## 2. How It Works — Big Picture

```
Caller dials college number
        │
        ▼
  Twilio receives call
        │
        ▼
 POST /voice/incoming  ──▶  Backend creates CallLog
        │                   Returns TwiML greeting + <Gather speech>
        ▼
  Caller speaks their question
        │
        ▼
 POST /voice/process   ──▶  Transcript received (Twilio STT or Google Cloud STT)
        │                   Language detected
        │                   NLU service predicts intent
        │                   Answer fetched from FAQ DB
        │
        ├── Confident answer found ──▶ Speak answer, ask for follow-up
        │
        └── Low confidence / unknown ──▶ Transfer to human staff (Twilio <Dial>)
        │
        ▼
 POST /voice/status    ──▶  Call ended — update duration, status, recording URL
```

---

## 3. Tech Stack

| Layer | Technology |
|---|---|
| **Web Framework** | Python + FastAPI (async) |
| **Database** | SQLite via SQLAlchemy async (`aiosqlite`) |
| **Telephony** | Twilio Voice + TwiML |
| **Speech-to-Text** | Google Cloud STT (with mock fallback) |
| **Text-to-Speech** | Google Cloud TTS (with mock fallback) |
| **NLU / Intent** | Rule/keyword-based (no external LLM required) |
| **Data Validation** | Pydantic v2 schemas |
| **Config** | python-dotenv `.env` file |
| **Testing** | pytest + httpx |

---

## 4. Repository Structure

```
ai-calling-agent-backend-recommended/
│
├── app/
│   ├── main.py                  # FastAPI app setup, startup, CORS, router mounting
│   ├── config.py                # Settings loaded from environment variables
│   ├── db.py                    # Async DB engine, session factory, init/migrations
│   ├── models.py                # SQLAlchemy ORM models (FAQ, CallLog, etc.)
│   ├── schemas.py               # Pydantic request/response schemas
│   ├── utils.py                 # Shared utility helpers
│   ├── run.py                   # Alternative entry point
│   │
│   ├── routers/
│   │   ├── voice.py             # Twilio webhook endpoints (incoming, process, status)
│   │   ├── simulate.py          # Simulated call endpoint (no Twilio needed)
│   │   ├── faqs.py              # FAQ CRUD endpoints
│   │   └── call_logs.py         # Call logs, stats, per-call interactions
│   │
│   └── services/
│       ├── nlu.py               # Intent detection + FAQ answer lookup
│       ├── stt.py               # Speech-to-text (Google Cloud or mock)
│       ├── tts.py               # Text-to-speech (Google Cloud or mock)
│       └── twilio_service.py    # TwiML builders, signature validation, call helpers
│
├── tests/
│   └── test_simulate.py         # Basic smoke test for /simulate-call
│
├── .env.template                # Required config variables template
├── requirements.txt             # Python dependencies
├── pytest.ini                   # Test configuration
├── college_ai.db                # SQLite database (auto-created on first run)
├── DOCUMENTATION.md             # ← You are here
└── Project.md                   # Condensed project overview
```

---

## 5. Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                        FastAPI App                          │
│                        (main.py)                            │
│                                                             │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌───────────┐  │
│  │  /voice  │  │  /faqs   │  │/call-logs│  │ /simulate │  │
│  │ (Twilio  │  │  (CRUD)  │  │(analytics│  │ (testing) │  │
│  │ webhooks)│  │          │  │ /stats)  │  │           │  │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └─────┬─────┘  │
│       │             │             │               │         │
│  ┌────▼─────────────▼─────────────▼───────────────▼─────┐  │
│  │                  SQLAlchemy Async Session             │  │
│  │               SQLite (college_ai.db)                 │  │
│  └──────────────────────────────────────────────────────┘  │
│                                                             │
│  ┌────────────────────┐  ┌──────────────────────────────┐  │
│  │   NLU Service      │  │  Twilio Service               │  │
│  │  (intent matching) │  │  (TwiML + validation)         │  │
│  └────────────────────┘  └──────────────────────────────┘  │
│                                                             │
│  ┌────────────────────┐  ┌──────────────────────────────┐  │
│  │   STT Service      │  │  TTS Service                 │  │
│  │  (Google / mock)   │  │  (Google / mock)             │  │
│  └────────────────────┘  └──────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

---

## 6. Call Flow — Step by Step

### Step 1 — Incoming Call (`POST /voice/incoming`)

1. Twilio calls this endpoint when a new call arrives at the college number.
2. The backend **validates the Twilio webhook signature** for security.
3. A new `CallLog` record is created in the database with `call_sid`, caller's `from_number`, `to_number`, and status.
4. The backend returns a **TwiML XML response** that:
   - Greets the caller (e.g., "Welcome to ABC College, how can I help you?")
   - Uses `<Gather input="speech">` to listen for the caller's query
   - Points the gathered speech to `/voice/process`

---

### Step 2 — Speech Processing (`POST /voice/process`)

1. Twilio sends the caller's spoken text via `SpeechResult` form field.
2. If `SpeechResult` is empty but a `RecordingUrl` is provided, the **STT service** transcribes audio via Google Cloud Speech-to-Text.
3. **Language detection** runs on the transcript (English, Hindi, Marathi).
4. The transcript and confidence are saved to the `CallLog`.
5. **Goodbye detection** — if the caller says "bye" / "thank you" / "that's all", the call ends gracefully.
6. The **NLU service** runs keyword scoring against known intents.
7. A `CallInteraction` record is created for this turn.
8. **Decision branch:**
   - ✅ **High confidence match** → `<Say>` the answer and `<Gather>` follow-up question
   - ❌ **Low confidence / unknown** → `<Dial>` transfers to human staff number

---

### Step 3 — Status Updates (`POST /voice/status`)

1. Twilio sends status updates as the call progresses (`in-progress`, `completed`, `failed`, etc.).
2. The backend updates `CallLog.call_status`, `call_duration`, and `ended_at`.
3. On call completion, the backend attempts to retrieve the **recording URL** from Twilio and stores it.

---

## 7. Data Models

### `FAQ` Table

Stores question-answer pairs indexed by intent.

| Column | Type | Description |
|---|---|---|
| `id` | Integer PK | Auto-increment ID |
| `intent` | String | Intent name (e.g., `admission`, `fees`) |
| `question` | Text | Representative question for this intent |
| `answer` | Text | The response to give the caller |
| `language` | String | Language code (`en`, `hi`, `mr`) |
| `is_active` | Boolean | Whether FAQ is enabled |
| `keywords` | JSON | Keywords for matching (e.g., `["fee", "fees", "tuition"]`) |
| `created_at` | DateTime | Creation timestamp |
| `updated_at` | DateTime | Last updated timestamp |

> **Unique constraint:** `(intent, language)` — one answer per intent per language.

---

### `CallLog` Table

One record per phone call.

| Column | Type | Description |
|---|---|---|
| `call_sid` | String (unique) | Twilio's unique call identifier |
| `from_number` | String | Caller's phone number |
| `to_number` | String | College's Twilio number |
| `call_status` | String | `in-progress`, `completed`, `failed`, etc. |
| `call_duration` | Integer | Duration in seconds |
| `audio_url` | String | URL to call recording |
| `transcript` | Text | Full caller speech transcript |
| `language_detected` | String | Detected language code |
| `confidence_score` | Float | STT confidence |
| `matched_intent` | String | NLU-detected intent |
| `matched_answer` | Text | Answer returned to caller |
| `raw_nlu_response` | JSON | Full NLU result payload |
| `was_transferred` | Boolean | Whether call was sent to human |
| `transferred_to` | String | Number it was transferred to |
| `transfer_reason` | String | Reason for transfer |
| `started_at` | DateTime | Call start time |
| `ended_at` | DateTime | Call end time |

---

### `CallInteraction` Table

One record per **turn** (caller utterance + AI response) within a call.

| Column | Type | Description |
|---|---|---|
| `call_log_id` | Integer (FK) | Links to `CallLog` |
| `sequence_number` | Integer | Turn order in the call |
| `user_input` | Text | What the caller said |
| `ai_response` | Text | What the AI responded |
| `intent_detected` | String | Detected intent for this turn |
| `confidence_score` | Float | NLU confidence |
| `user_audio_url` | String | URL to caller audio clip |
| `ai_audio_url` | String | URL to AI's audio response |

---

### `CollegeInfo` Table

Generic key-value store for college metadata (reserved for future use).

| Column | Type | Description |
|---|---|---|
| `category` | String | Category (e.g., `admission`, `facilities`) |
| `key` | String | Info key |
| `value` | Text | Info value |
| `language` | String | Language code |
| `is_active` | Boolean | Active flag |

---

## 8. API Endpoints

### Core

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Service info, college details, version |
| `GET` | `/health` | Health check — DB, Twilio, Google Cloud status |

### Voice (Twilio Webhooks)

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/voice/incoming` | Handle incoming Twilio voice call |
| `POST` | `/voice/process` | Process caller's speech + return AI answer |
| `POST` | `/voice/status` | Handle call status updates from Twilio |
| `GET` | `/voice/test` | Sanity check — verify voice service config |

### Simulation (No Twilio Required)

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/simulate-call` | Test NLU with a text query without a real call |

### FAQ Management

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/faqs/` | List all FAQs (filterable by language/intent) |
| `POST` | `/faqs/` | Create a new FAQ |
| `GET` | `/faqs/{id}` | Get a specific FAQ |
| `PUT` | `/faqs/{id}` | Update an existing FAQ |
| `DELETE` | `/faqs/{id}` | Delete a FAQ |

### Call Analytics

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/call-logs/` | List all call logs (filterable) |
| `GET` | `/call-logs/stats` | Dashboard statistics (total calls, transfers, etc.) |
| `GET` | `/call-logs/{call_id}/interactions` | All turns for a specific call |

---

## 9. Core Services

### `nlu.py` — Natural Language Understanding

- Purely **rule-based**, no external LLM dependency.
- Maintains a dictionary of **intents → keywords** (e.g., `admission → ["admission", "apply", "enroll"]`).
- Scores incoming transcript against all intents by counting keyword matches.
- If confidence exceeds threshold → retrieves answer from `FAQ` table (by intent + language, with English fallback).
- If confidence is too low → sets `should_transfer = True` to route to human.

**Supported intents (built-in):**
`admission`, `fees`, `timings`, `location`, `courses`, `greeting`, `goodbye`

---

### `stt.py` — Speech-to-Text

- Primary: **Google Cloud Speech-to-Text** (configured via service account credentials).
- Fallback: **Mock STT** — returns the input text as-is (for local dev without Google credentials).
- Includes `detect_language()` method using simple character/word heuristics for Hindi and Marathi detection.

---

### `tts.py` — Text-to-Speech

- Primary: **Google Cloud Text-to-Speech** — generates audio from AI response text.
- Fallback: **Mock TTS** — returns a placeholder audio indicator.

---

### `twilio_service.py` — Twilio Integration

Handles all TwiML generation and Twilio API calls:

| Method | Purpose |
|---|---|
| `create_initial_response()` | Returns greeting TwiML with `<Gather>` |
| `create_response_with_answer()` | Returns TwiML speaking the AI answer, optionally gathering follow-up |
| `create_transfer_response()` | Returns TwiML `<Dial>` to transfer to human staff |
| `create_error_response()` | Returns a polite error message TwiML |
| `validate_signature()` | Verifies Twilio webhook HMAC signature |
| `get_recording_url()` | Fetches recording URL from Twilio API for completed calls |
| `detect_goodbye()` | Checks if caller's text signals end of call |

---

## 10. NLU — Intent Detection

The NLU pipeline runs as follows:

```
Transcript (text)
      │
      ▼
Normalize (lowercase, strip punctuation)
      │
      ▼
Score each intent by counting keyword matches
      │
      ▼
Best intent = intent with highest score
      │
      ├─ Score > threshold ──▶ Query FAQ DB (intent + language)
      │                         ├─ Match found ──▶ Return answer
      │                         └─ No match ──▶ Try English fallback
      │
      └─ Score ≤ threshold ──▶ should_transfer = True
                                transfer_reason = "Low confidence"
```

**Design rationale:** Keeping NLU rule-based means zero external API costs, zero latency from LLM calls, and full control over intent accuracy. It can be upgraded to an LLM classifier later by replacing the `predict_intent()` method.

---

## 11. Configuration & Environment Variables

Copy `.env.template` to `.env` and fill in values:

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `sqlite+aiosqlite:///./college_ai.db` | Database connection string |
| `TWILIO_ACCOUNT_SID` | _(empty)_ | Twilio Account SID |
| `TWILIO_AUTH_TOKEN` | _(empty)_ | Twilio Auth Token |
| `TWILIO_PHONE_NUMBER` | _(empty)_ | College's Twilio phone number |
| `TWILIO_VALIDATE_SIGNATURE` | `False` | Enable webhook signature validation |
| `GOOGLE_CLOUD_CREDENTIALS_PATH` | _(empty)_ | Path to Google service account JSON |
| `GOOGLE_CLOUD_PROJECT_ID` | _(empty)_ | Google Cloud project ID |
| `BASE_URL` | `http://localhost:8000` | Public URL (used in TwiML callbacks) |
| `DEBUG` | `True` | Enable debug logging |
| `ADMIN_API_KEY` | _(empty)_ | API key for admin endpoints |
| `COLLEGE_NAME` | `ABC College` | College name used in responses |
| `COLLEGE_PHONE` | `+1234567890` | Human staff fallback number |
| `OFFICE_HOURS` | `9 AM to 5 PM, Mon–Sat` | Office hours used in FAQ answers |
| `DEFAULT_LANGUAGE` | `en-US` | Default language for voice responses |

**Supported languages:** `en-US` (English), `hi-IN` (Hindi), `mr-IN` (Marathi)

---

## 12. Setup & Running Locally

### Prerequisites

- Python 3.9+
- A Twilio account (optional for local testing — use `/simulate-call` instead)
- Google Cloud credentials (optional — mock fallbacks work without them)

### Installation

```bash
# 1. Install Python dependencies
pip install -r requirements.txt

# 2. Set up environment
copy .env.template .env
# Edit .env with your credentials

# 3. Start the development server
uvicorn app.main:app --reload
```

The API will be available at: `http://localhost:8000`

Interactive API docs (Swagger UI): `http://localhost:8000/docs`

### Testing Without Twilio

Use the `/simulate-call` endpoint to test NLU responses directly:

```bash
curl -X POST http://localhost:8000/simulate-call \
  -H "Content-Type: application/json" \
  -d '{"query": "What are the admission requirements?", "language": "en"}'
```

### Exposing to Twilio (Production/Staging)

Twilio must be able to reach your webhooks over the internet. Use [ngrok](https://ngrok.com/) for local testing:

```bash
ngrok http 8000
# Copy the HTTPS URL and set it in Twilio console as the Voice webhook
# Also update BASE_URL in your .env
```

---

## 13. Testing

```bash
# Run the test suite
pytest

# Run with verbose output
pytest -v tests/
```

Currently the test suite contains a smoke test (`tests/test_simulate.py`) that verifies the `/simulate-call` endpoint returns a valid response.

> **Note:** `pytest` must be installed separately in your virtual environment (`pip install pytest httpx`).

---

## 14. Known Limitations & Future Improvements

### Current Limitations

| Area | Limitation |
|---|---|
| NLU | Rule/keyword-based only — limited to known intents |
| Multi-turn | Each call is a single question/answer; multi-turn conversation is basic |
| Language detection | Heuristic-based, not production-grade |
| Test coverage | Only a single smoke test exists |
| Encoding | Hindi/Marathi text may show encoding artifacts in some terminals |
| Import style | Absolute imports are sensitive to how `uvicorn` is launched |

### Suggested Future Improvements

- [ ] **LLM-powered NLU** — Replace keyword matching with an LLM classifier (e.g., Gemini, GPT-4) for open-ended questions
- [ ] **Multi-turn conversation** — Track conversation state per call for contextual follow-ups
- [ ] **Admin dashboard** — Build a frontend UI for FAQ management and call log analytics
- [ ] **Production database** — Migrate from SQLite to PostgreSQL for concurrent production use
- [ ] **Full test suite** — Expand pytest coverage for all routers and services
- [ ] **Proper language detection** — Integrate a real language detection library (e.g., `langdetect`)
- [ ] **WhatsApp support** — Extend Twilio integration to WhatsApp messages in addition to voice
- [ ] **Hindi/Marathi FAQs** — Add translated FAQ entries for full multilingual support
- [ ] **Analytics dashboard** — Charts for call volume, common intents, transfer rates

---

*Documentation last updated: March 2026*
