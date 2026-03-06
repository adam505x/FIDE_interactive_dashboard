'use strict';

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const DATA_URL   = '../data/fide_titled.json';
const CHORO_URL  = '../data/fide_choropleth.json';
const CHART_BASE = '../charts/';

// ---------------------------------------------------------------------------
// Debug instrumentation helper (agent)
// ---------------------------------------------------------------------------

function agentLog(runId, hypothesisId, location, message, data) {
  // #region agent log
  fetch('http://127.0.0.1:7857/ingest/7cea129e-471d-470e-ab34-908d82865183', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Debug-Session-Id': '10ac71',
    },
    body: JSON.stringify({
      sessionId: '10ac71',
      runId,
      hypothesisId,
      location,
      message,
      data,
      timestamp: Date.now(),
    }),
  }).catch(() => {});
  // #endregion
}

// ---------------------------------------------------------------------------
// Choropleth metric config
// ---------------------------------------------------------------------------

const CHOROPLETH_METRICS = {
  gm_count: {
    field:  'gm_count',
    title:  'GM / WGM Count',
    label:  'GM Count',
    scheme: 'orangered',
    format: 'd',
  },
  gm_per_million: {
    field:  'gm_per_million',
    title:  'GMs per million population',
    label:  'GMs per million',
    scheme: 'blues',
    format: '.2f',
  },
  gm_per_gdp_per_capita: {
    field:  'gm_per_gdp_per_capita',
    title:  'GMs per $1k GDP per capita',
    label:  'GMs per $1k GDP pc',
    scheme: 'greens',
    format: '.2f',
  },
};

const SCHEME_COLOR = { orangered: '#e45756', blues: '#4c78a8', greens: '#54a24b' };

const FIDE_COUNTRY_NAMES = {
  'ENG/SCO/WLS': 'United Kingdom',
  RUS: 'Russia',         USA: 'United States',  IND: 'India',
  CHN: 'China',          GER: 'Germany',         FRA: 'France',
  ESP: 'Spain',          UKR: 'Ukraine',         ROU: 'Romania',
  HUN: 'Hungary',        BRA: 'Brazil',          NED: 'Netherlands',
  POL: 'Poland',         CZE: 'Czech Republic',  GEO: 'Georgia',
  ARM: 'Armenia',        AZE: 'Azerbaijan',      SRB: 'Serbia',
  BUL: 'Bulgaria',       INA: 'Indonesia',       GRE: 'Greece',
  SWE: 'Sweden',         NOR: 'Norway',          DEN: 'Denmark',
  AUT: 'Austria',        POR: 'Portugal',        TUR: 'Turkey',
  ISR: 'Israel',         CRO: 'Croatia',         SVK: 'Slovakia',
  SUI: 'Switzerland',    BEL: 'Belgium',         FIN: 'Finland',
  CAN: 'Canada',         AUS: 'Australia',       ARG: 'Argentina',
  PER: 'Peru',           CUB: 'Cuba',            MEX: 'Mexico',
  IRI: 'Iran',           VIE: 'Vietnam',         PHI: 'Philippines',
  MGL: 'Mongolia',       KAZ: 'Kazakhstan',      UZB: 'Uzbekistan',
  LTU: 'Lithuania',      LAT: 'Latvia',          EST: 'Estonia',
  BLR: 'Belarus',        BIH: 'Bosnia & Herzegovina', SLO: 'Slovenia',
  ITA: 'Italy',          JPN: 'Japan',           KOR: 'South Korea',
  ENG: 'England',        SCO: 'Scotland',        WLS: 'Wales',
  NZL: 'New Zealand',    CHI: 'Chile',           COL: 'Colombia',
  ECU: 'Ecuador',        VEN: 'Venezuela',       PAR: 'Paraguay',
  BOL: 'Bolivia',        URU: 'Uruguay',         KGZ: 'Kyrgyzstan',
  TKM: 'Turkmenistan',   TJK: 'Tajikistan',      MOL: 'Moldova',
  MKD: 'North Macedonia',ALB: 'Albania',         MNE: 'Montenegro',
  LUX: 'Luxembourg',     MAS: 'Malaysia',        THA: 'Thailand',
  SRI: 'Sri Lanka',      PAK: 'Pakistan',        BAN: 'Bangladesh',
  EGY: 'Egypt',          RSA: 'South Africa',    MAR: 'Morocco',
  NGR: 'Nigeria',        ALG: 'Algeria',         TUN: 'Tunisia',
  LIB: 'Lebanon',        SYR: 'Syria',           JOR: 'Jordan',
  IRQ: 'Iraq',           KUW: 'Kuwait',          UAE: 'United Arab Emirates',
  QAT: 'Qatar',          SAU: 'Saudi Arabia',
};

