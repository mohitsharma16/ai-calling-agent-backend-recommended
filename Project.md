# Project Overview: College AI Calling Agent Backend

## What this project is
This repository is a FastAPI backend for an **AI-powered college phone inquiry assistant**. It is designed to answer common college questions over voice calls, primarily through Twilio webhooks, with optional Google Cloud speech services.

In plain terms:
- A caller phones the college number.
- Twilio sends webhook events to this backend.
- The backend captures speech, detects intent, fetches an FAQ answer, and replies with generated voice prompts.
- If the question is unclear, it transfers the call to a human staff number.
- It logs call details and exposes APIs for FAQ management and call analytics.

## Primary goals
- Automate repetitive college inquiry calls (admissions, fees, timings, location, courses).
- Support multilingual interactions (English + Hindi + Marathi in design).
- Keep a record of call activity for dashboard/reporting.
- Fall back to human transfer for unresolved queries.

## Tech stack
- Python + FastAPI
- SQLAlchemy async + SQLite (`college_ai.db`)
- Twilio Voice/TwiML integration
- Optional Google Cloud STT/TTS (with mock fallbacks if unavailable)
- Pydantic schemas for API models

## Repository structure
- `app/main.py`: FastAPI app setup, startup hooks, router mounting, health/root endpoints.
- `app/config.py`: Environment-based settings.
- `app/db.py`: Async DB engine/session and model initialization.
- `app/models.py`: DB models (`FAQ`, `CallLog`, `CallInteraction`, `CollegeInfo`).
- `app/schemas.py`: Request/response schemas.
- `app/routers/voice.py`: Twilio webhook endpoints and voice call flow logic.
- `app/routers/simulate.py`: Simulated call endpoint for quick testing.
- `app/routers/faqs.py`: FAQ CRUD endpoints.
- `app/routers/call_logs.py`: Call logs listing, interactions, dashboard stats.
- `app/services/nlu.py`: Rule/keyword-based intent detection + FAQ answer fetch.
- `app/services/stt.py`: Speech-to-text (Google Cloud or mock).
- `app/services/tts.py`: Text-to-speech (Google Cloud or mock).
- `app/services/twilio_service.py`: TwiML response generation and Twilio helper methods.
- `tests/test_simulate.py`: Basic smoke test for `/simulate-call`.
- `.env.template`: Required configuration template.

## How the call flow works
1. Twilio calls `POST /voice/incoming`
- Creates a `CallLog` record.
- Returns TwiML with greeting + `<Gather input="speech">` to capture query.

2. Twilio sends speech to `POST /voice/process`
- Reads `SpeechResult` (or STT from recording URL if needed).
- Detects language and updates call log transcript.
- Checks for goodbye intent (ends call politely).
- Runs NLU intent prediction using keyword scoring.
- Logs interaction in `CallInteraction`.
- If unresolved: marks transfer fields and returns TwiML `<Dial>` to human.
- If resolved: speaks answer and asks for follow-up.

3. Twilio status updates to `POST /voice/status`
- Updates call status, duration, end time.
- Attempts to attach recording URL when completed.

## API surface summary
- `GET /` basic service metadata
- `GET /health` service health/config flags
- `POST /voice/incoming` Twilio inbound voice webhook
- `POST /voice/process` Twilio speech processing webhook
- `POST /voice/status` Twilio call status webhook
- `GET /voice/test` voice service sanity endpoint
- `POST /simulate-call` NLU simulation without real call
- `GET/POST/PUT/DELETE /faqs/*` FAQ management
- `GET /call-logs/` call listing/filtering
- `GET /call-logs/stats` dashboard statistics
- `GET /call-logs/{call_id}/interactions` per-call turn history

## Data model summary
- `FAQ`: intent-question-answer pairs with language, keywords, active flag.
- `CallLog`: per-call metadata, transcript, intent/answer match, transfer info, timestamps.
- `CallInteraction`: turn-level user input and AI response during a call.
- `CollegeInfo`: generic key-value college information table (currently not deeply used).

## NLU behavior (current implementation)
- Purely rule-based/keyword matching, no external LLM.
- Includes intent keyword dictionaries and confidence thresholds.
- Handles greeting detection.
- Fetches answer from FAQ DB by intent + language, with English fallback.
- Low-confidence/unknown queries trigger transfer suggestion.

## Setup and run
1. Install dependencies: `pip install -r requirements.txt`
2. Create `.env` from `.env.template`
3. Start API: `uvicorn app.main:app --reload`

Note: There is also `app/run.py`, but import style in codebase is tuned to run in a way that top-level modules (`routers`, `db`, etc.) are importable from the working directory context.

## Current status and gaps observed
- Core backend logic is implemented and coherent for a prototype.
- Defaults and mock services allow local development without Twilio/Google credentials.
- Startup seeds default FAQs if missing.
- Test suite exists but is minimal (single smoke test).
- In this environment, `pytest` command is not installed, so tests could not be executed here.
- Some strings show encoding artifacts in terminal output (likely file encoding/display mismatch), especially Hindi/Marathi text.
- Imports are mostly absolute module-style (`from routers import ...`) which may be sensitive to how the app is launched.

## What this project is trying to achieve overall
This is a **production-intent MVP backend** for automating college phone support using telephony + speech + intent classification, with a graceful human handoff model and operational logs for monitoring.

It solves the practical workflow of:
- answering FAQs quickly,
- reducing staff load,
- preserving caller experience with multilingual support,
- and escalating edge cases to human staff.
