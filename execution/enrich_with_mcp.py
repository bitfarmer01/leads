#!/usr/bin/env python3
"""
Multi-Provider MCP Enrichment Script
Cycles between Bright Data, Firecrawl, and Exa for maximum free tier capacity.
"""

import os
import sys
import json
import argparse
import asyncio
import aiohttp
from dotenv import load_dotenv

load_dotenv()

# API Keys
BRIGHTDATA_API_KEY = os.getenv('BRIGHTDATA_API_KEY')
FIRECRAWL_API_KEY = os.getenv('FIRECRAWL_API_KEY')
EXA_API_KEY = os.getenv('EXA_API_KEY')

# Quota tracking
QUOTA_FILE = '.tmp/mcp_quotas.json'

def load_quotas():
    """Load quota usage from file."""
    if os.path.exists(QUOTA_FILE):
        with open(QUOTA_FILE, 'r') as f:
            return json.load(f)
    return {
        'bright_data': {'limit': 5000, 'used': 0},
        'firecrawl': {'limit': 500, 'used': 0},
        'exa': {'limit': 1000, 'used': 0},
    }

def save_quotas(quotas):
    """Save quota usage to file."""
    os.makedirs(os.path.dirname(QUOTA_FILE) or '.tmp', exist_ok=True)
    with open(QUOTA_FILE, 'w') as f:
        json.dump(quotas, f, indent=2)

def get_best_provider(task_type='website'):
    """Get the best provider with remaining quota."""
    quotas = load_quotas()
    
    if task_type == 'website':
        # Firecrawl first since it's verified working
        priority = ['firecrawl', 'bright_data']
    elif task_type == 'news':
        priority = ['exa']
    else:
        priority = ['firecrawl', 'bright_data', 'exa']
    
    for provider in priority:
        if quotas[provider]['used'] < quotas[provider]['limit']:
            return provider
    
    return None  # All quotas exhausted


def increment_quota(provider):
    """Increment usage count for a provider."""
    quotas = load_quotas()
    if provider in quotas:
        quotas[provider]['used'] += 1
        save_quotas(quotas)


async def scrape_with_brightdata(session, url):
    """Use Bright Data for web scraping."""
    if not BRIGHTDATA_API_KEY:
        return None
    
    try:
        # Bright Data Web Scraper API
        api_url = "https://api.brightdata.com/scrape"
        headers = {
            "Authorization": f"Bearer {BRIGHTDATA_API_KEY}",
            "Content-Type": "application/json"
        }
        payload = {
            "url": url,
            "format": "markdown"
        }
        
        async with session.post(api_url, json=payload, headers=headers, timeout=30) as resp:
            if resp.status == 200:
                data = await resp.json()
                increment_quota('bright_data')
                return data.get('content') or data.get('markdown') or str(data)
            else:
                return None
    except Exception as e:
        print(f"  [Bright Data Error] {e}")
        return None


async def scrape_with_firecrawl(session, url):
    """Use Firecrawl for deep web scraping."""
    if not FIRECRAWL_API_KEY:
        return None
    
    try:
        api_url = "https://api.firecrawl.dev/v1/scrape"
        headers = {
            "Authorization": f"Bearer {FIRECRAWL_API_KEY}",
            "Content-Type": "application/json"
        }
        payload = {
            "url": url,
            "formats": ["markdown"]
        }
        
        async with session.post(api_url, json=payload, headers=headers, timeout=aiohttp.ClientTimeout(total=30)) as resp:
            text = await resp.text()
            if resp.status == 200:
                data = json.loads(text)
                increment_quota('firecrawl')
                if data.get('success'):
                    return data.get('data', {}).get('markdown', '')
                return None
            else:
                print(f"  [Firecrawl {resp.status}] {text[:100]}")
                return None
    except Exception as e:
        print(f"  [Firecrawl Error] {e}")
        return None



