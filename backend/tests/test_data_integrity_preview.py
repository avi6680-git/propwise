from fastapi.testclient import TestClient

from app.main import app


ADDRESSES = [
    "דגניה 10, חיפה",
    "דגניה 39, חיפה",
    "הקיבוצים 27, חיפה",
    "דפנה 10, קריית ביאליק",
    "משה שרת 79, חיפה",
]

FORBIDDEN_DEMO_VALUES = [
    "<strong>84</strong>",
    "92/100",
    "68/100",
    "85/100",
    "55/100",
    "כ־4,200 מ״ר",
    "כ־2,300 מ״ר",
    "<div>דירות קיימות בבניין</div><div>4</div>",
    "65–75 מ״ר",
    "~200 מתוכננות",
    "כ־5.0×",
    "הקיבוצים 23",
    "הקיבוצים 31",
    "שדרות הקק״ל 95",
    "₪1,260,000",
    "₪1,210,000",
    "₪1,140,000",
    "₪1,800,000",
    "פוטנציאל השבחה: גבוה",
    "נכס עם פוטנציאל השבחה משמעותי",
]


def test_preview_has_no_demo_leakage_for_target_addresses():
    client = TestClient(app)

    for address in ADDRESSES:
        response = client.get("/", params={"address": address})

        assert response.status_code == 200
        assert address in response.text
        for forbidden in FORBIDDEN_DEMO_VALUES:
            assert forbidden not in response.text, f"{address} leaked {forbidden}"


def test_unverified_badges_are_not_green():
    client = TestClient(app)
    response = client.get("/", params={"address": "דפנה 10, קריית ביאליק"})

    assert response.status_code == 200
    assert 'badge green">לא מאומת' not in response.text
    assert "טרם חושב" in response.text
    assert "טרם נמצאו עסקאות מאומתות" in response.text
    assert "לא נמצא מתחם התחדשות עירונית מאומת" not in response.text