function getCountryName(fed) {
  if (!fed) return fed;
  if (FIDE_COUNTRY_NAMES[fed]) return FIDE_COUNTRY_NAMES[fed];
  return fed.split('/').map(p => FIDE_COUNTRY_NAMES[p] || p).join(' / ');
}

let choroplethSpecBase = null;
let choroplethDataGlobal = null;

function buildChoroplethSpec(metric) {
  const m = CHOROPLETH_METRICS[metric];
  const spec = JSON.parse(JSON.stringify(choroplethSpecBase));
  agentLog('run1', 'H3', 'ui/main.js:buildChoroplethSpec', 'Building choropleth spec', {
    metric,
    hasBase: !!choroplethSpecBase,
    baseType: choroplethSpecBase && typeof choroplethSpecBase,
  });

  // Replace URL lookup with inline data so country_name is available in tooltip
  if (choroplethDataGlobal) {
    spec.layer[1].transform[0].from = {
      data: { values: choroplethDataGlobal },
      key: 'id',
      fields: ['fed', 'country_name', 'gm_count', 'total_players', 'avg_rating', 'gm_per_million', 'gm_per_gdp_per_capita'],
    };
  }

  spec.layer[1].encoding.color = {
    field: m.field,
    type: 'quantitative',
    scale: { scheme: m.scheme, type: 'sqrt' },
    legend: { title: m.title, orient: 'bottom-right', gradientLength: 130 },
  };

  spec.layer[1].encoding.tooltip = [
    { field: 'country_name', title: 'Country' },
    { field: 'fed', title: 'Code' },
    { field: 'gm_count', title: 'GMs / WGMs' },
    { field: 'total_players', title: 'Total players' },
    { field: 'avg_rating', title: 'Avg rating' },
    { field: 'gm_per_million', title: 'GMs per million', format: '.2f' },
    { field: 'gm_per_gdp_per_capita', title: 'GMs per $1k GDP pc', format: '.2f' },
  ];

  return spec;
}

// ---------------------------------------------------------------------------
// Top 10 countries
// ---------------------------------------------------------------------------

function buildTopCountriesSpec(metric, choroplethData) {
  const m = CHOROPLETH_METRICS[metric];
  const top10 = choroplethData
    .filter(d => d[m.field] != null)
    .sort((a, b) => b[m.field] - a[m.field])
    .slice(0, 10);

  return {
    $schema: 'https://vega.github.io/schema/vega-lite/v5.json',
    width: 280,
    height: 300,
    data: { values: top10 },
    mark: { type: 'bar', cornerRadiusEnd: 3 },
    encoding: {
      y: {
        field: 'fed',
        type: 'nominal',
        sort: '-x',
        title: null,
        axis: { labelLimit: 100 },
      },
      x: {
        field: m.field,
        type: 'quantitative',
        title: null,
        axis: { format: m.format, tickCount: 4 },
      },
      color: { value: SCHEME_COLOR[m.scheme] },
      tooltip: [
        { field: 'country_name', title: 'Country' },
        { field: 'fed',          title: 'Code' },
        { field: m.field,        title: m.label, format: m.format },
      ],
    },
  };
}

async function renderTopCountries(metric, choroplethData) {
  document.getElementById('top-countries-title').textContent =
    `Top 10 Countries - ${CHOROPLETH_METRICS[metric].label}`;
  await vegaEmbed('#top-countries', buildTopCountriesSpec(metric, choroplethData), {
    actions: false,
    config: { view: { stroke: null } },
  });
}

