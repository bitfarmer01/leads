#!/usr/bin/env python3
"""
World-Class Email Enrichment System
Transforms raw lead data into email-ready personalization columns for Instantly.

5-Layer Pipeline:
1. Pain Extraction - Extract pain keywords from descriptions
2. Niche Classification - Extract specific sub-industry
3. Tech Opportunity Scoring - Identify automation gaps
4. Subject Line Generation - Formula-based subject hooks
5. Icebreaker Generation - Personalized opening lines
"""

import os
import sys
import json
import argparse
import csv
from dotenv import load_dotenv

load_dotenv()

# Layer 1: Pain Patterns
PAIN_PATTERNS = {
    'coordination': 'coordinating across teams',
    'coordinate': 'coordinating across teams',
    'manual': 'manual processes',
    'scheduling': 'scheduling complexity',
    'schedule': 'scheduling complexity',
    'tracking': 'tracking operations',
    'track': 'tracking operations',
    'communication': 'communication overhead',
    'paperwork': 'paperwork management',
    'customer service': 'customer response time',
    'dispatch': 'dispatch coordination',
    'logistics': 'logistics management',
    'inventory': 'inventory tracking',
    'booking': 'booking management',
    'reservation': 'reservation handling',
    'vendor': 'vendor coordination',
    'supplier': 'supplier management',
    'report': 'reporting workflow',
    'document': 'document processing',
    'email': 'email management',
    'spreadsheet': 'spreadsheet-based processes',
    'time-consuming': 'time-consuming tasks',
    'complex': 'complex workflows',
    'high volume': 'high volume operations'
}

# Industry-specific subject templates
INDUSTRY_SUBJECTS = {
    'Consumer Services': 'Question about customer operations',
    'Hospitality': 'Question about guest experience ops',
    'Logistics & Supply Chain': 'Quick question about dispatch automation',
    'Retail': 'Question about inventory operations',
    'Renewables & Environment': 'Question about project coordination',
    'Restaurants': 'Question about reservation/staffing ops',
    'Facilities Services': 'Question about service scheduling',
    'default': 'Question about {niche}'
}

# Industry-specific icebreaker templates
INDUSTRY_ICEBREAKERS = {
    'Consumer Services': "Your focus on {niche} caught my attention—impressive service range.",
    'Hospitality': "Your approach to {niche} stands out—especially the attention to detail.",
    'Logistics & Supply Chain': "Your {niche} operations look well-organized—handling that scale is no small feat.",
    'Retail': "Your {niche} business has great positioning in the market.",
    'Renewables & Environment': "Your work in {niche} is timely—the industry is booming.",
    'Restaurants': "Your {niche} concept looks fantastic—love the approach.",
    'default': "Your work in {niche} is impressive."
}


def extract_pain(lead):
    """Layer 1: Extract pain keywords and statements from descriptions."""
    desc = (lead.get('company_description') or '').lower()
    website_desc = (lead.get('website_description') or '').lower()
    combined = desc + ' ' + website_desc
    
    for keyword, statement in PAIN_PATTERNS.items():
        if keyword in combined:
            return keyword, statement
    
    return None, None


def extract_niche(lead):
    """Layer 2: Extract specific niche from keywords."""
    keywords = lead.get('keywords') or ''
    industry = lead.get('industry') or ''
    
    if keywords:
        # Take first 2 keywords as niche
        keyword_list = [k.strip() for k in keywords.split(',') if k.strip()]
        if keyword_list:
            niche = keyword_list[0]
            # Clean up common suffixes
            niche = niche.replace(' services', '').replace(' solutions', '')
            return niche
    
    # Fallback to industry
    return industry.lower() if industry else 'business operations'


def score_tech_opportunity(lead):
    """Layer 3: Score tech opportunity and identify automation gaps."""
    tech_str = lead.get('company_technologies') or ''
    tech_list = [t.strip().lower() for t in tech_str.split(',') if t.strip()]
    tech_count = len(tech_list)
    
    has_crm = any(t in tech_str.lower() for t in ['hubspot', 'salesforce', 'zoho', 'pipedrive'])
    has_ai = any(t in tech_str.lower() for t in ['openai', 'ai', 'machine learning', 'chatgpt'])
    has_automation = any(t in tech_str.lower() for t in ['zapier', 'make', 'integromat', 'n8n'])
    
    # Determine automation gap
    if tech_count > 8 and not has_automation:
        gap = "multiple tools but no integration layer"
    elif tech_count > 5 and not has_crm:
        gap = "data spread across tools without central hub"
    elif tech_count < 4:
        gap = "lean tech stack ready for modern solutions"
    elif has_ai:
        gap = "AI-curious, ready for advanced automation"
    else:
        gap = "standard tech stack with automation potential"
    
    # Calculate score (adjusted for better distribution)
    score = 30  # Lower base
    
    # Seniority (+15 max)
    if lead.get('seniority_level') in ['owner', 'founder', 'cxo', 'c_suite']:
        score += 15
    
    # Tech signals (+20 max)
    if tech_count > 8:
        score += 10
    elif tech_count > 5:
        score += 5
    if has_ai:
        score += 10
    
    # Pain signals (+25 max)
    desc = (lead.get('company_description') or '').lower()
    pain_count = sum(1 for pain in ['manual', 'coordinate', 'schedule', 'complex', 'time'] if pain in desc)
    score += min(pain_count * 5, 25)
    
    # Industry boost (+10 max)
    high_value_industries = ['Logistics & Supply Chain', 'Consumer Services', 'Hospitality']
    if lead.get('industry') in high_value_industries:
        score += 10
    
    return score, tech_count, gap


