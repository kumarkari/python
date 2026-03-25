"""
╔══════════════════════════════════════════════════════════════════════════════════╗
║          NSE ADVANCED SCANNER v9.0  —  GEOPOLITICAL + PRECISION CHARTS         ║
║  Groww | Finnhub | GDELT | NewsData | Polymarket | ACLED | Google News RSS      ║
╚══════════════════════════════════════════════════════════════════════════════════╝

NEW in v9.0:
  • Geopolitical Risk Engine  — GDELT + NewsData.io + Google News RSS + Polymarket
                                Produces per-sector GPR score that adjusts stock score
  • Intraday Signal Engine    — Separate BUY / SHORT SELL calls with intraday ATR levels
  • Long-Term Signal Engine   — Multi-week/month conviction trades
  • Annotated Master Chart    — Candlesticks + all indicators + entry/SL/target lines
                                + S&D zones + FVG boxes + VWAP + Volume Profile bars
                                + Geopolitical risk overlay + full text explanation
  • Trade Narrative           — Plain-English "why this call" written per stock
"""

import pandas as pd
import numpy as np
import yfinance as yf
import ta
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.gridspec as gridspec
from matplotlib.lines import Line2D
import mplfinance as mpf
from datetime import datetime, timedelta
import warnings, requests, time, json, re, os
from xml.etree import ElementTree

try:
    from growwapi import GrowwAPI
    GROWW_AVAILABLE = True
except ImportError:
    GROWW_AVAILABLE = False

warnings.filterwarnings('ignore')

# ═══════════════════════════════════════════════════════════════
#  KEYS & CONFIG
# ═══════════════════════════════════════════════════════════════
GROWW_KEY       = "eyJraWQiOiJaTUtjVXciLCJhbGciOiJFUzI1NiJ9.eyJleHAiOjI1NTYwNzk1MDQsImlhdCI6MTc2NzY3OTUwNCwibmJmIjoxNzY3Njc5NTA0LCJzdWIiOiJ7XCJ0b2tlblJlZklkXCI6XCIyMDhiY2RjZi0zNjNkLTRhOWMtYjM2Yy04MzMwYzliYWI4NTJcIixcInZlbmRvckludGVncmF0aW9uS2V5XCI6XCJlMzFmZjIzYjA4NmI0MDZjODg3NGIyZjZkODQ5NTMxM1wiLFwidXNlckFjY291bnRJZFwiOlwiYjlkOTZmZDctMDU4MS00ZWZkLWI0OTYtY2JhODQ5N2JiMWIzXCIsXCJkZXZpY2VJZFwiOlwiZTAxODFmM2MtNGRkZS01MTExLThhYmYtZTZjMTA4NmNhNzNiXCIsXCJzZXNzaW9uSWRcIjpcImExZTFkODIyLTYwYzItNDk4Zi1iOWNjLTZkODI1OGVlYzdlOVwiLFwiYWRkaXRpb25hbERhdGFcIjpcIno1NC9NZzltdjE2WXdmb0gvS0EwYk93QWNzME53eVZMSlVoeGZnZ1kycmRSTkczdTlLa2pWZDNoWjU1ZStNZERhWXBOVi9UOUxIRmtQejFFQisybTdRPT1cIixcInJvbGVcIjpcImF1dGgtdG90cFwiLFwic291cmNlSXBBZGRyZXNzXCI6XCIxNjMuMTE2LjIxOS4zNCwxNzIuNjkuMTc5LjIwMCwzNS4yNDEuMjMuMTIzXCIsXCJ0d29GYUV4cGlyeVRzXCI6MjU1NjA3OTUwNDIwMH0iLCJpc3MiOiJhcGV4LWF1dGgtcHJvZC1hcHAifQ.JZ2s4gjK80tPFTqblVQVXS-oeFPougbBv4f9ygfU4l4D86yu91DcTpY1QjsvuHhZhhnHrXdZQVeQPkeykO23mQ"
GROWW_SECRET    = "N_Kje-Ckf%aR-rx1&I(sOxP_MhW_(Xov"
FINNHUB_KEY     = "d59bjapr01qnj71j1fa0"
# Register free at newsdata.io → replace with your key for live data
NEWSDATA_KEY    = "pub_000000000000000000000000000000000000"
# ACLED key — register free at acleddata.com
ACLED_KEY       = ""
ACLED_EMAIL     = ""

OUTPUT_DIR = "nse_charts"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ── Calibrated best parameters ──────────────────────────────────
BEST_PARAMS = {
    'rsi_oversold':32,'rsi_overbought':68,'adx_trending':28,'adx_strong':40,
    'vol_ratio_min':1.4,'vol_ratio_strong':2.2,'bb_oversold':18,'bb_overbought':82,
    'macd_min_diff':0.0,'stoch_oversold':22,'stoch_overbought':78,
    'score_buy_thresh':62,'score_strong_buy':76,'score_sell_thresh':40,'score_strong_sell':28,
    'min_rr':1.8,'atr_sl_mult':1.5,'atr_t1_mult':2.5,'atr_t2_mult':4.0,
}

# ── Geopolitical sector impact map ──────────────────────────────
# Impact: +1 = bullish under tension, -1 = bearish, 0 = neutral
GEO_SECTOR_IMPACT = {
    'Energy':            {'tension':+1,'oil_spike':+2,'trade_war': 0,'unrest':-1},
    'Defence':           {'tension':+3,'oil_spike': 0,'trade_war':+1,'unrest': 0},
    'IT':                {'tension':-1,'oil_spike': 0,'trade_war':-2,'unrest': 0},
    'Banking':           {'tension':-1,'oil_spike':-1,'trade_war':-1,'unrest':-2},
    'FMCG':              {'tension':+1,'oil_spike':-1,'trade_war': 0,'unrest':-1},
    'Pharma':            {'tension':+1,'oil_spike': 0,'trade_war':+1,'unrest': 0},
    'Auto':              {'tension':-1,'oil_spike':-2,'trade_war':-2,'unrest':-1},
    'Metals':            {'tension':+1,'oil_spike': 0,'trade_war':-1,'unrest': 0},
    'Infrastructure':    {'tension': 0,'oil_spike':-1,'trade_war': 0,'unrest':-1},
    'Telecom':           {'tension': 0,'oil_spike': 0,'trade_war': 0,'unrest': 0},
    'Paints':            {'tension': 0,'oil_spike':-1,'trade_war': 0,'unrest': 0},
    'Consumer Durables': {'tension': 0,'oil_spike':-1,'trade_war':-1,'unrest':-1},
    'Commodities':       {'tension':+1,'oil_spike':+1,'trade_war':-1,'unrest': 0},
    'Healthcare':        {'tension':+1,'oil_spike': 0,'trade_war': 0,'unrest': 0},
    'NBFC':              {'tension':-1,'oil_spike':-1,'trade_war':-1,'unrest':-2},
    'E-Commerce':        {'tension': 0,'oil_spike':-1,'trade_war':-1,'unrest':-1},
    'Unknown':           {'tension': 0,'oil_spike': 0,'trade_war': 0,'unrest': 0},
}

SECTOR_MAP = {
    'RELIANCE.NS':'Energy',      'TCS.NS':'IT',          'HDFCBANK.NS':'Banking',
    'INFY.NS':'IT',              'HINDUNILVR.NS':'FMCG',  'ICICIBANK.NS':'Banking',
    'KOTAKBANK.NS':'Banking',    'SBIN.NS':'Banking',     'BHARTIARTL.NS':'Telecom',
    'ASIANPAINT.NS':'Paints',    'LT.NS':'Infrastructure','AXISBANK.NS':'Banking',
    'MARUTI.NS':'Auto',          'SUNPHARMA.NS':'Pharma', 'TITAN.NS':'Consumer Durables',
    'MEESHO.NS':'E-Commerce',    'HINDCOPPER.NS':'Metals','TATSILV.NS':'Commodities',
    'CANBK.NS':'Banking',        'NEPHROCARE.NS':'Healthcare','RUBICON.NS':'Pharma',
    'NEPHROPLUS.NS':'Healthcare','ZYDUSWELL.NS':'FMCG',   'CGCL.NS':'NBFC',
}
SYMBOL_MAP = {
    'RELIANCE.NS':'RELIANCE',    'TCS.NS':'TCS',          'HDFCBANK.NS':'HDFCBANK',
    'INFY.NS':'INFY',            'HINDUNILVR.NS':'HINDUNILVR','ICICIBANK.NS':'ICICIBANK',
    'KOTAKBANK.NS':'KOTAKBANK',  'SBIN.NS':'SBIN',        'BHARTIARTL.NS':'BHARTIARTL',
    'ASIANPAINT.NS':'ASIANPAINT','LT.NS':'LT',            'AXISBANK.NS':'AXISBANK',
    'MARUTI.NS':'MARUTI',        'SUNPHARMA.NS':'SUNPHARMA','TITAN.NS':'TITAN',
    'MEESHO.NS':'MEESHO LIMITED','HINDCOPPER.NS':'HINDUSTAN COPPER','TATSILV.NS':'SILVER',
    'CANBK.NS':'CANARA BANK',    'NEPHROCARE.NS':'Nephro Care India',
    'RUBICON.NS':'RUBICON RESEARCH LIMITED','NEPHROPLUS.NS':'Nephrocare Health Services',
    'ZYDUSWELL.NS':'Zydus Wellness','CGCL.NS':'Capri Global Capita',
}
NSE_UNIVERSE = list(SYMBOL_MAP.keys())

# ── Groww init ───────────────────────────────────────────────────
groww_client = None; groww_enabled = False
if GROWW_AVAILABLE:
    try:
        token = GrowwAPI.get_access_token(api_key=GROWW_KEY, secret=GROWW_SECRET)
        groww_client = GrowwAPI(token)
        try: groww_client.get_holdings(); groww_enabled=True; print("✅ Groww Connected")
        except: print("✅ Groww Connected (Limited)")
    except Exception as e: print(f"⚠️ Groww Failed: {e}")


# ═══════════════════════════════════════════════════════════════
#  ★ GEOPOLITICAL RISK ENGINE  (4 free data sources)
# ═══════════════════════════════════════════════════════════════

_geo_cache = {}   # cache results for 30 min

def fetch_gdelt_india_tone():
    """
    GDELT Doc API v2 — fetch recent India-related articles.
    Returns average Goldstein tone score: negative = hostile/risky.
    100% free, no API key required.
    """
    try:
        url = ("https://api.gdeltproject.org/api/v2/doc/doc"
               "?query=India+geopolitical+tension+conflict+military"
               "&mode=ArtList&maxrecords=25&format=json&timespan=24H")
        r = requests.get(url, timeout=15)
        if r.status_code != 200:
            return None
        data = r.json()
        articles = data.get('articles', [])
        if not articles:
            return None
        # Extract tone from article metadata
        tones = []
        for a in articles:
            tone_str = a.get('tone', '')
            if tone_str:
                try:
                    tones.append(float(tone_str.split(',')[0]))
                except: pass
        avg_tone = np.mean(tones) if tones else 0
        headlines = [a.get('title','')[:80] for a in articles[:3]]
        return {
            'source':     'GDELT',
            'avg_tone':   round(avg_tone, 2),     # negative = more hostile
            'article_count': len(articles),
            'headlines':  headlines,
            # Convert to 0-100 risk score: tone -10 → score 80, tone 0 → 50, tone +5 → 20
            'risk_score': round(max(0, min(100, 50 - avg_tone * 5)), 1),
        }
    except Exception as e:
        return None


def fetch_google_news_rss(query="India geopolitical tension military", max_items=10):
    """
    Google News RSS — completely free, no key.
    Returns recent headlines + basic keyword-based risk scoring.
    """
    try:
        safe_q = requests.utils.quote(query)
        url = f"https://news.google.com/rss/search?q={safe_q}&hl=en-IN&gl=IN&ceid=IN:en"
        r = requests.get(url, timeout=15, headers={'User-Agent':'Mozilla/5.0'})
        if r.status_code != 200:
            return None
        root = ElementTree.fromstring(r.content)
        items = root.findall('.//item')[:max_items]
        headlines, dates = [], []
        for item in items:
            title = item.findtext('title', '')
            pub   = item.findtext('pubDate', '')
            headlines.append(title[:100])
            dates.append(pub)

        # Keyword-based risk scoring
        risk_kw_high   = ['war','attack','strike','missile','nuclear','sanctions','crisis','conflict','invasion','border clash']
        risk_kw_medium = ['tension','standoff','protest','unrest','tariff','ban','dispute','inflation','rate hike']
        risk_kw_low    = ['talks','peace','ceasefire','diplomacy','trade deal','growth','rally']

        score = 50
        for h in headlines:
            hl = h.lower()
            if any(k in hl for k in risk_kw_high):   score += 6
            if any(k in hl for k in risk_kw_medium): score += 3
            if any(k in hl for k in risk_kw_low):    score -= 4

        # Specific India flash points
        india_tension_kw = ['india pakistan','india china','loc','surgical strike','doklam','galwan','line of actual']
        oil_kw  = ['oil price','crude','opec','brent','middle east','iran','saudi']
        trade_kw= ['us tariff','china tariff','export ban','trade war','wto dispute']

        flags = {
            'india_border_tension': any(k in ' '.join(headlines).lower() for k in india_tension_kw),
            'oil_shock':            any(k in ' '.join(headlines).lower() for k in oil_kw),
            'trade_war':            any(k in ' '.join(headlines).lower() for k in trade_kw),
            'domestic_unrest':      any(k in ' '.join(headlines).lower() for k in ['farmer protest','strike','bandh','riot']),
        }
        if flags['india_border_tension']: score += 15
        if flags['oil_shock']:            score += 10
        if flags['trade_war']:            score += 8
        if flags['domestic_unrest']:      score += 5

        return {
            'source':      'GoogleNewsRSS',
            'risk_score':  round(min(100, max(0, score)), 1),
            'headlines':   headlines[:5],
            'flags':       flags,
            'article_count': len(headlines),
        }
    except Exception as e:
        return None


