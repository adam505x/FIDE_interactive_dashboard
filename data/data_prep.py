"""
FIDE data prep:
  1. Adds title_tier field to data/fide_mar2026.json
  2. Creates data/fide_choropleth.json (federation-level aggregation, ISO numeric IDs)
     - Population and GDP fetched live from World Bank API (SP.POP.TOTL, NY.GDP.MKTP.CD)
  3. Creates data/fide_heatmap.json (pre-aggregated age × rating bins, all players)
Run from project root: python data/data_prep.py
"""
import json
from collections import defaultdict, Counter
from urllib.request import urlopen
from urllib.error import URLError

# ---------------------------------------------------------------------------
# Country code mappings
# ---------------------------------------------------------------------------

# FIDE federation code → ISO 3166-1 numeric (used as choropleth map IDs)
FIDE_TO_ISO = {
    'RUS': 643, 'USA': 840, 'IND': 356, 'CHN': 156, 'GER': 276,
    'FRA': 250, 'ESP': 724, 'UKR': 804, 'ROU': 642, 'HUN': 348,
    'BRA': 76,  'NED': 528, 'POL': 616, 'CZE': 203, 'GEO': 268,
    'ARM': 51,  'AZE': 31,  'SRB': 688, 'BUL': 100, 'INA': 360,
    'GRE': 300, 'SWE': 752, 'NOR': 578, 'DEN': 208, 'AUT': 40,
    'POR': 620, 'TUR': 792, 'ISR': 376, 'CRO': 191, 'SVK': 703,
    'SUI': 756, 'BEL': 56,  'FIN': 246, 'CAN': 124, 'AUS': 36,
    'ARG': 32,  'PER': 604, 'CUB': 192, 'MEX': 484, 'IRI': 364,
    'VIE': 704, 'PHI': 608, 'MGL': 496, 'KAZ': 398, 'UZB': 860,
    'LTU': 440, 'LAT': 428, 'EST': 233, 'BLR': 112, 'BIH': 70,
    'SLO': 705, 'ITA': 380, 'JPN': 392, 'KOR': 410,
    'ENG': 826, 'SCO': 826, 'WLS': 826,
    'NZL': 554, 'CHI': 152, 'COL': 170, 'ECU': 218, 'VEN': 862,
    'PAR': 600, 'BOL': 68,  'URU': 858, 'KGZ': 417, 'TKM': 795,
    'TJK': 762, 'MOL': 498, 'MKD': 807, 'ALB': 8,   'MNE': 499,
    'LUX': 442, 'MAS': 458, 'THA': 764, 'SRI': 144, 'PAK': 586,
    'BAN': 50,  'EGY': 818, 'RSA': 710, 'MAR': 504, 'NGR': 566,
    'ALG': 12,  'TUN': 788, 'LIB': 422, 'SYR': 760, 'JOR': 400,
    'IRQ': 368, 'KUW': 414, 'UAE': 784, 'QAT': 634, 'SAU': 682,
}