def generate_subject(lead, niche, pain_keyword):
    """Layer 4: Generate subject line with company name for specificity."""
    company = lead.get('company_name') or ''
    
    # Use pain keyword with niche for specificity
    if pain_keyword and niche:
        return f"Quick question about {niche}"
    
    if pain_keyword:
        return f"Question about {pain_keyword} at {company}"
    
    # Fall back to niche-based
    if niche:
        return f"Quick question about {niche}"
    
    return f"Question for {company}"



def generate_icebreaker(lead, niche):
    """Layer 5: Generate personalized icebreaker."""
    industry = lead.get('industry') or ''
    template = INDUSTRY_ICEBREAKERS.get(industry, INDUSTRY_ICEBREAKERS['default'])
    return template.format(niche=niche)


def process_lead(lead):
    """Process a single lead through all 5 layers."""
    # Layer 1: Pain extraction
    pain_keyword, pain_statement = extract_pain(lead)
    
    # Layer 2: Niche classification
    niche = extract_niche(lead)
    
    # Layer 3: Tech opportunity scoring
    score, tech_count, automation_gap = score_tech_opportunity(lead)
    
    # Layer 4: Subject line generation
    subject_hook = generate_subject(lead, niche, pain_keyword)
    
    # Layer 5: Icebreaker generation
    icebreaker = generate_icebreaker(lead, niche)
    
    return {
        'email': lead.get('email') or '',
        'first_name': lead.get('first_name') or '',
        'last_name': lead.get('last_name') or '',
        'company_name': lead.get('company_name') or '',
        'industry': lead.get('industry') or '',
        'niche': niche,
        'pain_keyword': pain_keyword or '',
        'pain_statement': pain_statement or '',
        'tech_count': tech_count,
        'automation_gap': automation_gap,
        'score': score,
        'subject_hook': subject_hook,
        'icebreaker': icebreaker,
        'company_phone': lead.get('company_phone') or '',
        'linkedin': lead.get('linkedin') or '',
        'job_title': lead.get('job_title') or ''
    }


def main():
    parser = argparse.ArgumentParser(description="Email Enrichment Pipeline")
    parser.add_argument("input_file", help="Path to enriched leads JSON")
    parser.add_argument("--output", default=".tmp/instantly_ready.csv", help="Output CSV path")
    parser.add_argument("--min_score", type=int, default=0, help="Minimum score threshold")
    
    args = parser.parse_args()
    
    if not os.path.exists(args.input_file):
        print(f"Error: {args.input_file} not found")
        sys.exit(1)
    
    with open(args.input_file, 'r') as f:
        leads = json.load(f)
    
    print(f"Processing {len(leads)} leads through 5-layer enrichment...")
    
    enriched = []
    tier_counts = {'hot': 0, 'warm': 0, 'cold': 0}
    
    for lead in leads:
        result = process_lead(lead)
        
        if result['score'] >= args.min_score:
            enriched.append(result)
            
            if result['score'] >= 70:
                tier_counts['hot'] += 1
            elif result['score'] >= 40:
                tier_counts['warm'] += 1
            else:
                tier_counts['cold'] += 1
    
    # Sort by score descending
    enriched.sort(key=lambda x: -x['score'])
    
    # Export CSV
    os.makedirs(os.path.dirname(args.output) or '.tmp', exist_ok=True)
    
    fieldnames = ['email', 'first_name', 'last_name', 'company_name', 'industry', 
                  'niche', 'pain_keyword', 'pain_statement', 'tech_count', 
                  'automation_gap', 'score', 'subject_hook', 'icebreaker',
                  'company_phone', 'linkedin', 'job_title']
    
    with open(args.output, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(enriched)
    
    print(f"\n✅ Enrichment complete!")
    print(f"   Total processed: {len(enriched)}")
    print(f"   🔥 Tier 1 (Hot): {tier_counts['hot']}")
    print(f"   🌡️  Tier 2 (Warm): {tier_counts['warm']}")
    print(f"   📦 Tier 3 (Cold): {tier_counts['cold']}")
    print(f"\n   Output: {args.output}")


if __name__ == "__main__":
    main()