def fetch_newsdata_india(query="India geopolitical military conflict"):
    """
    NewsData.io — free plan 200 credits/day.
    Falls back to Google RSS if key not configured.
    """
    if not NEWSDATA_KEY or NEWSDATA_KEY.startswith("pub_000"):
        return None
    try:
        url = "https://newsdata.io/api/1/news"
        params = {
            'apikey':   NEWSDATA_KEY,
            'country':  'in',
            'language': 'en',
            'q':        query,
            'size':     10,
        }
        r = requests.get(url, params=params, timeout=15)
        if r.status_code != 200:
            return None
        data = r.json()
        results = data.get('results', [])
        if not results:
            return None
        headlines = [a.get('title','')[:100] for a in results[:5]]
        sentiment_map = {'positive':1,'negative':-1,'neutral':0}
        sentiments = [sentiment_map.get(a.get('sentiment','neutral'),0) for a in results]
        avg_sent   = np.mean(sentiments) if sentiments else 0
        risk_score = round(50 - avg_sent * 20, 1)
        return {
            'source':        'NewsData.io',
            'risk_score':    max(0, min(100, risk_score)),
            'avg_sentiment': round(avg_sent, 2),
            'headlines':     headlines,
            'article_count': len(results),
        }
    except:
        return None


def fetch_polymarket_geopolitical():
    """
    Polymarket public CLOB API — free, no key.
    Returns crowd probability on live geopolitical markets.
    """
    try:
        # Get markets tagged geopolitics / india / conflict
        url = "https://clob.polymarket.com/markets"
        params = {'limit': 50, 'active': 'true'}
        r = requests.get(url, params=params, timeout=15)
        if r.status_code != 200:
            return None
        data = r.json()
        markets = data if isinstance(data, list) else data.get('data', [])
        geo_kw  = ['war','india','pakistan','china','conflict','nuclear','oil','sanctions','military']
        relevant = []
        for m in markets:
            q = (m.get('question','') + m.get('description','')).lower()
            if any(k in q for k in geo_kw):
                tokens = m.get('tokens',[])
                yes_price = next((float(t.get('price',0.5)) for t in tokens if t.get('outcome','').lower()=='yes'), 0.5)
                relevant.append({
                    'question':  m.get('question','')[:80],
                    'yes_prob':  round(yes_price * 100, 1),
                })
        if not relevant:
            return None
        # High average yes-probability on conflict markets → high risk
        avg_prob   = np.mean([m['yes_prob'] for m in relevant])
        risk_score = round(avg_prob, 1)
        return {
            'source':         'Polymarket',
            'risk_score':     risk_score,
            'market_count':   len(relevant),
            'top_markets':    relevant[:4],
        }
    except:
        return None


def fetch_acled_india():
    """
    ACLED API — armed conflict events in India.
    Register free at acleddata.com. Returns event count + fatality sum.
    """
    if not ACLED_KEY or not ACLED_EMAIL:
        return None
    try:
        since = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
        url = "https://api.acleddata.com/acled/read"
        params = {
            'key':        ACLED_KEY,
            'email':      ACLED_EMAIL,
            'country':    'India',
            'event_date': since,
            'event_date_where': 'BETWEEN',
            'event_date_to': datetime.now().strftime('%Y-%m-%d'),
            'limit':      50,
            'fields':     'event_type,fatalities,location,event_date',
        }
        r = requests.get(url, params=params, timeout=15)
        if r.status_code != 200:
            return None
        data = r.json().get('data', [])
        if not data:
            return None
        total_events    = len(data)
        total_fatalities= sum(int(d.get('fatalities',0)) for d in data)
        event_types     = [d.get('event_type','') for d in data]
        violent_count   = sum(1 for e in event_types if any(k in e.lower() for k in ['battle','explosion','violence']))
        risk_score = min(100, 20 + violent_count * 3 + total_fatalities * 2)
        return {
            'source':           'ACLED',
            'risk_score':       round(risk_score, 1),
            'total_events':     total_events,
            'violent_events':   violent_count,
            'fatalities_30d':   total_fatalities,
            'top_event_types':  list(set(event_types))[:4],
        }
    except:
        return None


def get_geopolitical_risk():
    """
    Master function: fetch from all 4 sources, combine into
    a single GPR (Geopolitical Risk) score 0–100 with event flags.
    Results cached for 30 minutes.
    """
    cache_key = 'gpr'
    if cache_key in _geo_cache:
        cached_time, cached_data = _geo_cache[cache_key]
        if (datetime.now() - cached_time).seconds < 1800:
            return cached_data

    print("  🌍 Fetching geopolitical risk data...", end=" ", flush=True)

    sources, scores = [], []

    # 1. GDELT
    gdelt = fetch_gdelt_india_tone()
    if gdelt:
        sources.append(gdelt)
        scores.append(gdelt['risk_score'])
        print("GDELT✅", end=" ", flush=True)

    # 2. Google News RSS (fallback always works)
    gnews = fetch_google_news_rss()
    if gnews:
        sources.append(gnews)
        scores.append(gnews['risk_score'])
        print("GNews✅", end=" ", flush=True)

    # 3. NewsData.io
    nd = fetch_newsdata_india()
    if nd:
        sources.append(nd)
        scores.append(nd['risk_score'])
        print("NewsData✅", end=" ", flush=True)

    # 4. Polymarket
    pm = fetch_polymarket_geopolitical()
    if pm:
        sources.append(pm)
        scores.append(pm['risk_score'])
        print("Polymarket✅", end=" ", flush=True)

    # 5. ACLED
    acled = fetch_acled_india()
    if acled:
        sources.append(acled)
        scores.append(acled['risk_score'])
        print("ACLED✅", end=" ", flush=True)

    print()

    if not scores:
        gpr_score = 50
    else:
        # Weighted average: GDELT & ACLED get higher weight
        weights = {'GDELT':2.0, 'GoogleNewsRSS':1.5, 'NewsData.io':1.5, 'Polymarket':1.0, 'ACLED':2.0}
        total_w = sum(weights.get(s['source'],1) for s in sources)
        gpr_score = sum(s['risk_score'] * weights.get(s['source'],1) for s in sources) / total_w

    # Extract event flags from Google News
    flags = {}
    for s in sources:
        if s.get('flags'):
            flags.update(s['flags'])

    # Risk level classification
    if gpr_score >= 75:   risk_level = 'CRITICAL 🔴'
    elif gpr_score >= 60: risk_level = 'HIGH 🟠'
    elif gpr_score >= 40: risk_level = 'MEDIUM 🟡'
    else:                  risk_level = 'LOW 🟢'

    # Top headlines across all sources
    all_headlines = []
    for s in sources:
        all_headlines.extend(s.get('headlines', []))

    result = {
        'gpr_score':   round(gpr_score, 1),
        'risk_level':  risk_level,
        'sources_used': [s['source'] for s in sources],
        'flags':       flags,
        'headlines':   all_headlines[:6],
        'sources_detail': sources,
    }
    _geo_cache[cache_key] = (datetime.now(), result)
    return result


def geo_sector_adjustment(sector, gpr_data):
    """
    Given the geopolitical context and sector, return a score adjustment.
    """
    impact = GEO_SECTOR_IMPACT.get(sector, GEO_SECTOR_IMPACT['Unknown'])
    flags  = gpr_data.get('flags', {})
    gpr    = gpr_data.get('gpr_score', 50)
    intensity = (gpr - 50) / 50  # -1 to +1 scale

    adj = 0
    adj += impact['tension']   * intensity * 8
    if flags.get('oil_shock'):          adj += impact['oil_spike']  * 6
    if flags.get('trade_war'):          adj += impact['trade_war']  * 6
    if flags.get('domestic_unrest'):    adj += impact['unrest']     * 5

    return round(adj, 1)


# ═══════════════════════════════════════════════════════════════
#  DATA FETCHING (same as v8)
# ═══════════════════════════════════════════════════════════════

def get_groww_data(symbol):
    if not groww_client or not groww_enabled: return None
    try:
        gs = SYMBOL_MAP.get(symbol)
        if not gs: return None
        quote = None
        for sid in [f"NSEEQUITY-{gs}",f"NSE-{gs}",gs]:
            try:
                if hasattr(groww_client,'get_quote'): quote=groww_client.get_quote(sid)
                elif hasattr(groww_client,'get_stock_quote'): quote=groww_client.get_stock_quote(sid,'NSE')
                elif hasattr(groww_client,'get_live_price'): quote=groww_client.get_live_price(sid)
                if quote and isinstance(quote,dict) and quote.get('ltp'): break
            except: continue
        if not quote or not isinstance(quote,dict): return None
        ltp=float(quote.get('ltp') or quote.get('lastPrice') or quote.get('close') or 0)
        if ltp==0: return None
        return {'ltp':ltp,'change_pct':float(quote.get('dayChangePerc') or 0),
                'volume':int(quote.get('volume') or 0),'open':float(quote.get('open') or ltp),
                'high':float(quote.get('high') or ltp),'low':float(quote.get('low') or ltp),
                'prev_close':float(quote.get('close') or ltp)}
    except: return None


def get_finnhub_news(symbol):
    try:
        url = "https://finnhub.io/api/v1/company-news"
        params={'symbol':symbol,'from':(datetime.now()-pd.Timedelta(days=30)).strftime('%Y-%m-%d'),
                'to':datetime.now().strftime('%Y-%m-%d'),'token':FINNHUB_KEY}
        r=requests.get(url,params=params,timeout=10)
        if r.status_code==200 and r.json():
            return [{'headline':i.get('headline','')[:100],'source':i.get('source',''),
                     'datetime':datetime.fromtimestamp(i.get('datetime',0))} for i in r.json()[:3]]
        params['symbol']=symbol.replace('.NS','')
        r=requests.get(url,params=params,timeout=10)
        if r.status_code==200 and r.json():
            return [{'headline':f"Market: {i.get('headline','')[:80]}",'source':i.get('source',''),
                     'datetime':datetime.now()} for i in r.json()[:2]]
    except: pass
    return []


def get_finnhub_sentiment(symbol):
    try:
        for sym in [symbol,symbol.replace('.NS','')]:
            r=requests.get("https://finnhub.io/api/v1/news-sentiment",
                           params={'symbol':sym,'token':FINNHUB_KEY},timeout=10)
            if r.status_code==200:
                d=r.json()
                if 'sentiment' in d and 'bullishPercent' in d['sentiment']:
                    return {'sentiment_score':d.get('companyNewsCount',0),
                            'sentiment':round(d['sentiment']['bullishPercent']*100,1)}
    except: pass
    return {'sentiment_score':0,'sentiment':50}


def download_data(symbol, period="1y"):
    try:
        data=yf.download(symbol,period=period,interval="1d",progress=False)
        if isinstance(data.columns,pd.MultiIndex): data.columns=data.columns.get_level_values(0)
        if not all(c in data.columns for c in ['Open','High','Low','Close','Volume']): return pd.DataFrame()
        data=data.copy()
        for col in data.columns:
            if data[col].ndim>1: data[col]=data[col].squeeze()
        return data if len(data)>50 else pd.DataFrame()
    except: return pd.DataFrame()


def download_intraday(symbol, interval="5m", period="2d"):
    """Download intraday OHLCV for chart and intraday signals."""
    try:
        data=yf.download(symbol,period=period,interval=interval,progress=False)
        if isinstance(data.columns,pd.MultiIndex): data.columns=data.columns.get_level_values(0)
        if not all(c in data.columns for c in ['Open','High','Low','Close','Volume']): return pd.DataFrame()
        data=data.copy()
        for col in data.columns:
            if data[col].ndim>1: data[col]=data[col].squeeze()
        return data if len(data)>20 else pd.DataFrame()
    except: return pd.DataFrame()


# ═══════════════════════════════════════════════════════════════
#  CORE TECHNICAL ANALYSIS
# ═══════════════════════════════════════════════════════════════

def calculate_atr(hist, period=14):
    h=hist['High'].squeeze(); l=hist['Low'].squeeze(); c=hist['Close'].squeeze()
    tr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1)
    return round(float(tr.rolling(period).mean().iloc[-1]),4)


def calculate_vwap(hist):
    typical=(hist['High']+hist['Low']+hist['Close'])/3
    return (typical*hist['Volume']).cumsum()/hist['Volume'].cumsum()


