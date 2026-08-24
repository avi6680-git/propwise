# Implementation Notes

## 2026-08-23 — Address Resolver MVP

בוצע:

- חולץ פרויקט `PropWise_v0.3_Technical_Foundation` לתיקיית העבודה.
- תוקנה הרצת tests מה-root באמצעות `pytest.ini` שמוסיף את `backend` ל-`pythonpath`.
- נוסף מודול `backend/app/address_resolver.py` עבור parsing, normalization ו-resolution ראשוני לכתובות בישראל.
- נוסף endpoint:
  - `POST /api/v1/address/resolve`
- נתמך seed ראשון:
  - קלט: `דגניה 10, חיפה`
  - פלט: כתובת מנורמלת, רכיבי כתובת, קואורדינטות `EPSG:4326`, Evidence בסיסי, ו-`parcel_resolution` במצב `pending_gis_intersection`.
- נוספו בדיקות ל-resolver ול-API.
- README עודכן עם הוראות שימוש ב-Address Resolver MVP.

לא בוצע בכוונה:

- לא שונה ה-Design Master.
- לא שונתה ארכיטקטורת המוצר.
- לא חובר geocoder חיצוני או GIS רשמי חי בשלב זה.
- לא נטען גוש/חלקה בפועל; הוחזרה הכנה מפורשת לחיבור עתידי ל-PostGIS ופוליגוני גוש/חלקה רשמיים.

אימות:

- `python -m pytest backend\tests` עבר: 5 tests.
- Uvicorn עלה בהצלחה על `http://127.0.0.1:8000`.
- `/health` החזיר `{"status": "ok", "version": "0.3.0"}`.
- `POST /api/v1/address/resolve` עבור `דגניה 10, חיפה` החזיר `status=resolved`.

## 2026-08-23 — Root Web Preview

בוצע:

- `GET /` מגיש עכשיו את קובץ ה-Design Master הסטטי במקום JSON של API.
- `Dockerfile` מעתיק את תיקיית `design` לתוך image, כדי שה-root preview יעבוד גם ב-Docker.
- נוספה בדיקה שמוודאת ש-`/` מחזיר HTML של PropWise.

## 2026-08-23 — משה שרת 79 Preview

בוצע:

- נוסף seed ראשוני עבור `משה שרת 79, חיפה`.
- `GET /` מקבל query param בשם `address`, וברירת המחדל היא `משה שרת 79, חיפה`.
- התצוגה מחליפה את כתובת הדמו במסך ה-Design Master בלי לערוך את קובץ ה-HTML המקורי.
- גוש/חלקה מוצג כ-`נדרש אימות GIS רשמי`, כדי לא להציג נתון לא מאומת.

## 2026-08-23 — Address Resolver Data Engine

בוצע:

- ה-Address Resolver הוסב מ-seed יחיד למנוע עם live connectors:
  - GovMap autocomplete עבור geocoding.
  - ArcGIS עיריית חיפה, שכבת `חלקות מוסדר`, עבור גוש/חלקה ופוליגון.
  - ArcGIS קריית ביאליק, שכבת `חלקות`, כהכנה לחיתוך רשמי כאשר תהיה התאמה.
- נשמרו snapshots מתשובות מקורות רשמיים עבור בדיקות deterministic, לא כנתוני demo.
- לכל שלב בתוצאה נוסף `source`, `confidence`, ו-`retrieved_from`.
- כאשר אין התאמה ודאית, מוחזר `unverified`.
- דגניה 10 ודגניה 39 נבדקות כשתי ישויות נפרדות עם גוש/חלקה שונים.
- נוספו tests לכל ארבע כתובות היעד.
- נוסף שדה `urban_renewal_intersection` עם שכבות מועמדות לחיתוך הבא; הוא `ready` רק כשיש polygon חלקה מאומת.

סטטוס ארבע כתובות:

- `דגניה 10, חיפה`: כתובת, קואורדינטות, גוש/חלקה ופוליגון מאומתים.
- `דגניה 39, חיפה`: כתובת, קואורדינטות, גוש/חלקה ופוליגון מאומתים.
- `הקיבוצים 27, חיפה`: כתובת, קואורדינטות, גוש/חלקה ופוליגון מאומתים.
- `דפנה 10, קריית ביאליק`: כתובת וקואורדינטות מאומתות דרך GovMap; גוש/חלקה ופוליגון נשארים `unverified`.

## 2026-08-23 — Data Integrity Pass

בוצע:

- הופסקה הצגת ערכי demo קבועים במסך הדוח כאשר הם אינם שייכים לכתובת הנוכחית.
- Opportunity Score מוצג כ-`טרם חושב` עד שיהיו inputs אמיתיים.
- מדדי score פנימיים מוצגים כ-`לא אומת` במקום `92/68/85/55`.
- פרטי נכס ללא מקור, כמו בנוי קיים, זכויות, דירות ושטח דירה, מוצגים כ-`טרם נמצא`.
- טבלת עסקאות מוחלפת בהודעת `טרם נמצאו עסקאות מאומתות` עד חיבור מקור עסקאות אמיתי.
- Badge ירוק נשאר רק לשדה מאומת; ערכים לא מאומתים מקבלים badge כתום.
- נוספו tests שמוודאים שאין זליגה של ערכי demo עבור חמש כתובות הבדיקה.

