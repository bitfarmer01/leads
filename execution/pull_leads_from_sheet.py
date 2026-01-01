import os
import sys
import json
import argparse
import gspread
from google_auth_oauthlib.flow import InstalledAppFlow
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive"
]

def get_credentials():
    """
    Load Google credentials using pure OAuth 2.0 flow from environment.
    """
    client_id = os.getenv("GOOGLE_CLIENT_ID")
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET")
    
    if not client_id or not client_secret:
        print("Error: GOOGLE_CLIENT_ID or GOOGLE_CLIENT_SECRET not found in .env")
        return None

    client_config = {
        "web": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": ["http://localhost:8080/"]
        }
    }
    
    try:
        flow = InstalledAppFlow.from_client_config(client_config, SCOPES)
        creds = flow.run_local_server(port=8080, prompt='consent')
        return creds
    except Exception as e:
        print(f"Error during OAuth flow: {e}")
        return None

def pull_leads(sheet_url):
    """
    Pull leads from a Google Sheet.
    """
    creds = get_credentials()
    if not creds:
        return []

    client = gspread.authorize(creds)
    
    try:
        spreadsheet = client.open_by_url(sheet_url)
        worksheet = spreadsheet.get_worksheet(0)
        records = worksheet.get_all_records()
        print(f"Successfully pulled {len(records)} leads from sheet.")
        return records
    except Exception as e:
        print(f"Error pulling from Google Sheet: {e}")
        return []

def main():
    parser = argparse.ArgumentParser(description="Pull leads from Google Sheet for enrichment testing")
    parser.add_argument("sheet_url", help="URL of the Google Sheet")
    parser.add_argument("--output", default=".tmp/sheet_leads.json", help="Output file path")

    args = parser.parse_args()
    
    leads = pull_leads(args.sheet_url)
    if leads:
        os.makedirs(".tmp", exist_ok=True)
        with open(args.output, "w") as f:
            json.dump(leads, f, indent=2)
        print(f"Saved leads to {args.output}")
    else:
        print("No leads found or error occurred.")

if __name__ == "__main__":
    main()