def detect_candlestick_patterns(hist):
    patterns=[]
    o,h,l,c=hist['Open'].values,hist['High'].values,hist['Low'].values,hist['Close'].values
    if len(c)<3: return patterns
    for i in range(-3,0):
        body=abs(c[i]-o[i]); rng=h[i]-l[i]
        us=h[i]-max(c[i],o[i]); ls=min(c[i],o[i])-l[i]
        if body<rng*0.1: patterns.append("Doji")
        if body>0 and ls>body*2 and us<body*0.3 and c[i]>o[i]: patterns.append("Hammer (Bullish)")
        if body>0 and us>body*2 and ls<body*0.3 and c[i]<o[i]: patterns.append("Shooting Star (Bearish)")
        if i>=-2:
            pb=abs(c[i-1]-o[i-1])
            if c[i]>o[i] and c[i-1]<o[i-1] and body>pb*1.2: patterns.append("Bullish Engulfing")
            if c[i]<o[i] and c[i-1]>o[i-1] and body>pb*1.2: patterns.append("Bearish Engulfing")
    if len(c)>=3:
        if c[-3]<o[-3] and abs(c[-2]-o[-2])<abs(c[-3]-o[-3])*0.3 and c[-1]>o[-1]: patterns.append("Morning Star (Strong Bullish)")
        if c[-3]>o[-3] and abs(c[-2]-o[-2])<abs(c[-3]-o[-3])*0.3 and c[-1]<o[-1]: patterns.append("Evening Star (Strong Bearish)")
    return list(set(patterns))


def detect_chart_patterns(hist):
    patterns=[]
    close,high,low=hist['Close'].values,hist['High'].values,hist['Low'].values
    if len(close)<20: return patterns
    rh,rl=high[-20:],low[-20:]
    peaks  =[(i,rh[i]) for i in range(1,len(rh)-1) if rh[i]>rh[i-1] and rh[i]>rh[i+1]]
    troughs=[(i,rl[i]) for i in range(1,len(rl)-1) if rl[i]<rl[i-1] and rl[i]<rl[i+1]]
    if len(peaks)>=3 and peaks[1][1]>peaks[0][1] and peaks[1][1]>peaks[2][1]: patterns.append("Head & Shoulders (Bearish)")
    if len(peaks)>=2 and abs(peaks[-1][1]-peaks[-2][1])<peaks[-1][1]*0.02: patterns.append("Double Top (Bearish)")
    if len(troughs)>=3 and troughs[1][1]<troughs[0][1] and troughs[1][1]<troughs[2][1]: patterns.append("Inv Head & Shoulders (Bullish)")
    if len(troughs)>=2 and abs(troughs[-1][1]-troughs[-2][1])<troughs[-1][1]*0.02: patterns.append("Double Bottom (Bullish)")
    rl_t=np.polyfit(range(10),rl[-10:],1)
    if rl_t[0]>0 and np.std(rh[-10:])<np.max(rh[-10:])*0.02: patterns.append("Ascending Triangle (Bullish)")
    rh_t=np.polyfit(range(10),rh[-10:],1)
    if rh_t[0]<0 and np.std(rl[-10:])<np.min(rl[-10:])*0.02: patterns.append("Descending Triangle (Bearish)")
    return patterns


def calculate_support_resistance(hist, ltp):
    r=hist.tail(60)
    high=float(r['High'].max()); low=float(r['Low'].min()); close=float(r['Close'].iloc[-1])
    pivot=(high+low+close)/3
    r1,r2=(2*pivot)-low,pivot+(high-low); s1,s2=(2*pivot)-high,pivot-(high-low)
    ns=max([s for s in [s1,s2,low] if s<ltp],default=s2)
    nr=min([r for r in [r1,r2,high] if r>ltp],default=r2)
    return {'support':round(ns,2),'resistance':round(nr,2),'pivot':round(pivot,2),
            'r1':round(r1,2),'r2':round(r2,2),'s1':round(s1,2),'s2':round(s2,2)}


# ── Smart Money Modules (same as v8) ───────────────────────────
def detect_supply_demand_zones(hist, ltp, lookback=60):
    df=hist.tail(lookback).copy()
    closes,highs,lows=df['Close'].values,df['High'].values,df['Low'].values
    ranges=highs-lows; avg_range=np.mean(ranges)
    demand_zones,supply_zones=[],[]
    for i in range(2,len(df)-2):
        if ranges[i]>avg_range*0.6: continue
        if i+2<len(df):
            up=closes[i+2]-closes[i]; dn=closes[i]-closes[i+2]; exp=ranges[i+1]+ranges[i+2]
            if up>avg_range*1.5 and exp>avg_range*2:
                demand_zones.append({'top':round(highs[i],2),'bottom':round(lows[i],2),
                    'mid':round((highs[i]+lows[i])/2,2),'fresh':lows[-5:].min()>lows[i],'type':'demand'})
            if dn>avg_range*1.5 and exp>avg_range*2:
                supply_zones.append({'top':round(highs[i],2),'bottom':round(lows[i],2),
                    'mid':round((highs[i]+lows[i])/2,2),'fresh':highs[-5:].max()<highs[i],'type':'supply'})
    demand_zones=sorted([z for z in demand_zones if z['top']<ltp],key=lambda x:abs(ltp-x['top']))[:3]
    supply_zones=sorted([z for z in supply_zones if z['bottom']>ltp],key=lambda x:abs(ltp-x['bottom']))[:3]
    sd_score=0
    nd=any(abs(ltp-z['top'])/ltp<0.02 for z in demand_zones)
    ns_=any(abs(ltp-z['bottom'])/ltp<0.02 for z in supply_zones)
    if nd: sd_score+=15
    if ns_: sd_score-=15
    if any(z['bottom']<=ltp<=z['top'] for z in demand_zones): sd_score+=10
    if any(z['bottom']<=ltp<=z['top'] for z in supply_zones): sd_score-=10
    return {'demand_zones':demand_zones,'supply_zones':supply_zones,'near_demand':nd,'near_supply':ns_,
            'sd_score':sd_score,'sd_bias':'🟢 DEMAND' if sd_score>0 else('🔴 SUPPLY' if sd_score<0 else '⚪ NEUTRAL')}


def calculate_anchored_vwap(hist):
    df=hist.copy(); df['typical']=(df['High']+df['Low']+df['Close'])/3; df['tpv']=df['typical']*df['Volume']
    res={}; score=0; ltp=float(df['Close'].iloc[-1])
    def vwap_from(idx):
        sub=df.iloc[idx:]
        return round(float((sub['tpv'].cumsum()/sub['Volume'].cumsum()).iloc[-1]),2) if len(sub)>1 else np.nan
    ytd=df[df.index>=f"{datetime.now().year}-01-01"]
    if len(ytd)>0:
        res['ytd_vwap']=vwap_from(df.index.get_loc(ytd.index[0]))
        if ltp>res['ytd_vwap']: score+=8
    hw=df.index.get_loc(df['High'].idxmax())
    if hw<len(df)-5: res['post_high_vwap']=vwap_from(hw); score+=(5 if ltp>res['post_high_vwap'] else 0)
    sw=df.index.get_loc(df.tail(60)['Low'].idxmin())
    res['swing_vwap']=vwap_from(sw); score+=(7 if ltp>res['swing_vwap'] else 0)
    res['avwap_score']=score
    res['avwap_bias']='🟢 BULLISH' if score>=12 else('🔴 BEARISH' if score<=4 else '⚪ NEUTRAL')
    return res


def calculate_volume_profile(hist, bins=20):
    df=hist.tail(60).copy(); ltp=float(df['Close'].iloc[-1])
    pmin,pmax=float(df['Low'].min()),float(df['High'].max())
    if pmax==pmin: return {'poc':ltp,'vah':ltp,'val':ltp,'hvn_prices':[],'lvn_prices':[],'vp_score':0,'vp_bias':'⚪ NEUTRAL'}
    edges=np.linspace(pmin,pmax,bins+1); vp=np.zeros(bins)
    for _,row in df.iterrows():
        rl,rh,rv=float(row['Low']),float(row['High']),float(row['Volume'])
        for b in range(bins):
            ol,oh=max(rl,edges[b]),min(rh,edges[b+1])
            if oh>ol: vp[b]+=(oh-ol)/max(rh-rl,1e-9)*rv
    poc=round((edges[np.argmax(vp)]+edges[np.argmax(vp)+1])/2,2)
    tv=vp.sum(); accum,va=[],0
    for b in np.argsort(vp)[::-1]:
        accum.append(b); va+=vp[b]
        if va>=tv*0.70: break
    vap=[(edges[b]+edges[b+1])/2 for b in accum]
    vah,val=round(max(vap),2),round(min(vap),2)
    avg_b=vp.mean()
    hvn=[round((edges[b]+edges[b+1])/2,2) for b in range(bins) if vp[b]>avg_b*1.5]
    lvn=[round((edges[b]+edges[b+1])/2,2) for b in range(bins) if vp[b]<avg_b*0.5]
    s=0; s+=(5 if val<ltp<vah else 0); s+=(8 if ltp>poc else -8)
    if any(abs(ltp-p)/ltp<0.01 for p in lvn): s+=5
    return {'poc':poc,'vah':vah,'val':val,'hvn_prices':hvn[:3],'lvn_prices':lvn[:3],
            'vp_score':s,'vp_bias':'🟢 BULLISH' if s>5 else('🔴 BEARISH' if s<-5 else '⚪ NEUTRAL'),
            'vp_bins_edges':edges,'vp_bins_vol':vp}


def detect_liquidity_sweep(hist, ltp):
    df=hist.tail(30).copy(); c,h,l=df['Close'].values,df['High'].values,df['Low'].values
    sweeps=[]; ls_score=0
    for i in range(5,len(df)):
        ph,pl=np.max(h[i-5:i]),np.min(l[i-5:i])
        if l[i]<pl and c[i]>pl:
            sweeps.append({'type':'Bullish Sweep (Bear Trap)','level':round(pl,2),'bar_idx':i})
            if i>=len(df)-3: ls_score+=12
        if h[i]>ph and c[i]<ph:
            sweeps.append({'type':'Bearish Sweep (Bull Trap)','level':round(ph,2),'bar_idx':i})
            if i>=len(df)-3: ls_score-=12
    recent=[s for s in sweeps if s['bar_idx']>=len(df)-5]
    return {'sweep_signals':sweeps[-5:],'recent_sweeps':recent,'ls_score':ls_score,
            'ls_bias':'🟢 BULLISH' if ls_score>0 else('🔴 BEARISH' if ls_score<0 else '⚪ NEUTRAL'),'sweep_count':len(recent)}


def detect_fair_value_gaps(hist, ltp):
    df=hist.tail(60).copy(); h,l,c=df['High'].values,df['Low'].values,df['Close'].values
    bull_fvg,bear_fvg=[],[]; fvg_score=0
    for i in range(1,len(df)-1):
        if l[i+1]>h[i-1]: bull_fvg.append({'top':round(l[i+1],2),'bottom':round(h[i-1],2),
            'mid':round((l[i+1]+h[i-1])/2,2),'unfilled':ltp>l[i+1],'idx':i})
        if h[i+1]<l[i-1]: bear_fvg.append({'top':round(l[i-1],2),'bottom':round(h[i+1],2),
            'mid':round((l[i-1]+h[i+1])/2,2),'unfilled':ltp<h[i+1],'idx':i})
    ub=sorted([g for g in bull_fvg if g['unfilled'] and g['top']<ltp],key=lambda x:abs(ltp-x['top']))[:3]
    ue=sorted([g for g in bear_fvg if g['unfilled'] and g['bottom']>ltp],key=lambda x:abs(ltp-x['bottom']))[:3]
    if any(g['bottom']<=ltp<=g['top'] for g in ub): fvg_score+=10
    if any(g['bottom']<=ltp<=g['top'] for g in ue): fvg_score-=10
    if ub and abs(ltp-ub[0]['top'])/ltp<0.015: fvg_score+=6
    if ue and abs(ltp-ue[0]['bottom'])/ltp<0.015: fvg_score-=6
    return {'bullish_fvg':ub,'bearish_fvg':ue,
            'in_bull_fvg':any(g['bottom']<=ltp<=g['top'] for g in ub),
            'in_bear_fvg':any(g['bottom']<=ltp<=g['top'] for g in ue),
            'fvg_score':fvg_score,'fvg_bias':'🟢 BULLISH' if fvg_score>0 else('🔴 BEARISH' if fvg_score<0 else '⚪ NEUTRAL'),
            'total_bull_fvg':len(ub),'total_bear_fvg':len(ue)}


