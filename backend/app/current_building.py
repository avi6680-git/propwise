from __future__ import annotations

import json
import os
import re
from html.parser import HTMLParser
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
import psycopg
from psycopg.rows import dict_row
from shapely.geometry import shape


HAIFA_BUILDING_FILES_URL = "https://haifa.complot.co.il/tikbinyan/"
HAIFA_PERMIT_APPLICATIONS_URL = "https://haifa.complot.co.il/iturbakashot/"
HAIFA_BUILDING_LICENSING_URL = "https://www.haifa.muni.il/development-and-construction/building-licensing/"
HAIFA_SCANNED_FILES_INFO_URL = "https://www2.haifa.muni.il/smartcity/story.aspx?id=7"
HAIFA_BUILDINGS_2021_URL = (
    "https://gisserver.haifa.muni.il/arcgiswebadaptor/rest/services/"
    "PublicSite/Building_2021/FeatureServer/0/query"
)
HAIFA_BUILDINGS_2021_LAYER = (
    "https://gisserver.haifa.muni.il/arcgiswebadaptor/rest/services/"
    "PublicSite/Building_2021/FeatureServer/0"
)
MIN_BUILDING_INTERSECTION_RATIO = 0.5
COMPLOT_SITE_ID = "16"
COMPLOT_BASE_URL = "https://handasi.complot.co.il/"
COMPLOT_XPA_URL = "https://handasi.complot.co.il/magicscripts/mgrqispi.dll?appname=cixpa&prgname="
COMPLOT_WS_URL = "https://handasi.complot.co.il/wsComplotPublicData/ComplotPublicData.asmx/"

OFFICIAL_HAIFA_PERMIT_SOURCES: list[dict[str, Any]] = [
    {
        "name": "Haifa Local Planning Committee building files",
        "url": HAIFA_BUILDING_FILES_URL,
        "authority": "official_municipal",
        "purpose": "building_file_and_scanned_permit_documents",
    },
    {
        "name": "Haifa Local Planning Committee permit applications",
        "url": HAIFA_PERMIT_APPLICATIONS_URL,
        "authority": "official_municipal",
        "purpose": "permit_application_search",
    },
    {
        "name": "Haifa Municipality building licensing",
        "url": HAIFA_BUILDING_LICENSING_URL,
        "authority": "official_municipal",
        "purpose": "municipal_building_licensing_context",
    },
    {
        "name": "Haifa scanned building files service information",
        "url": HAIFA_SCANNED_FILES_INFO_URL,
        "authority": "official_municipal",
        "purpose": "official_description_of_available_scanned_files",
    },
]

OFFICIAL_HAIFA_OBSERVED_SOURCES: list[dict[str, Any]] = [
    {
        "name": "Haifa municipal GIS - Buildings_2021",
        "url": HAIFA_BUILDINGS_2021_LAYER,
        "authority": "official_municipal",
        "classification": "observed_gis",
        "purpose": "observed_building_footprints",
    }
]

COMPLOT_DISCOVERY: list[dict[str, Any]] = [
    {
        "endpoint": f"{COMPLOT_WS_URL}GetYeshuvim",
        "method": "POST",
        "required_parameters": ["site_id"],
        "response_format": "json: {d:[{label,v,k}]}",
        "cookies_session_requirements": "none observed for public ASMX lookup",
    },
    {
        "endpoint": f"{COMPLOT_WS_URL}GetStreets",
        "method": "POST",
        "required_parameters": ["site_id"],
        "response_format": "json: {d:[{label,v,k}]} where v=street_id and k=city_id",
        "cookies_session_requirements": "none observed for public ASMX lookup",
    },
    {
        "endpoint": f"{COMPLOT_XPA_URL}GetTikimByAddress",
        "method": "GET",
        "required_parameters": ["siteid", "c", "s", "h", "l", "arguments"],
        "response_format": "html table",
        "cookies_session_requirements": "none observed; public route may be protected by normal site availability controls",
    },
    {
        "endpoint": f"{COMPLOT_XPA_URL}GetTikimByGush",
        "method": "GET",
        "required_parameters": ["siteid", "g", "h", "m", "l", "arguments"],
        "response_format": "html table",
        "cookies_session_requirements": "none observed; public route may be protected by normal site availability controls",
    },
    {
        "endpoint": f"{COMPLOT_XPA_URL}GetBakashotByTik",
        "method": "GET",
        "required_parameters": ["siteid", "grp", "t", "k", "arguments"],
        "response_format": "html table",
        "cookies_session_requirements": "none observed; public route may be protected by normal site availability controls",
    },
    {
        "endpoint": f"{COMPLOT_XPA_URL}GetTikDocs / GetBakashaDocs / GetDocumentIFN",
        "method": "GET",
        "required_parameters": ["siteid", "t or b or guid", "arguments"],
        "response_format": "html table / download landing page",
        "cookies_session_requirements": "none observed; no authentication or CAPTCHA bypass attempted",
    },
]

HAIFA_STREET_IDS = {
    "דגניה": {"label": "שד' דגניה", "street_id": "110", "city_id": "4000"},
    "הקיבוצים": {"label": "רח' הקיבוצים", "street_id": "169", "city_id": "4000"},
}

