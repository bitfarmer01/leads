import os
import sys
import json
import argparse
import gspread
from google_auth_oauthlib.flow import InstalledAppFlow
from dotenv import load_dotenv
import time
from execution.observability_utils import log_step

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

    # Construct client config for 'installed' application type
    client_config = {
        "web": {  # Using 'web' as user specified they got it from web app type
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": ["http://localhost:8080/"]
        }
    }
    
    try:
        flow = InstalledAppFlow.from_client_config(client_config, SCOPES)
        # Force prompt to ensure fresh auth every time as requested
        creds = flow.run_local_server(port=8080, prompt='consent')
        return creds
    except Exception as e:
        print(f"Error during OAuth flow: {e}")
        return None

def update_google_sheet(leads, sheet_name=None, sheet_url=None, append=False):
    """
    Upload leads to Google Sheets.
    """
    creds = get_credentials()
    if not creds:
        print("Error: Google credentials not found.")
        return None

    client = gspread.authorize(creds)
    
    # Prioritize provided URL, then environment MASTER_SHEET_URL
    target_url = sheet_url or os.getenv("MASTER_SHEET_URL")

    try:
        if target_url:
            print(f"Opening existing spreadsheet: {target_url}")
            spreadsheet = client.open_by_url(target_url)
        else:
            name = sheet_name or f"Leads_{time.strftime('%Y%m%d_%H%M%S')}"
            print(f"Creating new spreadsheet: {name}")
            spreadsheet = client.create(name)
            # Share with user emails if specified in .env
            share_email = os.getenv("SHARE_SHEET_WITH")
            if share_email:
                spreadsheet.share(share_email, perm_type='user', role='writer')
        
        worksheet = spreadsheet.get_worksheet(0)
    except Exception as e:
        print(f"Error opening/creating sheet: {e}")
        return None

    if not leads:
        print("No leads to upload.")
        return spreadsheet.url

    # Prepare data for sheet
    headers = list(leads[0].keys())
    
    if append:
        print(f"Appending {len(leads)} leads to Google Sheet...")
        # Check if worksheet is empty to add headers
        existing_values = worksheet.get_all_values()
        if not existing_values:
            data = [headers]
            for lead in leads:
                row = [str(lead.get(h, "")) for h in headers]
                data.append(row)
            worksheet.update('A1', data)
        else:
            rows_to_append = []
            for lead in leads:
                row = [str(lead.get(h, "")) for h in headers]
                rows_to_append.append(row)
            worksheet.append_rows(rows_to_append)
    else:
        print(f"Overwriting Google Sheet with {len(leads)} leads...")
        data = [headers]
        for lead in leads:
            row = [str(lead.get(h, "")) for h in headers]
            data.append(row)
        worksheet.clear()
        worksheet.update('A1', data)
    
    # Formatting
    worksheet.format("A1:Z1", {"textFormat": {"bold": True}})
    
    print(f"Successfully updated sheet: {spreadsheet.url}")
    log_step("Delivery", "Success", input_count=len(leads), details=f"Sheet: {spreadsheet.url} (Mode: {'Append' if append else 'Overwrite'})")
    return spreadsheet.url

def main():
    parser = argparse.ArgumentParser(description="Upload Leads to Google Sheets")
    parser.add_argument("input_file", help="Path to the JSON file with leads")
    parser.add_argument("--sheet_name", help="Name of the sheet to create")
    parser.add_argument("--sheet_url", help="URL of an existing sheet to update")
    parser.add_argument("--append", action="store_true", help="Append to existing data instead of overwriting")

    args = parser.parse_args()

    if not os.path.exists(args.input_file):
        print(f"Error: File {args.input_file} not found.")
        sys.exit(1)

    with open(args.input_file, "r") as f:
        leads = json.load(f)

    result_url = update_google_sheet(leads, args.sheet_name, args.sheet_url, args.append)
    
    if result_url:
        print(f"\nDeliverable ready: {result_url}")

if __name__ == "__main__":
    main()
