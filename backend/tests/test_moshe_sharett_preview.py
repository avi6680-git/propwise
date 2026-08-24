from fastapi.testclient import TestClient

from app.address_resolver import resolve_israel_address
from app.main import app


def test_resolves_moshe_sharett_79_haifa_seed():
    result = resolve_israel_address("משה שרת 79, חיפה", use_live_sources=False)

    assert result["status"] == "unverified"
    assert result["normalized_address"] == "משה שרת 79, חיפה"
    assert result["location"]["status"] == "verified"
    assert result["parcel_resolution"]["status"] == "unverified"


def test_root_can_preview_moshe_sharett_79():
    client = TestClient(app)

    response = client.get("/", params={"address": "משה שרת 79, חיפה"})

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "משה שרת 79" in response.text
    assert "לא אומת" in response.text
    assert "טרם חושב" in response.text