PERMIT_SNAPSHOTS: dict[str, dict[str, Any]] = {
    "11571/133": {
        "building_file_candidates": [
            {"building_file_number": "572035", "matched_address": "שד' דגניה 10 חיפה", "block": "11571", "parcel": "133", "match_source": "address"},
            {"building_file_number": "781845", "matched_address": "שד' דגניה 10 א חיפה", "block": "11572", "parcel": "201", "match_source": "address"},
        ],
        "parcel_candidates": [
            {"building_file_number": "572035", "matched_address": "רח' בוסל יוסף 2 חיפה", "block": "11571", "parcel": "133", "match_source": "parcel"},
        ],
        "applications": [
            {"application_number": "57203500", "building_file_number": "572035", "submitted_date": "01/01/1957", "applicant": "לא ידוע", "matched_address": "רח' בוסל יוסף 2 חיפה", "block": "11571", "parcel": "133"},
            {"application_number": "57203501", "building_file_number": "572035", "submitted_date": "24/01/2012", "applicant": "עמיגור בע\"מ", "matched_address": "שד' דגניה 12 חיפה", "block": "11571", "parcel": "133"},
            {"application_number": "57203502", "building_file_number": "572035", "submitted_date": "05/11/2018", "applicant": "ששון ויקטוריה", "matched_address": "רח' בוסל יוסף 2 חיפה", "block": "11572", "parcel": "29"},
        ],
        "documents": {
            "57203500": [
                {"document_id": "{6DEB7FBD-7DD7-4C8E-8DF5-993EE546B5DC}", "type": "permit", "title": "היתר בניה", "date": "25/05/2009"},
                {"document_id": "{E9113318-D7BB-41BB-8C49-AB78E73D884D}", "type": "form_4_5", "title": "ספח סגירת משימה", "date": "21/06/2008"},
                {"document_id": "{8618B9CF-2351-4BE3-BCE8-C09E7FC4FB2F}", "type": "decisions", "title": "כתובות ,החלטות ופרוטוקולים של מוסדות התכנון", "date": "25/05/2009"},
            ],
            "57203501": [
                {"document_id": "{0CE41C7B-8242-4939-B7FD-7442175B73E6}", "type": "permit", "title": "b55afc6098e944d0a932033bb0e152ea.tif", "date": "14/05/2012"},
                {"document_id": "{78E9648E-EEF7-4FF2-963A-717037F4C0D1}", "type": "permit", "title": "הקמת רמפת גישה", "date": "14/05/2012"},
            ],
        },
    },
    "11583/161": {
        "building_file_candidates": [
            {"building_file_number": "664601", "matched_address": "רח' הקיבוצים 27 חיפה", "block": "11583", "parcel": "161", "match_source": "address"},
        ],
        "parcel_candidates": [
            {"building_file_number": "664601", "matched_address": "רח' הקיבוצים 27 חיפה", "block": "11583", "parcel": "161", "match_source": "parcel"},
            {"building_file_number": "20096000", "matched_address": "רח' לוטוס 25 חיפה", "block": "11583", "parcel": "161", "lot": "XIII", "match_source": "parcel"},
        ],
        "applications": [
            {"application_number": "66460100", "building_file_number": "664601", "submitted_date": "01/01/1966", "applicant": "לא ידוע", "matched_address": "רח' הקיבוצים 27 חיפה", "block": "11583", "parcel": "161"},
            {"application_number": "66460101", "building_file_number": "664601", "submitted_date": "25/12/1987", "applicant": "פינקלשטיין מכאל", "matched_address": "רח' הקיבוצים 27 חיפה", "block": "11583", "parcel": "161"},
            {"application_number": "66460102", "building_file_number": "664601", "submitted_date": "05/09/2012", "applicant": "ברקוביץ רחל", "matched_address": "רח' הקיבוצים 29 חיפה", "block": "11583", "parcel": "161"},
            {"application_number": "66460103", "building_file_number": "664601", "submitted_date": "10/05/2018", "applicant": "עו\"ד שמואל נדר", "matched_address": "רח' הקיבוצים 27 חיפה", "block": "11583", "parcel": "161"},
        ],
        "documents": {
            "66460100": [
                {"document_id": "{646B61EC-99BC-465F-88E5-CCBF55598EA6}", "type": "permit", "title": "היתר בניה", "date": "26/04/2009"},
                {"document_id": "{E9113318-D7BB-41BB-8C49-AB78E73D884D}", "type": "form_4_5", "title": "ספח סגירת משימה", "date": "05/06/2008"},
                {"document_id": "{8618B9CF-2351-4BE3-BCE8-C09E7FC4FB2F}", "type": "decisions", "title": "כתובות ,החלטות ופרוטוקולים של מוסדות התכנון", "date": "26/04/2009"},
                {"document_id": "{9CD3AC84-8CE1-4791-BFDF-52FB5028E2A9}", "type": "approved_plan_or_drawing", "title": "שרטוטים ותרשימים", "date": "26/04/2009"},
                {"document_id": "{1DC87B9D-B418-4906-AD56-57B4DC32C6C7}", "type": "approved_plan_or_drawing", "title": "שרטוטים ותרשימים", "date": "26/04/2009"},
                {"document_id": "{9C124228-8E05-4EB5-8006-CB6C8CAFE08C}", "type": "approved_plan_or_drawing", "title": "שרטוטים ותרשימים", "date": "26/04/2009"},
            ],
            "66460101": [
                {"document_id": "{646B61EC-99BC-465F-88E5-CCBF55598EA6}", "type": "permit", "title": "היתר בניה", "date": "28/11/2013"},
                {"document_id": "{8618B9CF-2351-4BE3-BCE8-C09E7FC4FB2F}", "type": "decisions", "title": "כתובות ,החלטות ופרוטוקולים של מוסדות התכנון", "date": "26/04/2009"},
                {"document_id": "{1881C20D-45BE-49B5-9F30-C7EE5D6C12BF}", "type": "permit", "title": "היתר בניה", "date": "28/11/2013"},
                {"document_id": "{711216AF-1F8F-4B5E-B6C7-5EC1D3D3D1DA}", "type": "permit", "title": "היתר בניה", "date": "26/04/2009"},
                {"document_id": "{BD814B21-1E70-48D2-A26B-9B4D0E073471}", "type": "permit", "title": "היתר בניה", "date": "26/04/2009"},
                {"document_id": "{63211B2D-DA75-4530-A930-7272676EFE9C}", "type": "permit", "title": "היתר בניה", "date": "26/04/2009"},
                {"document_id": "{A5736285-54D8-4D39-AEC1-7923C37E3F3E}", "type": "permit", "title": "היתר בניה", "date": "26/04/2009"},
                {"document_id": "{CC2B6F29-2E21-4555-88DC-3020D08F7A95}", "type": "approved_plan_or_drawing", "title": "שרטוטים ותרשימים", "date": "26/04/2009"},
            ],
            "66460102": [
                {"document_id": "{8E158529-9F81-4746-8F69-2696970DA84D}", "type": "permit", "title": "היתר בניה", "date": "01/03/2015"},
                {"document_id": "{4305FB28-4365-498D-94B6-9B5171A06BDB}", "type": "permit", "title": "תוספת מוצעת", "date": "01/03/2015"},
            ],
            "66460103": [],
        },
    },
    "11567/570": {
        "building_file_candidates": [
            {"building_file_number": "592619", "matched_address": "שד' דגניה 39 ד חיפה", "block": "11567", "parcel": "561", "match_source": "address"},
        ],
        "parcel_candidates": [
            {"building_file_number": "592619", "matched_address": "שד' דגניה 35 ד חיפה", "block": "11567", "parcel": "570", "match_source": "parcel"},
        ],
        "applications": [
            {"application_number": "59261902", "building_file_number": "592619", "submitted_date": "13/12/2001", "applicant": "שולמן אורלי ואריה", "matched_address": "שד' דגניה 35 חיפה", "block": "11567", "parcel": "570"},
        ],
        "documents": {
            "59261902": [
                {"document_id": "{5CE160FD-1F9F-4A3F-8B1F-A8AFBD89E21A}", "type": "permit", "title": "היתר בניה", "date": "04/02/2019"},
                {"document_id": "{C529995A-1421-4112-A7FA-28F6F38040A1}", "type": "permit", "title": "היתר בניה", "date": "09/06/2009"},
                {"document_id": "{92EDD991-9A3F-4EE2-94E9-643DD456BA15}", "type": "decisions", "title": "כתובות ,החלטות ופרוטוקולים של מוסדות התכנון", "date": "11/06/2009"},
                {"document_id": "{4166AA88-010E-483A-B08D-731F013C1EBD}", "type": "approved_plan_or_drawing", "title": "שרטוטים ותרשימים", "date": "11/06/2009"},
            ],
        },
    },
}

APPROVED_EXTRACTION_TARGET_FILES = {"664601", "572035"}
APPROVED_FACT_FIELDS = [
    "approved_main_area_sqm",
    "approved_service_area_sqm",
    "approved_total_area_sqm",
    "approved_units",
    "approved_floors",
    "approved_footprint_sqm",
    "approved_uses",
]
REVIEW_FACTS_PATH = Path(__file__).resolve().parents[1] / "data" / "review_console" / "review_facts.json"

