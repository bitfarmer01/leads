import os
import sys
import json
import asyncio
import aiohttp
import argparse
from bs4 import BeautifulSoup
from urllib.parse import urlparse
from dotenv import load_dotenv
from execution.observability_utils import log_step

# Load environment variables
load_dotenv()

import random

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14.1; rv:109.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_1) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
]

def get_random_headers():
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Referer": "https://www.google.com/",
        "DNT": "1",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1"
    }

async def scrape_website(session, url, lead_data, retries=2):
    """
    Scrape a single website with anti-bot measures and retries.
    """
    if not url:
        return lead_data

    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    # Randomized staggering to avoid burst detection
    await asyncio.sleep(random.uniform(0.5, 2.0))
    
    for attempt in range(retries + 1):
        try:
            headers = get_random_headers()
            async with session.get(url, headers=headers, timeout=20, ssl=False) as response:
                if response.status == 200:
                    html = await response.text()
                    soup = BeautifulSoup(html, "html.parser")
                    
                    # 1. Extract Title
                    lead_data["website_title"] = soup.title.string.strip() if soup.title else ""
                    
                    # 2. Extract Meta Description
                    desc_tag = soup.find("meta", attrs={"name": "description"}) or \
                               soup.find("meta", attrs={"property": "og:description"})
                    lead_data["website_description"] = desc_tag.get("content", "").strip() if desc_tag else ""
                    
                    # 3. Basic Industry Heuristic
                    text_content = soup.get_text().lower()
                    if not lead_data.get("industry"):
                        if any(kw in text_content for kw in ["software", "saas", "app"]):
                            lead_data["industry"] = "Software/SaaS"
                        elif "agency" in text_content:
                            lead_data["industry"] = "Agency"

                    print(f"  [Success] {url}")
                    return lead_data
                
                elif response.status in [403, 429] and attempt < retries:
                    wait_time = (attempt + 1) * 5
                    print(f"  [Blocked {response.status}] {url} - Retrying in {wait_time}s...")
                    await asyncio.sleep(wait_time)
                else:
                    print(f"  [Error {response.status}] {url}")
                    break
                    
        except Exception as e:
            if attempt < retries:
                await asyncio.sleep(2)
                continue
            print(f"  [Exception] {url}: {e}")
            break
            
    return lead_data

async def enrich_leads(leads, concurrency=20):
    """
    Run the parallel scraping task with controlled concurrency and session management.
    """
    tasks = []
    # Lower concurrency per host to be polite
    connector = aiohttp.TCPConnector(limit_per_host=2, limit=concurrency)
    cookie_jar = aiohttp.CookieJar()
    
    async with aiohttp.ClientSession(connector=connector, cookie_jar=cookie_jar) as session:
        for lead in leads:
            url = lead.get("website") or lead.get("company_domain")
            tasks.append(scrape_website(session, url, lead))
        
        results = await asyncio.gather(*tasks)
        return results

def main():
    parser = argparse.ArgumentParser(description="Parallel Website Enrichment")
    parser.add_argument("input_file", help="Path to the JSON file with leads")
    parser.add_argument("--concurrency", type=int, default=50, help="Number of concurrent requests")
    parser.add_argument("--output_prefix", default="enriched_leads", help="Prefix for the output file")

    args = parser.parse_args()

    if not os.path.exists(args.input_file):
        print(f"Error: File {args.input_file} not found.")
        sys.exit(1)

    with open(args.input_file, "r") as f:
        leads = json.load(f)

    print(f"Starting parallel enrichment for {len(leads)} leads (Concurrency: {args.concurrency})...")
    log_step("Enrichment", "Started", input_count=len(leads))
    
    loop = asyncio.get_event_loop()
    enriched_leads = loop.run_until_complete(enrich_leads(leads, args.concurrency))

    # Save results
    timestamp = args.input_file.split("_")[-1].replace(".json", "")
    os.makedirs(".tmp", exist_ok=True)
    output_file = f".tmp/{args.output_prefix}_{timestamp}.json"
    
    with open(output_file, "w") as f:
        json.dump(enriched_leads, f, indent=2)
        
    print(f"\nEnrichment complete. Results saved to {output_file}")
    log_step("Enrichment", "Success", output_count=len(leads), details=f"Parallel enrichment complete")

if __name__ == "__main__":
    main()