// ---------------------------------------------------------------------------
// JSON loader with instrumentation
// ---------------------------------------------------------------------------

async function loadJSON(name, url) {
  agentLog('run1', 'H1', 'ui/main.js:loadJSON:start', 'Starting JSON load', {
    name,
    url,
    href: window.location.href,
  });

  const res = await fetch(url);

  const contentType = res.headers.get('content-type') || '';
  const text = await res.text();

  agentLog('run1', 'H1', 'ui/main.js:loadJSON:afterFetch', 'Fetched resource', {
    name,
    url,
    status: res.status,
    ok: res.ok,
    contentType,
    firstChar: text[0] || null,
  });

  try {
    const json = JSON.parse(text);
    agentLog('run1', 'H2', 'ui/main.js:loadJSON:parsed', 'Parsed JSON successfully', {
      name,
      url,
      isArray: Array.isArray(json),
    });
    return json;
  } catch (err) {
    agentLog('run1', 'H2', 'ui/main.js:loadJSON:parseError', 'JSON parse failed', {
      name,
      url,
      error: err && err.message,
      snippet: text.slice(0, 80),
    });
    throw err;
  }
}

// ---------------------------------------------------------------------------
// Main
// ---------------------------------------------------------------------------

async function main() {
  ['title-bar', 'distribution', 'heatmap', 'choropleth', 'top-countries']
    .forEach(id => {
      const el = document.getElementById(id);
      if (el) el.innerHTML = '<div class="loading">Loading\u2026</div>';
    });

  const [
    choroplethData,
    titleBarSpec,
    distSpec,
    heatmapSpec,
    choroplethSpec,
  ] = await Promise.all([
    loadJSON('choroplethData', CHORO_URL),
    loadJSON('titleBarSpec', CHART_BASE + 'title_bar.vl.json'),
    loadJSON('distSpec', CHART_BASE + 'distribution.vl.json'),
    loadJSON('heatmapSpec', CHART_BASE + 'heatmap.vl.json'),
    loadJSON('choroplethSpec', CHART_BASE + 'choropleth.vl.json'),
  ]);

  choroplethSpecBase = choroplethSpec;
  choroplethData.forEach(d => {
    if (d.population_m && d.gdp_trillion && d.gdp_trillion > 0) {
      const gdp_per_capita = (d.gdp_trillion * 1e12) / (d.population_m * 1e6);
      d.gm_per_gdp_per_capita = d.gm_count / (gdp_per_capita / 1000);
    }
    d.country_name = getCountryName(d.fed);
  });
  choroplethDataGlobal = choroplethData;

  const embedOpts = { actions: false, config: { view: { stroke: null } } };

  // 1. Title bar — standalone (loads its own data URL)
  await vegaEmbed('#title-bar', titleBarSpec, embedOpts);

  // 2. Distribution — standalone (loads its own data URL)
  await vegaEmbed('#distribution', distSpec, embedOpts);

  // 3. Heatmap — standalone (loads ../data/fide_heatmap.json via its own URL)
  await vegaEmbed('#heatmap', heatmapSpec, embedOpts);

  // 4. Choropleth — initial render (GM count)
  await vegaEmbed('#choropleth', buildChoroplethSpec('gm_count'), embedOpts);

  // 5. Top 10 countries — initial render (GM count)
  await renderTopCountries('gm_count', choroplethData);

  // 6. Dropdown: update both choropleth and top-10 together
  document.getElementById('choropleth-metric').addEventListener('change', e => {
    const metric = e.target.value;
    vegaEmbed('#choropleth', buildChoroplethSpec(metric), embedOpts);
    renderTopCountries(metric, choroplethData);
  });
}

main().catch(err => {
  console.error('Dashboard error:', err);
  document.querySelector('main').insertAdjacentHTML('afterbegin',
    `<div class="card" style="color:#c00;padding:1rem">
       Error loading dashboard: ${err.message}<br>
       <small>Check browser console for details.</small>
     </div>`
  );
});