BUILDING_SNAPSHOTS: dict[str, list[dict[str, Any]]] = {
    "11583/161": [
        {
            "attributes": {
                "OBJECTID": 5117,
                "Layer": "M2200",
                "Elevation": 12.4625,
                "Disc": "מבנה / בית",
                "Shape__Area": 346.61365439,
                "Shape__Length": 100.8137920046312,
                "GlobalID": "{FFC0CA1E-432D-42B4-9A6F-4DC52EF1C8A9}",
            },
            "polygon": {"type": "Polygon", "coordinates": [[[35.075133251736816, 32.823384224311084], [35.075136141439394, 32.823387229924926], [35.07522839132467, 32.82348316133957], [35.075241076902245, 32.82347446409815], [35.07532324500065, 32.82341813367875], [35.07532151970629, 32.82341633843706], [35.07529325279936, 32.82338694392751], [35.07530922118572, 32.82337599674002], [35.0752954582826, 32.82336168443779], [35.07537129362986, 32.823309694504566], [35.075374573248126, 32.82330744636356], [35.07537163128919, 32.82330438750156], [35.07535046924286, 32.82328238066556], [35.07534631734077, 32.82328522662924], [35.075319679032305, 32.82325214498772], [35.07527963839203, 32.82327959533782], [35.075263015661406, 32.823262309011284], [35.075280582149894, 32.82325026521663], [35.07524340841625, 32.82321160835809], [35.07522961114313, 32.82322106638161], [35.07522548878772, 32.82321677909712], [35.075186841010506, 32.82324327506296], [35.075178381973934, 32.82323447755224], [35.07514193840726, 32.82325946184095], [35.07517818221553, 32.82330236833892], [35.075186437928615, 32.82329670883384], [35.07520497787957, 32.823315988082165], [35.075216025931994, 32.823327477104385], [35.07516634945564, 32.82336153317725], [35.075133251736816, 32.823384224311084]]]},
        },
        {
            "attributes": {
                "OBJECTID": 5120,
                "Layer": "M2200",
                "Elevation": 14.7725,
                "Disc": "מבנה / בית",
                "Shape__Area": 321.81600495,
                "Shape__Length": 96.73941577520839,
                "GlobalID": "{E42499BE-3827-4D57-99DB-02F8EB8F07FC}",
            },
            "polygon": {"type": "Polygon", "coordinates": [[[35.07519966740214, 32.82386827980805], [35.075200577185136, 32.823867602675804], [35.07529688694012, 32.82379588239176], [35.075289952914446, 32.82378924330591], [35.07532340316375, 32.823764333435314], [35.07532652485862, 32.8237620084892], [35.07533332451472, 32.82376851759107], [35.07537568439728, 32.82373697233484], [35.075387990491144, 32.823727808513745], [35.075430147208834, 32.82369641631682], [35.075424327615075, 32.823690845086475], [35.07544450633834, 32.82367581936542], [35.075442869345515, 32.823674251442434], [35.07539166079106, 32.82362522786105], [35.07538026876786, 32.82363371094674], [35.07537054919604, 32.8236244054001], [35.07536902311384, 32.82362294489165], [35.075367644202395, 32.823621624296955], [35.07527534264921, 32.82369035876654], [35.07528775925582, 32.823702245937376], [35.07525780702888, 32.823724550816834], [35.07524447140333, 32.82373448180322], [35.07521732934517, 32.82370849773054], [35.07519761669206, 32.82372317674505], [35.075195128783676, 32.82373399987406], [35.07516905085101, 32.82375341881277], [35.075180247440784, 32.82376413794701], [35.07514612470351, 32.82378954842488], [35.07515688298553, 32.82379984872413], [35.07512162914606, 32.823826101107926], [35.0751735745795, 32.82387583068092], [35.07519268752014, 32.823861597388415], [35.07519966740214, 32.82386827980805]]]},
        },
    ],
    "11571/133": [
        {
            "attributes": {
                "OBJECTID": 4255,
                "Layer": "M2200",
                "Elevation": 17.54043621,
                "Disc": "מבנה / בית",
                "Shape__Area": 232.63817889,
                "Shape__Length": 78.70584023656158,
                "GlobalID": "{2C0827C9-BB0E-4243-B853-91EAC8DA55C9}",
            },
            "polygon": {"type": "Polygon", "coordinates": [[[35.0608680405656, 32.82852571956645], [35.0609339382365, 32.82848309740501], [35.060897870332184, 32.828443346548106], [35.06090487180083, 32.82843881817424], [35.060888849567, 32.82842116005001], [35.06088200739409, 32.828425584911336], [35.06081407102242, 32.8283507109368], [35.06082150867723, 32.82834589993734], [35.06080537133849, 32.828328115433656], [35.06079819133459, 32.82833275991515], [35.06077574491365, 32.82830802155192], [35.06077858120545, 32.8283061880645], [35.060769775347644, 32.828296482090934], [35.06076667391976, 32.82829848839831], [35.06076148742073, 32.82829277114411], [35.06069529153164, 32.82833558673703], [35.06071738186375, 32.8283599333725], [35.06070461478763, 32.82836819081732], [35.060749017233455, 32.82841712688981], [35.0607615042112, 32.82840905035874], [35.06080090675832, 32.82845247766278], [35.060788671015054, 32.82846039128014], [35.060792810629295, 32.82846495407088], [35.06083016313199, 32.82850612028073], [35.06083270148622, 32.82850891843018], [35.06084536486966, 32.82850072757863], [35.0608680405656, 32.82852571956645]]]},
        },
        {
            "attributes": {
                "OBJECTID": 4256,
                "Layer": "M2200",
                "Elevation": 17.59293621,
                "Disc": "מבנה / בית",
                "Shape__Area": 230.751276975,
                "Shape__Length": 78.04193499252747,
                "GlobalID": "{352C7AC7-F9BA-4DBF-A992-18EF8669A27E}",
            },
            "polygon": {"type": "Polygon", "coordinates": [[[35.06055526632564, 32.82864537359858], [35.060557434720565, 32.8286477781917], [35.06055875771636, 32.82864924676113], [35.060566762862656, 32.82865812768457], [35.06059936021283, 32.828694289530326], [35.06060521667595, 32.82869052629418], [35.06061107313711, 32.828686763959446], [35.06063329120496, 32.828711411919556], [35.06070010702235, 32.8286684780512], [35.060664105664635, 32.828628539653096], [35.06067087939567, 32.828624187762166], [35.06065442453643, 32.828605933094856], [35.06064707777575, 32.82861065311784], [35.06064547333563, 32.82860887224153], [35.06058161340828, 32.8285380297708], [35.060580087860075, 32.828536336448146], [35.060588095315204, 32.82853119068892], [35.06057252106448, 32.82851391355228], [35.06056504601616, 32.828518716378596], [35.06056325927948, 32.82851673421489], [35.06052868338085, 32.828478377175436], [35.06046212313665, 32.82852114623838], [35.060484491439325, 32.82854596030908], [35.060471655979086, 32.82855420863429], [35.06049383026836, 32.8285788069763], [35.0605154747287, 32.82860281950866], [35.06052859563562, 32.82859438936585], [35.06054261449057, 32.82860994159118], [35.06056747958131, 32.82863752580185], [35.06055526632564, 32.82864537359858]]]},
        },
    ],
    "11567/570": [
        {
            "attributes": {
                "OBJECTID": 7443,
                "Layer": "M2200",
                "Elevation": 12.02725578,
                "Disc": "מבנה / בית",
                "Shape__Area": 211.25954487,
                "Shape__Length": 67.54178810286193,
                "GlobalID": "{DFABD590-41B6-47A2-982D-565642592240}",
            },
            "polygon": {"type": "Polygon", "coordinates": [[[35.05630603721573, 32.830093882061796], [35.056467058356944, 32.830271506003704], [35.056538685689866, 32.83022522126652], [35.05650585456177, 32.83018900489806], [35.05650824944454, 32.83018745682215], [35.05649107326373, 32.83016851006672], [35.05648882806207, 32.830169960936715], [35.05642679580358, 32.83010153234986], [35.056428799377336, 32.83010023808925], [35.05641221488759, 32.83008194304198], [35.0564103802367, 32.83008312929935], [35.05637798309384, 32.83004739130519], [35.05630603721573, 32.830093882061796]]]},
        }
    ],
}


def source_payload() -> dict[str, Any]:
    return {
        "primary": "Haifa Local Planning Committee building files",
        "url": HAIFA_BUILDING_FILES_URL,
        "source_candidates": list(OFFICIAL_HAIFA_PERMIT_SOURCES),
    }


def observed_source_payload(retrieved_from: str) -> dict[str, Any]:
    confidence = 0.0 if retrieved_from == "not_run" else 0.86 if retrieved_from == "live" else 0.82
    return {
        "name": "Haifa municipal GIS - Buildings_2021",
        "url": HAIFA_BUILDINGS_2021_LAYER,
        "classification": "observed_gis",
        "confidence": confidence,
        "retrieved_from": retrieved_from,
    }


def complot_source_payload(retrieved_from: str) -> dict[str, Any]:
    return {
        "name": "Haifa Complot public engineering system",
        "url": HAIFA_BUILDING_FILES_URL,
        "classification": "permitted_official",
        "confidence": 0.86 if retrieved_from == "live" else 0.78,
        "retrieved_from": retrieved_from,
    }


def source_classification_for(field: str) -> str:
    if field.startswith("registered"):
        return "registered_official"
    if field.startswith("permitted") or field.startswith("approved") or field in {"building_file", "additions_or_changes"}:
        return "permitted_official"
    return "official"


class TableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.rows: list[list[dict[str, Any]]] = []
        self._row: list[dict[str, Any]] = []
        self._cell: list[str] | None = None
        self._links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_dict = dict(attrs)
        if tag == "tr":
            self._row = []
        if tag in {"td", "th"}:
            self._cell = []
            self._links = []
        if self._cell is not None and tag in {"a", "button"}:
            link = attrs_dict.get("href") or attrs_dict.get("onclick") or attrs_dict.get("onClick")
            if link:
                self._links.append(link)

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"td", "th"} and self._cell is not None:
            self._row.append({"text": " ".join("".join(self._cell).split()), "links": list(self._links)})
            self._cell = None
            self._links = []
        if tag == "tr" and self._row:
            self.rows.append(self._row)


def table_rows(html: str) -> list[list[dict[str, Any]]]:
    parser = TableParser()
    parser.feed(html)
    return [row for row in parser.rows if any(cell["text"] for cell in row)]


def complot_xpa_url(program: str, params: dict[str, Any]) -> str:
    query = "&".join(f"{key}={value}" for key, value in params.items())
    return f"{COMPLOT_XPA_URL}{program}&{query}"


def query_complot_html(program: str, params: dict[str, Any], timeout: float = 15.0) -> str | None:
    try:
        response = httpx.get(complot_xpa_url(program, params), timeout=timeout)
        response.raise_for_status()
    except httpx.HTTPError:
        return None
    return response.text


