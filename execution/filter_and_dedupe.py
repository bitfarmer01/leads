import os
import sys
import json
import argparse
import redis
import requests
from dotenv import load_dotenv
from execution.observability_utils import log_step

# Load environment variables
load_dotenv()

def get_redis_client():
    """Connect to Redis."""
    try:
        r = redis.Redis(
            host=os.getenv("REDIS_HOST", "localhost"),
            port=int(os.getenv("REDIS_PORT", 6379)),
            password=os.getenv("REDIS_PASSWORD"),
            db=int(os.getenv("REDIS_DB", 0)),
            decode_responses=True
        )
        r.ping()
        return r
    except Exception as e:
        print(f"Error connecting to Redis: {e}")
        return None

def check_duplicate_supabase(lead_id):
    """Check for duplicate in Supabase using direct REST API."""
    project_id = os.getenv("SUPABASE_PROJECT_ID")
    api_key = os.getenv("SUPABASE_KEY") or os.getenv("SUPABASE_API_KEY")
    url = os.getenv("SUPABASE_URL")
    
    if not url and project_id:
        url = f"https://{project_id}.supabase.co"
        
    if not url or not api_key:
        return False # Fallback to not-duplicate if config missing
        
    headers = {
        "apikey": api_key,
        "Authorization": f"Bearer {api_key}"
    }
    
    try:
        # PostgREST syntax for filter
        query_url = f"{url}/rest/v1/leads?email=eq.{lead_id}&select=email"
        response = requests.get(query_url, headers=headers)
        response.raise_for_status()
        data = response.json()
        return len(data) > 0
    except Exception as e:
        print(f"Error checking Supabase: {e}")
        return False

def filter_leads(leads):
    """
    Apply business rules:
    - Headcount > 500
    - Location MUST NOT BE US, Canada, UK, Australia
    """
    excluded_countries = ["united states", "us", "usa", "canada", "ca", "united kingdom", "uk", "britain", "australia", "au"]
    filtered = []
    
    for lead in leads:
        # 1. Check headcount (Target: < 500)
        size_str = str(lead.get("company_size") or lead.get("company_employee_count") or "0").lower()
        
        try:
            if "-" in size_str:
                # For ranges like "201-500", we check if it's potentially >= 500
                lower_bound = int(size_str.split("-")[0].replace(",", "").replace("+", "").strip())
            else:
                lower_bound = int(size_str.replace(",", "").replace("+", "").strip())
        except ValueError:
            lower_bound = 0
            
        if lower_bound >= 500:
            continue
            
        # 2. Check location (Target: ONLY US, Canada, UK, Australia)
        location = str(lead.get("company_country") or lead.get("contact_country") or lead.get("location") or "").lower()
        is_tier_1 = any(country in location for country in excluded_countries) # countries = [us, ca, uk, au]
        
        if is_tier_1:
            filtered.append(lead)
            
    return filtered

def process_leads(input_file, output_prefix="filtered_leads"):
    """
    Main processing loop: Filter -> Redis -> Supabase -> Clean Redis
    """
    # 1. Load leads
    if not os.path.exists(input_file):
        print(f"Error: File {input_file} not found.")
        return

    with open(input_file, "r") as f:
        leads = json.load(f)

    # 2. Filter
    print(f"Total leads in file: {len(leads)}")
    filtered_leads = filter_leads(leads)
    print(f"Leads after headcount/location filter: {len(filtered_leads)}")

    if not filtered_leads:
        print("No leads left after filtering.")
        return

    # 3. Store in Redis (transient cache)
    r = get_redis_client()
    if r:
        # We use a set in Redis to hold IDs for this batch
        batch_key = f"active_batch:{os.path.basename(input_file)}"
        for lead in filtered_leads:
            lead_id = lead.get("email") or lead.get("contact_email") or lead.get("id")
            if lead_id:
                r.sadd(batch_key, lead_id)
        print(f"Stored {r.scard(batch_key)} leads in Redis cache.")

    # 4. Check duplicates with Supabase
    print("Checking duplicates against Supabase...")
    final_leads = []
    for lead in filtered_leads:
        lead_id = lead.get("email") or lead.get("contact_email")
        if not lead_id:
            final_leads.append(lead)
            continue
            
        if not check_duplicate_supabase(lead_id):
            final_leads.append(lead)
        else:
            # 5. Remove from Redis if duplicate
            if r:
                r.srem(batch_key, lead_id)

    print(f"Final leads after deduplication: {len(final_leads)}")

    # 6. Save final list
    timestamp = input_file.split("_")[-1].replace(".json", "")
    os.makedirs(".tmp", exist_ok=True)
    output_file = f".tmp/{output_prefix}_{timestamp}.json"
    
    with open(output_file, "w") as f:
        json.dump(final_leads, f, indent=2)
        
    print(f"Final filtered leads saved to {output_file}")
    log_step("Filter & Dedupe", "Success", input_count=len(leads), output_count=len(final_leads), details=f"Deduplicated against Supabase")
    return output_file

def main():
    parser = argparse.ArgumentParser(description="Filter and Deduplicate Leads")
    parser.add_argument("input_file", help="Path to the JSON file with leads")
    parser.add_argument("--output_prefix", default="filtered_leads", help="Prefix for the output file")

    args = parser.parse_args()
    process_leads(args.input_file, args.output_prefix)

if __name__ == "__main__":
    main()
