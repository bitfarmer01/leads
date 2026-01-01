import os
import sys
import json
import argparse
import requests
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def pull_leads(limit=5000):
    """
    Query Supabase for leads and extract websites from raw_data.
    """
    project_id = os.getenv("SUPABASE_PROJECT_ID")
    api_key = os.getenv("SUPABASE_API_KEY")
    url = os.getenv("SUPABASE_URL")
    
    if not url and project_id:
        url = f"https://{project_id}.supabase.co"
        
    if not url or not api_key:
        print("Error: Supabase configuration missing.")
        return []
        
    headers = {
        "apikey": api_key,
        "Authorization": f"Bearer {api_key}"
    }
    
    # Query for leads.
    query_url = f"{url}/rest/v1/leads?select=*&limit={limit}"
    
    try:
        response = requests.get(query_url, headers=headers)
        response.raise_for_status()
        raw_leads = response.json()
        
        leads_to_test = []
        for rl in raw_leads:
            raw_data = rl.get("raw_data") or {}
            website = raw_data.get("company_website") or raw_data.get("website") or raw_data.get("company_domain")
            if website:
                # Reconstruct a lead object that the enrichment script expects
                lead = {
                    "email": rl.get("email"),
                    "website": website,
                    "company_name": raw_data.get("company_name"),
                    "industry": raw_data.get("industry")
                }
                leads_to_test.append(lead)
                
        print(f"Successfully pulled and extracted {len(leads_to_test)} leads with websites from Supabase.")
        return leads_to_test
    except Exception as e:
        print(f"Error pulling from Supabase: {e}")
        return []

def main():
    parser = argparse.ArgumentParser(description="Pull leads from Supabase for enrichment testing")
    parser.add_argument("--limit", type=int, default=50, help="Number of leads to pull")
    parser.add_argument("--output", default=".tmp/supabase_leads.json", help="Output file path")

    args = parser.parse_args()
    
    leads = pull_leads(args.limit)
    if leads:
        os.makedirs(".tmp", exist_ok=True)
        with open(args.output, "w") as f:
            json.dump(leads, f, indent=2)
        print(f"Saved test data to {args.output}")
    else:
        print("No leads found or error occurred.")

if __name__ == "__main__":
    main()
