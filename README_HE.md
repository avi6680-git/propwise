# PropWise v0.3 — Technical Foundation

מטרת החבילה: להפוך את ה-Design Master למוצר Web אמיתי עם Data + Evidence + Scoring.

## מה יש בחבילה
- PostgreSQL + PostGIS schema.
- FastAPI starter backend.
- Opportunity Score + Confidence Score.
- Evidence model: כל טענה נשמרת עם מקור, תאריך, איכות ורמת ודאות.
- API endpoints ראשונים.
- Test Suite: הקיבוצים 27, דגניה 10, דפנה 10.
- Data-source map למקורות ממשלתיים/עירוניים.
- Docker Compose לסביבת פיתוח.

## עיקרון מוצר
לא מציגים "עובדה" בלי Evidence.
Opportunity Score ו-Confidence Score תמיד נפרדים.

## Run (Development)
1. העתק `.env.example` ל-`.env`.
2. `docker compose up --build`
3. Backend: http://localhost:8000
4. OpenAPI docs: http://localhost:8000/docs

הגרסה הזו היא Foundation. מחברי data אמיתיים ל-XPLAN / GIS / datasets הם השלב הבא.

## Address Resolver Engine
נוסף resolver ראשון לכתובות בישראל עם שרשרת:

`Address → normalized address → latitude/longitude → גוש/חלקה → polygon`

- Endpoint: `POST /api/v1/address/resolve`
- קלט לדוגמה: `{ "address": "דגניה 10, חיפה" }`
- פלט: כתובת מנורמלת, רכיבי כתובת, קואורדינטות `EPSG:4326`, גוש/חלקה, polygon כאשר אומת, source ו-confidence לכל שלב.

מקורות:

- Geocoding: GovMap autocomplete של המרכז למיפוי ישראל.
- Haifa parcels: שכבת `חלקות מוסדר` בשירות ArcGIS הציבורי של עיריית חיפה.
- Kiryat Bialik parcels: שכבת `חלקות` בשירות ArcGIS הציבורי שזוהה עבור קריית ביאליק.

כאשר אין התאמה חד-ערכית למקור רשמי, המערכת מחזירה `unverified` במקום לנחש.
