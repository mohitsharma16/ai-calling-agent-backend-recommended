import pytest
from httpx import AsyncClient
from app.main import app
from app.config import settings
from app.services.twilio_service import twilio_service

@pytest.mark.asyncio
async def test_simulate():
    async with AsyncClient(app=app, base_url="http://test") as ac:
        resp = await ac.post("/simulate-call", json={"transcript": "What are the fees?"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["intent"] == "fees"
        assert data["should_transfer"] is False


@pytest.mark.asyncio
async def test_faqs_requires_admin_api_key(monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_API_KEY", "test-key")

    async with AsyncClient(app=app, base_url="http://test") as ac:
        no_auth = await ac.get("/faqs/")
        assert no_auth.status_code == 401

        with_auth = await ac.get("/faqs/", headers={"X-Admin-API-Key": "test-key"})
        assert with_auth.status_code == 200
        assert isinstance(with_auth.json(), list)


@pytest.mark.asyncio
async def test_call_logs_requires_admin_api_key(monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_API_KEY", "test-key")

    async with AsyncClient(app=app, base_url="http://test") as ac:
        no_auth = await ac.get("/call-logs/stats")
        assert no_auth.status_code == 401

        with_auth = await ac.get("/call-logs/stats", headers={"X-Admin-API-Key": "test-key"})
        assert with_auth.status_code == 200
        payload = with_auth.json()
        assert "total_calls" in payload
        assert "success_rate" in payload


@pytest.mark.asyncio
async def test_voice_rejects_invalid_twilio_signature(monkeypatch):
    monkeypatch.setattr(settings, "TWILIO_VALIDATE_SIGNATURE", True)
    monkeypatch.setattr(twilio_service, "validate_signature", lambda *args, **kwargs: False)

    async with AsyncClient(app=app, base_url="http://test") as ac:
        resp = await ac.post(
            "/voice/incoming",
            data={
                "CallSid": "CA_TEST_123",
                "From": "+10000000000",
                "To": "+10000000001",
                "CallStatus": "ringing",
            },
        )
        assert resp.status_code == 403
