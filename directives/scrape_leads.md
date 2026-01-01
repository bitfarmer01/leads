# Lead Scraping & Verification (Cost Optimized)

## Goal
Scrape leads using Apify (`code_crafter/leads-finder`) in a **single API call** to minimize costs. Verify relevance and deliver to Google Sheets.

## Inputs
- **Query**: Search keyword.
- **Location**: Target country or city.
- **Total Count**: Desired number of leads.

## Tools/Scripts
- Script: `execution/scrape_apify_direct.py` (Stateless, single-run REST API)
- Script: `execution/update_sheet.py` (OAuth 2.0 delivery)
- Dependencies: Apify API Token, `.env` for credentials

## Process

### Standard Scrape (Cost-Optimized)
1. **Full Scrape**
   - Run `execution/scrape_apify_direct.py` with full **Total Count**.
   - This makes exactly **one** actor run on Apify.
   - Output: `.tmp/leads_[timestamp].json`.

2. **Sequential Refinement**
   - If you need multiple regions, specify them in the `--location` string (CSV) or run separate jobs. 
   - **Recommendation**: Bundle locations into one string to use the actor's internal capability for single-run processing.

3. **Classification & Delivery**
   - Follow the standard pipeline for filtering and delivery as defined in [complex_lead_pipeline.md](complex_lead_pipeline.md).

## Cost Awareness
- **Single Run**: One POST to Apify's `/runs` endpoint.
- **No Partitioning**: We avoid geographically splitting the run into multiple sub-jobs unless manually requested, keeping compute and start-up costs at a bare minimum.

## Delivery
- Deliver results exclusively via Google Sheets using the secured OAuth 2.0 flow.