# FIDE federation code → ISO 3166-1 alpha-3 (used for World Bank API queries)
# ENG / SCO / WLS all map to GBR since World Bank reports UK as a whole.
FIDE_TO_ALPHA3 = {
    'RUS': 'RUS', 'USA': 'USA', 'IND': 'IND', 'CHN': 'CHN', 'GER': 'DEU',
    'FRA': 'FRA', 'ESP': 'ESP', 'UKR': 'UKR', 'ROU': 'ROU', 'HUN': 'HUN',
    'BRA': 'BRA', 'NED': 'NLD', 'POL': 'POL', 'CZE': 'CZE', 'GEO': 'GEO',
    'ARM': 'ARM', 'AZE': 'AZE', 'SRB': 'SRB', 'BUL': 'BGR', 'INA': 'IDN',
    'GRE': 'GRC', 'SWE': 'SWE', 'NOR': 'NOR', 'DEN': 'DNK', 'AUT': 'AUT',
    'POR': 'PRT', 'TUR': 'TUR', 'ISR': 'ISR', 'CRO': 'HRV', 'SVK': 'SVK',
    'SUI': 'CHE', 'BEL': 'BEL', 'FIN': 'FIN', 'CAN': 'CAN', 'AUS': 'AUS',
    'ARG': 'ARG', 'PER': 'PER', 'CUB': 'CUB', 'MEX': 'MEX', 'IRI': 'IRN',
    'VIE': 'VNM', 'PHI': 'PHL', 'MGL': 'MNG', 'KAZ': 'KAZ', 'UZB': 'UZB',
    'LTU': 'LTU', 'LAT': 'LVA', 'EST': 'EST', 'BLR': 'BLR', 'BIH': 'BIH',
    'SLO': 'SVN', 'ITA': 'ITA', 'JPN': 'JPN', 'KOR': 'KOR',
    'ENG': 'GBR', 'SCO': 'GBR', 'WLS': 'GBR',
    'NZL': 'NZL', 'CHI': 'CHL', 'COL': 'COL', 'ECU': 'ECU', 'VEN': 'VEN',
    'PAR': 'PRY', 'BOL': 'BOL', 'URU': 'URY', 'KGZ': 'KGZ', 'TKM': 'TKM',
    'TJK': 'TJK', 'MOL': 'MDA', 'MKD': 'MKD', 'ALB': 'ALB', 'MNE': 'MNE',
    'LUX': 'LUX', 'MAS': 'MYS', 'THA': 'THA', 'SRI': 'LKA', 'PAK': 'PAK',
    'BAN': 'BGD', 'EGY': 'EGY', 'RSA': 'ZAF', 'MAR': 'MAR', 'NGR': 'NGA',
    'ALG': 'DZA', 'TUN': 'TUN', 'LIB': 'LBN', 'SYR': 'SYR', 'JOR': 'JOR',
    'IRQ': 'IRQ', 'KUW': 'KWT', 'UAE': 'ARE', 'QAT': 'QAT', 'SAU': 'SAU',
}

# ---------------------------------------------------------------------------
# World Bank API helper
# ---------------------------------------------------------------------------

def fetch_world_bank(indicator, alpha3_filter):
    """
    Fetch the most recent non-null value for `indicator` for all countries from
    the World Bank REST API, then filter to `alpha3_filter`.

    Uses the /country/all endpoint to avoid long URLs with many country codes.

    Common indicators:
      SP.POP.TOTL    — total population
      NY.GDP.MKTP.CD — GDP, current USD

    Returns {alpha3: float} dict.  Missing / null entries are excluded.
    Dataset source: https://data.worldbank.org
    """
    url = (
        f'https://api.worldbank.org/v2/country/all/indicator/{indicator}'
        f'?format=json&per_page=500&mrv=1'
    )
    try:
        with urlopen(url, timeout=45) as resp:
            payload = json.loads(resp.read())
    except Exception as exc:
        print(f'  WARNING: World Bank request failed — {exc}. Values will be None.')
        return {}

    if not payload or len(payload) < 2 or not payload[1]:
        return {}

    result = {}
    for rec in payload[1]:
        code = rec.get('countryiso3code')
        val  = rec.get('value')
        if code and val and val > 0 and code in alpha3_filter:
            result[code] = val
    return result


# ---------------------------------------------------------------------------
# Title tier helper
# ---------------------------------------------------------------------------

def get_title_tier(title):
    if title in ('GM', 'WGM'):
        return 'GM'
    elif title in ('IM', 'WIM'):
        return 'IM'
    elif title in ('FM', 'WFM'):
        return 'FM'
    elif title in ('CM', 'WCM'):
        return 'CM'
    else:
        return 'Unrated'


# ---------------------------------------------------------------------------
# Step 1: load data + add title_tier
# ---------------------------------------------------------------------------

print('Loading data/fide_mar2026.json ...')
with open('data/fide_mar2026.json', 'r', encoding='utf-8') as f:
    data = json.load(f)
print(f'  Loaded {len(data):,} records')

print('Adding title_tier field ...')
for rec in data:
    rec['title_tier'] = get_title_tier(rec.get('title') or '')

print('Writing data/fide_mar2026.json ...')
with open('data/fide_mar2026.json', 'w', encoding='utf-8') as f:
    json.dump(data, f, separators=(',', ':'))
print('  Done.')

# ---------------------------------------------------------------------------
# Step 2: pre-aggregate heatmap data (age × rating bins, all players)
# ---------------------------------------------------------------------------

