from pathlib import Path
import os
from urllib.parse import urlparse

from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse
import psycopg
from psycopg.rows import dict_row
from app.address_resolver import AddressResolutionError, resolve_israel_address
from app.admin_review import router as admin_review_router
from app.routers.properties import router as properties_router

DESIGN_MASTER_FILENAME = "PropWise_Professional_MVP_v0.2.html"


def design_master_path() -> Path:
    here = Path(__file__).resolve()
    candidates = [
        here.parents[2] / "design" / DESIGN_MASTER_FILENAME,
        here.parents[1] / "design" / DESIGN_MASTER_FILENAME,
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    raise FileNotFoundError(f"Design Master not found: {DESIGN_MASTER_FILENAME}")


def render_design_preview(address: str) -> str:
    html = design_master_path().read_text(encoding="utf-8")
    try:
        resolved = resolve_israel_address(address)
    except AddressResolutionError:
        return html

    components = resolved["components"]
    title = f"{components['street']} {components['house_number']}"
    subtitle = f"{components['city']} · עודכן לאחרונה: 23.8.2026"
    parcel_resolution = resolved["parcel_resolution"]
    urban_renewal = resolved.get("urban_renewal", {})
    developer_project = urban_renewal.get("developer_project", {})
    master_plan = urban_renewal.get("master_plan", {})
    parcel_verified = parcel_resolution["status"] == "verified"
    renewal_found = urban_renewal.get("found") is True
    parcel_status = "לא אומת"
    parcel_area = "לא אומת"
    if parcel_resolution["status"] == "verified":
        parcel_status = f"{parcel_resolution['block']} / {parcel_resolution['parcel']}"
        parcel_area_value = parcel_resolution.get("area_sqm")
        if parcel_area_value:
            parcel_area = f"{round(parcel_area_value):,} מ״ר"
    status_label = (
        f"התחדשות עירונית: {urban_renewal.get('status')}"
        if renewal_found
        else "לא נמצא בשכבה הרשמית שנבדקה"
    )
    stage_label = urban_renewal.get("project_name") if renewal_found else "אין התאמה מרחבית מאומתת"
    badge_class = "green" if renewal_found else "orange"
    badge_text = "נמצא" if renewal_found else "לא נמצא"
    plan_label = urban_renewal.get("plan_number") or "טרם נמצא"
    summary = (
        "לא נמצא בשכבה הרשמית שנבדקה. "
        "כל שדה שאינו מאומת מוצג כחסר או לא מאומת."
    )

    if resolved["status"] == "resolved":
        location = resolved["location"]
        confidence = round(location["source"]["confidence"] * 100)
        parcel_confidence = round(parcel_resolution["source"]["confidence"] * 100)
        summary = (
            f"הכתובת נורמלה ואומתה מול GovMap ברמת ביטחון {confidence}%. "
            f"גוש/חלקה אומתו בחיתוך GIS רשמי ברמת ביטחון {parcel_confidence}%. "
            "לא נמצא בשכבה הרשמית שנבדקה."
        )
    if renewal_found:
        renewal_confidence = round(urban_renewal["confidence"] * 100)
        spatial_note = "מרחבית" if urban_renewal.get("spatially_verified") else "לא מרחבית"
        summary = (
            f"נמצא evidence להתחדשות עירונית ({spatial_note}). "
            f"שם הפרויקט: {urban_renewal['project_name']}. "
            f"רמת ביטחון: {renewal_confidence}%, יחס חיתוך: {urban_renewal['intersection_ratio']}."
        )
    developer_label = developer_project.get("developer") if developer_project.get("found") else "טרם נמצא"
    units_label = (
        str(developer_project.get("existing_units"))
        if developer_project.get("found") and developer_project.get("existing_units") != "unverified"
        else "טרם נמצא"
    )
    proposed_label = (
        str(developer_project.get("proposed_units"))
        if developer_project.get("found") and developer_project.get("proposed_units") != "unverified"
        else "לא מאומת"
    )
    if master_plan.get("found") and not developer_project.get("found"):
        developer_label = "unverified"

    replacements = {
        "conic-gradient(var(--green) 0 84%,#edf0f4 84%)": "conic-gradient(#edf0f4 0 100%)",
        'value="הקיבוצים 27, קריית חיים מזרחית, חיפה"': f'value="{resolved["normalized_address"]}"',
        "<h1>הקיבוצים 27 ☆</h1>": f"<h1>{title} ☆</h1>",
        "קריית חיים מזרחית, חיפה · עודכן לאחרונה: 23.8.2026": subtitle,
        "<div class=\"scoreRing\"><strong>84</strong><small>מתוך 100</small></div>": (
            "<div class=\"scoreRing\"><strong style=\"font-size:20px\">טרם חושב</strong><small>אין inputs</small></div>"
        ),
        "<div class=\"scoreLabel\">פוטנציאל השבחה: גבוה</div>": (
            "<div class=\"scoreLabel\" style=\"color:var(--muted)\">Opportunity Score: טרם חושב</div>"
        ),
        "<div class=\"muted\" style=\"margin-top:8px\">נכס עם פוטנציאל השבחה משמעותי<br/>מעל הממוצע באזור</div>": (
            "<div class=\"muted\" style=\"margin-top:8px\">נדרשים inputs אמיתיים לפני חישוב ציון<br/>אין שימוש בערכי Demo</div>"
        ),
        "<div>כתובת</div><div>הקיבוצים 27, חיפה</div>": (
            f"<div>כתובת</div><div>{resolved['normalized_address']}</div>"
        ),
        "<div>גוש / חלקה</div><div>11073 / 25</div>": (
            f"<div>גוש / חלקה</div><div>{parcel_status}</div>"
        ),
        "<div>ייעוד קרקע</div><div>מגורים</div>": "<div>ייעוד קרקע</div><div>טרם נמצא</div>",
        "<div>שטח מגרש</div><div>כ־4,200 מ״ר</div>": f"<div>שטח מגרש</div><div>{parcel_area}</div>",
        "<div>בנוי קיים במתחם</div><div>כ־2,300 מ״ר</div>": "<div>בנוי קיים במתחם</div><div>טרם נמצא</div>",
        "<div>זכויות בנייה קיימות</div><div>לבדיקה סטטוטורית</div>": "<div>זכויות בנייה קיימות</div><div>טרם נמצא</div>",
        "<div>זכויות בנייה נוספות</div><div>פוטנציאל לתוספת משמעותית</div>": "<div>זכויות בנייה נוספות</div><div>טרם נמצא</div>",
        "<div>דירות קיימות בבניין</div><div>4</div>": "<div>דירות קיימות בבניין</div><div>טרם נמצא</div>",
        "<div>שטח דירה לפי פרסום</div><div>65–75 מ״ר (לא מאומת)</div>": (
            "<div>שטח דירה לפי פרסום</div><div>טרם נמצא</div>"
        ),
        "<div class=\"tile\"><div class=\"icon\">🏢</div><b>סטטוס כללי</b><small>פרויקט התחדשות עירונית</small><span class=\"badge green\">פעיל</span></div>": (
            f"<div class=\"tile\"><div class=\"icon\">🏢</div><b>סטטוס כללי</b><small>{status_label}</small><span class=\"badge {badge_class}\">{badge_text}</span></div>"
        ),
        "<div class=\"tile\"><div class=\"icon\">◷</div><b>שלב נוכחי</b><small>החתמות דיירים</small><span class=\"badge orange\">תכנון ראשוני</span></div>": (
            f"<div class=\"tile\"><div class=\"icon\">◷</div><b>שלב נוכחי</b><small>{stage_label}</small><span class=\"badge {badge_class}\">{badge_text}</span></div>"
        ),
        "<div class=\"tile\"><div class=\"icon\">👤</div><b>יזם</b><small>שדה קוזיה</small><span class=\"badge green\">מזוהה</span></div>": (
            f"<div class=\"tile\"><div class=\"icon\">👤</div><b>יזם</b><small>{developer_label}</small><span class=\"badge orange\">לא מאומת מרחבית</span></div>"
        ),
        "<div class=\"tile\"><div class=\"icon\">🏙</div><b>דירות במתחם</b><small>40 קיימות</small><span class=\"badge green\">~200 מתוכננות</span></div>": (
            f"<div class=\"tile\"><div class=\"icon\">🏙</div><b>דירות במתחם</b><small>{units_label}</small><span class=\"badge orange\">{proposed_label}</span></div>"
        ),
        "<div class=\"tile\"><div class=\"icon\">↗</div><b>מכפיל דירות</b><small>כ־5.0×</small><span class=\"badge green\">פוטנציאל גבוה</span></div>": (
            "<div class=\"tile\"><div class=\"icon\">↗</div><b>מכפיל דירות</b><small>טרם חושב</small><span class=\"badge orange\">לא מאומת</span></div>"
        ),
        "<div class=\"tile\"><div class=\"icon\">📄</div><b>תב״ע חדשה</b><small>לא אותרה מאושרת</small><span class=\"badge red\">טרם אושרה</span></div>": (
            f"<div class=\"tile\"><div class=\"icon\">📄</div><b>תב״ע חדשה</b><small>{plan_label}</small><span class=\"badge {badge_class}\">{badge_text}</span></div>"
        ),
        "<div class=\"metricrow\"><span>התחדשות עירונית</span><div class=\"bar\"><i style=\"width:92%\"></i></div><b>92/100</b></div>": (
            "<div class=\"metricrow\"><span>התחדשות עירונית</span><div class=\"bar\"><i style=\"width:0%\"></i></div><b>לא אומת</b></div>"
        ),
        "<div class=\"metricrow\"><span>תכנון וזכויות</span><div class=\"bar\"><i style=\"width:68%\"></i></div><b>68/100</b></div>": (
            "<div class=\"metricrow\"><span>תכנון וזכויות</span><div class=\"bar\"><i style=\"width:0%\"></i></div><b>לא אומת</b></div>"
        ),
        "<div class=\"metricrow\"><span>כלכלה ושוק</span><div class=\"bar\"><i style=\"width:85%\"></i></div><b>85/100</b></div>": (
            "<div class=\"metricrow\"><span>כלכלה ושוק</span><div class=\"bar\"><i style=\"width:0%\"></i></div><b>לא אומת</b></div>"
        ),
        "<div class=\"metricrow\"><span>סיכון</span><div class=\"bar orange\"><i style=\"width:55%\"></i></div><b>55/100</b></div>": (
            "<div class=\"metricrow\"><span>סיכון</span><div class=\"bar orange\"><i style=\"width:0%\"></i></div><b>לא אומת</b></div>"
        ),
        """<tr><td>הקיבוצים 23</td><td>01/2026</td><td>70 מ״ר</td><td>₪1,260,000</td><td>₪18,000</td></tr>
              <tr><td>הקיבוצים 31</td><td>12/2025</td><td>68 מ״ר</td><td>₪1,210,000</td><td>₪17,794</td></tr>
              <tr style="background:#f2efff"><td>הקיבוצים 27</td><td>03/2026</td><td>65 מ״ר</td><td>₪1,140,000</td><td>₪17,540</td></tr>
              <tr><td>שדרות הקק״ל 95</td><td>02/2026</td><td>74 מ״ר</td><td>₪1,800,000</td><td>₪24,324</td></tr>""": (
            "<tr><td colspan=\"5\">טרם נמצאו עסקאות מאומתות עבור הכתובת או האזור שחושב בפועל</td></tr>"
        ),
        'value="1150000"': 'value=""',
        'value="1230000"': 'value=""',
        '<div class="result" id="result"><strong>המחיר מעניין!</strong><br/>לפי תרחיש ההמחשה, המחיר נמצא בטווח שמצדיק בדיקה מעמיקה.</div>': (
            '<div class="result" id="result"><strong style="color:var(--muted)">טרם חושב</strong><br/>אין נתוני שוק מאומתים לחישוב מחיר יעד.</div>'
        ),
        "<div class=\"doc\"><div class=\"icon\">📄</div><b>דוח זכויות בנייה</b><small>PDF</small></div>": (
            "<div class=\"doc\"><div class=\"icon\">📄</div><b>דוח זכויות בנייה</b><small>טרם נמצא</small></div>"
        ),
        "<div class=\"doc\"><div class=\"icon\">📋</div><b>נסח טאבו</b><small>הוצא</small></div>": (
            "<div class=\"doc\"><div class=\"icon\">📋</div><b>נסח טאבו</b><small>לא הופק</small></div>"
        ),
        "<div class=\"doc\"><div class=\"icon\">🗺</div><b>תוכניות בתוקף</b><small>18 זמינות</small></div>": (
            "<div class=\"doc\"><div class=\"icon\">🗺</div><b>תוכניות בתוקף</b><small>טרם נמצא</small></div>"
        ),
        "<div class=\"doc\"><div class=\"icon\">🏢</div><b>התחדשות עירונית</b><small>פרטים מלאים</small></div>": (
            "<div class=\"doc\"><div class=\"icon\">🏢</div><b>התחדשות עירונית</b><small>טרם נמצא</small></div>"
        ),
        "הנכס נמצא בתוך מתחם התחדשות עירונית פעיל עם יזם נבחר והליך החתמות מתקדם. הפוטנציאל הכלכלי גבוה, אך יש לקחת בחשבון שטרם אותרה תב״ע חדשה ולכן קיים סיכון ללוחות זמנים.": summary,
    }
    for old, new in replacements.items():
        html = html.replace(old, new)
    return html


app = FastAPI(
    title="PropWise API",
    version="0.3.0",
    description="Property Intelligence / Opportunity Engine foundation"
)

@app.get("/health")
def health():
    return {"status": "ok", "version": "0.3.0"}


def configured_database_url() -> str:
    return (
        os.getenv("SUPABASE_DB_URL")
        or os.getenv("DATABASE_URL")
        or ""
    ).replace("postgresql+psycopg://", "postgresql://", 1)


def configured_database_host(db_url: str) -> str | None:
    if not db_url:
        return None
    parsed = urlparse(db_url)
    if parsed.hostname:
        return parsed.hostname
    for part in db_url.split():
        if part.startswith("host="):
            return part.split("=", 1)[1]
    return None


@app.get("/health/config")
def health_config():
    db_url = configured_database_url()
    return {
        "status": "ok",
        "review_store_backend": os.getenv("REVIEW_STORE_BACKEND", "json"),
        "supabase_url_configured": bool(os.getenv("SUPABASE_URL")),
        "supabase_db_url_configured": bool(os.getenv("SUPABASE_DB_URL")),
        "database_url_configured": bool(os.getenv("DATABASE_URL")),
        "db_host": configured_database_host(db_url),
        "db_url_parseable": bool(configured_database_host(db_url)),
        "admin_auth_configured": bool(os.getenv("ADMIN_USERNAME") and os.getenv("ADMIN_PASSWORD")),
    }


@app.get("/health/review-store")
def health_review_store():
    db_url = configured_database_url()
    if os.getenv("REVIEW_STORE_BACKEND", "json").strip().lower() != "postgres":
        return {"status": "disabled", "backend": os.getenv("REVIEW_STORE_BACKEND", "json")}
    if not db_url:
        return {"status": "missing_database_url", "backend": "postgres"}
    try:
        with psycopg.connect(db_url, row_factory=dict_row, connect_timeout=5) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    select
                      count(*) filter (where deleted = false) as review_facts_count,
                      count(*) filter (
                        where deleted = false
                          and verification_level <> 'machine_candidate'
                      ) as verified_facts_count
                    from review_facts
                    """
                )
                row = cur.fetchone()
                return {
                    "status": "ok",
                    "backend": "postgres",
                    "review_facts_count": row["review_facts_count"],
                    "verified_facts_count": row["verified_facts_count"],
                }
    except Exception as exc:
        return {
            "status": "connection_failed",
            "backend": "postgres",
            "error_type": type(exc).__name__,
        }


@app.get("/")
def root(address: str = Query("משה שרת 79, חיפה")):
    return HTMLResponse(render_design_preview(address))


app.include_router(properties_router, prefix="/api/v1")
app.include_router(admin_review_router)