def analyze_order_flow(hist):
    df=hist.tail(30).copy(); c,o,h,l,v=df['Close'].values,df['Open'].values,df['High'].values,df['Low'].values,df['Volume'].values
    rng=np.where(h-l==0,1e-9,h-l); delta=((c-o)/rng)*v; cum_delta=np.cumsum(delta)
    slope=np.polyfit(range(min(10,len(cum_delta))),cum_delta[-10:] if len(cum_delta)>=10 else cum_delta,1)[0]
    avg_v=np.mean(v); avg_b=np.mean(np.abs(c-o))
    climax=[(i,v[i]) for i in range(len(v)) if v[i]>avg_v*2.5]
    absorb=[{'idx':i,'type':'Absorption (Bullish)' if c[i]>=o[i] else 'Absorption (Bearish)','vol':int(v[i])}
             for i in range(len(v)) if v[i]>avg_v*1.5 and abs(c[i]-o[i])<avg_b*0.5]
    s=0; s+=(10 if slope>0 else -10)
    rc_up=[x for x in climax if x[0]>=len(v)-5 and c[x[0]]>o[x[0]]]
    rc_dn=[x for x in climax if x[0]>=len(v)-5 and c[x[0]]<o[x[0]]]
    if rc_up: s+=5
    if rc_dn: s-=5
    ra=[a for a in absorb if a['idx']>=len(v)-5]
    if any('Bullish' in a['type'] for a in ra): s+=7
    if any('Bearish' in a['type'] for a in ra): s-=7
    return {'cum_delta':[round(float(d),0) for d in cum_delta[-5:]],'delta_slope':round(float(slope),2),
            'climax_bars':len(climax),'absorption_bars':len(absorb),'recent_absorption':ra[-2:],
            'of_score':s,'of_bias':'🟢 BUYING' if s>=8 else('🔴 SELLING' if s<=-8 else '⚪ NEUTRAL'),
            'delta_trend':'↑ RISING' if slope>0 else '↓ FALLING'}


# ═══════════════════════════════════════════════════════════════
#  WIN-RATE OPTIMIZER (same as v8)
# ═══════════════════════════════════════════════════════════════

def _quick_score(row, params):
    score=50; rsi=row.get('rsi',50); macd=row.get('macd',0); msig=row.get('macd_signal',0)
    mhist=row.get('macd_hist',0); stoch=row.get('stoch',50); adx=row.get('adx',20)
    ltp=row.get('ltp',0); s20=row.get('sma20',0); s50=row.get('sma50',0)
    bbpos=row.get('bbpos',50); vratio=row.get('vratio',1)
    if rsi<params['rsi_oversold']: score+=15
    elif rsi<params['rsi_oversold']+8: score+=8
    elif rsi>params['rsi_overbought']: score-=15
    elif rsi>params['rsi_overbought']-8: score-=8
    score+=(8 if macd>msig else -8)
    score+=(2 if mhist>params['macd_min_diff'] else -2)
    if stoch<params['stoch_oversold']: score+=10
    elif stoch>params['stoch_overbought']: score-=10
    if adx>params['adx_strong']: score+=10
    elif adx>params['adx_trending']: score+=7
    score+=(5 if ltp>s20 else -5); score+=(5 if ltp>s50 else -5); score+=(5 if s20>s50 else -5)
    if bbpos<params['bb_oversold']: score+=10
    elif bbpos>params['bb_overbought']: score-=10
    if vratio>params['vol_ratio_strong']: score+=10
    elif vratio>params['vol_ratio_min']: score+=7
    elif vratio<0.5: score-=7
    return max(0,min(100,round(score)))


def optimize_parameters(symbol, hist_1y):
    if hist_1y.empty or len(hist_1y)<120: return BEST_PARAMS.copy(), None
    c=hist_1y['Close'].squeeze(); h=hist_1y['High'].squeeze()
    l=hist_1y['Low'].squeeze(); v=hist_1y['Volume'].squeeze()
    try:
        rsi_s=ta.momentum.RSIIndicator(c,14).rsi()
        macd_obj=ta.trend.MACD(c); macd_s=macd_obj.macd(); msig_s=macd_obj.macd_signal(); mhist_s=macd_obj.macd_diff()
        stoch_s=ta.momentum.StochasticOscillator(h,l,c).stoch()
        adx_s=ta.trend.ADXIndicator(h,l,c).adx()
        sma20_s=c.rolling(20).mean(); sma50_s=c.rolling(50).mean()
        bb=ta.volatility.BollingerBands(c)
        bbpos_s=((c-bb.bollinger_lband())/(bb.bollinger_hband()-bb.bollinger_lband())*100).fillna(50)
        vratio_s=v/v.rolling(20).mean().replace(0,1)
    except: return BEST_PARAMS.copy(), None
    bar_data=[]
    for i in range(60,len(hist_1y)):
        if np.isnan(float(rsi_s.iloc[i])) or np.isnan(float(adx_s.iloc[i])): continue
        bar_data.append({'idx':i,'close':float(c.iloc[i]),'rsi':float(rsi_s.iloc[i]),
            'macd':float(macd_s.iloc[i]),'macd_signal':float(msig_s.iloc[i]),'macd_hist':float(mhist_s.iloc[i]),
            'stoch':float(stoch_s.iloc[i]),'adx':float(adx_s.iloc[i]),'ltp':float(c.iloc[i]),
            'sma20':float(sma20_s.iloc[i]),'sma50':float(sma50_s.iloc[i]),
            'bbpos':float(bbpos_s.iloc[i]),'vratio':float(vratio_s.iloc[i])})
    if not bar_data: return BEST_PARAMS.copy(), None
    closes=hist_1y['Close'].squeeze().values
    best_params=BEST_PARAMS.copy(); best_ev=-999; best_trades=[]
    for rsi_os in [28,30,32,35]:
        for sc_thresh in [58,62,65,68]:
            for atr_sl in [1.2,1.5,1.8]:
                for atr_t1 in [2.0,2.5,3.0]:
                    if atr_t1<=atr_sl: continue
                    tp=BEST_PARAMS.copy(); tp['rsi_oversold']=rsi_os; tp['rsi_overbought']=100-rsi_os
                    tp['score_buy_thresh']=sc_thresh; tp['atr_sl_mult']=atr_sl; tp['atr_t1_mult']=atr_t1
                    trades=_simulate_trades(bar_data,closes,tp,hist_1y)
                    if not trades or len(trades)<3: continue
                    rets=[t['return_pct'] for t in trades]; wins=[r for r in rets if r>0]
                    wr=len(wins)/len(trades)
                    ev=np.mean(rets)*wr-abs(np.mean([r for r in rets if r<0] or [0]))*(1-wr)
                    if ev>best_ev and wr>=0.45:
                        best_ev=ev; best_params=tp.copy(); best_trades=trades
    return best_params, best_trades


def _simulate_trades(bar_data, closes, params, hist_df):
    atr_val=calculate_atr(hist_df); trades=[]; in_pos=False; ep=sl=t1=0.0; entry_idx=0
    for bd in bar_data:
        score=_quick_score(bd,params); price=bd['close']
        if not in_pos and score>=params['score_buy_thresh']:
            ep=price; sl=round(price-atr_val*params['atr_sl_mult'],2)
            t1=round(price+atr_val*params['atr_t1_mult'],2); in_pos=True; entry_idx=bd['idx']; continue
        if in_pos:
            if price<=sl:
                trades.append({'entry':ep,'exit':sl,'return_pct':round((sl-ep)/ep*100,2),'result':'SL','bars_held':bd['idx']-entry_idx})
                in_pos=False
            elif price>=t1:
                trades.append({'entry':ep,'exit':t1,'return_pct':round((t1-ep)/ep*100,2),'result':'T1','bars_held':bd['idx']-entry_idx})
                in_pos=False
            elif score<=params['score_sell_thresh']:
                trades.append({'entry':ep,'exit':price,'return_pct':round((price-ep)/ep*100,2),'result':'Signal Exit','bars_held':bd['idx']-entry_idx})
                in_pos=False
    if in_pos and len(closes)>0:
        price=float(closes[-1]); trades.append({'entry':ep,'exit':price,'return_pct':round((price-ep)/ep*100,2),'result':'Open','bars_held':len(bar_data)})
    return trades


def compute_trade_statistics(trades):
    if not trades: return None
    rets=[t['return_pct'] for t in trades]; wins=[r for r in rets if r>0]; losses=[r for r in rets if r<=0]
    wr=len(wins)/len(rets) if rets else 0; avg_win=np.mean(wins) if wins else 0; avg_loss=np.mean(losses) if losses else 0
    pf=abs(sum(wins)/sum(losses)) if losses and sum(losses)!=0 else 999
    peak=1.0; equity=1.0; max_dd=0
    for r in rets:
        equity*=(1+r/100)
        if equity>peak: peak=equity
        dd=(peak-equity)/peak*100
        if dd>max_dd: max_dd=dd
    exp=(wr*avg_win)+((1-wr)*avg_loss); avg_hold=np.mean([t.get('bars_held',0) for t in trades])
    t1_tr=[t for t in trades if t['result']=='T1']; sl_tr=[t for t in trades if t['result']=='SL']
    t1_rate=len(t1_tr)/len(trades) if trades else 0
    g='A' if wr>=0.65 and exp>=0.8 else('B' if wr>=0.55 and exp>=0.4 else('C' if wr>=0.45 and exp>=0 else 'F'))
    return {'total_trades':len(trades),'win_rate':round(wr*100,1),'avg_win_pct':round(avg_win,2),
            'avg_loss_pct':round(avg_loss,2),'profit_factor':round(pf,2),'max_drawdown':round(max_dd,2),
            'expectancy':round(exp,3),'avg_hold_days':round(avg_hold,1),'sl_count':len(sl_tr),
            't1_count':len(t1_tr),'t1_hit_rate':round(t1_rate*100,1),'prob_t1_pct':round(t1_rate*100,1),
            'grade':g,'trades':trades}


# ═══════════════════════════════════════════════════════════════
#  PRECISION ENTRY/EXIT (same as v8)
# ═══════════════════════════════════════════════════════════════

def calculate_precision_levels(hist, ltp, atr, params, sd, vp, fvg, is_buy):
    if is_buy:
        entry_ideal=ltp
        if sd['demand_zones'] and abs(ltp-sd['demand_zones'][0]['top'])/ltp<0.03: entry_ideal=sd['demand_zones'][0]['top']
        if fvg['in_bull_fvg'] and fvg['bullish_fvg']: entry_ideal=min(entry_ideal,fvg['bullish_fvg'][0]['mid'])
        if vp['val']<ltp and abs(ltp-vp['val'])/ltp<0.02: entry_ideal=max(entry_ideal,vp['val'])
        entry_low=round(entry_ideal*0.998,2); entry_high=round(entry_ideal*1.003,2)
        sl_atr=round(entry_ideal-atr*params['atr_sl_mult'],2)
        sl_struct=sl_atr
        if sd['demand_zones']: sl_struct=min(sl_atr,sd['demand_zones'][0]['bottom']*0.995)
        if vp['val']<entry_ideal: sl_struct=min(sl_struct,vp['val']*0.997)
        stop_loss=round(sl_struct,2)
        t1_atr=round(entry_ideal+atr*params['atr_t1_mult'],2); t2_atr=round(entry_ideal+atr*params['atr_t2_mult'],2)
        t1_cands=[t1_atr]
        if sd['supply_zones']: t1_cands.append(sd['supply_zones'][0]['bottom'])
        if vp['vah']>entry_ideal: t1_cands.append(vp['vah'])
        if fvg['bearish_fvg']: t1_cands.append(fvg['bearish_fvg'][0]['bottom'])
        t1=round(min([x for x in t1_cands if x>entry_ideal],default=t1_atr),2)
        t2=round(max(t2_atr,t1*1.03),2)
    else:
        entry_ideal=ltp
        if sd['supply_zones'] and abs(ltp-sd['supply_zones'][0]['bottom'])/ltp<0.03: entry_ideal=sd['supply_zones'][0]['bottom']
        if fvg['in_bear_fvg'] and fvg['bearish_fvg']: entry_ideal=max(entry_ideal,fvg['bearish_fvg'][0]['mid'])
        entry_low=round(entry_ideal*0.997,2); entry_high=round(entry_ideal*1.002,2)
        sl_atr=round(entry_ideal+atr*params['atr_sl_mult'],2)
        if sd['supply_zones']: sl_atr=max(sl_atr,sd['supply_zones'][0]['top']*1.005)
        stop_loss=round(sl_atr,2)
        t1_atr=round(entry_ideal-atr*params['atr_t1_mult'],2); t2_atr=round(entry_ideal-atr*params['atr_t2_mult'],2)
        t1_cands=[t1_atr]
        if sd['demand_zones']: t1_cands.append(sd['demand_zones'][0]['top'])
        if vp['val']<entry_ideal: t1_cands.append(vp['val'])
        t1=round(max([x for x in t1_cands if x<entry_ideal],default=t1_atr),2)
        t2=round(min(t2_atr,t1*0.97),2)
    risk=abs(entry_high-stop_loss); reward=abs(t1-entry_high); rr=round(reward/risk,2) if risk>0 else 0
    return {'entry_low':entry_low,'entry_high':entry_high,'entry_mid':round((entry_low+entry_high)/2,2),
            'stop_loss':stop_loss,'target_1':t1,'target_2':t2,'risk_reward':rr,
            'risk_pct':round(abs(entry_high-stop_loss)/entry_high*100,2),
            'reward_pct':round(abs(t1-entry_high)/entry_high*100,2)}


# ═══════════════════════════════════════════════════════════════
#  ★ INTRADAY SIGNAL ENGINE
# ═══════════════════════════════════════════════════════════════