async def search_with_exa(session, query):
    """Use Exa for semantic web search."""
    if not EXA_API_KEY:
        return None
    
    try:
        api_url = "https://api.exa.ai/search"
        headers = {
            "x-api-key": EXA_API_KEY,
            "Content-Type": "application/json"
        }
        payload = {
            "query": query,
            "numResults": 3,
            "useAutoprompt": True
        }
        
        async with session.post(api_url, json=payload, headers=headers, timeout=30) as resp:
            if resp.status == 200:
                data = await resp.json()
                increment_quota('exa')
                results = data.get('results', [])
                return [{"title": r.get('title'), "url": r.get('url'), "snippet": r.get('text', '')[:200]} for r in results]
            else:
                return None
    except Exception as e:
        print(f"  [Exa Error] {e}")
        return None


async def enrich_lead(session, lead):
    """Enrich a single lead with multi-provider rotation."""
    url = lead.get('company_website') or lead.get('company_domain')
    company_name = lead.get('company_name', 'Unknown')
    
    if not url:
        lead['mcp_content'] = None
        lead['mcp_provider'] = None
        return lead
    
    if not url.startswith(('http://', 'https://')):
        url = 'https://' + url
    
    # Get best provider for website scraping
    provider = get_best_provider('website')
    content = None
    
    if provider == 'bright_data':
        content = await scrape_with_brightdata(session, url)
    elif provider == 'firecrawl':
        content = await scrape_with_firecrawl(session, url)
    
    if content:
        lead['mcp_content'] = content[:3000] if isinstance(content, str) else json.dumps(content)[:3000]
        lead['mcp_provider'] = provider
        print(f"  [✓] {company_name} via {provider}")
    else:
        lead['mcp_content'] = None
        lead['mcp_provider'] = None
        print(f"  [—] {company_name} no MCP content")
    
    # Get news/events with Exa for high-score leads
    if lead.get('score', 0) >= 70:
        news_provider = get_best_provider('news')
        if news_provider == 'exa':
            news = await search_with_exa(session, f"{company_name} news 2024")
            lead['recent_news'] = news
            if news:
                print(f"      + Found {len(news)} news items")
    
    return lead


async def enrich_batch(leads, concurrency=5):
    """Enrich a batch of leads."""
    connector = aiohttp.TCPConnector(limit=concurrency)
    
    async with aiohttp.ClientSession(connector=connector) as session:
        tasks = [enrich_lead(session, lead) for lead in leads]
        results = await asyncio.gather(*tasks)
        return results


def main():
    parser = argparse.ArgumentParser(description="Multi-Provider MCP Enrichment")
    parser.add_argument("input_file", help="Path to leads JSON")
    parser.add_argument("--output", default=".tmp/mcp_enriched.json", help="Output path")
    parser.add_argument("--limit", type=int, default=None, help="Limit leads")
    parser.add_argument("--concurrency", type=int, default=5, help="Concurrent requests")
    
    args = parser.parse_args()
    
    if not os.path.exists(args.input_file):
        print(f"Error: {args.input_file} not found")
        sys.exit(1)
    
    with open(args.input_file, 'r') as f:
        leads = json.load(f)
    
    if args.limit:
        leads = leads[:args.limit]
    
    print(f"=== Multi-Provider MCP Enrichment ===")
    print(f"Leads: {len(leads)}")
    print(f"Bright Data: {'✓' if BRIGHTDATA_API_KEY else '✗'}")
    print(f"Firecrawl: {'✓' if FIRECRAWL_API_KEY else '✗'}")
    print(f"Exa: {'✓' if EXA_API_KEY else '✗'}")
    
    quotas = load_quotas()
    print(f"\nQuotas:")
    for k, v in quotas.items():
        print(f"  {k}: {v['used']}/{v['limit']}")
    print()
    
    # Run enrichment
    loop = asyncio.get_event_loop()
    enriched = loop.run_until_complete(enrich_batch(leads, args.concurrency))
    
    # Save results
    os.makedirs(os.path.dirname(args.output) or '.tmp', exist_ok=True)
    with open(args.output, 'w') as f:
        json.dump(enriched, f, indent=2)
    
    # Summary
    by_provider = {}
    for lead in enriched:
        p = lead.get('mcp_provider') or 'none'
        by_provider[p] = by_provider.get(p, 0) + 1
    
    print(f"\n✅ Enrichment complete!")
    print(f"   Output: {args.output}")
    print(f"   By provider: {by_provider}")


if __name__ == "__main__":
    main()