## 2026-08-23 — Urban Renewal Intersection Pass

בוצע:

- נוסף מודול `backend/app/urban_renewal.py` לחיתוך `Parcel Polygon → Urban Renewal Polygon`.
- מקור חיפה: שכבת `התחדשות עירונית` הרשמית בשירות ArcGIS הציבורי של עיריית חיפה, `MapServer/36`.
- חישוב `intersection_ratio` נעשה עם Shapely, ולא לפי שם רחוב.
- התאמה מאושרת רק כאשר יחס החיתוך גדול מ-`0.01`; נגיעה בגבול אינה מספיקה.
- לכל match מוחזרים `source`, `confidence`, `intersection_ratio` ו-`evidence`.
- אם אין polygon חלקה מאומת, לא מתבצע inference ומוחזר `found=false`.
- `developer`, `existing_units`, ו-`proposed_units` נשארים `unverified` כאשר אינם קיימים במקור הרשמי.
- נוספו tests למניעת ערבוב מתחמי דגניה, false positive בדפנה 10, source חובה, ו-boundary touch.

סטטוס בדיקות חי:

- `דגניה 10, חיפה`: חיתוך נמצא מול `קרית חיים מערבית חפ/2390 תכנית אב להתחדשות עירונית`.
- `דגניה 39, חיפה`: חיתוך נמצא מול אותו מתחם רשמי, אך נשמרת חלקה נפרדת.
- `הקיבוצים 27, חיפה`: לא נמצא חיתוך מול שכבת ההתחדשות.
- `דפנה 10, קריית ביאליק`: לא נבדק שיוך התחדשות כי אין polygon חלקה מאומת.

## 2026-08-23 — Urban Renewal Resolution Pass v2

בוצע:

- מודל `urban_renewal` הורחב לשלוש שכבות נפרדות:
  - `master_plan`
  - `official_complex`
  - `developer_project`
- שכבת חיפה `MapServer/36` מסווגת עכשיו כ-`master_plan`, לא כפרויקט יזמי.
- מאגר ההתחדשות העירונית הממשלתי של data.gov.il מחובר כ-`official_complex` לפי יישוב ומספר תוכנית כאשר קיים.
- evidence יזמי ללא GIS רשמי נכנס ל-`developer_project` עם `spatially_verified=false` ו-confidence נמוך יותר.
- דגניה 10 ודגניה 39 יכולות לחלוק `master_plan` בלי שהמערכת תניח שהן אותו developer project.
- הקיבוצים 27 יכול לשמור evidence חיצוני גם כאשר אינו נמצא בשכבת master plan.
- דפנה 10 עדיין אינה מקבלת false positive ללא parcel polygon מאומת.
- הניסוח הפנימי שונה ל-`לא נמצא בשכבה הרשמית שנבדקה`.

## 2026-08-23 — Planning Intersection Pass

בוצע:

- נוסף מודול `backend/app/planning.py` עבור חיתוך `Parcel Polygon → Planning Layers`.
- התוצאה מחוברת ל-Address Resolver תחת `planning_context`.
- `planning_context` מפריד בין:
  - `effective_plans`
  - `pending_plans`
  - `superseded_plans`
  - `master_plans`
- מקור רשמי: שירות ArcGIS הציבורי של עיריית חיפה:
  - `MapServer/8` — תוכניות מופקדות.
  - `MapServer/9` — תוכניות מאושרות.
  - `MapServer/10` — תכניות לעדכון.
  - `MapServer/11` — תוכניות נושאיות.
- לכל תוכנית נשמרים `plan_number`, `plan_name`, `status`, `plan_type`, `lifecycle`, `source`, `confidence`, `intersection_ratio` ו-`evidence`.
- תוכניות נושאיות נשמרות תחת `master_plans` ואינן מסווגות כתוכנית סטטוטורית מחייבת.
- אם אין polygon חלקה מאומת, לא מתבצע חיתוך תכנוני.
- לא מוסקות זכויות בנייה, קומות, יח"ד, תכסית, קווי בניין או זכויות לא מנוצלות.
- נשמרו snapshots רשמיים מינימליים לבדיקות deterministic; בהרצה רגילה המערכת מנסה live GIS וחוזרת ל-snapshot רק אם המקור אינו זמין.
- נוספו tests שמוודאים שאין ערבוב תוכניות בין דגניה 10, דגניה 39 והקיבוצים 27.

אימות:

- `python -m pytest backend\tests` עבר: 26 tests.
- בדיקת live מול GIS עיריית חיפה הצליחה בהרשאת רשת והחזירה תוכניות נפרדות לכל חלקה.
- לא בוצע שינוי ב-Design Master.

## 2026-08-23 — Plan Authority & Freshness Pass

בוצע:

- מודל התוכנית הורחב כך ש-`gis_status` נשמר בנפרד מ-`canonical_status`.
- נוסף `status_source` ו-`status_updated_at` לכל תוכנית.
- סטטוס קנוני יכול להגיע ממקור תכנוני בעל סמכות גבוהה יותר משכבת ה-GIS.
- כאשר סטטוס GIS סותר את הסטטוס הקנוני, הסתירה נשמרת ב-`status_conflicts` וב-`evidence`.
- Golden case `304-1266535 / חפ/מק/3002` עודכן:
  - `gis_status=בהפקדה`
  - `canonical_status=פרסום לתוקף ברשומות`
  - `approval_or_publication_date=2026-07-02`
  - `status_updated_at=2026-07-05`
- נוסף סיווג תוכנית ב-`plan_class`:
  - `parcel_specific`
  - `local_detailed`
  - `thematic_statutory`
  - `citywide_statutory`
  - `master_policy`
  - `renewal_policy`
- `חפ/229/ה` מסווגת כ-`thematic_statutory`, ולא כ-master plan.
- נוספו שדות applicability:
  - `applies_to_entire_parcel`
  - `applicability_scope`
  - `rights_extraction_allowed`
- חיתוך חלקי, כמו `הקיבוצים 27 + חפ/62/א/2` עם יחס `0.3588`, חוסם חילוץ זכויות לכל החלקה.
- נוספו שדות יחסים:
  - `changes`
  - `supersedes`
  - `subject_to`
  - `modifies`

אימות:

- `python -m pytest backend\tests` עבר: 28 tests.
- לא בוצע חילוץ זכויות בנייה.
- לא בוצע שינוי ב-Design Master.

## 2026-08-23 — Rights Extraction Pass v1

בוצע:

- נוסף מודול `backend/app/rights_extraction.py`.
- ה-Address Resolver מחזיר עכשיו `rights_extraction` לצד `planning_context`.
- לכל תוכנית נוסף `governs_fields`, כדי להפריד בין תוכנית שקובעת גובה, תוכנית שקובעת אחוזי בנייה ותוכנית שקובעת שימוש/בינוי.
- החילוץ מתבצע רק עבור תוכניות עם `rights_extraction_allowed=true`.
- תוכנית שחלה חלקית בלבד על חלקה, כמו `חפ/62/א/2` בהקיבוצים 27, אינה מייצרת facts כלל-חלקתיים.
- לכל fact נשמרים `source_document`, `source_url`, `document_date`, `page` או `section`, `extraction_method`, `confidence`, `applies_to_entire_parcel` ו-`applicability_scope`.
- facts שמקורם אינו PDF רשמי ישיר מסומנים ב-confidence נמוך יותר וב-`extraction_method` מפורש.
- נוספה תשתית `conflict=true` ששומרת facts סותרים במקום להכריע ביניהם.

לא בוצע בכוונה:

- לא חושבו זכויות סופיות לנכס.
- לא בוצע איחוד בין תוכניות.
- לא חושבו זכויות בלתי מנוצלות.
- לא הופעל OCR אוטומטי לכל מסמך.
- לא שונה ה-Design Master.

אימות:

- `python -m pytest backend\tests` עבר: 33 tests.

## 2026-08-23 — Zoning Cell & Rights Table Resolution Pass

בוצע:

- לתוכניות `local_detailed` / `parcel_specific` נוסף `zoning_cells` כאשר יש זיהוי תא ייעוד מתוך מקור זמין.
- כל zoning cell כולל `zone_code`, `zone_name`, `land_use`, `zone_intersection_ratio`, `source` ו-`confidence`.
- facts של זכויות הורחבו עם:
  - `zone_code`
  - `table_number`
  - `row_identifier`
  - `column_identifier`
  - `source_document_id`
  - `scope_type`
  - `scope_identifier`
  - `can_apply_to_property`
  - `requires_additional_condition`
- בוצעה הפרדה סמנטית בין:
  - `zone_land_area_sqm`
  - `parcel_area_sqm`
  - `permitted_main_floor_area_sqm`
  - `permitted_service_floor_area_sqm`
  - `permitted_total_floor_area_sqm`
  - `existing_built_area_sqm`
- `חפ/922 → 3415 sqm` סווג כ-`permitted_main_floor_area_sqm` לפי עמודת `מגורים (מ"ר)` בטבלת השטחים, ולא כ-`building_area_sqm` כללי.
- עבור `חפ/922` נוסף גם `zone_land_area_sqm=17089` מתוך `17.089 דונם` בשורת `מגורים`.
- `חפ/62/א/2` נשאר חסום לחילוץ זכויות כלל-חלקתיות בגלל חיתוך חלקי.
- `229/ה` עדיין אינה מייצרת אחוזי בנייה מספריים ללא טבלה רשמית מתאימה.
- confidence מוגבל כאשר אין page או table/row/column מדויקים.

אימות:

- `python -m pytest backend\tests` עבר: 39 tests.
- לא חושבו זכויות סופיות ולא זכויות בלתי מנוצלות.
- לא שונה ה-Design Master.

