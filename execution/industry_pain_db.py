#!/usr/bin/env python3
"""
Industry Pain Database
Generated from search_web research. Cached in Redis for fast lookup.
"""

import os
import json
import redis
from dotenv import load_dotenv

load_dotenv()

# Industry-specific pain points, solutions, and social proof
# Generated from search_web research on 2024-12-29
INDUSTRY_PAINS = {
    "Logistics & Supply Chain": {
        "pain_keywords": ["dispatch", "route", "tracking", "coordination", "visibility"],
        "pain_statement": "coordinating dispatch and managing route changes across multiple drivers",
        "solution": "AI-powered route optimization and real-time dispatch coordination",
        "proof": "logistics companies using AI route optimization report 20-30% fuel savings",
        "hook": "With driver shortages hitting 80% of logistics firms, how are you handling dispatch?"
    },
    "Consumer Services": {
        "pain_keywords": ["scheduling", "booking", "double-booking", "no-show", "manual"],
        "pain_statement": "managing client bookings and preventing scheduling conflicts",
        "solution": "automated scheduling with smart conflict detection and client reminders",
        "proof": "service businesses using automated scheduling reduce no-shows by 40%",
        "hook": "Manual scheduling can eat up 20 hours/week in fixes alone. Sound familiar?"
    },
    "Hospitality": {
        "pain_keywords": ["staffing", "guest", "reservation", "turnover", "experience"],
        "pain_statement": "managing staff schedules and maintaining consistent guest experience",
        "solution": "AI-powered staff scheduling and automated guest communication",
        "proof": "80% of hotels report staffing shortages—automation fills the gap",
        "hook": "With 80% of hotels facing staffing challenges, how's your team holding up?"
    },
    "Facilities Services": {
        "pain_keywords": ["dispatch", "service", "schedule", "route", "maintenance"],
        "pain_statement": "coordinating service technicians and managing emergency requests",
        "solution": "intelligent dispatch with route optimization and real-time tracking",
        "proof": "facilities companies using smart dispatch cut response times by 35%",
        "hook": "Emergency service calls can throw off your entire day's schedule."
    },
    "Renewables & Environment": {
        "pain_keywords": ["project", "coordination", "site", "installation", "tracking"],
        "pain_statement": "coordinating installation crews across multiple project sites",
        "solution": "project coordination platform with automated crew scheduling",
        "proof": "renewable energy installers using AI scheduling boost throughput 25%",
        "hook": "Juggling multiple installation sites? Let's simplify coordination."
    },
    "Restaurants": {
        "pain_keywords": ["inventory", "staffing", "reservation", "orders", "waste"],
        "pain_statement": "managing inventory, staff scheduling, and reducing food waste",
        "solution": "AI-driven demand forecasting and automated staff scheduling",
        "proof": "restaurants using AI inventory cut food waste by 30%",
        "hook": "Food costs rising? Most restaurants leave 20-30% savings on the table."
    },
    "Package/freight Delivery": {
        "pain_keywords": ["tracking", "route", "delivery", "dispatch", "last-mile"],
        "pain_statement": "optimizing last-mile delivery routes and managing driver assignments",
        "solution": "AI route optimization with real-time delivery tracking",
        "proof": "delivery companies using AI routing reduce costs 15-20%",
        "hook": "Last-mile is 53% of shipping costs. Are you optimizing it?"
    },
    "Retail": {
        "pain_keywords": ["inventory", "stock", "supply", "orders", "fulfillment"],
        "pain_statement": "managing inventory levels and preventing stockouts",
        "solution": "AI demand forecasting with automated reorder triggers",
        "proof": "retailers using AI inventory reduce stockouts by 50%",
        "hook": "Stockouts cost retailers $1T annually. What's it costing you?"
    }
}


def get_redis_client():
    """Get Redis client for caching."""
    try:
        host = os.getenv('REDIS_HOST', 'localhost')
        client = redis.Redis(host=host, port=6379, decode_responses=True)
        client.ping()
        return client
    except:
        return None


def cache_industry_pains():
    """Cache industry pains in Redis for fast lookup."""
    client = get_redis_client()
    if client:
        for industry, data in INDUSTRY_PAINS.items():
            key = f"industry_pain:{industry.lower().replace(' ', '_')}"
            client.set(key, json.dumps(data), ex=86400 * 30)  # 30 day cache
        print(f"Cached {len(INDUSTRY_PAINS)} industries in Redis")
    else:
        print("Redis not available, using in-memory lookup")


def get_industry_pain(industry):
    """Get pain data for an industry."""
    # Try Redis first
    client = get_redis_client()
    if client:
        key = f"industry_pain:{industry.lower().replace(' ', '_')}"
        cached = client.get(key)
        if cached:
            return json.loads(cached)
    
    # Fall back to in-memory
    return INDUSTRY_PAINS.get(industry)


def enrich_lead_with_industry(lead):
    """Enrich a lead with industry-specific pain data."""
    industry = lead.get('industry', '')
    pain_data = get_industry_pain(industry)
    
    if pain_data:
        # Use industry data if lead doesn't have pain already
        if not lead.get('pain_statement'):
            lead['pain_statement'] = pain_data['pain_statement']
            lead['pain_keyword'] = pain_data['pain_keywords'][0]
        
        # Always add industry-specific fields
        lead['industry_solution'] = pain_data['solution']
        lead['industry_proof'] = pain_data['proof']
        lead['industry_hook'] = pain_data['hook']
    
    return lead


if __name__ == "__main__":
    # Cache to Redis on run
    cache_industry_pains()
    
    # Test lookup
    print("\n=== Industry Pain Lookup Test ===")
    for industry in ["Logistics & Supply Chain", "Consumer Services", "Hospitality"]:
        data = get_industry_pain(industry)
        if data:
            print(f"\n{industry}:")
            print(f"  Pain: {data['pain_statement']}")
            print(f"  Solution: {data['solution']}")
            print(f"  Hook: {data['hook']}")
