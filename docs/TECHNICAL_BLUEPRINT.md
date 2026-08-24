# PropWise — Technical Blueprint v0.3

## 1. Product contract
Input: כתובת בישראל.
Output: Decision Support Report הכולל:
- זיהוי נכס/חלקה.
- תוכניות סטטוטוריות.
- זכויות בנייה זמינות/פוטנציאליות.
- התחדשות עירונית.
- אירועים שמשנים ערך.
- עסקאות/מחירי שוק.
- Opportunity Score.
- Confidence Score.
- AI conclusion עם הפניות לראיות.
- Missing evidence / next actions.

## 2. Architecture
Frontend:
- Next.js + TypeScript.
- RTL-first.
- MapLibre/Mapbox-compatible map.
- Design Master = המסך שאושר.

Backend:
- FastAPI / Python.
- Async connector layer.
- Rules + GIS + AI orchestration.
- Never let LLM write directly into canonical facts without evidence validation.

Database:
- PostgreSQL 16 + PostGIS.
- Canonical entities: Property, Parcel, Address, Plan, UrbanRenewalProject, Evidence, Claim, MarketObservation, ScoreSnapshot.

Storage:
- Object storage for PDFs and source snapshots.

Jobs:
- Scheduled source refresh.
- Watchlist change detection.
- OCR only when PDF text is unavailable.

## 3. Resolution pipeline
1. Normalize address.
2. Geocode.
3. Resolve parcel/block.
4. Spatial intersect against:
   - statutory plans,
   - renewal polygons,
   - municipal layers.
5. Pull plan metadata and documents.
6. Extract structured claims.
7. Deduplicate/conflict detection.
8. Evidence quality scoring.
9. Opportunity calculation.
10. Generate user-facing explanation only from approved claims.

## 4. Evidence architecture
Every claim must store:
- claim_type
- value
- units
- source_type
- source_url / source_document
- source_date
- retrieved_at
- geographic_scope
- entity_scope
- extraction_method
- confidence
- supersedes / conflicts_with

Source priority proposal:
1. Binding statutory source / official plan document.
2. Government dataset / municipal GIS.
3. Official developer / company filing.
4. Court / tender / owner-representative document.
5. Reputable media.
6. Commercial listing.
7. Unverified web post.

A lower-priority source may never silently override a higher-priority source.

## 5. Two-score model
### Opportunity Score
Measures upside, not certainty.
Suggested MVP components:
- Urban-renewal catalyst: 30
- Planning / unused rights: 20
- Market gap: 25
- Timing / catalyst maturity: 15
- Liquidity / comparables: 10
Risk may be applied as a visible adjustment, not hidden.

### Confidence Score
- source authority
- recency
- geographic match
- exact-address match
- cross-source corroboration
- document completeness
- conflict penalty

## 6. Safety / professional boundaries
PropWise is Decision Support:
- לא מידע תכנוני מחייב.
- לא שמאות.
- לא ייעוץ משפטי.
- כל פלט מציג מקור, תאריך ו-confidence.
- מסמך מחייב גובר על extraction/AI.

## 7. Golden acceptance tests

### Test A — הקיבוצים 27, חיפה
Must:
- identify correct property/parcel;
- detect the relevant renewal activity;
- distinguish proposal / selected developer / statutory plan / permit;
- flag missing resident agreement;
- not copy terms from a losing developer as current entitlement.

### Test B — דגניה 10, חיפה
Must:
- attach only the correct Dagania renewal polygon/project;
- not mix projects from other address ranges on the same street.

### Test C — רחוב דגניה, חיפה
Must:
- split street into multiple opportunity clusters;
- show different developer/project/status by polygon.

### Test D — דפנה 10, קריית ביאליק
Must:
- avoid false positive merely because nearby addresses have renewal projects;
- lower confidence when exact polygon membership is unverified.

## 8. MVP release criteria
A beta is allowed only when:
- 90%+ correct address-to-parcel on supported geography.
- zero known cross-project contamination in Golden Tests.
- every material claim has at least one evidence item.
- Confidence is visible.
- stale source timestamps are visible.
- user can open original source.
