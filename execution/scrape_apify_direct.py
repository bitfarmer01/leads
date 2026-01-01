import os
import sys
import json
import argparse
import time
from datetime import datetime
from dotenv import load_dotenv
import requests
from execution.observability_utils import log_step

# Load environment variables
load_dotenv()

def execute_scrape(api_token, query, location, total_count, job_titles, company_keywords, require_email):
    """
    Executes exactly one Apify actor run using the raw REST API.
    """
    url = f"https://api.apify.com/v2/acts/code_crafter~leads-finder/runs?token={api_token}"
    
    # Map our input to Apify's specific field names
    run_input = {
        "fetch_count": total_count,
        "company_industry": [
            "consumer services",
            "hospitality",
            "business supplies & equipment",
            "renewables & environment",
            "logistics & supply chain",
            "import & export"
        ],
        "contact_location": [
            "united states",
            "united kingdom",
            "australia"
        ],
        "email_status": ["validated"],
        "size": [
            "1-10",
            "11-20",
            "21-50",
            "51-100",
            "101-200",
            "201-500"
        ]
    }
    
    if company_keywords:
        run_input["company_keywords"] = company_keywords

    print(f"Starting single Apify scrape for '{query}' in '{location}'...")
    
    try:
        # 1. Start Actor Run
        response = requests.post(url, json=run_input, timeout=300)
        if response.status_code == 400:
            print(f"Error 400: {response.text}")
            return []
        response.raise_for_status()
        run_data = response.json()["data"]
        run_id = run_data["id"]
        dataset_id = run_data["defaultDatasetId"]
        
        print(f"Run ID: {run_id} | Dataset ID: {dataset_id}")
        
        # 2. Poll for completion
        status_url = f"https://api.apify.com/v2/actor-runs/{run_id}?token={api_token}"
        while True:
            status_res = requests.get(status_url)
            status = status_res.json()["data"]["status"]
            if status in ["SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"]:
                break
            time.sleep(10)
            
        if status != "SUCCEEDED":
            print(f"Run failed with status: {status}")
            return []
            
        # 3. Fetch Dataset Items
        items_url = f"https://api.apify.com/v2/datasets/{dataset_id}/items?token={api_token}"
        items_res = requests.get(items_url)
        results = items_res.json()
        
        print(f"Found {len(results)} leads.")
        return results
    except Exception as e:
        print(f"Error: {e}")
        return []

def main():
    parser = argparse.ArgumentParser(description="Direct Single-Call Apify Lead Scraper")
    parser.add_argument("--query", required=True, help="Search query (e.g., 'Plumbers')")
    parser.add_argument("--location", required=True, help="Location (e.g., 'United States')")
    parser.add_argument("--total_count", type=int, default=100, help="Total number of leads desired")
    parser.add_argument("--job_titles", nargs='+', help="Specific job titles to target")
    parser.add_argument("--company_keywords", nargs='+', help="Company keywords to filter")
    parser.add_argument("--no-email-filter", action="store_true", help="Don't filter by validated emails")

    args = parser.parse_args()

    api_token = os.getenv("APIFY_API_KEY") or os.getenv("APIFY_API_TOKEN")
    if not api_token:
        print("Error: APIFY_API_KEY (or APIFY_API_TOKEN) not found in .env")
        sys.exit(1)

    require_email = not args.no_email_filter
    
    log_step("Scrape", "Started", input_count=1, details=f"Query: {args.query}, Location: {args.location}")
    
    # Single execution logic
    results = execute_scrape(
        api_token, 
        args.query, 
        args.location, 
        args.total_count, 
        args.job_titles, 
        args.company_keywords, 
        require_email
    )

    # Save results
    if results:
        log_step("Scrape", "Success", output_count=len(results), api_calls=1)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        os.makedirs(".tmp", exist_ok=True)
        filename = f".tmp/leads_{timestamp}.json"
        
        with open(filename, "w") as f:
            json.dump(results, f, indent=2)
            
        print(f"Final results saved to {filename}")
    else:
        print("No leads found or error occurred.")

if __name__ == "__main__":
    main()