## 2026-08-23 — Rights Allocation Pass v1

בוצע:

- נוסף מודול `backend/app/rights_allocation.py`.
- ה-Address Resolver מחזיר עכשיו `rights_allocation` לצד `rights_extraction`.
- לכל fact מחולץ נוספו:
  - `allocation_scope`
  - `allocation_method`
  - `allocation_formula`
  - `allocation_basis`
  - `property_share`
  - `can_allocate_to_property`
  - `allocation_confidence`
  - `historic_lot_mapping`
- `property_rights` נשאר ריק כאשר אין הוכחת allocation.
- `unused_rights` נשאר `not_calculated`.
- עבור `חפ/922`, `3415 / 17089` נשמר כ-`derived_ratio_candidate_pct=19.98`.
- ה-derived ratio מסומן כ-`derived_fact`, כולל שני source facts, ואינו מוקצה לנכס.
- מיפוי `11583/161 → מגרש היסטורי/תא מגרש חפ/922` נשמר `allocation_status=unverified`.
- לא מתבצע pro-rata לפי שטח קרקע ללא כלל הקצאה רשמי.
- `229/ה` עדיין אינה מייצרת אחוז בנייה מספרי ללא טבלה רשמית מתאימה.

אימות:

- `python -m pytest backend\tests` עבר: 45 tests.
- לא חושבו זכויות סופיות ולא זכויות בלתי מנוצלות.
- לא שונה ה-Design Master.

## 2026-08-23 — Canonical Rights Source Acquisition Pass

בוצע:

- נוסף מעקב `source_acquisition` עבור מקורות קנוניים חסרים.
- `חפ/229/ה` מסומנת `not_resolved` עבור facts מספריים:
  - לא נמצא URL רשמי ישיר למסמך הוראות מאושר.
  - לא נמצאה טבלת זכויות רשמית עם page/table/row/column.
  - לא נמצאו תנאי בחירת שורה קנוניים לאזור מגורים/גודל מגרש/קומות/חריגים.
- `חפ/922` מסומנת `partially_resolved`:
  - קיים מידע טבלאי ציבורי על מגרשים I-XIII.
  - לא נמצא תשריט/טבלת הקצאה רשמית שממפה את חלקה נוכחית `11583/161` למגרש תכנית ספציפי.
- נוסף `property_effect`:
  - `context_only`
  - `governs_property`
  - `allocatable_right`
- `zone_land_area_sqm` מסומן `context_only` בלבד.
- `permitted_uses` יכול להיות `governs_property` כאשר יש התאמת zone.
- `allocatable_right` נשמר רק לזכות שניתנת להקצאה בפועל; כרגע אין כאלה.
- נוסף `effective_rights_preview` שמציג רק שדות מוכחים:
  - land use יכול להיות `verified`.
  - building percentage, floors, setbacks נשארים `unresolved`.
  - height נשאר `conditional/unresolved` כאשר קיימת רק הוראת מסגרת.

אימות:

- `python -m pytest backend\tests` עבר: 49 tests.
- לא חושבו זכויות אפקטיביות סופיות.
- לא חושבו זכויות בלתי מנוצלות.
- לא שונה ה-Design Master.

## 2026-08-23 — Haifa 229 Family Canonical Document Harvester

בוצע:

- נוסף מודול `backend/app/canonical_documents.py`.
- נוסף cache מקומי למסמכים רשמיים תחת `backend/data/canonical_documents`.
- נבדקו מקורות רשמיים לפי סדר עדיפות:
  - `mavat.iplan.gov.il`
  - `apps.land.gov.il/IturTabotData`
  - מקורות עירוניים/אינדקסים ציבוריים לגילוי בלבד
- הורדו ונשמרו מסמכים רשמיים זמינים:
  - `חפ/229/ה/1` תקנון, document_id `3005254`.
  - `304-0153056` תקנון, document_id `3008804`.
  - `חפ/922` תקנון ותשריט, document_id `3000922`.
- לכל מסמך שמור `official_url`, `document_id`, `sha256`, `fetched_at`, `text_available`, `page_count`.
- מסמכים סרוקים ללא שכבת טקסט מסומנים `text_available=false`; לא הופעל OCR אוטומטי.
- נבנה relation graph ראשוני למשפחת `חפ/229`:
  - `changes`
  - `modifies`
  - `subject_to`
- אתרי Tabainfo/Tabanow/Ramibox נשמרים כ-`discovery_sources` בלבד ואינם canonical.
- `חפ/229/ה` נשאר `acquisition_status=blocked` כי לא נמצא direct official PDF URL למסמך המאושר.
- לא חולצו numeric rights ללא מסמך רשמי + page/section/table מדויק.

אימות:

- `python -m pytest backend\tests` עבר: 54 tests.
- לא שונה UI, scoring או unused rights.

## 2026-08-23 — Haifa 229 Official Rights Corpus Pass

בוצע:

- הורחב `canonical_documents.py` עם `rights_corpus_occurrences`.
- נוספו `authority_class`:
  - `primary_statutory`
  - `official_derivative`
  - `official_decision`
  - `commercial_discovery_only`