def parse_building_file_rows(html: str, match_source: str) -> list[dict[str, Any]]:
    candidates = []
    for row in table_rows(html)[1:]:
        if len(row) < 8:
            continue
        match = re.search(r"getBuilding\((\d+)\)", " ".join(row[1]["links"] + row[0]["links"]))
        building_file_number = match.group(1) if match else row[1]["text"]
        candidates.append(
            {
                "building_file_number": building_file_number,
                "matched_address": row[2]["text"],
                "block": row[3]["text"],
                "parcel": row[4]["text"],
                "lot": row[5]["text"],
                "match_source": match_source,
            }
        )
    return candidates


def parse_application_rows(html: str) -> list[dict[str, Any]]:
    applications = []
    for row in table_rows(html)[1:]:
        if len(row) < 8:
            continue
        match = re.search(r"getRequest\((\d+)\)", " ".join(row[1]["links"] + row[0]["links"]))
        applications.append(
            {
                "application_number": match.group(1) if match else row[1]["text"],
                "building_file_number": row[2]["text"],
                "application_type": None,
                "status": "unverified",
                "submitted_date": row[3]["text"] or None,
                "decision_date": None,
                "permit_date": None,
                "description": None,
                "applicant": row[4]["text"] or None,
                "matched_address": row[5]["text"],
                "block": row[6]["text"],
                "parcel": row[7]["text"],
                "source": complot_source_payload("live"),
                "confidence": 0.76,
                "evidence": [],
            }
        )
    return applications


def classify_document(title: str, subject: str) -> str:
    combined = f"{title} {subject}"
    if "טופס 4" in combined or "טופס 5" in combined or "תעודות גמר" in combined:
        return "form_4_5"
    if "היתר" in combined:
        return "permit"
    if "שרטוט" in combined or "תרשים" in combined:
        return "approved_plan_or_drawing"
    if "החלט" in combined or "פרוטוקול" in combined:
        return "decisions"
    return "other_building_file_document"


def official_document_url(document_id: str) -> str:
    return complot_xpa_url(
        "GetDocumentIFN",
        {"siteid": COMPLOT_SITE_ID, "guid": document_id, "arguments": "siteid,guid"},
    )


def normalize_document(document: dict[str, Any], retrieved_from: str, application_number: str | None = None) -> dict[str, Any]:
    document_id = document.get("document_id")
    return {
        "document_id": document_id,
        "type": document.get("type") or classify_document(document.get("title", ""), document.get("subject", "")),
        "title": document.get("title"),
        "date": document.get("date"),
        "official_url": official_document_url(document_id) if document_id else None,
        "source": complot_source_payload(retrieved_from),
        "sha256": document.get("sha256"),
        "sha256_status": "available" if document.get("sha256") else "not_downloaded_inventory_only",
        "application_number": application_number,
        "confidence": 0.74 if document_id else 0.55,
        "evidence": [
            {
                "field": "document_inventory",
                "source_type": "official_municipal_permit_system",
                "source_name": "Haifa Complot GetBakashaDocs",
                "source_url": COMPLOT_XPA_URL,
                "retrieved_from": retrieved_from,
                "document_id": document_id,
            }
        ],
    }


def parse_document_rows(html: str, application_number: str) -> list[dict[str, Any]]:
    documents = []
    for row in table_rows(html)[1:]:
        if len(row) < 3 or "לא נמצאו" in row[0]["text"]:
            continue
        link_text = " ".join(row[0]["links"])
        match = re.search(r"showIFNFile\('([^']+)'\)", link_text)
        document_id = match.group(1) if match else None
        documents.append(
            normalize_document(
                {
                    "document_id": document_id,
                    "type": classify_document(row[0]["text"], row[1]["text"]),
                    "title": row[0]["text"] or row[1]["text"],
                    "date": row[2]["text"] or None,
                },
                "live",
                application_number,
            )
        )
    return documents


def parse_ddmmyyyy(value: str | None) -> datetime:
    if not value:
        return datetime.max
    try:
        return datetime.strptime(value, "%d/%m/%Y")
    except ValueError:
        return datetime.max


def documents_for_application(documents: list[dict[str, Any]], application_number: str) -> list[dict[str, Any]]:
    return [document for document in documents if document.get("application_number") == application_number]


def classify_permit_effect(application: dict[str, Any], documents: list[dict[str, Any]]) -> str:
    text = " ".join(
        str(value or "")
        for value in [
            application.get("description"),
            application.get("matched_address"),
            *(document.get("title") for document in documents),
            *(document.get("type") for document in documents),
        ]
    )
    if "הריסה" in text:
        return "demolishes_area"
    if "תוספת" in text or "הקמת רמפת" in text:
        return "adds_area"
    if "שינוי" in text or "תיקון" in text:
        return "modifies_only"
    return "unknown"


def chronology_item(application: dict[str, Any], documents: list[dict[str, Any]]) -> dict[str, Any]:
    app_docs = documents_for_application(documents, application["application_number"])
    permit_docs = [document for document in app_docs if document["type"] == "permit"]
    return {
        "permit_application_number": application["application_number"],
        "status": application.get("status", "unverified"),
        "issue_date": permit_docs[0]["date"] if permit_docs else application.get("permit_date"),
        "submitted_date": application.get("submitted_date"),
        "decision_date": application.get("decision_date"),
        "description": application.get("description") or application.get("matched_address"),
        "permit_effect": classify_permit_effect(application, app_docs),
        "documents_attached": app_docs,
        "source": application.get("source"),
        "confidence": application.get("confidence", 0.0),
        "evidence": application.get("evidence", []),
    }


def needs_review_attempt(field: str, documents: list[dict[str, Any]], reason: str) -> dict[str, Any]:
    source_document = next(
        (document for document in documents if document["type"] in {"approved_plan_or_drawing", "permit"}),
        documents[0] if documents else None,
    )
    return {
        "field": field,
        "value": None,
        "status": "needs_review",
        "permit_number": source_document.get("application_number") if source_document else None,
        "source_document_id": source_document.get("document_id") if source_document else None,
        "source_url": source_document.get("official_url") if source_document else HAIFA_PERMIT_APPLICATIONS_URL,
        "page_sheet": None,
        "exact_label_table": None,
        "extraction_method": "targeted_review_required_scanned_document",
        "confidence": 0.0,
        "evidence": [
            {
                "field": field,
                "status": "needs_review",
                "reason": reason,
                "source_document_id": source_document.get("document_id") if source_document else None,
                "source_url": source_document.get("official_url") if source_document else HAIFA_PERMIT_APPLICATIONS_URL,
            }
        ],
    }


def observed_vs_permitted_consistency(observed_existing: dict[str, Any], snapshot: dict[str, Any]) -> dict[str, Any]:
    observed = observed_existing.get("primary_building_footprint_sqm")
    approved_footprint = snapshot.get("approved_footprint_sqm", {}).get("value")
    if observed is None or approved_footprint is None:
        return {
            "status": "not_comparable",
            "observed_footprint_sqm": observed,
            "approved_footprint_sqm": approved_footprint,
            "reason": "Approved footprint was not extracted from an official permit drawing.",
            "confidence": 0.0,
        }
    return {
        "status": "available_not_decisive",
        "observed_footprint_sqm": observed,
        "approved_footprint_sqm": approved_footprint,
        "difference_sqm": round(observed - approved_footprint, 2),
        "confidence": 0.5,
    }


def database_url() -> str | None:
    url = os.getenv("SUPABASE_DB_URL") or os.getenv("DATABASE_URL")
    if not url:
        return None
    return url.replace("postgresql+psycopg://", "postgresql://", 1)