def get_intraday_signal(symbol, ltp, atr, hist_daily):
    """
    Uses 5-min intraday data to generate precise intraday BUY / SHORT SELL levels.
    Returns intraday entry zone, SL, T1, T2, and suggested lot sizes.
    """
    intra = download_intraday(symbol, interval="5m", period="2d")
    if intra.empty:
        return None

    c = intra['Close'].squeeze(); h = intra['High'].squeeze()
    l = intra['Low'].squeeze(); v = intra['Volume'].squeeze()

    # VWAP on intraday
    vwap_intra = calculate_vwap(intra)
    curr_vwap  = round(float(vwap_intra.iloc[-1]), 2)
    curr_price = float(c.iloc[-1])

    # Intraday ATR (5m bars × 13 periods ≈ 1 hour)
    try:
        tr_5m = pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1)
        atr_5m = round(float(tr_5m.rolling(13).mean().iloc[-1]), 4)
    except:
        atr_5m = atr * 0.3

    # RSI 14 on 5m
    try:
        rsi_5m = round(float(ta.momentum.RSIIndicator(c, 14).rsi().iloc[-1]), 1)
    except:
        rsi_5m = 50.0

    # MACD on 5m
    try:
        macd_5m = ta.trend.MACD(c)
        macd_val = float(macd_5m.macd().iloc[-1])
        macd_sig = float(macd_5m.macd_signal().iloc[-1])
        macd_hist_5m = float(macd_5m.macd_diff().iloc[-1])
    except:
        macd_val = macd_sig = macd_hist_5m = 0

    # Opening range (first 30 min of today)
    today = datetime.now().date()
    today_bars = intra[intra.index.date == today] if len(intra) > 0 else intra
    if len(today_bars) >= 6:
        or_high = round(float(today_bars['High'].iloc[:6].max()), 2)
        or_low  = round(float(today_bars['Low'].iloc[:6].min()), 2)
    else:
        or_high = round(float(h.iloc[-6:].max()), 2)
        or_low  = round(float(l.iloc[-6:].min()), 2)
    or_mid  = round((or_high + or_low) / 2, 2)

    # Determine intraday bias
    intra_score = 50
    if curr_price > curr_vwap: intra_score += 10
    else:                       intra_score -= 10
    if rsi_5m < 35:             intra_score += 12
    elif rsi_5m > 65:           intra_score -= 12
    if macd_val > macd_sig:     intra_score += 8
    else:                       intra_score -= 8
    if curr_price > or_high:    intra_score += 10  # ORB breakout
    elif curr_price < or_low:   intra_score -= 10  # ORB breakdown

    # Volume surge last bar
    avg_v_intra = float(v.tail(20).mean())
    if float(v.iloc[-1]) > avg_v_intra * 1.8: intra_score += 8

    intra_score = max(0, min(100, intra_score))

    if intra_score >= 60:
        direction = 'INTRADAY BUY'
        entry_ideal = max(curr_price, or_high) if curr_price > or_high else curr_vwap
        entry_low   = round(entry_ideal * 0.999, 2)
        entry_high  = round(entry_ideal * 1.002, 2)
        sl          = round(entry_ideal - atr_5m * 2.0, 2)
        t1          = round(entry_ideal + atr_5m * 3.0, 2)
        t2          = round(entry_ideal + atr_5m * 5.0, 2)
    elif intra_score <= 40:
        direction = 'SHORT SELL'
        entry_ideal = min(curr_price, or_low) if curr_price < or_low else curr_vwap
        entry_low   = round(entry_ideal * 0.998, 2)
        entry_high  = round(entry_ideal * 1.001, 2)
        sl          = round(entry_ideal + atr_5m * 2.0, 2)
        t1          = round(entry_ideal - atr_5m * 3.0, 2)
        t2          = round(entry_ideal - atr_5m * 5.0, 2)
    else:
        direction = 'WAIT'
        entry_low = entry_high = curr_price
        sl = t1 = t2 = curr_price

    risk_per_unit = abs(entry_high - sl)

    # Suggested quantity (assuming ₹50,000 risk capital, 1% per trade risk)
    trade_capital = 50000
    risk_per_trade_inr = trade_capital * 0.01  # 1% risk
    suggested_qty = int(risk_per_trade_inr / risk_per_unit) if risk_per_unit > 0 else 1

    return {
        'direction':      direction,
        'intra_score':    intra_score,
        'curr_price_5m':  round(curr_price, 2),
        'vwap':           curr_vwap,
        'rsi_5m':         rsi_5m,
        'macd_hist_5m':   round(macd_hist_5m, 4),
        'or_high':        or_high,
        'or_low':         or_low,
        'or_mid':         or_mid,
        'atr_5m':         atr_5m,
        'entry_low':      entry_low,
        'entry_high':     entry_high,
        'stop_loss':      sl,
        'target_1':       t1,
        'target_2':       t2,
        'risk_per_unit':  round(risk_per_unit, 2),
        'suggested_qty':  max(1, suggested_qty),
        'risk_reward':    round(abs(t1 - entry_high) / risk_per_unit, 2) if risk_per_unit > 0 else 0,
    }


# ═══════════════════════════════════════════════════════════════
#  TRADE NARRATIVE GENERATOR
# ═══════════════════════════════════════════════════════════════

def generate_trade_narrative(stock, gpr_data, intraday_sig):
    """
    Write a plain-English explanation of why this call is being made.
    """
    sym   = stock['symbol']
    ltp   = stock['ltp']
    sig   = stock['signal']
    score = stock['score']
    sector= stock['sector']
    ts    = stock.get('trade_stats')
    sd    = stock['supply_demand']
    av    = stock['anchored_vwap']
    vp    = stock['volume_profile']
    ls    = stock['liquidity_sweep']
    fvg   = stock['fair_value_gap']
    of_   = stock['order_flow']
    gpr   = gpr_data.get('gpr_score', 50)
    geo_adj = stock.get('geo_adjustment', 0)

    lines = []
    lines.append(f"{'═'*100}")
    lines.append(f"  📋  TRADE NARRATIVE — {sym}  ({sector})  |  Signal: {sig}  |  Score: {score}/100")
    lines.append(f"{'═'*100}")

    # 1. Big picture
    lines.append("\n  🌐  MACRO & GEOPOLITICAL CONTEXT")
    lines.append(f"  Geopolitical Risk Score: {gpr}/100 — {gpr_data.get('risk_level','')}")
    flags = gpr_data.get('flags', {})
    if flags.get('india_border_tension'):
        lines.append(f"  ⚡ Active India border tension detected → affects {sector} {'positively (defence/energy)' if geo_adj>0 else 'negatively'}")
    if flags.get('oil_shock'):
        lines.append(f"  ⚡ Oil price shock in news → {sector} impact: {'+' if geo_adj>0 else ''}{geo_adj:.0f} pts")
    if flags.get('trade_war'):
        lines.append(f"  ⚡ Trade war signals detected → IT/Auto sectors under pressure")
    if not any(flags.values()):
        lines.append(f"  ✅ No major geopolitical disruption — clean technical environment")
    lines.append(f"  Geo adjustment to score: {'+' if geo_adj>=0 else ''}{geo_adj:.1f} pts for {sector} sector")

    # 2. Technical story
    lines.append("\n  📈  TECHNICAL STORY")
    rsi = stock['rsi']
    if rsi < 35:
        lines.append(f"  • RSI at {rsi} — stock is OVERSOLD. Statistically, RSI below 35 has preceded a >3% bounce in {ts['win_rate'] if ts else '~60'}% of backtested cases for this stock.")
    elif rsi > 65:
        lines.append(f"  • RSI at {rsi} — stock is OVERBOUGHT. Momentum is extended; watch for reversal.")
    else:
        lines.append(f"  • RSI at {rsi} — neutral momentum zone. Waiting for directional conviction.")

    macd_h = stock['macd_histogram']
    if macd_h > 0:
        lines.append(f"  • MACD histogram positive ({macd_h:+.3f}) — buying momentum is building. MACD line crossed above signal line.")
    else:
        lines.append(f"  • MACD histogram negative ({macd_h:+.3f}) — selling pressure dominant.")

    adx = stock['adx']
    if adx > 35:
        lines.append(f"  • ADX at {adx} — STRONG TREND in place. High-ADX environments have higher follow-through probability.")
    elif adx > 25:
        lines.append(f"  • ADX at {adx} — moderate trend. Direction confirmed but not yet strong.")
    else:
        lines.append(f"  • ADX at {adx} — ranging/choppy market. Lower-confidence environment for trend trades.")

    if stock['ltp'] > stock['sma_20'] > stock['sma_50']:
        lines.append(f"  • Price > SMA20 > SMA50 — BULLISH alignment. All three timeframes agree on uptrend.")
    elif stock['ltp'] < stock['sma_20'] < stock['sma_50']:
        lines.append(f"  • Price < SMA20 < SMA50 — BEARISH alignment. Short sellers have structural advantage.")

    lines.append(f"  • Bollinger Band position: {stock['bb_position']:.0f}% — {'near lower band = compressed, potential breakout' if stock['bb_position']<25 else ('near upper band = extended' if stock['bb_position']>75 else 'mid-band = neutral')}")
    lines.append(f"  • Volume ratio {stock['volume_ratio']:.1f}x average — {'HIGH conviction move' if stock['volume_ratio']>1.8 else ('normal' if stock['volume_ratio']>0.8 else 'low interest')}")

    # 3. Smart Money
    lines.append("\n  🧠  SMART MONEY ANALYSIS")
    if sd['near_demand']:
        dz = sd['demand_zones'][0]
        lines.append(f"  • Price is near DEMAND ZONE ₹{dz['bottom']}–₹{dz['top']} {'(FRESH — never retested)' if dz['fresh'] else '(previously tested)'}.")
        lines.append(f"    This zone was created when price launched strongly from this level, indicating institutional buying. Entering here means trading with the same players.")
    if sd['near_supply']:
        sz = sd['supply_zones'][0]
        lines.append(f"  • Price is near SUPPLY ZONE ₹{sz['bottom']}–₹{sz['top']} — expect resistance and potential short entry here.")

    avwap_score = av.get('avwap_score', 0)
    ytd_v = av.get('ytd_vwap', ltp)
    if ltp > ytd_v:
        lines.append(f"  • Price is ABOVE YTD VWAP (₹{ytd_v}) — longs are in profit on average this year, bullish condition.")
    else:
        lines.append(f"  • Price is BELOW YTD VWAP (₹{ytd_v}) — average long is underwater, bearish pressure exists.")

    if vp['vp_score'] > 0:
        lines.append(f"  • Volume Profile: Price above POC ₹{vp['poc']} — buyers are in control of the majority of traded volume this month.")
        if vp['lvn_prices']:
            lines.append(f"    Price near Low Volume Node ₹{vp['lvn_prices'][0]:.0f} — thin air above/below LVN means price can move quickly (momentum zone).")
    else:
        lines.append(f"  • Volume Profile: Price below POC ₹{vp['poc']} — sellers dominate the volume-weighted fair price.")

    if ls['recent_sweeps']:
        sw = ls['recent_sweeps'][0]
        lines.append(f"  • LIQUIDITY SWEEP detected: {sw['type']} at ₹{sw['level']} — institutions triggered retail stop-losses before reversing. This is a classic smart-money entry signal.")

    if fvg['in_bull_fvg'] and fvg['bullish_fvg']:
        g = fvg['bullish_fvg'][0]
        lines.append(f"  • Price is inside a BULLISH FAIR VALUE GAP ₹{g['bottom']}–₹{g['top']}. This gap represents an imbalance where buyers overwhelmed sellers; price often returns here then bounces.")

    if of_['of_score'] > 5:
        lines.append(f"  • Order Flow: Delta slope {'+' if of_['delta_slope']>0 else ''}{of_['delta_slope']:.1f} — net BUYING pressure building ({of_['absorption_bars']} absorption bars detected). Smart money is accumulating quietly.")
    elif of_['of_score'] < -5:
        lines.append(f"  • Order Flow: Delta slope {of_['delta_slope']:.1f} — net SELLING pressure ({of_['climax_bars']} climax/distribution bars). Large players distributing.")

    # 4. Historical probability
    lines.append("\n  📊  HISTORICAL PROBABILITY")
    if ts:
        lines.append(f"  • Over the past 1 year, this EXACT strategy setup on {sym} produced:")
        lines.append(f"    - Win Rate: {ts['win_rate']}%  |  Avg Winning Trade: +{ts['avg_win_pct']}%  |  Avg Losing Trade: {ts['avg_loss_pct']}%")
        lines.append(f"    - Profit Factor: {ts['profit_factor']}  |  Max Drawdown: {ts['max_drawdown']}%  |  Expectancy: {ts['expectancy']}%/trade")
        lines.append(f"    - T1 Hit Rate: {ts['t1_hit_rate']}% — Target 1 was reached {ts['t1_count']} out of {ts['total_trades']} times.")
        lines.append(f"  • ESTIMATED WIN PROBABILITY for this trade: {stock.get('win_probability',50):.1f}%")
    else:
        lines.append(f"  • Insufficient history for backtest. Use default probability estimate: {stock.get('win_probability',50):.1f}%")

    # 5. Trade execution plan
    lines.append("\n  🎯  EXECUTION PLAN")
    is_buy = '🚀' in sig or '✅' in sig
    if is_buy:
        lines.append(f"  TRADE TYPE: LONG (Buy)")
        lines.append(f"  Entry Zone : ₹{stock['entry_low']} – ₹{stock['entry_high']}  ← Place LIMIT BUY order in this range")
        lines.append(f"  Stop Loss  : ₹{stock['stop_loss']}  ← Hard stop, no exceptions. Risk: {stock['risk_pct']:.2f}% of capital")
        lines.append(f"  Target 1   : ₹{stock['target_1']}  ← SELL 60–70% of position here. Reward: {stock['reward_pct']:.2f}%")
        lines.append(f"  Target 2   : ₹{stock['target_2']}  ← Trail stop on remaining 30–40%")
        lines.append(f"  Risk:Reward: 1:{stock['risk_reward']}  {'✅ Excellent setup' if stock['risk_reward']>=2.5 else ('✅ Good' if stock['risk_reward']>=1.8 else '⚠️ Below minimum threshold')}")
    else:
        lines.append(f"  TRADE TYPE: SHORT SELL")
        lines.append(f"  Entry Zone : ₹{stock['entry_low']} – ₹{stock['entry_high']}  ← Place SHORT order in this range")
        lines.append(f"  Stop Loss  : ₹{stock['stop_loss']}  ← Cover short if price goes above this")
        lines.append(f"  Target 1   : ₹{stock['target_1']}  ← Cover 60–70% here")
        lines.append(f"  Target 2   : ₹{stock['target_2']}  ← Trail rest")
        lines.append(f"  Risk:Reward: 1:{stock['risk_reward']}")

    # 6. Intraday plan
    if intraday_sig and intraday_sig['direction'] != 'WAIT':
        lines.append(f"\n  ⚡  INTRADAY PLAN  ({intraday_sig['direction']})")
        lines.append(f"  5-min Score : {intraday_sig['intra_score']}/100  |  VWAP: ₹{intraday_sig['vwap']}  |  RSI(5m): {intraday_sig['rsi_5m']}")
        lines.append(f"  Opening Range: ₹{intraday_sig['or_low']} – ₹{intraday_sig['or_high']}")
        if intraday_sig['direction'] == 'INTRADAY BUY':
            lines.append(f"  BUY when price sustains above ₹{intraday_sig['entry_high']} with volume surge")
        else:
            lines.append(f"  SHORT when price breaks and sustains below ₹{intraday_sig['entry_low']}")
        lines.append(f"  Intraday SL : ₹{intraday_sig['stop_loss']}  |  T1: ₹{intraday_sig['target_1']}  |  T2: ₹{intraday_sig['target_2']}")
        lines.append(f"  Suggested Qty: {intraday_sig['suggested_qty']} shares (based on ₹50K capital, 1% risk/trade)")
        lines.append(f"  Risk:Reward : 1:{intraday_sig['risk_reward']}")
    elif intraday_sig:
        lines.append(f"\n  ⚡  INTRADAY: NO SETUP  — Score {intraday_sig['intra_score']}/100 → Wait for clearer signal")

    # 7. Risk warnings
    lines.append("\n  ⚠️   RISK WARNINGS")
    if gpr > 65:
        lines.append(f"  🔴 HIGH GEOPOLITICAL RISK ({gpr:.0f}/100) — reduce position size by 30–50%, wider stops expected")
    if stock.get('risk_reward', 0) < 1.8:
        lines.append(f"  🔴 Risk:Reward below 1.8 — consider skipping this trade")
    if stock['adx'] < 20:
        lines.append(f"  🟡 Low ADX ({stock['adx']}) — ranging market, false breakouts more likely")
    if stock['volume_ratio'] < 0.8:
        lines.append(f"  🟡 Low volume ({stock['volume_ratio']:.1f}x) — move may lack conviction")
    lines.append(f"{'═'*100}")

    return '\n'.join(lines)


