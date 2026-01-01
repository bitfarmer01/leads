# Complex Lead Generation Pipeline SOP

This SOP defines the 7-step high-performance workflow for scraping, filtering, deduplicating, and enriching leads using Apify, Redis, Supabase, and Google Sheets.

## Overview

The pipeline is designed for speed and reliability, optimized for MINIMUM API COST by using single-call execution for scraping and asynchronous I/O for website enrichment.

## 7-Step Workflow

### 1. Scrape
Run the direct scraper to fetch leads from Apify in a single call.
```bash
uv run execution/scrape_apify_direct.py \
  --query "Software Agencies" \
  --location "United States" \
  --total_count 1000
```
- **Output**: `.tmp/leads_[timestamp].json`

### 2. Filter
Apply business rules for headcount and location.
- **Criteria**: Headcount < 500 AND (Location must be US, Canada, UK, or Australia).
```bash
uv run execution/filter_and_dedupe.py .tmp/leads_[timestamp].json
```
- **Output**: `.tmp/filtered_leads_[timestamp].json`

### 3. Cache & Deduplicate (Automated in step 2)
The `filter_and_dedupe.py` script automatically:
- Caches leads in Redis for the current session.
- Cross-references with Supabase to remove previously processed leads.
- Cleans Redis of duplicates.

### 4. Enrich
Perform high-speed parallel website scraping for personalized details.
```bash
uv run execution/enrich_websites_parallel.py .tmp/filtered_leads_[timestamp].json --concurrency 100
```
- **Output**: `.tmp/enriched_leads_[timestamp].json`

### 5. Deliver
Upload the final, enriched dataset to Google Sheets via secure environment-based OAuth 2.0.
```bash
uv run execution/update_sheet.py .tmp/enriched_leads_[timestamp].json --sheet_name "B2B Leads - [Date]"
```
- **Output**: Google Sheet URL

## Tools & Scripts

- `execution/scrape_apify_direct.py`: Single-call Apify scraping using direct REST API.
- `execution/filter_and_dedupe.py`: Business logic and external DB integration (Redis/Supabase).
- `execution/enrich_websites_parallel.py`: Asynchronous website processing.
- `execution/update_sheet.py`: Google Sheets delivery via OAuth 2.0.

## Configuration (.env)

Ensure the following variables are set:
- `APIFY_API_TOKEN`: Your Apify API Key.
- `REDIS_HOST`, `REDIS_PORT`, `REDIS_PASSWORD`: Your UPSTASH or Local Redis credentials.
- `SUPABASE_URL`, `SUPABASE_KEY`: Your Supabase connection details.
- `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`: Your Google OAuth 2.0 credentials.

## Edge Cases

- **Duplicate Leads**: Automatically handled by Supabase comparison.
- **Slow Websites**: `enrich_websites_parallel.py` uses a 15s timeout.
- **Cost Management**: Always uses `scrape_apify_direct.py` to ensure only one actor run per query.
