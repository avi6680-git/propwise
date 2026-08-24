# Data Sources — Israel MVP

## Tier A — official / high authority

### Israel Planning Administration — XPLAN / ArcGIS services
PlanningPublic services expose MapServer layers and queryable GIS services.
Use: plan geometry, plan identifiers, planning metadata, spatial intersection.

Service catalog:
https://ags.iplan.gov.il/services/?f=PlanningPublic&s=null

### Government Urban Renewal Dataset
Publisher: Ministry of Construction and Housing.
Fields available in the published table include project number, locality, project name,
existing/proposed units, declaration date, plan number, permit counts and status.
Dataset:
https://data.gov.il/he/datasets/ministry_of_housing/urban_renewal/f65a0daf-f737-49c5-9424-d378d52104f5

### Urban Renewal GIS layers
Spatial layers for declared / renewal complexes.
https://data.gov.il/he/datasets/ministry_of_housing/gis_urban_renewal

### Mavat / Planning documents
Use official plan identifiers from XPLAN to resolve plan documents and status.
https://mavat.iplan.gov.il/

## Tier B — municipality

### Haifa
Urban-renewal/planning information is published by the municipality and its urban-renewal administration.
https://www.haifa.muni.il/development-and-construction/urban-planning/urban-renewal/

Connector strategy:
- Prefer official GIS/feature services when exposed.
- Fallback to structured pages/documents.
- Municipality adapters are versioned independently.

## Tier C — market / commercial
Only use data under a lawful license/feed/API.
Do not build the core product on unauthorized scraping of protected listing sites.

## Data freshness
Store:
- source_updated_at
- fetched_at
- valid_from / valid_to when available
- source_hash for change detection

## Implementation order
1. XPLAN ArcGIS connector.
2. Government urban-renewal dataset ingestion.
3. Urban-renewal polygon ingestion.
4. Haifa municipality adapter.
5. Address-to-parcel resolver.
6. Plan document extractor.
7. Market-feed connector after a licensed source is selected.