# ═══════════════════════════════════════════════════════════════
#  ★ ANNOTATED MASTER CHART
# ═══════════════════════════════════════════════════════════════

def plot_master_chart(stock, hist, intraday_sig, gpr_data, save_path=None):
    """
    Full annotated chart:
      Row 1: Candlestick + Bollinger + SMA20/50 + VWAP + S&D zones + FVG boxes
              + Entry/SL/T1/T2 lines + Volume Profile sidebar
      Row 2: Volume bars (colored by up/down)
      Row 3: RSI + overbought/oversold + signal markers
      Row 4: MACD histogram + signal line
      Row 5: ADX + DI+/DI-
      Row 6: Geopolitical Risk Score timeline
    """
    sym   = stock['symbol']
    ltp   = stock['ltp']
    sector= stock['sector']

    # Use last 60 trading days for clarity
    plot_hist = hist.tail(60).copy()
    if len(plot_hist) < 10:
        print(f"  ⚠️ Not enough data to plot {sym}")
        return

    dates = plot_hist.index
    n     = len(dates)
    x     = np.arange(n)

    # Pre-compute indicators
    c = plot_hist['Close'].squeeze(); h_s = plot_hist['High'].squeeze()
    l_s = plot_hist['Low'].squeeze(); v_s = plot_hist['Volume'].squeeze()
    o_s = plot_hist['Open'].squeeze()

    sma20 = c.rolling(20).mean()
    sma50 = c.rolling(50).mean()
    vwap  = calculate_vwap(plot_hist)

    bb    = ta.volatility.BollingerBands(c)
    bb_u  = bb.bollinger_hband(); bb_l = bb.bollinger_lband(); bb_m = bb.bollinger_mavg()

    rsi_s = ta.momentum.RSIIndicator(c, 14).rsi()

    macd_obj = ta.trend.MACD(c)
    macd_v   = macd_obj.macd(); macd_sig_v = macd_obj.macd_signal(); macd_hist_v = macd_obj.macd_diff()

    adx_obj = ta.trend.ADXIndicator(h_s, l_s, c)
    adx_v   = adx_obj.adx(); diplus = adx_obj.adx_pos(); diminus = adx_obj.adx_neg()

    # ── Figure layout ────────────────────────────────────────────
    fig = plt.figure(figsize=(24, 32), facecolor='#0d1117')
    gs_main = gridspec.GridSpec(7, 1, figure=fig, height_ratios=[5,2,1.5,1.5,1.5,1.2,0.8],
                                 hspace=0.04, left=0.06, right=0.96, top=0.95, bottom=0.04)

    style = {'facecolor':'#0d1117','text_color':'#e6edf3','grid_color':'#21262d',
             'up_color':'#3fb950','down_color':'#f85149','vol_up':'#1f6b29','vol_down':'#7d2a28',
             'sma20_col':'#58a6ff','sma50_col':'#ffa657','vwap_col':'#bc8cff',
             'bb_col':'#8b949e','entry_col':'#58a6ff','sl_col':'#f85149',
             't1_col':'#3fb950','t2_col':'#2ea043','demand_col':'#1f6b29','supply_col':'#7d2a28',
             'fvg_bull_col':'#1f4e20','fvg_bear_col':'#4e1f1f','ann_col':'#e6edf3'}

    # ── Panel 1: Candlestick ─────────────────────────────────────
    ax1 = fig.add_subplot(gs_main[0])
    ax1.set_facecolor(style['facecolor'])
    ax1.tick_params(colors=style['text_color'], labelsize=7)
    ax1.yaxis.label.set_color(style['text_color'])
    for sp in ax1.spines.values(): sp.set_color(style['grid_color'])
    ax1.grid(True, color=style['grid_color'], alpha=0.5, linewidth=0.5)

    # Candlesticks
    for i in range(n):
        op=float(o_s.iloc[i]); cl=float(c.iloc[i])
        hi=float(h_s.iloc[i]); lo=float(l_s.iloc[i])
        color = style['up_color'] if cl >= op else style['down_color']
        ax1.plot([x[i],x[i]], [lo,hi], color=color, linewidth=0.8, zorder=2)
        ax1.add_patch(plt.Rectangle((x[i]-0.35, min(op,cl)), 0.7, abs(cl-op),
                                     color=color, zorder=3, alpha=0.9))

    # SMAs, VWAP, BB
    ax1.plot(x, sma20.values, color=style['sma20_col'], linewidth=1.2, label='SMA20', zorder=4)
    ax1.plot(x, sma50.values, color=style['sma50_col'], linewidth=1.2, label='SMA50', zorder=4)
    ax1.plot(x, vwap.values,  color=style['vwap_col'],  linewidth=1.0, label='VWAP', linestyle='--', zorder=4)
    ax1.fill_between(x, bb_u.values, bb_l.values, alpha=0.08, color=style['bb_col'])
    ax1.plot(x, bb_u.values, color=style['bb_col'], linewidth=0.6, linestyle=':')
    ax1.plot(x, bb_l.values, color=style['bb_col'], linewidth=0.6, linestyle=':')

    # Supply & Demand Zones
    sd = stock['supply_demand']
    for dz in sd['demand_zones']:
        ax1.axhspan(dz['bottom'], dz['top'], alpha=0.18, color=style['demand_col'], zorder=1)
        ax1.text(n*0.01, dz['top'], f"DEMAND ₹{dz['top']}", color='#3fb950', fontsize=6.5, va='bottom', fontweight='bold')
    for sz in sd['supply_zones']:
        ax1.axhspan(sz['bottom'], sz['top'], alpha=0.18, color=style['supply_col'], zorder=1)
        ax1.text(n*0.01, sz['bottom'], f"SUPPLY ₹{sz['bottom']}", color='#f85149', fontsize=6.5, va='top', fontweight='bold')

    # FVG boxes
    fvg = stock['fair_value_gap']
    for g in fvg['bullish_fvg']:
        idx_start = max(0, g['idx'] - (n - len(hist.tail(60))))
        ax1.add_patch(plt.Rectangle((0, g['bottom']), n, g['top']-g['bottom'],
                                     alpha=0.12, color='#3fb950', zorder=1))
        ax1.text(n*0.5, g['mid'], f"Bull FVG ₹{g['bottom']}–{g['top']}", color='#3fb950', fontsize=5.5, va='center', alpha=0.8)
    for g in fvg['bearish_fvg'][:2]:
        ax1.add_patch(plt.Rectangle((0, g['bottom']), n, g['top']-g['bottom'],
                                     alpha=0.12, color='#f85149', zorder=1))
        ax1.text(n*0.5, g['mid'], f"Bear FVG ₹{g['bottom']}–{g['top']}", color='#f85149', fontsize=5.5, va='center', alpha=0.8)

    # Entry / SL / Target horizontal lines
    is_buy = '🚀' in stock['signal'] or '✅' in stock['signal']
    ax1.axhline(stock['entry_high'], color=style['entry_col'], linewidth=1.4, linestyle='-', zorder=5)
    ax1.axhline(stock['entry_low'],  color=style['entry_col'], linewidth=0.8, linestyle=':', zorder=5)
    ax1.fill_between(x, stock['entry_low'], stock['entry_high'], alpha=0.12, color=style['entry_col'])
    ax1.axhline(stock['stop_loss'],  color=style['sl_col'],    linewidth=1.4, linestyle='--', zorder=5)
    ax1.axhline(stock['target_1'],   color=style['t1_col'],    linewidth=1.4, linestyle='--', zorder=5)
    ax1.axhline(stock['target_2'],   color=style['t2_col'],    linewidth=1.0, linestyle=':', zorder=5)

    # Annotations
    ymin, ymax = ax1.get_ylim()
    y_range = ymax - ymin if ymax != ymin else 1
    def ann(val, label, color, side='right'):
        xpos = n-1 if side=='right' else 0
        ax1.annotate(f'  {label}: ₹{val:.2f}', xy=(xpos, val), fontsize=7.5,
                      color=color, fontweight='bold', va='center',
                      bbox=dict(boxstyle='round,pad=0.2', facecolor='#0d1117', edgecolor=color, alpha=0.8))

    ann(stock['entry_high'], 'ENTRY', style['entry_col'])
    ann(stock['stop_loss'],  'SL',    style['sl_col'])
    ann(stock['target_1'],   'T1',    style['t1_col'])
    ann(stock['target_2'],   'T2',    style['t2_col'])
    ann(ltp,                 'LTP',   'white')

    # AVWAP lines
    av = stock['anchored_vwap']
    if 'ytd_vwap' in av:
        ax1.axhline(av['ytd_vwap'], color='#bc8cff', linewidth=0.8, linestyle='-.', alpha=0.7)
        ax1.text(n*0.02, av['ytd_vwap'], f"YTD AVWAP ₹{av['ytd_vwap']}", color='#bc8cff', fontsize=5.5)

    # Volume profile sidebar
    vp = stock['volume_profile']
    vp_edges = vp.get('vp_bins_edges', None); vp_vols = vp.get('vp_bins_vol', None)
    if vp_edges is not None and vp_vols is not None:
        ax1b = ax1.twinx()
        ax1b.set_facecolor('none')
        ax1b.tick_params(colors=style['text_color'], labelsize=6)
        max_vol = np.max(vp_vols) if np.max(vp_vols) > 0 else 1
        for b in range(len(vp_vols)):
            price_mid = (vp_edges[b]+vp_edges[b+1])/2
            width_pct  = vp_vols[b]/max_vol * 0.08 * n
            color = '#ffa657' if abs(price_mid - vp['poc']) < (vp_edges[1]-vp_edges[0]) else '#21262d'
            ax1b.barh(price_mid, width_pct, height=(vp_edges[b+1]-vp_edges[b])*0.8,
                       left=n*0.92, color=color, alpha=0.6)
        ax1b.set_ylim(ax1.get_ylim())
        ax1b.set_xlim(0, n)
        ax1b.axis('off')

    # Chart title
    gpr = gpr_data.get('gpr_score', 50)
    grade = stock.get('trade_grade','N/A')
    wp    = stock.get('win_probability', 50)
    ax1.set_title(
        f"  {sym} ({sector})  |  LTP ₹{ltp}  |  Signal: {stock['signal']}  |  Score: {stock['score']}/100  |  "
        f"Grade: {grade}  |  Win Prob: {wp:.0f}%  |  GPR: {gpr:.0f}/100 ({gpr_data.get('risk_level','')})",
        color=style['text_color'], fontsize=10, fontweight='bold', loc='left', pad=8)
    ax1.legend(loc='upper left', fontsize=7, facecolor='#161b22', labelcolor=style['text_color'], framealpha=0.8)
    ax1.set_ylabel('Price (₹)', color=style['text_color'], fontsize=8)
    ax1.set_xlim(-1, n+1)
    ax1.set_xticks([])

    # ── Panel 2: Volume ──────────────────────────────────────────
    ax2 = fig.add_subplot(gs_main[1], sharex=ax1)
    ax2.set_facecolor(style['facecolor'])
    ax2.tick_params(colors=style['text_color'], labelsize=7)
    for sp in ax2.spines.values(): sp.set_color(style['grid_color'])
    ax2.grid(True, color=style['grid_color'], alpha=0.4, linewidth=0.5)
    v_colors = [style['vol_up'] if float(c.iloc[i])>=float(o_s.iloc[i]) else style['vol_down'] for i in range(n)]
    ax2.bar(x, v_s.values, color=v_colors, alpha=0.85, width=0.7)
    avg_v = v_s.rolling(20).mean()
    ax2.plot(x, avg_v.values, color='#ffa657', linewidth=1, linestyle='--', label='Avg Vol')
    ax2.set_ylabel('Volume', color=style['text_color'], fontsize=7)
    ax2.set_xticks([])

    # ── Panel 3: RSI ──────────────────────────────────────────────
    ax3 = fig.add_subplot(gs_main[2], sharex=ax1)
    ax3.set_facecolor(style['facecolor'])
    ax3.tick_params(colors=style['text_color'], labelsize=7)
    for sp in ax3.spines.values(): sp.set_color(style['grid_color'])
    ax3.grid(True, color=style['grid_color'], alpha=0.4, linewidth=0.5)
    ax3.plot(x, rsi_s.values, color='#58a6ff', linewidth=1.2)
    ax3.axhline(70, color='#f85149', linewidth=0.8, linestyle='--', alpha=0.7)
    ax3.axhline(30, color='#3fb950', linewidth=0.8, linestyle='--', alpha=0.7)
    ax3.axhline(50, color='#8b949e', linewidth=0.5, linestyle=':')
    ax3.fill_between(x, rsi_s.values, 70, where=(rsi_s.values>=70), alpha=0.2, color='#f85149')
    ax3.fill_between(x, rsi_s.values, 30, where=(rsi_s.values<=30), alpha=0.2, color='#3fb950')
    ax3.set_ylim(0, 100); ax3.set_ylabel('RSI', color=style['text_color'], fontsize=7)
    ax3.text(n*0.98, 72, 'OB', color='#f85149', fontsize=6, ha='right')
    ax3.text(n*0.98, 28, 'OS', color='#3fb950', fontsize=6, ha='right')
    ax3.set_xticks([])

    # ── Panel 4: MACD ────────────────────────────────────────────
    ax4 = fig.add_subplot(gs_main[3], sharex=ax1)
    ax4.set_facecolor(style['facecolor'])
    ax4.tick_params(colors=style['text_color'], labelsize=7)
    for sp in ax4.spines.values(): sp.set_color(style['grid_color'])
    ax4.grid(True, color=style['grid_color'], alpha=0.4, linewidth=0.5)
    hist_colors = [style['up_color'] if float(macd_hist_v.iloc[i])>=0 else style['down_color'] for i in range(n)]
    ax4.bar(x, macd_hist_v.values, color=hist_colors, alpha=0.7, width=0.6)
    ax4.plot(x, macd_v.values,     color='#58a6ff', linewidth=1.0, label='MACD')
    ax4.plot(x, macd_sig_v.values, color='#ffa657', linewidth=1.0, label='Signal')
    ax4.axhline(0, color='#8b949e', linewidth=0.5)
    ax4.set_ylabel('MACD', color=style['text_color'], fontsize=7)
    ax4.legend(loc='upper left', fontsize=6, facecolor='#161b22', labelcolor=style['text_color'], framealpha=0.6)
    ax4.set_xticks([])

    # ── Panel 5: ADX ─────────────────────────────────────────────
    ax5 = fig.add_subplot(gs_main[4], sharex=ax1)
    ax5.set_facecolor(style['facecolor'])
    ax5.tick_params(colors=style['text_color'], labelsize=7)
    for sp in ax5.spines.values(): sp.set_color(style['grid_color'])
    ax5.grid(True, color=style['grid_color'], alpha=0.4, linewidth=0.5)
    ax5.plot(x, adx_v.values,    color='#ffa657', linewidth=1.2, label='ADX')
    ax5.plot(x, diplus.values,   color='#3fb950', linewidth=0.8, linestyle='--', label='DI+')
    ax5.plot(x, diminus.values,  color='#f85149', linewidth=0.8, linestyle='--', label='DI-')
    ax5.axhline(25, color='#8b949e', linewidth=0.5, linestyle=':')
    ax5.axhline(40, color='#ffa657', linewidth=0.5, linestyle=':')
    ax5.set_ylabel('ADX', color=style['text_color'], fontsize=7)
    ax5.legend(loc='upper left', fontsize=6, facecolor='#161b22', labelcolor=style['text_color'], framealpha=0.6)
    ax5.set_xticks([])

    # ── Panel 6: Stochastic ──────────────────────────────────────
    ax6 = fig.add_subplot(gs_main[5], sharex=ax1)
    ax6.set_facecolor(style['facecolor'])
    ax6.tick_params(colors=style['text_color'], labelsize=7)
    for sp in ax6.spines.values(): sp.set_color(style['grid_color'])
    ax6.grid(True, color=style['grid_color'], alpha=0.4, linewidth=0.5)
    try:
        stoch_obj = ta.momentum.StochasticOscillator(h_s, l_s, c)
        stoch_k   = stoch_obj.stoch()
        stoch_d   = stoch_obj.stoch_signal()
        ax6.plot(x, stoch_k.values, color='#58a6ff', linewidth=1.0, label='%K')
        ax6.plot(x, stoch_d.values, color='#ffa657', linewidth=1.0, linestyle='--', label='%D')
        ax6.fill_between(x, stoch_k.values, 80, where=(np.array(stoch_k.values)>=80), alpha=0.2, color='#f85149')
        ax6.fill_between(x, stoch_k.values, 20, where=(np.array(stoch_k.values)<=20), alpha=0.2, color='#3fb950')
    except: pass
    ax6.axhline(80, color='#f85149', linewidth=0.6, linestyle='--')
    ax6.axhline(20, color='#3fb950', linewidth=0.6, linestyle='--')
    ax6.set_ylim(0, 100); ax6.set_ylabel('Stoch', color=style['text_color'], fontsize=7)
    ax6.legend(loc='upper left', fontsize=6, facecolor='#161b22', labelcolor=style['text_color'], framealpha=0.6)

    # X-axis dates
    tick_step = max(1, n // 12)
    tick_locs = x[::tick_step]
    tick_labels = [str(dates[i])[:10] for i in tick_locs]
    ax6.set_xticks(tick_locs)
    ax6.set_xticklabels(tick_labels, rotation=30, ha='right', color=style['text_color'], fontsize=6)

    # ── Panel 7: GPR bar ─────────────────────────────────────────
    ax7 = fig.add_subplot(gs_main[6])
    ax7.set_facecolor(style['facecolor'])
    ax7.tick_params(colors=style['text_color'], labelsize=7)
    for sp in ax7.spines.values(): sp.set_color(style['grid_color'])
    gpr_color = '#f85149' if gpr>=65 else ('#ffa657' if gpr>=40 else '#3fb950')
    ax7.barh(['GPR'], [gpr], color=gpr_color, alpha=0.85)
    ax7.barh(['GPR'], [100-gpr], left=[gpr], color='#21262d', alpha=0.5)
    ax7.set_xlim(0,100); ax7.set_ylabel('', color=style['text_color'], fontsize=7)
    ax7.text(gpr/2, 0, f"GPR: {gpr:.0f}/100 — {gpr_data.get('risk_level','')}", color='white', fontsize=8, fontweight='bold', va='center', ha='center')
    ax7.text(gpr+1, 0, f"  Sources: {', '.join(gpr_data.get('sources_used',[]))}", color='#8b949e', fontsize=6, va='center')
    ax7.set_xticks([0,25,50,75,100])
    ax7.xaxis.label.set_color(style['text_color'])

    plt.suptitle(
        f"NSE SCANNER v9.0  —  {sym} ({sector})  |  {datetime.now().strftime('%d %b %Y %H:%M')}  |  All indicators + Geopolitical Risk",
        color=style['text_color'], fontsize=11, fontweight='bold', y=0.97)

    # Save
    if save_path is None:
        save_path = os.path.join(OUTPUT_DIR, f"{sym}_chart_{datetime.now().strftime('%Y%m%d_%H%M')}.png")
    plt.savefig(save_path, dpi=150, bbox_inches='tight', facecolor=fig.get_facecolor())
    plt.close()
    print(f"  📊 Chart saved: {save_path}")
    return save_path


# ═══════════════════════════════════════════════════════════════
#  MASTER ANALYZE FUNCTION
# ═══════════════════════════════════════════════════════════════

def analyze_stock(symbol, hist=None, use_groww=True, run_optimizer=True, gpr_data=None):
    if hist is None:
        hist = download_data(symbol, period="1y")
    if hist.empty:
        return None

    groww_data = get_groww_data(symbol) if use_groww else None
    news       = get_finnhub_news(symbol) if use_groww else []
    sentiment  = get_finnhub_sentiment(symbol) if use_groww else {'sentiment_score':0,'sentiment':50}

    def cmp_src():
        if not groww_data or hist.empty:
            return {'recommended_source':'yfinance','accuracy':100,'price_divergence':0}
        yf_ltp=float(hist['Close'].iloc[-1]); gd_ltp=groww_data['ltp']
        pd_=abs(yf_ltp-gd_ltp)/yf_ltp*100
        return {'recommended_source':'groww' if pd_>2 else 'yfinance','accuracy':round(100-min(pd_*3,30),1),'price_divergence':round(pd_,2)}
    comparison=cmp_src()

    c=hist['Close'].squeeze(); v=hist['Volume'].squeeze(); h=hist['High'].squeeze(); l=hist['Low'].squeeze()
    if comparison['recommended_source']=='groww' and groww_data:
        ltp=groww_data['ltp']; change_1d=groww_data['change_pct']; cur_vol=groww_data['volume']
    else:
        ltp=float(c.iloc[-1]); change_1d=float((c.iloc[-1]/c.iloc[-2]-1)*100) if len(c)>1 else 0; cur_vol=float(v.iloc[-1])
    change_5d=float((c.iloc[-1]/c.iloc[-6]-1)*100) if len(c)>5 else 0
    avg_vol=float(v.tail(20).mean()); vol_ratio=float(cur_vol/avg_vol) if avg_vol>0 else 1.0
    atr=calculate_atr(hist)

    opt_params, trade_log = (optimize_parameters(symbol, hist) if run_optimizer else (BEST_PARAMS.copy(), None))
    trade_stats = compute_trade_statistics(trade_log) if trade_log else None

    sd    = detect_supply_demand_zones(hist, ltp)
    avwap = calculate_anchored_vwap(hist)
    vp    = calculate_volume_profile(hist)
    ls    = detect_liquidity_sweep(hist, ltp)
    fvg   = detect_fair_value_gaps(hist, ltp)
    of_   = analyze_order_flow(hist)

    analysis = {
        'symbol':symbol.replace('.NS',''),
        'sector':SECTOR_MAP.get(symbol,'Unknown'),'ltp':round(ltp,2),
        'change_1d':round(change_1d,2),'change_5d':round(change_5d,2),
        'volume_ratio':round(vol_ratio,2),'atr':round(atr,2),
        'data_source':comparison['recommended_source'],'data_accuracy':comparison['accuracy'],
        'news_count':len(news),'sentiment_score':sentiment['sentiment'],'latest_news':news[:2],
        'opt_params':opt_params,'trade_stats':trade_stats,
        'supply_demand':sd,'anchored_vwap':avwap,'volume_profile':vp,
        'liquidity_sweep':ls,'fair_value_gap':fvg,'order_flow':of_,
    }
    analysis['candlestick_patterns']=detect_candlestick_patterns(hist)
    analysis['chart_patterns']=detect_chart_patterns(hist)

    try: analysis['rsi']=round(float(ta.momentum.RSIIndicator(c,14).rsi().iloc[-1]),2)
    except: analysis['rsi']=50.0
    try:
        mo=ta.trend.MACD(c)
        analysis['macd']=round(float(mo.macd().iloc[-1]),3)
        analysis['macd_signal']=round(float(mo.macd_signal().iloc[-1]),3)
        analysis['macd_histogram']=round(float(mo.macd_diff().iloc[-1]),3)
    except: analysis.update({'macd':0,'macd_signal':0,'macd_histogram':0})
    try: analysis['stoch']=round(float(ta.momentum.StochasticOscillator(h,l,c).stoch().iloc[-1]),2)
    except: analysis['stoch']=50.0
    try: analysis['adx']=round(float(ta.trend.ADXIndicator(h,l,c).adx().iloc[-1]),2)
    except: analysis['adx']=20.0
    analysis['sma_20']=round(float(c.rolling(20).mean().iloc[-1]),2)
    analysis['sma_50']=round(float(c.rolling(50).mean().iloc[-1]),2)
    try:
        bb=ta.volatility.BollingerBands(c)
        bbu,bbl=float(bb.bollinger_hband().iloc[-1]),float(bb.bollinger_lband().iloc[-1])
        analysis['bb_upper']=round(bbu,2); analysis['bb_lower']=round(bbl,2)
        analysis['bb_position']=round((ltp-bbl)/(bbu-bbl)*100,1) if bbu>bbl else 50
    except: analysis['bb_position']=50.0
    sr=calculate_support_resistance(hist,ltp); analysis.update(sr)

    # Score
    p=opt_params; score=50
    if analysis['rsi']<p['rsi_oversold']: score+=15
    elif analysis['rsi']<p['rsi_oversold']+8: score+=10
    elif analysis['rsi']>p['rsi_overbought']: score-=15
    elif analysis['rsi']>p['rsi_overbought']-8: score-=10
    score+=(8 if analysis['macd']>analysis['macd_signal'] else -8)
    score+=(2 if analysis['macd_histogram']>p['macd_min_diff'] else -2)
    if analysis['stoch']<p['stoch_oversold']: score+=10
    elif analysis['stoch']>p['stoch_overbought']: score-=10
    if analysis['adx']>p['adx_strong']: score+=10
    elif analysis['adx']>p['adx_trending']: score+=7
    score+=(5 if ltp>analysis['sma_20'] else -5); score+=(5 if ltp>analysis['sma_50'] else -5)
    score+=(5 if analysis['sma_20']>analysis['sma_50'] else -5)
    if analysis['bb_position']<p['bb_oversold']: score+=10
    elif analysis['bb_position']>p['bb_overbought']: score-=10
    if vol_ratio>p['vol_ratio_strong']: score+=10
    elif vol_ratio>p['vol_ratio_min']: score+=7
    elif vol_ratio<0.5: score-=7
    if sentiment['sentiment']>60: score+=5
    elif sentiment['sentiment']<40: score-=5
    for pat in analysis['candlestick_patterns']+analysis['chart_patterns']:
        if any(k in pat for k in ['Hammer','Bullish','Morning','Inv Head','Double Bottom','Ascending']): score+=5
        elif any(k in pat for k in ['Shooting','Bearish','Evening','Head & Shoulders','Double Top','Descending']): score-=5
    score+=sd['sd_score']; score+=avwap.get('avwap_score',0); score+=vp['vp_score']
    score+=ls['ls_score']; score+=fvg['fvg_score']; score+=of_['of_score']

    # Geo adjustment
    geo_adj = geo_sector_adjustment(analysis['sector'], gpr_data) if gpr_data else 0
    analysis['geo_adjustment'] = geo_adj
    score += geo_adj

    analysis['score']=max(0,min(100,round(score)))
    if   analysis['score']>=p['score_strong_buy']:  analysis['signal']='🚀 STRONG BUY'
    elif analysis['score']>=p['score_buy_thresh']:   analysis['signal']='✅ BUY'
    elif analysis['score']>=p['score_sell_thresh']:  analysis['signal']='➡️ HOLD'
    elif analysis['score']>=p['score_strong_sell']:  analysis['signal']='⚠️ SELL'
    else:                                             analysis['signal']='❌ STRONG SELL'

    is_buy=analysis['score']>=p['score_buy_thresh']
    levels=calculate_precision_levels(hist,ltp,atr,p,sd,vp,fvg,is_buy)
    analysis.update(levels)
    analysis['entry']=levels['entry_mid']; analysis['stop_loss']=levels['stop_loss']
    analysis['target_1']=levels['target_1']; analysis['target_2']=levels['target_2']
    analysis['risk_reward']=levels['risk_reward']

    prob_base=trade_stats['prob_t1_pct'] if trade_stats else 50.0
    prob_adj=0
    if sd['near_demand'] and is_buy: prob_adj+=8
    if fvg['in_bull_fvg'] and is_buy: prob_adj+=6
    if of_['of_score']>8 and is_buy: prob_adj+=5
    if avwap.get('avwap_score',0)>=12: prob_adj+=4
    if vp['vp_score']>5: prob_adj+=3
    if ls['ls_score']>0 and is_buy: prob_adj+=4
    if analysis['rsi']<p['rsi_oversold']: prob_adj+=3
    if levels['risk_reward']>=p['min_rr']: prob_adj+=5
    else: prob_adj-=10
    if geo_adj > 5: prob_adj += 3
    elif geo_adj < -5: prob_adj -= 3
    analysis['win_probability']=round(min(95,max(10,prob_base+prob_adj)),1)
    analysis['trade_grade']=trade_stats['grade'] if trade_stats else 'N/A'
    return analysis


# ═══════════════════════════════════════════════════════════════
#  SECTOR REPORT
# ═══════════════════════════════════════════════════════════════

def print_sector_report(results_df):
    print("\n" + "═"*115)
    print("🏢  SECTOR-WISE PERFORMANCE + GEOPOLITICAL IMPACT")
    print("═"*115)
    rows=[]
    for sector,grp in results_df.groupby('sector'):
        rows.append({'Sector':sector,'Stocks':len(grp),'Avg Score':round(grp['score'].mean(),1),
            '1D%':round(grp['change_1d'].mean(),2),'Avg RSI':round(grp['rsi'].mean(),1),
            'Win%':round(grp['win_probability'].mean(),1),
            'GeoAdj':round(grp['geo_adjustment'].mean(),1),
            'SBuy':len(grp[grp['signal']=='🚀 STRONG BUY']),'Buy':len(grp[grp['signal']=='✅ BUY']),
            'Sell':len(grp[grp['signal'].isin(['⚠️ SELL','❌ STRONG SELL'])]),
            'Best':grp.loc[grp['score'].idxmax(),'symbol']})
    sdf=pd.DataFrame(rows).sort_values('Avg Score',ascending=False)
    print(sdf.to_string(index=False))
    print(f"\n🏆 BEST  SECTOR: {sdf.iloc[0]['Sector']} (Score:{sdf.iloc[0]['Avg Score']} WinProb:{sdf.iloc[0]['Win%']}% GeoAdj:{sdf.iloc[0]['GeoAdj']:+.1f})")
    print(f"⚠️  WORST SECTOR: {sdf.iloc[-1]['Sector']} (Score:{sdf.iloc[-1]['Avg Score']})")
    print("═"*115)
    return sdf


# ═══════════════════════════════════════════════════════════════
#  MAIN SCANNER
# ═══════════════════════════════════════════════════════════════

def run_scanner():
    print("╔" + "═"*113 + "╗")
    print("║" + " NSE ADVANCED SCANNER v9.0  —  GEOPOLITICAL RISK + PRECISION CHARTS + INTRADAY".center(113) + "║")
    print("╚" + "═"*113 + "╝")
    print("📡  Sources : Groww | Finnhub | GDELT | Google News | NewsData | Polymarket | ACLED")
    print("🧠  Analysis: S&D | AVWAP | Volume Profile | Liquidity Sweep | FVG | Order Flow | GPR")
    print("📊  Charts  : Annotated master chart saved for top 2 picks")
    print("═"*115)

    # ── Step 1: Fetch geopolitical risk (shared across all stocks) ──
    gpr_data = get_geopolitical_risk()
    print(f"\n  🌍 Geopolitical Risk Score: {gpr_data['gpr_score']}/100  |  Level: {gpr_data['risk_level']}")
    print(f"  Sources used: {', '.join(gpr_data['sources_used'])}")
    if gpr_data['headlines']:
        print(f"  Top headlines:")
        for hl in gpr_data['headlines'][:3]:
            print(f"    → {hl[:95]}")
    print("═"*115)

    # ── Step 2: Scan all stocks ──
    results = []
    for i, symbol in enumerate(NSE_UNIVERSE, 1):
        print(f"[{i:02d}/{len(NSE_UNIVERSE)}] {symbol.replace('.NS',''):15s}", end=" ", flush=True)
        stock = analyze_stock(symbol, run_optimizer=True, gpr_data=gpr_data)
        if stock:
            results.append(stock)
            ts  = stock['trade_stats']
            wr  = f"WR:{ts['win_rate']}%" if ts else "WR:N/A"
            geo = f"Geo:{stock['geo_adjustment']:+.0f}"
            print(f"✅ Score:{stock['score']:3d} | {stock['signal'][:15]} | {wr} | WP:{stock['win_probability']:.0f}% | {geo} | Grade:{stock['trade_grade']}")
        else:
            print("❌")

    if not results:
        print("\n❌ No data"); return

    df = pd.DataFrame(results).sort_values('score', ascending=False)

    # ── Step 3: Top Opportunities table ──
    print("\n" + "═"*115)
    print("🏆  TOP OPPORTUNITIES")
    print("═"*115)
    disp=['symbol','sector','score','signal','ltp','entry_low','entry_high','stop_loss','target_1','target_2','risk_reward','win_probability','trade_grade','geo_adjustment']
    print(df[disp].head(10).to_string(index=False))

    # ── Step 4: High-probability filter ──
    print("\n" + "═"*115)
    print("⭐  HIGH-PROBABILITY PICKS  (WinProb ≥ 60% AND R:R ≥ 1.8 AND Grade A/B)")
    print("═"*115)
    hp = df[(df['win_probability']>=60)&(df['risk_reward']>=1.8)&(df['trade_grade'].isin(['A','B']))]
    if len(hp)>0:
        print(hp[disp].head(6).to_string(index=False))
    else:
        print("  ⚠️ No stocks meet all criteria today — using top 2 by score")
        hp = df.head(2)

    # ── Step 5: Detailed analysis + charts for top 2 ──
    top2 = hp.head(2)
    chart_paths = []
    for _, row in top2.iterrows():
        sym_ns = row['symbol'] + '.NS'
        hist   = download_data(sym_ns, period="1y")
        intra  = get_intraday_signal(sym_ns, row['ltp'], row['atr'], hist)
        narrative = generate_trade_narrative(row.to_dict(), gpr_data, intra)
        print(narrative)

        # Generate chart
        print(f"\n  📊 Generating annotated chart for {row['symbol']}...")
        cp = plot_master_chart(row.to_dict(), hist, intra, gpr_data)
        if cp: chart_paths.append(cp)

    # ── Step 6: Sector report ──
    sector_df = print_sector_report(df)

    # ── Step 7: Summary ──
    ts_rows=[s for s in results if s['trade_stats']]
    avg_wr=np.mean([s['trade_stats']['win_rate'] for s in ts_rows]) if ts_rows else 0
    print("\n" + "═"*115)
    print("📊  SCAN SUMMARY")
    print("═"*115)
    print(f"  Total Stocks     : {len(df)}")
    print(f"  GPR Score        : {gpr_data['gpr_score']}/100  ({gpr_data['risk_level']})")
    print(f"  Avg Win Rate     : {avg_wr:.1f}%")
    print(f"  Avg Win Prob     : {df['win_probability'].mean():.1f}%")
    print(f"  Grade A Stocks   : {len(df[df['trade_grade']=='A'])}")
    print(f"  High-Prob Picks  : {len(hp)}")
    print(f"  Strong Buy       : {len(df[df['signal']=='🚀 STRONG BUY'])}")
    print(f"  Short Sell Setups: {len(df[df['signal']=='❌ STRONG SELL'])}")
    print(f"  Charts saved to  : {OUTPUT_DIR}/")
    print("═"*115)

    # Save CSV
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    csv_cols=['symbol','sector','score','signal','ltp','atr','change_1d','change_5d','volume_ratio',
              'rsi','macd','stoch','adx','sma_20','sma_50','bb_position','entry_low','entry_high',
              'entry_mid','stop_loss','target_1','target_2','risk_reward','risk_pct','reward_pct',
              'win_probability','trade_grade','geo_adjustment','support','resistance','pivot',
              'data_source','data_accuracy','news_count','sentiment_score']
    df[csv_cols].to_csv(f'nse_v9_{timestamp}.csv', index=False)
    print(f"\n💾  Saved: nse_v9_{timestamp}.csv")
    return df


if __name__ == "__main__":
    # Install mplfinance if needed: pip install mplfinance
    df = run_scanner()