- נבנה `229_rights_matrix_candidate` כ-`rights_matrix_candidates`.
- דוגמאות 60% / +10% או +6% / סעיף 5.1 נשמרות כמועמדות discovery בלבד כאשר אין URL רשמי ישיר למסמך/החלטה.
- candidate של `60%` מוגבל ל-`מגורים א'` ומוגדר במפורש שלא יחול על `מגורים ב'`.
- candidate של בונוס `מגרש בין דרכים` דורש הוכחת תנאים לפני כל החלה.
- כלל סעיף 5.1 דורש `verified planning lot/net lot area` לפני שימוש.
- לא קודם שום אחוז ל-`canonical_rule`.
- OCR ממוקד סומן `blocked` כי אין engine זמין בסביבה המקומית; הוגדרו 2-5 אזורי בדיקה מומלצים.

אימות:

- `python -m pytest backend\tests` עבר: 59 tests.
- לא שונה UI, scoring או unused rights.

## 2026-08-23 — Current Building & Permit Engine v1

בוצע:

- נוסף מודול `backend/app/current_building.py`.
- ה-Address Resolver מחזיר עכשיו:
  - `current_building`
  - `permits`
  - `approved_rights_consumption`
- לכל נתון במנוע ההיתרים נשמרים `value`, `source`, `permit_number`, `document_date`, `confidence` ו-`evidence`.
- בוצעה הפרדה מפורשת בין:
  - `observed_existing`
  - `registered_existing`
  - `permitted_existing`
- מקורות רשמיים שאותרו לחיפה:
  - אתר תיקי הבניין של הוועדה המקומית חיפה.
  - אתר איתור בקשות להיתר של הוועדה המקומית חיפה.
  - עמוד רישוי בנייה של עיריית חיפה.
  - עמוד עיריית חיפה שמתאר את מערכת תיקי הבניין הסרוקים.
- כל עוד לא נמצא מסמך היתר רשמי מדויק לנכס, כל שטח/יח"ד/קומות/שימושים מוחזרים `unresolved`.
- לא נעשה שימוש בשטחי ארנונה, מודעות או טאבו כתחליף לשטח מאושר בהיתר.
- נוספו tests שמוודאים שאין זליגת נתוני היתר בין דגניה 10 ודגניה 39.
- נוסף `review_queue` ל-`canonical_documents.py` עבור `Needs review: Rights table` של `חפ/229/ה`, כדי לאפשר Human-in-the-loop לפני קידום כלל קנוני.

לא בוצע בכוונה:

- לא חושבו זכויות בלתי מנוצלות.
- לא חושב Opportunity Score.
- לא שונה ה-Design Master.

## 2026-08-24 — Observed Building Geometry Pass v1

בוצע:

- נוספה שכבת `observed_existing` רשמית על בסיס GIS עיריית חיפה `Building_2021`.
- המקור מחובר תחת `current_building.current_building.observed_existing` בלבד.
- לכל building נשמרים:
  - `building_geometry`
  - `footprint_area_sqm`
  - `parcel_intersection_ratio`
  - `building_intersection_ratio`
  - `source`
  - `source_layer`
  - `source_date_version`
  - `confidence`
  - `evidence`
- מבנים שמתקבלים משאילתת `intersects` אבל חותכים את החלקה בסליבר זעיר נשמרים כ-`excluded_candidates` ולא משויכים לנכס.
- `Shape__Area` מסווג כ-footprint נצפה בלבד, ולא כשטח עיקרי/שירות/שטח מאושר.
- `Elevation` נשמר כ-raw attribute בלבד ואינו מפורש כגובה מבנה.
- נוספה הפרדת source classification:
  - `observed_gis`
  - `permitted_official`
  - `registered_official`
- `permitted_existing` ו-`registered_existing` נשארים `unresolved` עד מציאת מקור מתאים.

אימות:

- נוספו tests שמוודאים שמבנה סמוך לא משויך, footprint אינו floor area, אין inference לקומות/גובה, ומבנים/מועמדים נשמרים בנפרד.
- לא שונה UI, scoring או unused rights.

## 2026-08-24 — Haifa Building File & Permit Resolver v2

בוצע:

- בוצע Network/API discovery למערכת ההנדסית של חיפה/Complot.
- זוהו endpoints רשמיים:
  - `GetYeshuvim`
  - `GetStreets`
  - `GetTikimByAddress`
  - `GetTikimByGush`
  - `GetBakashotByTik`
  - `GetTikDocs`
  - `GetBakashaDocs`
  - `GetDocumentIFN`
- `site_id` של חיפה זוהה כ-`16`.
- קודי רחוב:
  - `שד' דגניה` → `110`
  - `רח' הקיבוצים` → `169`
  - `חיפה` → `4000`
- נוסף resolver שמצליב תיק בניין מול:
  - כתובת מדויקת
  - גוש/חלקה מאומתים
  - מועמדים לפי כתובת
  - מועמדים לפי גוש/חלקה