def load_verified_review_facts_from_postgres(building_file_number: str) -> list[dict[str, Any]]:
    url = database_url()
    if not url:
        return []
    with psycopg.connect(url, row_factory=dict_row, connect_timeout=5) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                select payload
                from review_facts
                where deleted = false
                  and verification_level <> 'machine_candidate'
                  and permit_number like %s
                order by updated_at, fact_id
                """,
                (f"{building_file_number}%",),
            )
            return [row["payload"] for row in cur.fetchall()]


def load_verified_review_facts_from_json(building_file_number: str) -> list[dict[str, Any]]:
    if not REVIEW_FACTS_PATH.exists():
        return []
    try:
        store = json.loads(REVIEW_FACTS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    facts = []
    for fact in store.get("facts", []):
        if fact.get("deleted") or fact.get("verification_level") == "machine_candidate":
            continue
        permit_number = str(fact.get("permit_number") or "")
        if not permit_number.startswith(building_file_number):
            continue
        facts.append(fact)
    return facts


def load_verified_review_facts(building_file_number: str) -> list[dict[str, Any]]:
    if os.getenv("REVIEW_STORE_BACKEND", "json").strip().lower() == "postgres":
        try:
            facts = load_verified_review_facts_from_postgres(building_file_number)
            if facts:
                return facts
        except Exception:
            pass
    return load_verified_review_facts_from_json(building_file_number)


def fact_value(facts: list[dict[str, Any]], field: str, *, whole_property_only: bool = False) -> dict[str, Any] | None:
    candidates = [fact for fact in facts if fact.get("field") == field]
    if whole_property_only:
        candidates = [fact for fact in candidates if fact.get("can_apply_to_property") is True]
    return candidates[-1] if candidates else None


def numeric_fact_value(fact: dict[str, Any] | None) -> float | None:
    if not fact:
        return None
    value = fact.get("verified_value")
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def fact_evidence(fact: dict[str, Any]) -> dict[str, Any]:
    return {
        "field": fact.get("field"),
        "value": fact.get("verified_value"),
        "unit": fact.get("unit"),
        "permit_number": fact.get("permit_number"),
        "source_document_id": fact.get("source_document_id"),
        "source_url": fact.get("source_url"),
        "page_sheet": fact.get("page_sheet"),
        "exact_label_table": fact.get("exact_label_table"),
        "verification_level": fact.get("verification_level"),
        "reviewer": fact.get("reviewer"),
        "timestamp": fact.get("timestamp"),
        "confidence": fact.get("confidence"),
        "can_apply_to_property": fact.get("can_apply_to_property"),
        "applicability_scope": fact.get("applicability_scope"),
    }


def latest_verified_relevant_permit(facts: list[dict[str, Any]]) -> str | None:
    relevant = [
        fact
        for fact in facts
        if fact.get("field") == "permit_issue_date"
        and fact.get("applicability_scope") != "neighbor_property"
    ]
    return relevant[-1].get("permit_number") if relevant else None


def permit_field_value(facts_by_permit: dict[str, list[dict[str, Any]]], permit_number: str, field: str) -> str | None:
    facts = facts_by_permit.get(permit_number, [])
    fact = fact_value(facts, field)
    return fact.get("verified_value") if fact else None


def has_unresolved_later_relevant_permit(
    chronology: list[dict[str, Any]],
    facts_by_permit: dict[str, list[dict[str, Any]]],
    latest_verified_permit: str | None,
) -> bool:
    if not latest_verified_permit:
        return True
    seen_latest = False
    for item in chronology:
        permit_number = item["permit_application_number"]
        if permit_number == latest_verified_permit:
            seen_latest = True
            continue
        if not seen_latest:
            continue
        scope = permit_field_value(facts_by_permit, permit_number, "permit_scope")
        status = permit_field_value(facts_by_permit, permit_number, "permit_status")
        effect = permit_field_value(facts_by_permit, permit_number, "permit_effect")
        if scope == "neighbor_property" or effect == "rejected_for_property" or status in {"rejected", "cancelled"}:
            continue
        return True
    return False


def apply_verified_review_facts(
    building_file_number: str,
    chronology: list[dict[str, Any]],
    snapshot: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, Any], list[dict[str, Any]]]:
    facts = load_verified_review_facts(building_file_number)
    if not facts:
        return chronology, snapshot, []

    facts_by_permit: dict[str, list[dict[str, Any]]] = {}
    for fact in facts:
        facts_by_permit.setdefault(str(fact.get("permit_number")), []).append(fact)

    for item in chronology:
        permit_facts = facts_by_permit.get(item["permit_application_number"], [])
        item["verified_facts"] = [fact_evidence(fact) for fact in permit_facts]
        issue_date = fact_value(permit_facts, "permit_issue_date")
        permit_status = fact_value(permit_facts, "permit_status")
        permit_type = fact_value(permit_facts, "permit_type")
        permit_scope = fact_value(permit_facts, "permit_scope")
        description = fact_value(permit_facts, "permit_description")
        permit_effect = fact_value(permit_facts, "permit_effect")
        relation = fact_value(permit_facts, "relation_to_previous_permit")
        if issue_date:
            item["issue_date"] = issue_date.get("verified_value")
        if permit_status:
            item["status"] = permit_status.get("verified_value")
        if permit_type:
            item["permit_type"] = permit_type.get("verified_value")
        if permit_scope:
            item["scope"] = permit_scope.get("verified_value")
        if description:
            item["description"] = description.get("verified_value")
        if permit_effect:
            item["permit_effect"] = permit_effect.get("verified_value")
        if relation:
            item["relation_to_previous_permit"] = relation.get("verified_value")

    applicable_facts = [fact for fact in facts if fact.get("can_apply_to_property") is True]
    main_fact = fact_value(applicable_facts, "approved_main_area_sqm", whole_property_only=True)
    service_fact = fact_value(applicable_facts, "approved_service_area_sqm", whole_property_only=True)
    total_fact = fact_value(applicable_facts, "approved_total_area_sqm", whole_property_only=True)
    units_fact = fact_value(applicable_facts, "approved_units", whole_property_only=True)
    floors_fact = fact_value(applicable_facts, "approved_floors", whole_property_only=True)
    latest_permit_fact = next(
        (
            fact
            for fact in reversed(facts)
            if fact.get("field") in {"permit_issue_date", "permit_description", "permit_effect"}
            and fact.get("applicability_scope") != "neighbor_property"
        ),
        None,
    )
    latest_issue_date_fact = next((fact for fact in reversed(facts) if fact.get("field") == "permit_issue_date"), None)
    latest_verified_permit = latest_verified_relevant_permit(facts)
    unresolved_later = has_unresolved_later_relevant_permit(chronology, facts_by_permit, latest_verified_permit)
    current_governing_permit = "unresolved" if unresolved_later else latest_verified_permit
    evidence = [fact_evidence(fact) for fact in facts]
    snapshot = snapshot | {
        "status": "resolved" if any([main_fact, service_fact, total_fact, units_fact, floors_fact]) and not unresolved_later else "partially_resolved",
        "main_area_sqm": numeric_fact_value(main_fact),
        "service_area_sqm": numeric_fact_value(service_fact),
        "total_area_sqm": numeric_fact_value(total_fact),
        "units": numeric_fact_value(units_fact),
        "floors": numeric_fact_value(floors_fact),
        "latest_verified_permit": latest_verified_permit,
        "current_governing_permit": current_governing_permit,
        "as_of_date": latest_issue_date_fact.get("verified_value") if latest_issue_date_fact and latest_issue_date_fact.get("applicability_scope") != "neighbor_property" else None,
        "confidence": 0.35 if evidence else 0.0,
        "evidence": evidence,
        "verified_facts": evidence,
        "missing_requirements": [
            "whole-property approved area/unit/floor fact"
            if not any([main_fact, service_fact, total_fact, units_fact, floors_fact])
            else "permit chronology relationship review before final aggregation",
            "later same-address application 66460103 has no documents and remains unresolved"
            if unresolved_later
            else "no unresolved later relevant permit",
        ],
    }
    return chronology, snapshot, facts


def approved_permit_extraction_payload(
    address: str | None,
    property_id: str,
    building_file: dict[str, Any],
    applications: list[dict[str, Any]],
    documents: list[dict[str, Any]],
    observed_existing: dict[str, Any],
) -> dict[str, Any]:
    building_file_number = building_file.get("building_file_number")
    if building_file_number not in APPROVED_EXTRACTION_TARGET_FILES:
        return {
            "status": "not_run",
            "reason": "Approved extraction v1 is limited to verified files 664601 and 572035.",
            "property_id": property_id,
            "building_file_number": building_file_number,
            "permit_chronology": [],
            "document_classification": [],
            "approved_facts": [],
            "extraction_attempts": [],
        "permitted_existing_snapshot": {"status": "unresolved"},
            "observed_vs_permitted_consistency": observed_vs_permitted_consistency(observed_existing, {}),
        }

    sorted_apps = sorted(applications, key=lambda item: parse_ddmmyyyy(item.get("submitted_date")))
    chronology = [chronology_item(application, documents) for application in sorted_apps]
    classified_documents = [
        {
            "document_id": document.get("document_id"),
            "application_number": document.get("application_number"),
            "type": document.get("type"),
            "date": document.get("date"),
            "official_url": document.get("official_url"),
            "source": document.get("source"),
            "sha256": document.get("sha256"),
            "confidence": document.get("confidence"),
            "classification_method": "complot_subject_and_title",
        }
        for document in documents
    ]
    reason = (
        "Official documents were inventoried, but approved area/unit/floor facts require targeted "
        "review of scanned permit/drawing pages before they can become accepted facts."
    )
    extraction_attempts = [needs_review_attempt(field, documents, reason) for field in APPROVED_FACT_FIELDS]
    snapshot = {
        "status": "partially_resolved" if documents else "unresolved",
        "source_classification": "permitted_official",
        "source": complot_source_payload("official_snapshot"),
        "main_area_sqm": None,
        "service_area_sqm": None,
        "total_area_sqm": None,
        "units": None,
        "floors": None,
        "as_of_permit": chronology[-1]["permit_application_number"] if chronology else None,
        "confidence": 0.0,
        "missing_requirements": [
            "targeted title-block / area-table review",
            "exact page/sheet and label/table evidence",
            "permit relationship resolution before aggregation",
        ],
        "evidence": [
            {
                "field": "permitted_existing",
                "status": "partially_resolved" if documents else "unresolved",
                "reason": "Permit/document inventory exists, but no approved area/unit/floor facts were extracted.",
            }
        ],
    }
    chronology, snapshot, verified_facts = apply_verified_review_facts(building_file_number, chronology, snapshot)
    return {
        "status": "partially_resolved" if documents else "unresolved",
        "address": address,
        "property_id": property_id,
        "building_file_number": building_file_number,
        "permit_chronology": chronology,
        "document_classification": classified_documents,
        "approved_facts": [fact_evidence(fact) for fact in verified_facts],
        "extraction_attempts": extraction_attempts,
        "permitted_existing_snapshot": snapshot,
        "observed_vs_permitted_consistency": observed_vs_permitted_consistency(observed_existing, snapshot),
        "aggregation_policy": "do_not_sum_permits_until_permit_effect_relationships_are_verified",
        "unused_rights": "not_calculated",
    }


def dagania_39_identity_resolution(
    property_id: str,
    components: dict[str, str],
    building_file_candidates: list[dict[str, Any]],
    observed_existing: dict[str, Any],
) -> dict[str, Any]:
    if property_id != "11567/570" or components.get("street") != "דגניה" or components.get("house_number") != "39":
        return {"status": "not_run", "reason": "identity resolution v1 currently targets דגניה 39 only."}
    aliases = sorted({candidate.get("matched_address") for candidate in building_file_candidates if candidate.get("matched_address")})
    candidates = [
        {
            "candidate": candidate.get("building_file_number"),
            "current_parcel": property_id,
            "historic_parcel": f"{candidate.get('block')}/{candidate.get('parcel')}" if candidate.get("block") and candidate.get("parcel") else None,
            "building_polygon": observed_existing.get("buildings", [{}])[0].get("building_id") if observed_existing.get("buildings") else None,
            "address_aliases": aliases,
            "evidence": candidate.get("evidence", [])
            + [
                {
                    "field": "identity_resolution",
                    "source": "Haifa Building_2021 + Complot address/gush records",
                    "current_parcel": property_id,
                    "candidate_parcel": f"{candidate.get('block')}/{candidate.get('parcel')}",
                    "exact_address_match": candidate.get("exact_address_match"),
                    "parcel_match": candidate.get("parcel_match"),
                }
            ],
            "confidence": min(candidate.get("confidence", 0.0), 0.64),
        }
        for candidate in building_file_candidates
    ]
    return {
        "status": "unresolved",
        "decision": "do_not_promote_canonical_building_file",
        "current_parcel": property_id,
        "observed_building_polygon": observed_existing.get("buildings", [{}])[0] if observed_existing.get("buildings") else None,
        "address_aliases": aliases,
        "candidates": candidates,
        "hypotheses": [
            "דגניה 39 may share a building file with neighboring house numbers.",
            "Complot may retain historical parcel references while the parcel resolver returns the current parcel.",
            "A separate building file may exist but was not found by the initial address/gush searches.",
        ],
        "confidence": 0.0,
        "promotion_rule": "requires high confidence and at least two independent evidence sources before verification",
    }


def unresolved_datum(field: str, reason: str, *, permit_number: str | None = None) -> dict[str, Any]:
    return {
        "field": field,
        "value": None,
        "status": "unresolved",
        "source": source_payload(),
        "source_classification": source_classification_for(field),
        "permit_number": permit_number,
        "document_date": None,
        "confidence": 0.0,
        "evidence": [
            {
                "field": field,
                "status": "unresolved",
                "reason": reason,
                "source_candidates": list(OFFICIAL_HAIFA_PERMIT_SOURCES),
            }
        ],
    }


def empty_observed_existing(reason: str) -> dict[str, Any]:
    return {
        "status": "unresolved",
        "source_classification": "observed_gis",
        "building_count": 0,
        "buildings": [],
        "excluded_candidates": [],
        "total_footprint_sqm": None,
        "primary_building_footprint_sqm": None,
        "geometry_verified": False,
        "confidence": 0.0,
        "source": observed_source_payload("not_run"),
        "evidence": [{"field": "observed_existing", "status": "unresolved", "reason": reason}],
        "safeguards": [
            "footprint_area_sqm_is_not_permitted_floor_area",
            "no_floor_multiplier_without_official_floors_source",
            "elevation_is_not_interpreted_as_building_height",
        ],
    }


def empty_current_building(reason: str) -> dict[str, Any]:
    return {
        "status": "blocked",
        "reason": reason,
        "property_id": None,
        "normalized_address": None,
        "building_file": unresolved_datum("building_file", reason),
        "current_building": {
            "observed_existing": empty_observed_existing(reason),
            "registered_existing": unresolved_datum(
                "registered_existing",
                "No official registry/building-file datum was resolved; non-permit areas are not treated as approved.",
            ),
            "permitted_existing": unresolved_datum(
                "permitted_existing",
                "No exact official permit document was resolved for this property.",
            ),
        },
        "permits": [],
        "permits_found": False,
        "approved_rights_consumption": approved_rights_consumption(reason),
        "lookup_attempts": [],
        "source_candidates": [],
    }


def polygon_intersection_metrics(parcel_polygon: dict[str, Any], building_polygon: dict[str, Any]) -> tuple[float, float]:
    parcel = shape(parcel_polygon)
    building = shape(building_polygon)
    if parcel.is_empty or building.is_empty:
        return 0.0, 0.0
    intersection = parcel.intersection(building)
    if intersection.is_empty or intersection.area == 0:
        return 0.0, 0.0
    parcel_ratio = round(intersection.area / parcel.area, 4) if parcel.area else 0.0
    building_ratio = round(intersection.area / building.area, 4) if building.area else 0.0
    return parcel_ratio, building_ratio


def normalize_building_feature(
    feature: dict[str, Any],
    parcel_polygon: dict[str, Any],
    retrieved_from: str,
) -> dict[str, Any]:
    attributes = feature.get("attributes", {})
    geometry = feature.get("polygon") or {"type": "Polygon", "coordinates": feature.get("geometry", {}).get("rings", [])}
    parcel_ratio, building_ratio = polygon_intersection_metrics(parcel_polygon, geometry)
    footprint = attributes.get("Shape__Area")
    confidence = 0.86 if retrieved_from == "live" else 0.82
    if building_ratio < 0.98:
        confidence = min(confidence, 0.62)
    return {
        "building_id": attributes.get("OBJECTID"),
        "global_id": attributes.get("GlobalID"),
        "building_geometry": geometry,
        "footprint_area_sqm": round(float(footprint), 2) if footprint is not None else None,
        "parcel_intersection_ratio": parcel_ratio,
        "building_intersection_ratio": building_ratio,
        "shared_or_ambiguous": building_ratio < 0.98,
        "source": observed_source_payload(retrieved_from),
        "source_layer": HAIFA_BUILDINGS_2021_LAYER,
        "source_date_version": "2021",
        "source_classification": "observed_gis",
        "confidence": confidence,
        "raw_attributes": {
            "OBJECTID": attributes.get("OBJECTID"),
            "Layer": attributes.get("Layer"),
            "Disc": attributes.get("Disc"),
            "Shape__Area": attributes.get("Shape__Area"),
            "Shape__Length": attributes.get("Shape__Length"),
            "Elevation": attributes.get("Elevation"),
        },
        "evidence": [
            {
                "field": "current_building.observed_existing",
                "source_type": "official_municipal_gis",
                "source_classification": "observed_gis",
                "source_name": "Haifa municipal GIS - Buildings_2021",
                "source_url": HAIFA_BUILDINGS_2021_LAYER,
                "source_layer": "PublicSite/Building_2021/FeatureServer/0",
                "source_date_version": "2021",
                "retrieved_from": retrieved_from,
                "spatial_evidence": True,
                "parcel_intersection_ratio": parcel_ratio,
                "building_intersection_ratio": building_ratio,
                "notes": [
                    "Shape__Area is treated only as observed footprint area.",
                    "Elevation is preserved as a raw attribute and is not interpreted as building height.",
                ],
            }
        ],
    }


def query_haifa_buildings(parcel_polygon: dict[str, Any], timeout: float = 10.0) -> list[dict[str, Any]] | None:
    geometry = {"rings": parcel_polygon["coordinates"], "spatialReference": {"wkid": 4326}}
    params = {
        "f": "json",
        "geometry": json.dumps(geometry, ensure_ascii=False),
        "geometryType": "esriGeometryPolygon",
        "inSR": "4326",
        "spatialRel": "esriSpatialRelIntersects",
        "outFields": "*",
        "returnGeometry": "true",
        "outSR": "4326",
    }
    try:
        response = httpx.get(HAIFA_BUILDINGS_2021_URL, params=params, timeout=timeout)
        response.raise_for_status()
    except httpx.HTTPError:
        return None
    features = []
    for feature in response.json().get("features", []):
        rings = feature.get("geometry", {}).get("rings", [])
        if not rings:
            continue
        features.append({"attributes": feature.get("attributes", {}), "polygon": {"type": "Polygon", "coordinates": rings}})
    return features


def resolve_observed_existing(
    property_id: str,
    parcel_polygon: dict[str, Any],
    use_live_sources: bool,
) -> dict[str, Any]:
    features = query_haifa_buildings(parcel_polygon) if use_live_sources else None
    retrieved_from = "live"
    if features is None:
        features = BUILDING_SNAPSHOTS.get(property_id, [])
        retrieved_from = "official_snapshot"

    normalized = [normalize_building_feature(feature, parcel_polygon, retrieved_from) for feature in features]
    buildings = [
        building
        for building in normalized
        if building["building_intersection_ratio"] >= MIN_BUILDING_INTERSECTION_RATIO
    ]
    excluded = [
        building | {"excluded_reason": "building_intersection_ratio_below_assignment_threshold"}
        for building in normalized
        if building["building_intersection_ratio"] < MIN_BUILDING_INTERSECTION_RATIO
    ]

    if not buildings:
        payload = empty_observed_existing("no_building_polygon_intersection_above_assignment_threshold")
        payload["excluded_candidates"] = excluded
        payload["source"] = observed_source_payload(retrieved_from)
        return payload

    buildings.sort(key=lambda item: (item["footprint_area_sqm"] or 0), reverse=True)
    total_footprint = round(sum(building["footprint_area_sqm"] or 0 for building in buildings), 2)
    confidence = round(min(building["confidence"] for building in buildings), 2)
    if excluded:
        confidence = round(min(confidence, 0.78), 2)
    return {
        "status": "verified",
        "source_classification": "observed_gis",
        "building_count": len(buildings),
        "buildings": buildings,
        "excluded_candidates": excluded,
        "total_footprint_sqm": total_footprint,
        "primary_building_footprint_sqm": buildings[0]["footprint_area_sqm"],
        "geometry_verified": True,
        "confidence": confidence,
        "source": observed_source_payload(retrieved_from),
        "source_layer": HAIFA_BUILDINGS_2021_LAYER,
        "source_date_version": "2021",
        "evidence": [
            {
                "field": "current_building.observed_existing",
                "source_type": "official_municipal_gis",
                "source_classification": "observed_gis",
                "source_name": "Haifa municipal GIS - Buildings_2021",
                "source_url": HAIFA_BUILDINGS_2021_LAYER,
                "source_date_version": "2021",
                "retrieved_from": retrieved_from,
                "method": "parcel_polygon_intersects_building_polygons",
                "assignment_threshold": MIN_BUILDING_INTERSECTION_RATIO,
                "building_count": len(buildings),
            }
        ],
        "safeguards": [
            "footprint_area_sqm_is_not_permitted_floor_area",
            "no_floor_multiplier_without_official_floors_source",
            "elevation_is_not_interpreted_as_building_height",
        ],
    }


def address_matches(candidate_address: str, street: str, house_number: str) -> bool:
    normalized = re.sub(r"\s+", " ", candidate_address.replace("שד'", "").replace("רח'", "")).strip()
    return street in normalized and re.search(rf"(^|\s){re.escape(house_number)}(\s|$)", normalized) is not None


def parcel_matches(candidate: dict[str, Any], block: str, parcel_number: str) -> bool:
    return str(candidate.get("block")) == str(block) and str(candidate.get("parcel")) == str(parcel_number)


def normalize_candidate(candidate: dict[str, Any], components: dict[str, str], block: str, parcel_number: str) -> dict[str, Any]:
    exact_address = address_matches(candidate.get("matched_address", ""), components["street"], components["house_number"])
    exact_parcel = parcel_matches(candidate, block, parcel_number)
    confidence = 0.9 if exact_address and exact_parcel else 0.64 if exact_parcel else 0.25
    return {
        **candidate,
        "street_id": HAIFA_STREET_IDS.get(components["street"], {}).get("street_id"),
        "house_number": components["house_number"],
        "entrance": None,
        "source_url": HAIFA_BUILDING_FILES_URL,
        "exact_address_match": exact_address,
        "parcel_match": exact_parcel,
        "exact_match": exact_address and exact_parcel,
        "confidence": confidence,
        "source": complot_source_payload(candidate.get("retrieved_from", "official_snapshot")),
        "evidence": [
            {
                "field": "building_file",
                "source_type": "official_municipal_permit_system",
                "source_name": "Haifa Complot GetTikimByAddress/GetTikimByGush",
                "source_url": HAIFA_BUILDING_FILES_URL,
                "address_match": exact_address,
                "parcel_match": exact_parcel,
            }
        ],
    }


def fetch_building_file_candidates(
    components: dict[str, str],
    block: str,
    parcel_number: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]] | None:
    street = HAIFA_STREET_IDS.get(components["street"])
    if not street:
        return None
    address_html = query_complot_html(
        "GetTikimByAddress",
        {
            "siteid": COMPLOT_SITE_ID,
            "c": street["city_id"],
            "s": street["street_id"],
            "h": components["house_number"],
            "l": "true",
            "arguments": "siteid,c,s,h,l",
        },
    )
    parcel_html = query_complot_html(
        "GetTikimByGush",
        {
            "siteid": COMPLOT_SITE_ID,
            "g": block,
            "h": parcel_number,
            "m": "",
            "l": "true",
            "arguments": "siteid,g,h,m,l",
        },
    )
    if address_html is None or parcel_html is None:
        return None
    address_candidates = parse_building_file_rows(address_html, "address")
    parcel_candidates = parse_building_file_rows(parcel_html, "parcel")
    for candidate in address_candidates + parcel_candidates:
        candidate["retrieved_from"] = "live"
    return address_candidates, parcel_candidates


def merge_snapshot_candidates(
    fetched: tuple[list[dict[str, Any]], list[dict[str, Any]]] | None,
    snapshot: dict[str, Any],
) -> tuple[tuple[list[dict[str, Any]], list[dict[str, Any]]], str]:
    snapshot_address = [
        candidate | {"retrieved_from": "official_snapshot"}
        for candidate in snapshot.get("building_file_candidates", [])
    ]
    snapshot_parcel = [
        candidate | {"retrieved_from": "official_snapshot"}
        for candidate in snapshot.get("parcel_candidates", [])
    ]
    if fetched is None:
        return (snapshot_address, snapshot_parcel), "official_snapshot"

    merged_address = [candidate | {"retrieved_from": "live"} for candidate in fetched[0]]
    merged_parcel = [candidate | {"retrieved_from": "live"} for candidate in fetched[1]]
    seen = {
        (
            candidate.get("building_file_number"),
            candidate.get("matched_address"),
            candidate.get("match_source"),
        )
        for candidate in merged_address + merged_parcel
    }
    for bucket, snapshot_candidates in ((merged_address, snapshot_address), (merged_parcel, snapshot_parcel)):
        for candidate in snapshot_candidates:
            key = (
                candidate.get("building_file_number"),
                candidate.get("matched_address"),
                candidate.get("match_source"),
            )
            if key not in seen:
                bucket.append(candidate)
                seen.add(key)
    return (merged_address, merged_parcel), "live_with_official_snapshot_fallback"


def fetch_applications_and_documents(building_file_number: str, max_documented_apps: int = 8) -> tuple[list[dict[str, Any]], list[dict[str, Any]]] | None:
    apps_html = query_complot_html(
        "GetBakashotByTik",
        {
            "siteid": COMPLOT_SITE_ID,
            "grp": "0",
            "t": "0",
            "k": building_file_number,
            "arguments": "siteId,grp,t,k",
        },
    )
    if apps_html is None:
        return None
    applications = parse_application_rows(apps_html)
    documents = []
    for application in applications[:max_documented_apps]:
        docs_html = query_complot_html(
            "GetBakashaDocs",
            {"siteid": COMPLOT_SITE_ID, "b": application["application_number"], "arguments": "siteid,b"},
        )
        if docs_html is None:
            continue
        documents.extend(parse_document_rows(docs_html, application["application_number"]))
    return applications, documents


def applications_from_snapshot(snapshot: dict[str, Any], building_file_number: str, retrieved_from: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    applications = []
    documents = []
    for application in snapshot.get("applications", []):
        if application["building_file_number"] != building_file_number:
            continue
        applications.append(
            application
            | {
                "application_type": None,
                "status": "unverified",
                "decision_date": None,
                "permit_date": None,
                "description": None,
                "source": complot_source_payload(retrieved_from),
                "confidence": 0.7,
                "evidence": [
                    {
                        "field": "applications",
                        "source_type": "official_municipal_permit_system",
                        "source_name": "Haifa Complot GetBakashotByTik",
                        "retrieved_from": retrieved_from,
                    }
                ],
            }
        )
        for document in snapshot.get("documents", {}).get(application["application_number"], []):
            documents.append(normalize_document(document, retrieved_from, application["application_number"]))
    return applications, documents


def resolve_building_file_and_permits(
    components: dict[str, str],
    block: str,
    parcel_number: str,
    use_live_sources: bool,
) -> dict[str, Any]:
    property_id = f"{block}/{parcel_number}"
    snapshot = PERMIT_SNAPSHOTS.get(property_id, {})
    fetched = fetch_building_file_candidates(components, block, parcel_number) if use_live_sources else None
    fetched, retrieved_from = merge_snapshot_candidates(fetched, snapshot)

    raw_candidates = fetched[0] + fetched[1]
    candidates = [
        normalize_candidate(candidate, components, block, parcel_number)
        for candidate in raw_candidates
    ]
    exact_candidates_by_number: dict[str, dict[str, Any]] = {}
    for candidate in candidates:
        if not candidate["exact_match"]:
            continue
        current = exact_candidates_by_number.get(candidate["building_file_number"])
        if current is None or candidate["confidence"] > current["confidence"]:
            exact_candidates_by_number[candidate["building_file_number"]] = candidate
    exact_candidates = list(exact_candidates_by_number.values())

    if len(exact_candidates) == 1:
        verified = exact_candidates[0]
        building_status = "verified"
        reason = None
    elif len(exact_candidates) > 1:
        verified = None
        building_status = "multiple_candidates"
        reason = "Multiple exact building files were returned; manual selection required."
    else:
        verified = None
        building_status = "unresolved"
        reason = "No building file matched both exact address and verified parcel."

    applications: list[dict[str, Any]] = []
    documents: list[dict[str, Any]] = []
    if verified:
        fetched_apps = fetch_applications_and_documents(verified["building_file_number"]) if use_live_sources else None
        if fetched_apps is None:
            applications, documents = applications_from_snapshot(snapshot, verified["building_file_number"], retrieved_from)
        else:
            applications, documents = fetched_apps

    building_file = (
        {
            "status": building_status,
            "building_file_number": verified["building_file_number"],
            "matched_address": verified["matched_address"],
            "street_id": verified["street_id"],
            "house_number": verified["house_number"],
            "entrance": verified["entrance"],
            "source_url": verified["source_url"],
            "exact_address_match": verified["exact_address_match"],
            "parcel_match": verified["parcel_match"],
            "exact_match": verified["exact_match"],
            "confidence": verified["confidence"],
            "source": verified["source"],
            "evidence": verified["evidence"],
        }
        if verified
        else unresolved_datum("building_file", reason or "building_file_unresolved")
        | {
            "building_file_number": None,
            "matched_address": None,
            "street_id": HAIFA_STREET_IDS.get(components["street"], {}).get("street_id"),
            "house_number": components["house_number"],
            "entrance": None,
            "source_url": HAIFA_BUILDING_FILES_URL,
            "candidates": candidates,
            "reason": reason,
        }
    )

    return {
        "building_file": building_file,
        "building_file_candidates": candidates,
        "applications": applications,
        "permits": [application for application in applications if any(doc["type"] == "permit" and doc["application_number"] == application["application_number"] for doc in documents)],
        "permits_found": any(document["type"] == "permit" for document in documents),
        "document_inventory": documents,
        "document_count": len(documents),
        "applications_count": len(applications),
        "network_discovery": list(COMPLOT_DISCOVERY),
        "source": complot_source_payload(retrieved_from),
    }


def approved_rights_consumption(reason: str) -> dict[str, Any]:
    return {
        "status": "unresolved",
        "approved_main_area_sqm": unresolved_datum("approved_main_area_sqm", reason),
        "approved_service_area_sqm": unresolved_datum("approved_service_area_sqm", reason),
        "approved_total_area_sqm": unresolved_datum("approved_total_area_sqm", reason),
        "approved_units": unresolved_datum("approved_units", reason),
        "approved_floors": unresolved_datum("approved_floors", reason),
        "approved_uses": unresolved_datum("approved_uses", reason),
        "additions_or_changes": unresolved_datum("additions_or_changes", reason),
    }


def resolve_current_building(address_resolution: dict[str, Any], use_live_sources: bool = True) -> dict[str, Any]:
    parcel = address_resolution.get("parcel_resolution", {})
    components = address_resolution.get("components", {})
    normalized_address = address_resolution.get("normalized_address")
    block = parcel.get("block")
    parcel_number = parcel.get("parcel")
    parcel_polygon = parcel.get("polygon")

    if parcel.get("status") != "verified" or not block or not parcel_number or not parcel_polygon:
        return empty_current_building("current_building_requires_verified_parcel")

    property_id = f"{block}/{parcel_number}"
    city = components.get("city")
    if city != "חיפה":
        payload = empty_current_building("official_permit_source_not_connected_for_city")
        payload.update({"status": "unresolved", "property_id": property_id, "normalized_address": normalized_address})
        return payload

    reason = (
        "Official Haifa building-file and permit search endpoints are identified, but no exact "
        "building file or permit document was machine-resolved for this address/property_id."
    )
    permit_resolution = resolve_building_file_and_permits(components, block, parcel_number, use_live_sources)
    observed_existing = resolve_observed_existing(property_id, parcel_polygon, use_live_sources)
    approved_extraction = approved_permit_extraction_payload(
        normalized_address,
        property_id,
        permit_resolution["building_file"],
        permit_resolution["applications"],
        permit_resolution["document_inventory"],
        observed_existing,
    )
    identity_resolution = dagania_39_identity_resolution(
        property_id,
        components,
        permit_resolution["building_file_candidates"],
        observed_existing,
    )
    lookup_key = {
        "normalized_address": normalized_address,
        "block": block,
        "parcel": parcel_number,
        "property_id": property_id,
    }
    return {
        "status": "unresolved",
        "reason": reason,
        "property_id": property_id,
        "normalized_address": normalized_address,
        "lookup_key": lookup_key,
        "building_file": permit_resolution["building_file"],
        "current_building": {
            "observed_existing": observed_existing,
            "registered_existing": unresolved_datum(
                "registered_existing",
                "No official registered-existing datum was resolved; arnona, ad, or tabu areas are not used as permit evidence.",
            ),
            "permitted_existing": approved_extraction["permitted_existing_snapshot"],
        },
        "approved_permit_extraction": approved_extraction,
        "building_identity_resolution": identity_resolution,
        "applications": permit_resolution["applications"],
        "applications_count": permit_resolution["applications_count"],
        "permits": permit_resolution["permits"],
        "permits_found": permit_resolution["permits_found"],
        "document_inventory": permit_resolution["document_inventory"],
        "document_count": permit_resolution["document_count"],
        "building_file_candidates": permit_resolution["building_file_candidates"],
        "network_discovery": permit_resolution["network_discovery"],
        "approved_rights_consumption": approved_rights_consumption(reason),
        "lookup_attempts": [
            {
                "source": "Haifa Local Planning Committee building files",
                "url": HAIFA_BUILDING_FILES_URL,
                "lookup_key": lookup_key,
                "status": "not_resolved",
                "result": "No machine-readable exact building-file id captured.",
            },
            {
                "source": "Haifa Local Planning Committee permit applications",
                "url": HAIFA_PERMIT_APPLICATIONS_URL,
                "lookup_key": lookup_key,
                "status": "not_resolved",
                "result": "No exact permit/application record captured for the current property.",
            },
        ],
        "source_candidates": list(OFFICIAL_HAIFA_PERMIT_SOURCES),
        "use_live_sources": use_live_sources,
    }
