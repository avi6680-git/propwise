from fastapi.testclient import TestClient

from app.address_resolver import resolve_israel_address
from app.main import app


def resolve_snapshot(address: str):
    return resolve_israel_address(address, use_live_sources=False)


def assert_source_payload(payload):
    assert payload["source"]["name"]
    assert payload["source"]["url"] is not None
    assert 0 <= payload["source"]["confidence"] <= 1


def test_resolves_dagania_10_haifa_to_parcel_polygon():
    result = resolve_snapshot("דגניה 10, חיפה")

    assert result["status"] == "resolved"
    assert result["normalized_address"] == "דגניה 10, חיפה"
    assert result["location"]["latitude"] == 32.8283650377
    assert result["location"]["longitude"] == 35.0606955774
    assert result["parcel_resolution"]["status"] == "verified"
    assert result["parcel_resolution"]["block"] == "11571"
    assert result["parcel_resolution"]["parcel"] == "133"
    assert result["parcel_resolution"]["polygon"]["type"] == "Polygon"
    assert result["urban_renewal_intersection"]["status"] == "ready"
    assert_source_payload(result["location"])
    assert_source_payload(result["parcel_resolution"])


def test_resolves_dagania_39_haifa_as_separate_entity():
    dagania_10 = resolve_snapshot("דגניה 10, חיפה")
    dagania_39 = resolve_snapshot("דגניה 39, חיפה")

    assert dagania_39["status"] == "resolved"
    assert dagania_39["normalized_address"] == "דגניה 39, חיפה"
    assert dagania_39["parcel_resolution"]["block"] == "11567"
    assert dagania_39["parcel_resolution"]["parcel"] == "570"
    assert dagania_39["parcel_resolution"]["polygon"]["coordinates"]
    assert dagania_39["urban_renewal_intersection"]["status"] == "ready"
    assert dagania_10["parcel_resolution"]["block"] != dagania_39["parcel_resolution"]["block"]
    assert dagania_10["parcel_resolution"]["parcel"] != dagania_39["parcel_resolution"]["parcel"]


def test_resolves_hakibbutzim_27_haifa_to_parcel_polygon():
    result = resolve_snapshot("הקיבוצים 27, חיפה")

    assert result["status"] == "resolved"
    assert result["normalized_address"] == "הקיבוצים 27, חיפה"
    assert result["location"]["latitude"] == 32.8237250191
    assert result["location"]["longitude"] == 35.0753615849
    assert result["parcel_resolution"]["status"] == "verified"
    assert result["parcel_resolution"]["block"] == "11583"
    assert result["parcel_resolution"]["parcel"] == "161"
    assert result["parcel_resolution"]["polygon"]["coordinates"]
    assert result["urban_renewal_intersection"]["status"] == "ready"


def test_dafna_10_kiryat_bialik_keeps_parcel_unverified():
    result = resolve_snapshot("דפנה 10, קריית ביאליק")

    assert result["status"] == "unverified"
    assert result["normalized_address"] == "דפנה 10, קריית ביאליק"
    assert result["location"]["status"] == "verified"
    assert result["location"]["latitude"] == 32.8291087937
    assert result["location"]["longitude"] == 35.0873292875
    assert result["parcel_resolution"]["status"] == "unverified"
    assert result["parcel_resolution"]["block"] is None
    assert result["parcel_resolution"]["parcel"] is None
    assert result["parcel_resolution"]["polygon"] is None
    assert result["urban_renewal_intersection"]["status"] == "blocked_until_verified_parcel_polygon"


def test_unknown_address_is_normalized_but_unverified():
    result = resolve_snapshot("לא קיים 1, חיפה")

    assert result["status"] == "unverified"
    assert result["normalized_address"] == "לא קיים 1, חיפה"
    assert result["location"]["status"] == "unverified"
    assert result["parcel_resolution"]["status"] == "unverified"


def test_resolve_address_api():
    client = TestClient(app)

    response = client.post("/api/v1/address/resolve", json={"address": "דגניה 10, חיפה"})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "resolved"
    assert body["normalized_address"] == "דגניה 10, חיפה"


def test_root_serves_design_preview():
    client = TestClient(app)

    response = client.get("/", params={"address": "דגניה 10, חיפה"})

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "דגניה 10" in response.text
    assert "11571 / 133" in response.text
