# Changelog

## 2026-03-08

### Added
- Added `app/__init__.py` so the backend is treated as a package and supports stable `app.*` imports.
- Added schema migration helper `migrate_faq_uniqueness()` in `app/db.py` to migrate FAQ uniqueness from `intent` to `(intent, language)` for SQLite databases.
- Added `app/CHANGELOG.md` to track backend changes.

### Changed
- Standardized imports across the codebase to package imports (`from app...`) in:
  - `app/main.py`
  - `app/db.py`
  - `app/routers/voice.py`
  - `app/routers/simulate.py`
  - `app/routers/faqs.py`
  - `app/routers/call_logs.py`
  - `app/services/nlu.py`
  - `app/services/stt.py`
  - `app/services/tts.py`
  - `app/services/twilio_service.py`
- Updated startup flow in `app/main.py` to run FAQ uniqueness migration after table creation.
- Updated dependency pins in `requirements.txt` for Python 3.13 compatibility:
  - `pydantic==2.12.5`
  - `sqlalchemy==2.0.48`
- Updated FAQ model in `app/models.py`:
  - Removed global unique constraint on `intent`.
  - Added composite unique constraint on `(intent, language)`.
- Improved NLU in `app/services/nlu.py`:
  - Fixed keyword list mutation bug by copying keyword arrays before extending.
  - Reworked intent scoring so single strong matches classify reliably.
  - Tightened greeting regex to reduce false-positive greeting detection.
- Updated simulated call logging in `app/routers/simulate.py`:
  - Replaced static `call_sid="SIMULATED"` with unique generated IDs.
- Updated `app/run.py` to run app using package path (`app.main:app`) and root-aware import/environment handling.
- Updated `app/schemas.py` (`NLUResponse`) to provide explicit `None` defaults for optional fields (`answer`, `transfer_reason`, `language_detected`, `raw_response`) for Pydantic v2 compatibility.

### Verified
- `tests/test_simulate.py` passes with the updated code.
- API smoke test confirmed:
  - `GET /health` works.
  - `POST /simulate-call` now correctly classifies admission intent instead of defaulting to unknown.

### Security Follow-up
- Added admin API key protection for admin-style endpoints:
  - `app/routers/faqs.py`
  - `app/routers/call_logs.py`
  - New dependency: `app/dependencies/auth.py`
- Added Twilio webhook signature validation support:
  - New setting: `TWILIO_VALIDATE_SIGNATURE` in `app/config.py`
  - New validator logic in `app/services/twilio_service.py`
  - Enforced validation in:
    - `POST /voice/incoming`
    - `POST /voice/process`
    - `POST /voice/status`
- Added environment template entries for:
  - `ADMIN_API_KEY`
  - `TWILIO_VALIDATE_SIGNATURE`

### Testing Follow-up
- Expanded test coverage in `tests/test_simulate.py` with new API tests:
  - `test_faqs_requires_admin_api_key`
  - `test_call_logs_requires_admin_api_key`
  - `test_voice_rejects_invalid_twilio_signature`
  - Strengthened `test_simulate` assertions for intent and transfer behavior.
- Added `pytest.ini` to reduce accidental collection issues:
  - `norecursedirs = .venv .tmp pytest-cache-files-*`
  - `asyncio_mode = auto`
- Verified full test run: `4 passed`.