- אם אין התאמה אחת מדויקת, המערכת מחזירה candidates ולא בוחרת אוטומטית.
- נוספה רשימת `applications`, `permits`, ו-`document_inventory`.
- מסמכי בקשות נשמרים כ-inventory בלבד; לא מחולצים מהם שטחים.
- `permitted_existing` ו-`approved_rights_consumption` נשארים `unresolved` עד חילוץ ערכים ממסמך היתר רשמי.
- דגניה 39 מסומנת כלא פתורה ברמת תיק בניין מדויק, כי קיימת סתירה בין התאמת כתובת לבין התאמת גוש/חלקה.
- תיק רחב/שכן כמו `20096000` בהקיבוצים נשמר כמועמד לא מדויק ואינו משויך לנכס.

אימות:

- נוספו tests ל-exact-address match, rejection של מספר בית/שכן, שמירת multiple candidates, missing/unresolved, ו-document inventory.
- `python -m pytest backend\tests` עבר: 76 tests.
- לא שונה UI, scoring או unused rights.

## 2026-08-24 — Approved Permit & Drawing Extraction v1

בוצע:

- נוספה שכבת `approved_permit_extraction` עבור תיקים מאומתים בלבד:
  - הקיבוצים 27 → תיק `664601`
  - דגניה 10 → תיק `572035`
- דגניה 39 אינה עוברת extraction בשלב זה.
- נבנה `permit_chronology` לפי תאריכי בקשה/היתר.
- כל בקשה מקבלת `permit_effect`, אך ללא ראיות מספיקות נשארת `unknown`/מוגבלת ולא משמשת לחיבור שטחים.
- נבנה `document_classification` לפי כותרת/נושא מתוך Complot:
  - permit
  - approved_plan_or_drawing
  - decisions
  - form_4_5
  - other
- לא חולץ אף fact מספרי ללא page/sheet + exact label/table.
- לכל field נוצר `extraction_attempt` במצב `needs_review` כאשר נדרש עיון ממוקד במסמך סרוק.
- `permitted_existing_snapshot.status` הוא `partially_resolved` כשיש תיק/בקשות/מסמכים, אך כל ערכי השטח/יח"ד/קומות נשארים `None`.
- `observed_vs_permitted_consistency` מוצג כ-`not_comparable` עד חילוץ footprint/שטח מאושר מתוך היתר.
- `unused_rights` נשאר `not_calculated`.

## 2026-08-24 — Dagania 39 Building Identity Resolution

בוצע:

- נוספה שכבת `building_identity_resolution` עבור דגניה 39.
- נשמרות כל רשומות ה-candidates במקום לבצע dedupe שמסתיר סתירות.
- הסתירה נשמרת:
  - חיפוש כתובת מצביע על תיק `592619` עם חלקה `11567/561`.
  - חיפוש גוש/חלקה `11567/570` מצביע על אותו תיק עם alias `דגניה 35 ד`.
- המערכת אינה מקדמת את תיק `592619` ל-verified עבור דגניה 39.
- הוגדר כלל קידום: נדרשות שתי ראיות בלתי תלויות ו-confidence גבוה לפני אימות.

אימות:

- `python -m pytest backend\tests` עבר: 83 tests.
- לא שונה UI, scoring או unused rights.

## 2026-08-24 — Document Review Console v1

בוצע:

- נוסף Admin Console פנימי ב-`/admin/review` עבור מסמכים שסומנו `needs_review`.
- הקונסול מתמקד בשלב זה ב:
  - הקיבוצים 27, חיפה — תיק `664601`
  - דגניה 10, חיפה — תיק `572035`
  - תוכנית `חפ/229/ה`
- נוסף endpoint JSON ב-`/admin/review/api` שמחזיר:
  - document metadata
  - source URL
  - permit/building file או plan number
  - מספר עמודים כאשר זמין
  - suggested pages לבדיקה ממוקדת
  - facts pending / facts verified
- נוסף מנגנון review facts עם רמות:
  - `machine_candidate`
  - `human_verified`
  - `professional_verified`
- `human_verified` ו-`professional_verified` דורשים:
  - reviewer
  - timestamp
  - source_document_id
  - page/sheet
  - exact label/table
- machine candidate וערך verified נשמרים בנפרד; אין קידום אוטומטי של candidate ל-verified.
- שינוי fact שומר version history.
- מחיקה/שינוי מסמנים היסטוריה ואינם מוחקים evidence מקורי.
- קיימת תשתית cache למסמך רשמי עם `sha256`, `page_count`, ו-`text_available`, כאשר הפעלת הורדה חיה נשארת פעולה יזומה ולא תנאי לפתיחת הקונסול.
- אין OCR גורף. עמודים מוצעים נבחרים לפי heuristics כגון טבלת שטחים, חישוב שטחים, טבלת זכויות, היתר וכותרת גרמושקה.
- `permitted_existing_snapshot` נשאר `partially_resolved` עד אישור facts והבנת chronology.

אימות:

- נוספו tests שמוודאים source/page ל-fact מאומת, audit trail, אי-קידום אוטומטי של machine candidate, version history, ושמירת evidence במחיקה.
- `python -m pytest backend\tests` עבר: 91 tests.
- לא שונה Design Master ציבורי, scoring או unused rights.

## 2026-08-24 — Document Review Console Ranking v1

בוצע:

- שופר `/admin/review` כך שתיק `664601` מקבל טבלת עמודים/מסמכים חשודים לפי סבירות למצוא:
  - טבלת שטחים
  - גרמושקה / approved drawing
  - מספר היתר / title block
- כל Suggested Page כולל:
  - `confidence`
  - `reason`
  - `page_sheet`
  - `document_id`
  - `permit_or_plan_number`
- הדירוג נשען על אותות metadata רשמיים וקובץ cache מקומי בלבד; אין אישור facts אוטומטי.
- נוספו כפתורים פנימיים:
  - `Mark as reviewed`
  - `Create verified fact`
- `Mark as reviewed` שומר audit event נפרד עם reviewer, timestamp, page/sheet ו-notes.
- `Create verified fact` ממלא את טופס ה-fact, אך עדיין דורש reviewer + page/sheet + exact label/table לפני שמירה כ-verified.
- facts מאומתים ממשיכים לשמור version history ולא מוחקים evidence קודם.

אימות:

- נוספו tests לדירוג `664601`, confidence/reason, כפתורי UI, ו-audit trail של `Mark as reviewed`.
- `python -m pytest backend\tests` עבר: 93 tests.
- לא שונה Design Master ציבורי, scoring או unused rights.

## 2026-08-24 — Permit Chronology & Verified Facts Pass — 664601

בוצע:

- העבודה צומצמה לנכס אחד: הקיבוצים 27, חיפה / תיק בניין `664601`.
- נבדקו ההיתרים `66460100` ו-`66460101`.
- בוצעה קריאת Complot חיה לאיתור מסמכי שרטוט/תרשים שלא היו ב-snapshot המקומי.
- הורדו ל-cache מסמכים רשמיים נוספים, כולל:
  - `{1881C20D-45BE-49B5-9F30-C7EE5D6C12BF}` — היתר בניה
  - `{CC2B6F29-2E21-4555-88DC-3020D08F7A95}` — שרטוטים/טופס שטחים
- נשמרו `7` verified facts ראשונים דרך מנגנון ה-Review Console.
- אומתו:
  - `66460100` → מספר היתר רשמי `4601/66`
  - `66460100` → תאריך תחילת היתר `09/10/1966`
  - `66460101` → תאריך היתר/חתימה `15/09/1989`
  - `66460101` → מהות: תוספת שטח בניה `20.2` מ"ר + פרגולה/מחסן לדירה בקומה א'
  - `66460101` → `permit_effect=adds_area`
  - `66460101` → שטח מוצע בטבלת שטחים `20.19` מ"ר
  - `66460101` → סך שטח דירה אחרי תוספת `69.38` מ"ר
- השטחים שנמצאו מסומנים `can_apply_to_property=false`, כי הם מתייחסים לדירה/תוספת ולא הוכחו כשטח מאושר של כל הנכס.
- `permitted_existing_snapshot` מתעדכן ל-`partially_resolved`, עם:
  - `current_governing_permit=66460101`
  - `as_of_date=15/09/1989`
  - שטחי נכס כלליים נשארים `None`
- לא בוצע חיבור שטחים בין היתרים.
- לא חושב `unused_rights`.

אימות:

- נוספו tests שמוודאים ששטח חלקי/דירתי אינו הופך לשטח כלל-נכסי, ש-amendment/addition לא נספר פעמיים, ושכל fact מאומת כולל source/page/label.
- `python -m pytest backend\tests` עבר: 95 tests.
- לא שונה Design Master ציבורי, scoring או unused rights.

## 2026-08-24 — Permit Completeness & Governing Permit Resolution — 664601

בוצע:

- תוקן `permitted_existing_snapshot` עבור הקיבוצים 27 / תיק `664601`:
  - `latest_verified_permit=66460101`
  - `current_governing_permit=unresolved`
  - `status=partially_resolved`
- הסיבה: קיימת בקשה מאוחרת `66460103` באותה כתובת, אך Complot מחזיר עבורה "לא נמצאו מסמכים לבקשה זו"; לכן לא ניתן לקבוע שהיתר `66460101` הוא ההיתר הקובע הסופי.
- נבדקה בקשה `66460102`:
  - נמצאו מסמכים רשמיים ב-Complot.
  - מסמך ההיתר מציין כתובת בנייה `רח' הקיבוצים 29 חיפה`.
  - הבקשה מסומנת `scope=neighbor_property`.
  - ההשפעה על הקיבוצים 27 מסומנת `permit_effect=rejected_for_property`.
  - היא אינה משנה את snapshot הנכס.
- נשמר fact מאומת ל-`66460103`:
  - `permit_status=unresolved_no_documents`
  - מקור: תגובת `GetBakashaDocs`
  - ללא inference לגבי אישור/דחייה/שטח.
