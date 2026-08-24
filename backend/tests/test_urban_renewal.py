from app.address_resolver import resolve_israel_address
from app.urban_renewal import resolve_urban_renewal


def resolve_snapshot(address: str):
    return resolve_israel_address(address, use_live_sources=False)


def test_dagania_addresses_can_share_master_plan_without_developer_project_merge():
    dagania_10 = resolve_snapshot("דגניה 10, חיפה")
    dagania_39 = resolve_snapshot("דגניה 39, חיפה")

    assert dagania_10["parcel_resolution"]["block"] != dagania_39["parcel_resolution"]["block"]
    assert dagania_10["parcel_resolution"]["parcel"] != dagania_39["parcel_resolution"]["parcel"]
    assert dagania_10["urban_renewal"]["master_plan"]["found"] is True
    assert dagania_39["urban_renewal"]["master_plan"]["found"] is True
    assert dagania_10["urban_renewal"]["master_plan"]["plan_number"] == "חפ/2390"
    assert dagania_39["urban_renewal"]["master_plan"]["plan_number"] == "חפ/2390"
    assert dagania_10["urban_renewal"]["developer_project"]["found"] is True
    assert dagania_10["urban_renewal"]["developer_project"]["spatially_verified"] is False
    assert dagania_39["urban_renewal"]["developer_project"]["found"] is False


def test_government_official_complex_is_separate_from_master_plan():
    result = resolve_snapshot("דגניה 10, חיפה")

    official_complex = result["urban_renewal"]["official_complex"]
    assert official_complex["found"] is False
    assert official_complex["status"] == "לא נמצא בשכבה הרשמית שנבדקה"
    assert official_complex["source"]["url"]


def test_hakibbutzim_27_absence_from_master_plan_does_not_erase_external_evidence():
    result = resolve_snapshot("הקיבוצים 27, חיפה")
    renewal = result["urban_renewal"]

    assert result["parcel_resolution"]["status"] == "verified"
    assert renewal["master_plan"]["found"] is False
    assert renewal["official_complex"]["found"] is False
    assert renewal["developer_project"]["found"] is True
    assert renewal["developer_project"]["spatially_verified"] is False
    assert renewal["developer_project"]["source"]["url"]


def test_dafna_10_does_not_get_nearby_false_positive():
    result = resolve_snapshot("דפנה 10, קריית ביאליק")
    renewal = result["urban_renewal"]

    assert result["parcel_resolution"]["status"] == "unverified"
    assert renewal["master_plan"]["found"] is False
    assert renewal["official_complex"]["found"] is False
    assert renewal["developer_project"]["found"] is False


def test_found_true_requires_evidence_in_each_layer():
    result = resolve_snapshot("דגניה 10, חיפה")
    renewal = result["urban_renewal"]

    for layer_name in ["master_plan", "developer_project"]:
        layer = renewal[layer_name]
        assert layer["found"] is True
        assert layer["source"]["url"]
        assert layer["evidence"]


def test_spatial_found_true_requires_spatial_evidence():
    result = resolve_snapshot("דגניה 10, חיפה")
    master_plan = result["urban_renewal"]["master_plan"]

    assert master_plan["found"] is True
    assert master_plan["spatially_verified"] is True
    assert master_plan["spatial_evidence"]["method"] == "parcel_polygon_intersects_master_plan_polygon"
    assert master_plan["intersection_ratio"] > 0.01


def test_boundary_touch_is_not_enough_for_master_plan_match():
    touching_parcel = {
        "input": "גבול בלבד 1, חיפה",
        "components": {"street": "גבול בלבד", "house_number": "1", "city": "חיפה", "country": "ישראל"},
        "parcel_resolution": {
            "status": "verified",
            "polygon": {
                "type": "Polygon",
                "coordinates": [[
                    [35.04990731133245, 32.8322231652304],
                    [35.04890731133245, 32.8322231652304],
                    [35.04890731133245, 32.8332231652304],
                    [35.04990731133245, 32.8332231652304],
                    [35.04990731133245, 32.8322231652304],
                ]],
            },
        },
    }

    renewal = resolve_urban_renewal(touching_parcel, use_live_sources=False)

    assert renewal["master_plan"]["found"] is False
    assert renewal["master_plan"]["intersection_ratio"] == 0.0