AGE_STEP    = 5
RATING_STEP = 50

print('Computing heatmap aggregation (age × rating) ...')
heatmap_counts = Counter()
for rec in data:
    r = rec.get('rating')
    a = rec.get('age')
    if not r or not a or r <= 0 or a <= 0:
        continue
    r_bin = int(r // RATING_STEP) * RATING_STEP
    a_bin = int(a // AGE_STEP) * AGE_STEP
    heatmap_counts[(a_bin, r_bin)] += 1

heatmap_data = [
    {
        'age':        a,
        'age_end':    a + AGE_STEP,
        'rating':     r,
        'rating_end': r + RATING_STEP,
        'count':      c,
    }
    for (a, r), c in sorted(heatmap_counts.items())
]
print(f'  {len(heatmap_data)} bins')

print('Writing data/fide_heatmap.json ...')
with open('data/fide_heatmap.json', 'w', encoding='utf-8') as f:
    json.dump(heatmap_data, f, separators=(',', ':'))
print('  Done.')

# ---------------------------------------------------------------------------
# Step 3: fetch population & GDP from World Bank API
# ---------------------------------------------------------------------------

unique_alpha3 = set(FIDE_TO_ALPHA3.values())

print(f'Fetching World Bank population (SP.POP.TOTL) for {len(unique_alpha3)} countries ...')
pop_raw = fetch_world_bank('SP.POP.TOTL', unique_alpha3)
print(f'  Received {len(pop_raw)} entries')

print(f'Fetching World Bank GDP (NY.GDP.MKTP.CD) for {len(unique_alpha3)} countries ...')
gdp_raw = fetch_world_bank('NY.GDP.MKTP.CD', unique_alpha3)
print(f'  Received {len(gdp_raw)} entries')

# Convert to per-million population and per-trillion USD
POP_M = {k: v / 1e6  for k, v in pop_raw.items()}   # total → millions
GDP_T = {k: v / 1e12 for k, v in gdp_raw.items()}   # USD   → trillions

# ---------------------------------------------------------------------------
# Step 4: federation aggregation for choropleth
# ---------------------------------------------------------------------------

print('Aggregating by federation ...')
iso_groups = defaultdict(lambda: {
    'total': 0, 'gm': 0, 'ratings': [], 'feds': set(), 'alpha3': None,
})

for rec in data:
    fed = rec.get('fed') or ''
    iso = FIDE_TO_ISO.get(fed)
    if iso is None:
        continue
    g = iso_groups[iso]
    g['total'] += 1
    g['feds'].add(fed)
    if g['alpha3'] is None:
        g['alpha3'] = FIDE_TO_ALPHA3.get(fed)
    if rec.get('title') in ('GM', 'WGM'):
        g['gm'] += 1
    r = rec.get('rating')
    if r and r > 0:
        g['ratings'].append(r)

choropleth = []
for iso, stats in iso_groups.items():
    alpha3   = stats['alpha3']
    pop      = POP_M.get(alpha3) if alpha3 else None
    gdp      = GDP_T.get(alpha3) if alpha3 else None
    gm_count = stats['gm']
    total    = stats['total']
    avg_r    = round(sum(stats['ratings']) / len(stats['ratings']), 1) if stats['ratings'] else 0
    gm_per_m   = round(gm_count / pop, 3) if pop else None
    gm_per_gdp = round(gm_count / gdp, 2) if gdp and gdp > 0 else None

    choropleth.append({
        'id':                iso,
        'fed':               '/'.join(sorted(stats['feds'])),
        'gm_count':          gm_count,
        'total_players':     total,
        'avg_rating':        avg_r,
        'population_m':      round(pop, 2) if pop else None,
        'gm_per_million':    gm_per_m,
        'gdp_trillion':      round(gdp, 3) if gdp else None,
        'gm_per_gdp_trillion': gm_per_gdp,
    })

choropleth.sort(key=lambda x: x['gm_count'], reverse=True)
print(f'  {len(choropleth)} country records')

print('Writing data/fide_choropleth.json ...')
with open('data/fide_choropleth.json', 'w', encoding='utf-8') as f:
    json.dump(choropleth, f, separators=(',', ':'))
print('  Done.')

print('All done!')