- נוספה הפרדה פנימית בין:
  - `latest_verified_permit`
  - `current_governing_permit`
- נשמר הכלל: שטח ברמת דירה/תוספת או שכן אינו הופך לשטח כלל-בנייני.

אימות:

- נוספו tests עבור:
  - later unresolved permit prevents final governing permit
  - apartment-level area cannot become building total
  - neighbor/rejected-for-property application does not alter snapshot
  - base + addition are not double-counted
  - every snapshot number must trace to verified source evidence
- `python -m pytest backend\tests` עבר: 97 tests.
- לא שונה Design Master ציבורי, scoring או unused rights.

## 2026-08-24 — Current Building Live Fallback Hardening

בוצע:

- תוקן fallback שמרני ב-`current_building` עבור מצב שבו Complot live מחזיר רשימה ריקה/חלקית במקום כשל מלא.
- live source עדיין מועדף, אבל candidates/applications/documents רשמיים מה-`official_snapshot` מושלמים כאשר אין מספיק התאמה חיה כדי לזהות תיק בניין.
- הקיבוצים 27 / תיק `664601` נשמר כ-`verified` גם דרך API חי כאשר Complot לא מחזיר את כל הנתונים בזמן הבדיקה.
- ה-`permitted_existing_snapshot` נשאר זהיר:
  - `status=partially_resolved`
  - `latest_verified_permit=66460101`
  - `current_governing_permit=unresolved`
  - שטחי בניין כלליים נשארים `None`
- לא קודם אף שטח דירה/תוספת לשטח כלל-בנייני.

אימות:

- נוספה בדיקה שמדמה live lookup ריק ומוודאת fallback ל-`official_snapshot`.
- `python -m pytest backend\tests` עבר: 98 tests.

## 2026-08-24 — External Hosting Prep

בוצע:

- הוכן PropWise לפריסה קבועה כ-Docker web service.
- עודכן `Dockerfile`:
  - הוסר `--reload`
  - השירות מאזין ל-`0.0.0.0`
  - port נקרא מ-`$PORT` עם fallback ל-`8000`
- נוסף `render.yaml` כ-blueprint לפריסה חיצונית.
- נוסף `docs/DEPLOYMENT.md` עם משתני סביבה נדרשים.
- נוסף Basic Auth ל-`/admin/review` כאשר מוגדרים:
  - `ADMIN_USERNAME`
  - `ADMIN_PASSWORD`
- ברירת מחדל מקומית נשארת פתוחה כדי לא לשבור את סביבת הפיתוח כאשר env לא מוגדר.
- לא שונה Design Master ציבורי, scoring או unused rights.

אימות:

- נוספו tests שמוודאים:
  - `/admin/review` דורש Basic Auth כאשר admin credentials מוגדרים.
  - credentials נכונים פותחים את הקונסול.
- `python -m pytest backend\tests` עבר: 100 tests.
- Docker CLI אינו מותקן/זמין במחשב הנוכחי, לכן לא בוצע build מקומי של image.
- בדיקת API מקומית ל-`הקיבוצים 27, חיפה` החזירה:
  - תיק בניין `664601`
  - `4` בקשות
  - `16` מסמכים
  - snapshot `partially_resolved`
- לא שונה Design Master ציבורי, scoring או unused rights.

## 2026-08-24 — Supabase Project Prep

בוצע:

- הוכן חיבור מקומי לפרויקט Supabase:
  - Project URL: `https://adnmunthjeitaqdmfqbz.supabase.co`
  - Project ref: `adnmunthjeitaqdmfqbz`
- נוספה תיקיית `supabase` עם:
  - `supabase/config.toml`
  - migration ראשונית: `supabase/migrations/20260824000000_initial_propwise_schema.sql`
- ה-migration מבוססת על `db/schema.sql` ומכינה את טבלאות:
  - addresses
  - parcels
  - properties
  - planning_plans
  - urban_renewal_projects
  - evidence
  - claims
  - claim_evidence
  - market_observations
  - score_snapshots
  - watchlists
- נוספו משתני Supabase ל-`.env.example` ללא סיסמת DB אמיתית וללא service-role key.
- נוסף `.gitignore` כדי למנוע commit של `.env`, קבצי Supabase זמניים ו-cache.
- נוסף תיעוד הפעלה ב-`docs/SUPABASE_SETUP.md`.
- נוסף backend דו-מצבי ל-Review Console:
  - ברירת מחדל: JSON מקומי (`REVIEW_STORE_BACKEND=json`)
  - אופציונלי: Supabase/Postgres (`REVIEW_STORE_BACKEND=postgres`)
- נוספו לטבלאות Supabase:
  - `review_facts`
  - `review_events`
- audit trail של facts/review events נשמר כ-jsonb מלא כאשר עובדים מול Supabase.

אימות:

- Supabase CLI זמין זמנית דרך `pnpm dlx supabase --version`: `2.115.0`.
- `supabase login/link/db push` לא הורצו כי הם דורשים login אינטראקטיבי/סיסמת DB של המשתמש.
- `python -m pytest backend\tests` עבר: 98 tests.
