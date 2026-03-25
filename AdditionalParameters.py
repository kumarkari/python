import pandas as pd
import numpy as np
import yfinance as yf
import ta
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.gridspec import GridSpec
from datetime import datetime
import warnings
import requests
from collections import defaultdict

try:
    from growwapi import GrowwAPI
    GROWW_AVAILABLE = True
except ImportError:
    GROWW_AVAILABLE = False
    print("⚠️ growwapi not installed. Using yfinance only.")

warnings.filterwarnings('ignore')

# ─────────────────────────────────────────────
# API CONFIGURATION
# ─────────────────────────────────────────────
GROWW_KEY    = "eyJraWQiOiJaTUtjVXciLCJhbGciOiJFUzI1NiJ9.eyJleHAiOjI1NTYwNzk1MDQsImlhdCI6MTc2NzY3OTUwNCwibmJmIjoxNzY3Njc5NTA0LCJzdWIiOiJ7XCJ0b2tlblJlZklkXCI6XCIyMDhiY2RjZi0zNjNkLTRhOWMtYjM2Yy04MzMwYzliYWI4NTJcIixcInZlbmRvckludGVncmF0aW9uS2V5XCI6XCJlMzFmZjIzYjA4NmI0MDZjODg3NGIyZjZkODQ5NTMxM1wiLFwidXNlckFjY291bnRJZFwiOlwiYjlkOTZmZDctMDU4MS00ZWZkLWI0OTYtY2JhODQ5N2JiMWIzXCIsXCJkZXZpY2VJZFwiOlwiZTAxODFmM2MtNGRkZS01MTExLThhYmYtZTZjMTA4NmNhNzNiXCIsXCJzZXNzaW9uSWRcIjpcImExZTFkODIyLTYwYzItNDk4Zi1iOWNjLTZkODI1OGVlYzdlOVwiLFwiYWRkaXRpb25hbERhdGFcIjpcIno1NC9NZzltdjE2WXdmb0gvS0EwYk93QWNzME53eVZMSlVoeGZnZ1kycmRSTkczdTlLa2pWZDNoWjU1ZStNZERhWXBOVi9UOUxIRmtQejFFQisybTdRPT1cIixcInJvbGVcIjpcImF1dGgtdG90cFwiLFwic291cmNlSXBBZGRyZXNzXCI6XCIxNjMuMTE2LjIxOS4zNCwxNzIuNjkuMTc5LjIwMCwzNS4yNDEuMjMuMTIzXCIsXCJ0d29GYUV4cGlyeVRzXCI6MjU1NjA3OTUwNDIwMH0iLCJpc3MiOiJhcGV4LWF1dGgtcHJvZC1hcHAifQ.JZ2s4gjK80tPFTqblVQVXS-oeFPougbBv4f9ygfU4l4D86yu91DcTpY1QjsvuHhZhhnHrXdZQVeQPkeykO23mQ"
GROWW_SECRET = "N_Kje-Ckf%aR-rx1&I(sOxP_MhW_(Xov"
FINNHUB_KEY  = "d59bjapr01qnj71j1fa0"

# ─────────────────────────────────────────────
# SECTOR MAPPING
# ─────────────────────────────────────────────
SECTOR_MAP = {
    'RELIANCE.NS':    'Energy',
    'TCS.NS':         'IT',
    'HDFCBANK.NS':    'Banking',
    'INFY.NS':        'IT',
    'HINDUNILVR.NS':  'FMCG',
    'ICICIBANK.NS':   'Banking',
    'KOTAKBANK.NS':   'Banking',
    'SBIN.NS':        'Banking',
    'BHARTIARTL.NS':  'Telecom',
    'ASIANPAINT.NS':  'Paints',
    'LT.NS':          'Infrastructure',
    'AXISBANK.NS':    'Banking',
    'MARUTI.NS':      'Auto',
    'SUNPHARMA.NS':   'Pharma',
    'TITAN.NS':       'Consumer Durables',
    'MEESHO.NS':      'E-Commerce',
    'HINDCOPPER.NS':  'Metals',
    'TATSILV.NS':     'Commodities',
    'CANBK.NS':       'Banking',
    'NEPHROCARE.NS':  'Healthcare',
    'RUBICON.NS':     'Pharma',
    'NEPHROPLUS.NS':  'Healthcare',
    'ZYDUSWELL.NS':   'FMCG',
    'CGCL.NS':        'NBFC',
}

# Symbol mapping NSE to Groww
SYMBOL_MAP = {
    'RELIANCE.NS': 'RELIANCE',     'TCS.NS': 'TCS',
    'HDFCBANK.NS': 'HDFCBANK',     'INFY.NS': 'INFY',
    'HINDUNILVR.NS': 'HINDUNILVR', 'ICICIBANK.NS': 'ICICIBANK',
    'KOTAKBANK.NS': 'KOTAKBANK',   'SBIN.NS': 'SBIN',
    'BHARTIARTL.NS': 'BHARTIARTL', 'ASIANPAINT.NS': 'ASIANPAINT',
    'LT.NS': 'LT',                 'AXISBANK.NS': 'AXISBANK',
    'MARUTI.NS': 'MARUTI',         'SUNPHARMA.NS': 'SUNPHARMA',
    'TITAN.NS': 'TITAN',           'MEESHO.NS': 'MEESHO LIMITED',
    'HINDCOPPER.NS': 'HINDUSTAN COPPER', 'TATSILV.NS': 'SILVER',
    'CANBK.NS': 'CANARA BANK',     'NEPHROCARE.NS': 'Nephro Care India',
    'RUBICON.NS': 'RUBICON RESEARCH LIMITED',
    'NEPHROPLUS.NS': 'Nephrocare Health Services',
    'ZYDUSWELL.NS': 'Zydus Wellness', 'CGCL.NS': 'Capri Global Capita',
}

NSE_UNIVERSE = list(SYMBOL_MAP.keys())

# ─────────────────────────────────────────────
# GROWW API INIT
# ─────────────────────────────────────────────
groww_client  = None
groww_enabled = False

if GROWW_AVAILABLE:
    try:
        token = GrowwAPI.get_access_token(api_key=GROWW_KEY, secret=GROWW_SECRET)
        groww_client = GrowwAPI(token)
        try:
            groww_client.get_holdings()
            groww_enabled = True
            print("✅ Groww API Connected & Verified")
        except:
            print("✅ Groww API Connected (Limited access)")
    except Exception as e:
        print(f"⚠️ Groww API Failed: {e}")


# ═══════════════════════════════════════════════════════════════
#  DATA FETCHING
# ═══════════════════════════════════════════════════════════════

def get_groww_data(symbol):
    if not groww_client or not groww_enabled:
        return None
    try:
        groww_symbol = SYMBOL_MAP.get(symbol)
        if not groww_symbol:
            return None
        for search_id in [f"NSEEQUITY-{groww_symbol}", f"NSE-{groww_symbol}", groww_symbol]:
            try:
                quote = None
                if hasattr(groww_client, 'get_quote'):
                    quote = groww_client.get_quote(search_id)
                elif hasattr(groww_client, 'get_stock_quote'):
                    quote = groww_client.get_stock_quote(search_id, 'NSE')
                elif hasattr(groww_client, 'get_live_price'):
                    quote = groww_client.get_live_price(search_id)
                if quote and isinstance(quote, dict) and quote.get('ltp'):
                    break
            except:
                continue
        if not quote or not isinstance(quote, dict):
            return None
        ltp = float(quote.get('ltp') or quote.get('lastPrice') or quote.get('close') or 0)
        if ltp == 0:
            return None
        return {
            'ltp': ltp,
            'change_pct': float(quote.get('dayChangePerc') or quote.get('percentChange') or 0),
            'volume': int(quote.get('volume') or quote.get('totalTradedVolume') or 0),
            'open': float(quote.get('open') or quote.get('openPrice') or ltp),
            'high': float(quote.get('high') or quote.get('dayHigh') or ltp),
            'low': float(quote.get('low') or quote.get('dayLow') or ltp),
            'prev_close': float(quote.get('close') or quote.get('previousClose') or ltp),
        }
    except:
        return None


def get_finnhub_news(symbol):
    try:
        url = "https://finnhub.io/api/v1/company-news"
        params = {
            'symbol': symbol,
            'from': (datetime.now() - pd.Timedelta(days=30)).strftime('%Y-%m-%d'),
            'to': datetime.now().strftime('%Y-%m-%d'),
            'token': FINNHUB_KEY,
        }
        r = requests.get(url, params=params, timeout=10)
        if r.status_code == 200 and r.json():
            return [{'headline': i.get('headline','')[:100], 'summary': i.get('summary','')[:200],
                     'source': i.get('source',''), 'datetime': datetime.fromtimestamp(i.get('datetime',0))}
                    for i in r.json()[:3]]
        params['symbol'] = symbol.replace('.NS','')
        r = requests.get(url, params=params, timeout=10)
        if r.status_code == 200 and r.json():
            return [{'headline': f"Market News: {i.get('headline','')[:80]}", 'summary': '',
                     'source': i.get('source',''), 'datetime': datetime.now()} for i in r.json()[:2]]
    except Exception as e:
        print(f"[News Error: {str(e)[:20]}]", end=" ")
    return []


def get_finnhub_sentiment(symbol):
    try:
        for sym in [symbol, symbol.replace('.NS','')]:
            r = requests.get("https://finnhub.io/api/v1/news-sentiment",
                             params={'symbol': sym, 'token': FINNHUB_KEY}, timeout=10)
            if r.status_code == 200:
                d = r.json()
                if 'sentiment' in d and 'bullishPercent' in d['sentiment']:
                    return {'sentiment_score': d.get('companyNewsCount', 0),
                            'sentiment': round(d['sentiment']['bullishPercent'] * 100, 1)}
    except:
        pass
    return {'sentiment_score': 0, 'sentiment': 50}


def download_data(symbol, period="6mo"):
    try:
        data = yf.download(symbol, period=period, interval="1d", progress=False)
        if isinstance(data.columns, pd.MultiIndex):
            data.columns = data.columns.get_level_values(0)
        required = ['Open', 'High', 'Low', 'Close', 'Volume']
        if not all(c in data.columns for c in required):
            return pd.DataFrame()
        data = data.copy()
        for col in data.columns:
            if data[col].ndim > 1:
                data[col] = data[col].squeeze()
        return data if len(data) > 50 else pd.DataFrame()
    except:
        return pd.DataFrame()


def compare_data_sources(symbol, yf_data, groww_data):
    if not groww_data or yf_data.empty:
        return {'status': 'yfinance_only', 'accuracy': 100, 'divergence': 0,
                'recommended_source': 'yfinance', 'price_divergence': 0, 'volume_divergence': 0}
    yf_ltp    = float(yf_data['Close'].iloc[-1])
    yf_volume = float(yf_data['Volume'].iloc[-1])
    price_diff = abs(yf_ltp - groww_data['ltp']) / yf_ltp * 100
    vol_diff = abs(yf_volume - groww_data['volume']) / yf_volume * 100 if groww_data['volume'] > 0 else 0
    accuracy = 100 - min(price_diff + vol_diff * 0.3, 30)
    return {
        'status': 'validated' if price_diff < 2 else 'divergent',
        'accuracy': round(accuracy, 1),
        'price_divergence': round(price_diff, 2),
        'volume_divergence': round(vol_diff, 2),
        'yf_ltp': round(yf_ltp, 2),
        'groww_ltp': round(groww_data['ltp'], 2),
        'recommended_source': 'groww' if price_diff > 2 else 'yfinance',
    }


# ═══════════════════════════════════════════════════════════════
#  PATTERN DETECTION (existing)
# ═══════════════════════════════════════════════════════════════

def detect_candlestick_patterns(hist):
    patterns = []
    o, h, l, c = hist['Open'].values, hist['High'].values, hist['Low'].values, hist['Close'].values
    if len(c) < 3:
        return patterns
    for i in range(-3, 0):
        body         = abs(c[i] - o[i])
        range_hl     = h[i] - l[i]
        upper_shadow = h[i] - max(c[i], o[i])
        lower_shadow = min(c[i], o[i]) - l[i]
        if body < (range_hl * 0.1):
            patterns.append("Doji")
        if body > 0 and lower_shadow > (body * 2) and upper_shadow < (body * 0.3) and c[i] > o[i]:
            patterns.append("Hammer (Bullish)")
        if body > 0 and upper_shadow > (body * 2) and lower_shadow < (body * 0.3) and c[i] < o[i]:
            patterns.append("Shooting Star (Bearish)")
        if i >= -2:
            prev_body = abs(c[i-1] - o[i-1])
            if c[i] > o[i] and c[i-1] < o[i-1] and body > prev_body * 1.2:
                patterns.append("Bullish Engulfing")
            if c[i] < o[i] and c[i-1] > o[i-1] and body > prev_body * 1.2:
                patterns.append("Bearish Engulfing")
    if len(c) >= 3:
        if (c[-3] < o[-3] and abs(c[-2]-o[-2]) < abs(c[-3]-o[-3])*0.3 and
                c[-1] > o[-1] and c[-1] > (c[-3]+o[-3])/2):
            patterns.append("Morning Star (Strong Bullish)")
        if (c[-3] > o[-3] and abs(c[-2]-o[-2]) < abs(c[-3]-o[-3])*0.3 and
                c[-1] < o[-1] and c[-1] < (c[-3]+o[-3])/2):
            patterns.append("Evening Star (Strong Bearish)")
    return list(set(patterns))


def detect_chart_patterns(hist):
    patterns = []
    close, high, low = hist['Close'].values, hist['High'].values, hist['Low'].values
    if len(close) < 20:
        return patterns
    rh, rl = high[-20:], low[-20:]
    peaks   = [(i, rh[i]) for i in range(1, len(rh)-1) if rh[i] > rh[i-1] and rh[i] > rh[i+1]]
    troughs = [(i, rl[i]) for i in range(1, len(rl)-1) if rl[i] < rl[i-1] and rl[i] < rl[i+1]]
    if len(peaks) >= 3 and peaks[1][1] > peaks[0][1] and peaks[1][1] > peaks[2][1]:
        patterns.append("Head & Shoulders (Bearish)")
    if len(peaks) >= 2 and abs(peaks[-1][1] - peaks[-2][1]) < peaks[-1][1] * 0.02:
        patterns.append("Double Top (Bearish)")
    if len(troughs) >= 3 and troughs[1][1] < troughs[0][1] and troughs[1][1] < troughs[2][1]:
        patterns.append("Inv Head & Shoulders (Bullish)")
    if len(troughs) >= 2 and abs(troughs[-1][1] - troughs[-2][1]) < troughs[-1][1] * 0.02:
        patterns.append("Double Bottom (Bullish)")
    resistance_level = np.max(rh[-10:])
    lows_trend = np.polyfit(range(10), rl[-10:], 1)
    if lows_trend[0] > 0 and np.std(rh[-10:]) < resistance_level * 0.02:
        patterns.append("Ascending Triangle (Bullish)")
    support_level = np.min(rl[-10:])
    highs_trend = np.polyfit(range(10), rh[-10:], 1)
    if highs_trend[0] < 0 and np.std(rl[-10:]) < support_level * 0.02:
        patterns.append("Descending Triangle (Bearish)")
    return patterns


def calculate_support_resistance(hist, ltp):
    recent = hist.tail(60)
    high   = float(recent['High'].max())
    low    = float(recent['Low'].min())
    close  = float(recent['Close'].iloc[-1])
    pivot  = (high + low + close) / 3
    r1, r2 = (2*pivot)-low, pivot+(high-low)
    s1, s2 = (2*pivot)-high, pivot-(high-low)
    ns = max([s for s in [s1, s2, low] if s < ltp], default=s2)
    nr = min([r for r in [r1, r2, high] if r > ltp], default=r2)
    return {'support': round(ns,2), 'resistance': round(nr,2), 'pivot': round(pivot,2),
            'r1': round(r1,2), 'r2': round(r2,2), 's1': round(s1,2), 's2': round(s2,2)}


# ═══════════════════════════════════════════════════════════════
#  NEW ADVANCED ANALYSIS MODULES
# ═══════════════════════════════════════════════════════════════

# ── 1. SUPPLY & DEMAND ZONES ────────────────────────────────
def detect_supply_demand_zones(hist, ltp, lookback=60):
    """
    Identify institutional supply (sell) and demand (buy) zones using
    base-explosion logic. A 'base' is tight consolidation; an 'explosion'
    is a strong directional move away from that base.
    """
    df = hist.tail(lookback).copy()
    closes = df['Close'].values
    highs  = df['High'].values
    lows   = df['Low'].values
    ranges = highs - lows
    avg_range = np.mean(ranges)

    demand_zones  = []   # strong buying interest
    supply_zones  = []   # strong selling interest

    for i in range(2, len(df) - 2):
        # Tight base: small candle body
        base_range = ranges[i]
        if base_range > avg_range * 0.6:
            continue  # not a base candle

        # Check for explosive move after base
        if i + 2 < len(df):
            up_move   = closes[i+2] - closes[i]
            down_move = closes[i] - closes[i+2]
            explosion = ranges[i+1] + ranges[i+2]

            # Demand zone: base followed by strong up move
            if up_move > avg_range * 1.5 and explosion > avg_range * 2:
                zone_top    = highs[i]
                zone_bottom = lows[i]
                fresh = lows[-5:].min() > zone_bottom  # price hasn't retested yet
                demand_zones.append({
                    'top':    round(zone_top, 2),
                    'bottom': round(zone_bottom, 2),
                    'mid':    round((zone_top + zone_bottom) / 2, 2),
                    'fresh':  fresh,
                    'type':   'demand'
                })

            # Supply zone: base followed by strong down move
            if down_move > avg_range * 1.5 and explosion > avg_range * 2:
                zone_top    = highs[i]
                zone_bottom = lows[i]
                fresh = highs[-5:].max() < zone_top
                supply_zones.append({
                    'top':    round(zone_top, 2),
                    'bottom': round(zone_bottom, 2),
                    'mid':    round((zone_top + zone_bottom) / 2, 2),
                    'fresh':  fresh,
                    'type':   'supply'
                })

    # Keep only nearest zones to current price
    demand_zones = sorted(
        [z for z in demand_zones if z['top'] < ltp],
        key=lambda x: abs(ltp - x['top'])
    )[:3]
    supply_zones = sorted(
        [z for z in supply_zones if z['bottom'] > ltp],
        key=lambda x: abs(ltp - x['bottom'])
    )[:3]

    # Score: price near demand zone → bullish; near supply → bearish
    sd_score = 0
    near_demand = any(abs(ltp - z['top']) / ltp < 0.02 for z in demand_zones)
    near_supply = any(abs(ltp - z['bottom']) / ltp < 0.02 for z in supply_zones)
    if near_demand:
        sd_score += 15
    if near_supply:
        sd_score -= 15

    # Inside demand zone
    in_demand = any(z['bottom'] <= ltp <= z['top'] for z in demand_zones)
    in_supply = any(z['bottom'] <= ltp <= z['top'] for z in supply_zones)
    if in_demand:
        sd_score += 10
    if in_supply:
        sd_score -= 10

    return {
        'demand_zones':  demand_zones,
        'supply_zones':  supply_zones,
        'near_demand':   near_demand,
        'near_supply':   near_supply,
        'sd_score':      sd_score,
        'sd_bias':       '🟢 DEMAND' if sd_score > 0 else ('🔴 SUPPLY' if sd_score < 0 else '⚪ NEUTRAL'),
    }


# ── 2. ANCHORED VWAP ────────────────────────────────────────
def calculate_anchored_vwap(hist, anchor_points=None):
    """
    Compute VWAP anchored at:
      - YTD start
      - Last 52-week high
      - Last significant swing low
    Returns score based on price position relative to each AVWAP.
    """
    df = hist.copy()
    df['typical'] = (df['High'] + df['Low'] + df['Close']) / 3
    df['tpv']     = df['typical'] * df['Volume']

    avwap_results = {}
    avwap_score   = 0

    # Helper
    def vwap_from(start_idx):
        sub = df.iloc[start_idx:]
        if len(sub) < 2:
            return np.nan
        cum_tpv = sub['tpv'].cumsum()
        cum_vol = sub['Volume'].cumsum()
        vwap    = (cum_tpv / cum_vol).iloc[-1]
        return round(float(vwap), 2)

    ltp = float(df['Close'].iloc[-1])

    # YTD VWAP
    ytd_start = df[df.index >= f"{datetime.now().year}-01-01"]
    if len(ytd_start) > 0:
        ytd_idx = df.index.get_loc(ytd_start.index[0])
        ytd_vwap = vwap_from(ytd_idx)
        avwap_results['ytd_vwap'] = ytd_vwap
        if ltp > ytd_vwap:
            avwap_score += 8

    # 52-week high anchor
    high_52w_idx = df['High'].idxmax()
    hw_pos = df.index.get_loc(high_52w_idx)
    if hw_pos < len(df) - 5:
        post_high_vwap = vwap_from(hw_pos)
        avwap_results['post_high_vwap'] = post_high_vwap
        if ltp > post_high_vwap:
            avwap_score += 5

    # Swing low anchor (last significant low in recent 60 days)
    recent = df.tail(60)
    swing_low_idx = recent['Low'].idxmin()
    sw_pos = df.index.get_loc(swing_low_idx)
    swing_vwap = vwap_from(sw_pos)
    avwap_results['swing_vwap'] = swing_vwap
    if ltp > swing_vwap:
        avwap_score += 7

    avwap_results['avwap_score'] = avwap_score
    avwap_results['avwap_bias']  = '🟢 BULLISH' if avwap_score >= 12 else ('🔴 BEARISH' if avwap_score <= 4 else '⚪ NEUTRAL')
    return avwap_results


# ── 3. VOLUME PROFILE ───────────────────────────────────────
def calculate_volume_profile(hist, bins=20):
    """
    Build a volume profile (price histogram weighted by volume).
    Identifies:
      - POC (Point of Control): highest volume price node
      - VAH (Value Area High) / VAL (Value Area Low): 70% of volume
      - HVN: High Volume Node (above average)
      - LVN: Low Volume Node (below average – fast move zones)
    """
    df = hist.tail(60).copy()
    ltp = float(df['Close'].iloc[-1])

    price_min = float(df['Low'].min())
    price_max = float(df['High'].max())
    if price_max == price_min:
        return {'poc': ltp, 'vah': ltp, 'val': ltp, 'vp_score': 0, 'vp_bias': '⚪ NEUTRAL'}

    bin_edges = np.linspace(price_min, price_max, bins + 1)
    volume_profile = np.zeros(bins)

    for _, row in df.iterrows():
        low_row  = float(row['Low'])
        high_row = float(row['High'])
        vol_row  = float(row['Volume'])
        for b in range(bins):
            overlap_low  = max(low_row, bin_edges[b])
            overlap_high = min(high_row, bin_edges[b+1])
            if overlap_high > overlap_low:
                frac = (overlap_high - overlap_low) / max(high_row - low_row, 1e-9)
                volume_profile[b] += frac * vol_row

    poc_idx  = np.argmax(volume_profile)
    poc_price = round((bin_edges[poc_idx] + bin_edges[poc_idx+1]) / 2, 2)

    # Value area (70% of total volume)
    total_vol   = volume_profile.sum()
    target_vol  = total_vol * 0.70
    sorted_bins = np.argsort(volume_profile)[::-1]
    accum, va_bins = 0, []
    for b in sorted_bins:
        accum += volume_profile[b]
        va_bins.append(b)
        if accum >= target_vol:
            break

    va_prices = [(bin_edges[b] + bin_edges[b+1]) / 2 for b in va_bins]
    vah = round(max(va_prices), 2)
    val = round(min(va_prices), 2)

    avg_vol_per_bin = volume_profile.mean()
    hvn_prices = [(bin_edges[b]+bin_edges[b+1])/2 for b in range(bins) if volume_profile[b] > avg_vol_per_bin * 1.5]
    lvn_prices = [(bin_edges[b]+bin_edges[b+1])/2 for b in range(bins) if volume_profile[b] < avg_vol_per_bin * 0.5]

    # Score
    vp_score = 0
    if val < ltp < vah:
        vp_score += 5   # inside value area
    if ltp > poc_price:
        vp_score += 8   # trading above POC = bullish
    elif ltp < poc_price:
        vp_score -= 8
    if any(abs(ltp - p) / ltp < 0.01 for p in lvn_prices):
        vp_score += 5   # at LVN = momentum potential

    return {
        'poc':       poc_price,
        'vah':       vah,
        'val':       val,
        'hvn_prices': [round(p,2) for p in hvn_prices[:3]],
        'lvn_prices': [round(p,2) for p in lvn_prices[:3]],
        'vp_score':  vp_score,
        'vp_bias':   '🟢 BULLISH' if vp_score > 5 else ('🔴 BEARISH' if vp_score < -5 else '⚪ NEUTRAL'),
    }


# ── 4. LIQUIDITY SWEEP DETECTION ────────────────────────────
def detect_liquidity_sweep(hist, ltp):
    """
    Detect liquidity sweeps: price briefly breaks a key level (high/low)
    then reverses sharply — indicating stop-hunt / institutional reversal.
    """
    df = hist.tail(30).copy()
    closes = df['Close'].values
    highs  = df['High'].values
    lows   = df['Low'].values
    opens  = df['Open'].values

    sweep_signals = []
    ls_score = 0

    for i in range(5, len(df)):
        # Recent swing high / low (look back 5 bars)
        prev_high = np.max(highs[i-5:i])
        prev_low  = np.min(lows[i-5:i])

        # Bullish sweep: wick below prev low then close above it (bear trap)
        if lows[i] < prev_low and closes[i] > prev_low:
            sweep_signals.append({
                'type':  'Bullish Sweep (Bear Trap)',
                'level': round(prev_low, 2),
                'date':  df.index[i],
                'bar_idx': i,
            })
            if i >= len(df) - 3:   # recent
                ls_score += 12

        # Bearish sweep: wick above prev high then close below it (bull trap)
        if highs[i] > prev_high and closes[i] < prev_high:
            sweep_signals.append({
                'type':  'Bearish Sweep (Bull Trap)',
                'level': round(prev_high, 2),
                'date':  df.index[i],
                'bar_idx': i,
            })
            if i >= len(df) - 3:
                ls_score -= 12

    recent_sweeps = [s for s in sweep_signals if s['bar_idx'] >= len(df) - 5]
    return {
        'sweep_signals':  sweep_signals[-5:],
        'recent_sweeps':  recent_sweeps,
        'ls_score':       ls_score,
        'ls_bias':        '🟢 BULLISH' if ls_score > 0 else ('🔴 BEARISH' if ls_score < 0 else '⚪ NEUTRAL'),
        'sweep_count':    len(recent_sweeps),
    }


# ── 5. FAIR VALUE GAP (FVG / Imbalance) ────────────────────
def detect_fair_value_gaps(hist, ltp):
    """
    A Fair Value Gap (FVG) is a 3-candle pattern where there is an
    imbalance (gap) between candle[i-1].high and candle[i+1].low (bullish FVG)
    or candle[i-1].low and candle[i+1].high (bearish FVG).
    Price tends to revert to fill these gaps.
    """
    df = hist.tail(60).copy()
    highs  = df['High'].values
    lows   = df['Low'].values
    closes = df['Close'].values

    bullish_fvg = []  # gap below price (support / buy zone)
    bearish_fvg = []  # gap above price (resistance / sell zone)
    fvg_score   = 0

    for i in range(1, len(df) - 1):
        # Bullish FVG: candle[i+1].low > candle[i-1].high
        if lows[i+1] > highs[i-1]:
            gap_bottom = highs[i-1]
            gap_top    = lows[i+1]
            unfilled   = ltp > gap_top  # price hasn't filled down yet
            bullish_fvg.append({
                'top':      round(gap_top, 2),
                'bottom':   round(gap_bottom, 2),
                'mid':      round((gap_top + gap_bottom) / 2, 2),
                'unfilled': unfilled,
                'date':     df.index[i],
                'idx':      i,
            })

        # Bearish FVG: candle[i+1].high < candle[i-1].low
        if highs[i+1] < lows[i-1]:
            gap_bottom = highs[i+1]
            gap_top    = lows[i-1]
            unfilled   = ltp < gap_bottom
            bearish_fvg.append({
                'top':      round(gap_top, 2),
                'bottom':   round(gap_bottom, 2),
                'mid':      round((gap_top + gap_bottom) / 2, 2),
                'unfilled': unfilled,
                'date':     df.index[i],
                'idx':      i,
            })

    # Nearest unfilled FVGs
    unfilled_bull = sorted(
        [g for g in bullish_fvg if g['unfilled'] and g['top'] < ltp],
        key=lambda x: abs(ltp - x['top'])
    )[:3]
    unfilled_bear = sorted(
        [g for g in bearish_fvg if g['unfilled'] and g['bottom'] > ltp],
        key=lambda x: abs(ltp - x['bottom'])
    )[:3]

    # If price is in a bullish FVG = potential support
    in_bull_fvg = any(g['bottom'] <= ltp <= g['top'] for g in unfilled_bull)
    in_bear_fvg = any(g['bottom'] <= ltp <= g['top'] for g in unfilled_bear)

    if in_bull_fvg:
        fvg_score += 10
    if in_bear_fvg:
        fvg_score -= 10
    if unfilled_bull and abs(ltp - unfilled_bull[0]['top']) / ltp < 0.015:
        fvg_score += 6
    if unfilled_bear and abs(ltp - unfilled_bear[0]['bottom']) / ltp < 0.015:
        fvg_score -= 6

    return {
        'bullish_fvg':    unfilled_bull,
        'bearish_fvg':    unfilled_bear,
        'in_bull_fvg':    in_bull_fvg,
        'in_bear_fvg':    in_bear_fvg,
        'fvg_score':      fvg_score,
        'fvg_bias':       '🟢 BULLISH' if fvg_score > 0 else ('🔴 BEARISH' if fvg_score < 0 else '⚪ NEUTRAL'),
        'total_bull_fvg': len(unfilled_bull),
        'total_bear_fvg': len(unfilled_bear),
    }


# ── 6. ORDER FLOW ANALYSIS ──────────────────────────────────
def analyze_order_flow(hist):
    """
    Proxy order flow analysis using OHLCV data:
    - Delta = (Close - Open) / (High - Low) * Volume  → buying vs selling pressure per bar
    - Cumulative Delta trend → net institutional direction
    - Volume climax bars → exhaustion signals
    - Absorption: high volume + small price move → big player absorption
    """
    df = hist.tail(30).copy()
    closes = df['Close'].values
    opens  = df['Open'].values
    highs  = df['High'].values
    lows   = df['Low'].values
    vols   = df['Volume'].values

    # Bar delta (buying/selling pressure proxy)
    ranges = highs - lows
    ranges = np.where(ranges == 0, 1e-9, ranges)
    bar_delta = ((closes - opens) / ranges) * vols
    cum_delta = np.cumsum(bar_delta)

    # Cumulative delta trend (last 10 bars)
    delta_slope = np.polyfit(range(min(10, len(cum_delta))),
                             cum_delta[-10:] if len(cum_delta) >= 10 else cum_delta, 1)[0]

    # Volume climax
    avg_vol = np.mean(vols)
    climax_bars = [(i, vols[i]) for i in range(len(vols)) if vols[i] > avg_vol * 2.5]

    # Absorption: high volume + small body
    avg_body = np.mean(np.abs(closes - opens))
    absorption_bars = []
    for i in range(len(vols)):
        body = abs(closes[i] - opens[i])
        if vols[i] > avg_vol * 1.5 and body < avg_body * 0.5:
            absorption_bars.append({
                'idx':  i,
                'type': 'Absorption (Bullish)' if closes[i] >= opens[i] else 'Absorption (Bearish)',
                'vol':  int(vols[i]),
            })

    # Score
    of_score = 0
    if delta_slope > 0:
        of_score += 10
    elif delta_slope < 0:
        of_score -= 10

    # Recent climax on down move = bullish exhaustion
    recent_climax_up   = [c for c in climax_bars if c[0] >= len(vols)-5 and closes[c[0]] > opens[c[0]]]
    recent_climax_down = [c for c in climax_bars if c[0] >= len(vols)-5 and closes[c[0]] < opens[c[0]]]
    if recent_climax_up:
        of_score += 5
    if recent_climax_down:
        of_score -= 5

    recent_absorption = [a for a in absorption_bars if a['idx'] >= len(vols) - 5]
    if any('Bullish' in a['type'] for a in recent_absorption):
        of_score += 7
    if any('Bearish' in a['type'] for a in recent_absorption):
        of_score -= 7

    return {
        'cum_delta':          [round(float(d), 0) for d in cum_delta[-5:]],
        'delta_slope':        round(float(delta_slope), 2),
        'climax_bars':        len(climax_bars),
        'absorption_bars':    len(absorption_bars),
        'recent_absorption':  recent_absorption[-2:],
        'of_score':           of_score,
        'of_bias':            '🟢 BUYING PRESSURE' if of_score >= 8 else ('🔴 SELLING PRESSURE' if of_score <= -8 else '⚪ NEUTRAL'),
        'delta_trend':        '↑ RISING' if delta_slope > 0 else '↓ FALLING',
    }


# ═══════════════════════════════════════════════════════════════
#  MASTER ANALYSIS FUNCTION
# ═══════════════════════════════════════════════════════════════

def analyze_stock(symbol, hist=None, use_groww=True):
    if hist is None:
        hist = download_data(symbol)
    if hist.empty:
        return None

    groww_data = get_groww_data(symbol) if use_groww else None
    news       = get_finnhub_news(symbol)   if use_groww else []
    sentiment  = get_finnhub_sentiment(symbol) if use_groww else {'sentiment_score': 0, 'sentiment': 50}
    comparison = compare_data_sources(symbol, hist, groww_data)

    close_series  = hist['Close'].squeeze()
    volume_series = hist['Volume'].squeeze()
    high_series   = hist['High'].squeeze()
    low_series    = hist['Low'].squeeze()

    if comparison['recommended_source'] == 'groww' and groww_data:
        ltp            = groww_data['ltp']
        change_1d      = groww_data['change_pct']
        current_volume = groww_data['volume']
    else:
        ltp            = float(close_series.iloc[-1])
        change_1d      = float((close_series.iloc[-1]/close_series.iloc[-2]-1)*100) if len(close_series)>1 else 0
        current_volume = float(volume_series.iloc[-1])

    change_5d = float((close_series.iloc[-1]/close_series.iloc[-6]-1)*100) if len(close_series)>5 else 0
    avg_vol   = float(volume_series.tail(20).mean())
    vol_ratio = float(current_volume/avg_vol) if avg_vol > 0 else 1.0

    analysis = {
        'symbol':         symbol.replace('.NS',''),
        'sector':         SECTOR_MAP.get(symbol, 'Unknown'),
        'ltp':            round(ltp, 2),
        'change_1d':      round(change_1d, 2),
        'change_5d':      round(change_5d, 2),
        'volume_ratio':   round(vol_ratio, 2),
        'data_source':    comparison['recommended_source'],
        'data_accuracy':  comparison['accuracy'],
        'news_count':     len(news),
        'sentiment_score': sentiment['sentiment'],
        'latest_news':    news[:2] if news else [],
    }

    analysis['candlestick_patterns'] = detect_candlestick_patterns(hist)
    analysis['chart_patterns']       = detect_chart_patterns(hist)

    # ── Classic Technical Indicators ──
    try:
        analysis['rsi'] = round(float(ta.momentum.RSIIndicator(close_series, 14).rsi().iloc[-1]), 2)
    except:
        analysis['rsi'] = 50.0

    try:
        macd = ta.trend.MACD(close_series)
        analysis['macd']           = round(float(macd.macd().iloc[-1]), 3)
        analysis['macd_signal']    = round(float(macd.macd_signal().iloc[-1]), 3)
        analysis['macd_histogram'] = round(float(macd.macd_diff().iloc[-1]), 3)
    except:
        analysis.update({'macd': 0, 'macd_signal': 0, 'macd_histogram': 0})

    try:
        stoch = ta.momentum.StochasticOscillator(high_series, low_series, close_series)
        analysis['stoch'] = round(float(stoch.stoch().iloc[-1]), 2)
    except:
        analysis['stoch'] = 50.0

    try:
        adx = ta.trend.ADXIndicator(high_series, low_series, close_series)
        analysis['adx'] = round(float(adx.adx().iloc[-1]), 2)
    except:
        analysis['adx'] = 20.0

    analysis['sma_20'] = round(float(close_series.rolling(20).mean().iloc[-1]), 2)
    analysis['sma_50'] = round(float(close_series.rolling(50).mean().iloc[-1]), 2)

    try:
        bb = ta.volatility.BollingerBands(close_series)
        bb_upper = float(bb.bollinger_hband().iloc[-1])
        bb_lower = float(bb.bollinger_lband().iloc[-1])
        analysis['bb_upper']    = round(bb_upper, 2)
        analysis['bb_lower']    = round(bb_lower, 2)
        analysis['bb_position'] = round((ltp-bb_lower)/(bb_upper-bb_lower)*100,1) if bb_upper>bb_lower else 50
    except:
        analysis['bb_position'] = 50.0

    sr = calculate_support_resistance(hist, ltp)
    analysis.update(sr)

    # ── NEW ADVANCED MODULES ──
    sd    = detect_supply_demand_zones(hist, ltp)
    avwap = calculate_anchored_vwap(hist)
    vp    = calculate_volume_profile(hist)
    ls    = detect_liquidity_sweep(hist, ltp)
    fvg   = detect_fair_value_gaps(hist, ltp)
    of_   = analyze_order_flow(hist)

    analysis['supply_demand']     = sd
    analysis['anchored_vwap']     = avwap
    analysis['volume_profile']    = vp
    analysis['liquidity_sweep']   = ls
    analysis['fair_value_gap']    = fvg
    analysis['order_flow']        = of_

    # ── SCORING (existing + new modules) ──
    score = 50

    # RSI
    if analysis['rsi'] < 30:   score += 15
    elif analysis['rsi'] < 40: score += 10
    elif analysis['rsi'] > 70: score -= 15
    elif analysis['rsi'] > 60: score -= 10

    # MACD
    if analysis['macd'] > analysis['macd_signal']: score += 8
    else: score -= 8
    score += 2 if analysis['macd_histogram'] > 0 else -2

    # Stoch
    if analysis['stoch'] < 20:   score += 10
    elif analysis['stoch'] > 80: score -= 10

    # ADX
    if analysis['adx'] > 40:   score += 10
    elif analysis['adx'] > 25: score += 7

    # SMAs
    if ltp > analysis['sma_20']:             score += 5
    else:                                     score -= 5
    if ltp > analysis['sma_50']:             score += 5
    else:                                     score -= 5
    if analysis['sma_20'] > analysis['sma_50']: score += 5
    else:                                        score -= 5

    # BB
    if analysis['bb_position'] < 20:   score += 10
    elif analysis['bb_position'] > 80: score -= 10

    # Volume
    if vol_ratio > 2.0:   score += 10
    elif vol_ratio > 1.5: score += 7
    elif vol_ratio < 0.5: score -= 7

    # News sentiment
    if sentiment['sentiment'] > 60:   score += 5
    elif sentiment['sentiment'] < 40: score -= 5

    # Candlestick / chart patterns
    bullish_kw = ['Hammer','Bullish','Morning','Inv Head','Double Bottom','Ascending']
    bearish_kw = ['Shooting','Bearish','Evening','Head & Shoulders','Double Top','Descending']
    for pat in analysis['candlestick_patterns'] + analysis['chart_patterns']:
        if any(k in pat for k in bullish_kw): score += 5
        elif any(k in pat for k in bearish_kw): score -= 5

    # NEW: Supply & Demand
    score += sd['sd_score']

    # NEW: Anchored VWAP
    score += avwap.get('avwap_score', 0)

    # NEW: Volume Profile
    score += vp['vp_score']

    # NEW: Liquidity Sweep
    score += ls['ls_score']

    # NEW: Fair Value Gap
    score += fvg['fvg_score']

    # NEW: Order Flow
    score += of_['of_score']

    analysis['score'] = max(0, min(100, round(score)))

    if   analysis['score'] >= 75: analysis['signal'] = '🚀 STRONG BUY'
    elif analysis['score'] >= 60: analysis['signal'] = '✅ BUY'
    elif analysis['score'] >= 45: analysis['signal'] = '➡️ HOLD'
    elif analysis['score'] >= 30: analysis['signal'] = '⚠️ SELL'
    else:                          analysis['signal'] = '❌ STRONG SELL'

    support, resistance = analysis['support'], analysis['resistance']
    s2, r2 = analysis['s2'], analysis['r2']

    if analysis['score'] >= 60:
        analysis['entry']       = round(ltp, 2)
        analysis['stop_loss']   = round(support * 0.98, 2)
        analysis['target_1']    = round(resistance, 2)
        analysis['target_2']    = round(r2, 2)
        risk = analysis['entry'] - analysis['stop_loss']
        reward = analysis['target_1'] - analysis['entry']
        analysis['risk_reward'] = round(reward/risk, 2) if risk > 0 else 0
    elif analysis['score'] <= 40:
        analysis['entry']       = round(ltp, 2)
        analysis['stop_loss']   = round(resistance * 1.02, 2)
        analysis['target_1']    = round(support, 2)
        analysis['target_2']    = round(analysis['s2'], 2)
        risk = analysis['stop_loss'] - analysis['entry']
        reward = analysis['entry'] - analysis['target_1']
        analysis['risk_reward'] = round(reward/risk, 2) if risk > 0 else 0
    else:
        analysis['entry']       = ltp
        analysis['stop_loss']   = support
        analysis['target_1']    = resistance
        analysis['target_2']    = resistance
        risk = ltp - support
        reward = resistance - ltp
        analysis['risk_reward'] = round(reward/risk, 2) if risk > 0 else 0

    return analysis


# ═══════════════════════════════════════════════════════════════
#  REPORTING
# ═══════════════════════════════════════════════════════════════

def print_detailed_report(stock):
    print("\n" + "═"*110)
    print(f"📊 {stock['symbol']} ({stock['sector']}) — MULTI-SOURCE ANALYSIS REPORT")
    print("═"*110)
    print(f"\n💰 PRICE: ₹{stock['ltp']:.2f} | 1D: {stock['change_1d']:+.2f}% | 5D: {stock['change_5d']:+.2f}%")
    print(f"📊 Volume: {stock['volume_ratio']:.2f}x | Source: {stock['data_source'].upper()} ({stock['data_accuracy']:.1f}% accurate)")
    print(f"📰 News: {stock['news_count']} articles | Sentiment: {stock['sentiment_score']:.1f}% bullish")

    if stock['latest_news']:
        print(f"\n📰 LATEST NEWS:")
        for n in stock['latest_news']:
            print(f"   • {n['headline'][:80]}... ({n['source']})")

    print(f"\n🎯 SIGNAL: {stock['signal']} (Score: {stock['score']}/100)")

    if stock['candlestick_patterns']:
        print(f"\n🕯️ CANDLESTICK: {', '.join(stock['candlestick_patterns'][:3])}")
    if stock['chart_patterns']:
        print(f"📊 CHART:       {', '.join(stock['chart_patterns'][:2])}")

    print(f"\n💹 TRADE LEVELS: Entry ₹{stock['entry']:.2f} | SL ₹{stock['stop_loss']:.2f} | T1 ₹{stock['target_1']:.2f} | T2 ₹{stock['target_2']:.2f} | R:R 1:{stock['risk_reward']:.2f}")
    print(f"🎚️  PIVOTS: S1 ₹{stock['s1']:.2f} | S2 ₹{stock['s2']:.2f} | Pivot ₹{stock['pivot']:.2f} | R1 ₹{stock['r1']:.2f} | R2 ₹{stock['r2']:.2f}")
    print(f"📈 TECHNICALS: RSI {stock['rsi']:.1f} | MACD {stock['macd']:.3f} | Stoch {stock['stoch']:.1f} | ADX {stock['adx']:.1f}")

    # Advanced Modules
    sd  = stock['supply_demand']
    av  = stock['anchored_vwap']
    vp  = stock['volume_profile']
    ls  = stock['liquidity_sweep']
    fvg = stock['fair_value_gap']
    of_ = stock['order_flow']

    print(f"\n{'─'*110}")
    print(f"🏗️  SUPPLY & DEMAND: {sd['sd_bias']} (Score: {sd['sd_score']:+d})")
    if sd['demand_zones']:
        dz = sd['demand_zones'][0]
        print(f"   Nearest Demand Zone: ₹{dz['bottom']} – ₹{dz['top']} {'(FRESH)' if dz['fresh'] else '(Tested)'}")
    if sd['supply_zones']:
        sz = sd['supply_zones'][0]
        print(f"   Nearest Supply Zone: ₹{sz['bottom']} – ₹{sz['top']} {'(FRESH)' if sz['fresh'] else '(Tested)'}")
    if sd['near_demand']:
        print(f"   ⚡ Price NEAR DEMAND ZONE — potential reversal point")
    if sd['near_supply']:
        print(f"   ⚡ Price NEAR SUPPLY ZONE — potential rejection point")

    print(f"\n⚓ ANCHORED VWAP: {av.get('avwap_bias','⚪ NEUTRAL')} (Score: {av.get('avwap_score',0):+d})")
    if 'ytd_vwap'   in av: print(f"   YTD VWAP:        ₹{av['ytd_vwap']:.2f}")
    if 'swing_vwap' in av: print(f"   Swing Low VWAP:  ₹{av['swing_vwap']:.2f}")

    print(f"\n📊 VOLUME PROFILE: {vp['vp_bias']} (Score: {vp['vp_score']:+d})")
    print(f"   POC: ₹{vp['poc']} | VAH: ₹{vp['vah']} | VAL: ₹{vp['val']}")
    if vp['hvn_prices']: print(f"   HVN (support): {vp['hvn_prices']}")
    if vp['lvn_prices']: print(f"   LVN (momentum): {vp['lvn_prices']}")

    print(f"\n🌊 LIQUIDITY SWEEP: {ls['ls_bias']} (Score: {ls['ls_score']:+d})")
    if ls['recent_sweeps']:
        for sw in ls['recent_sweeps']:
            print(f"   ⚡ {sw['type']} at ₹{sw['level']}")
    else:
        print(f"   No recent sweeps detected")

    print(f"\n🕳️  FAIR VALUE GAP: {fvg['fvg_bias']} (Score: {fvg['fvg_score']:+d})")
    print(f"   Unfilled Bullish FVGs: {fvg['total_bull_fvg']} | Unfilled Bearish FVGs: {fvg['total_bear_fvg']}")
    if fvg['bullish_fvg']:
        g = fvg['bullish_fvg'][0]
        print(f"   Nearest Bull FVG: ₹{g['bottom']} – ₹{g['top']} (mid: ₹{g['mid']})")
    if fvg['bearish_fvg']:
        g = fvg['bearish_fvg'][0]
        print(f"   Nearest Bear FVG: ₹{g['bottom']} – ₹{g['top']} (mid: ₹{g['mid']})")

    print(f"\n💡 ORDER FLOW: {of_['of_bias']} (Score: {of_['of_score']:+d})")
    print(f"   Delta Trend: {of_['delta_trend']} | Climax Bars: {of_['climax_bars']} | Absorption Bars: {of_['absorption_bars']}")
    if of_['recent_absorption']:
        for ab in of_['recent_absorption']:
            print(f"   ⚡ {ab['type']} detected (vol: {ab['vol']:,})")

    print("═"*110)


def print_sector_report(results_df):
    """Print sector-wise summary."""
    print("\n" + "═"*110)
    print("🏢 SECTOR-WISE PERFORMANCE REPORT")
    print("═"*110)

    sector_groups = results_df.groupby('sector')

    sector_summary = []
    for sector, group in sector_groups:
        avg_score    = group['score'].mean()
        avg_chg_1d   = group['change_1d'].mean()
        avg_rsi      = group['rsi'].mean()
        strong_buys  = len(group[group['signal'] == '🚀 STRONG BUY'])
        buys         = len(group[group['signal'] == '✅ BUY'])
        sells        = len(group[group['signal'].isin(['⚠️ SELL','❌ STRONG SELL'])])
        best_stock   = group.loc[group['score'].idxmax(), 'symbol']
        worst_stock  = group.loc[group['score'].idxmin(), 'symbol']

        sector_summary.append({
            'Sector':      sector,
            'Stocks':      len(group),
            'Avg Score':   round(avg_score, 1),
            '1D Chg%':     round(avg_chg_1d, 2),
            'Avg RSI':     round(avg_rsi, 1),
            'Strong Buy':  strong_buys,
            'Buy':         buys,
            'Sell/Short':  sells,
            'Best Pick':   best_stock,
        })

    sector_df = pd.DataFrame(sector_summary).sort_values('Avg Score', ascending=False)
    print(sector_df.to_string(index=False))

    print(f"\n🏆 BEST SECTOR: {sector_df.iloc[0]['Sector']} (Avg Score: {sector_df.iloc[0]['Avg Score']})")
    print(f"⚠️  WORST SECTOR: {sector_df.iloc[-1]['Sector']} (Avg Score: {sector_df.iloc[-1]['Avg Score']})")
    print("═"*110)
    return sector_df


# ═══════════════════════════════════════════════════════════════
#  BACKTESTING
# ═══════════════════════════════════════════════════════════════

def backtest_stock(symbol):
    hist = download_data(symbol, period="1y")
    if hist.empty or len(hist) < 100:
        return None

    trades, equity = [], [1.0]
    in_position, entry_price = False, 0

    for i in range(60, len(hist)):
        sub_hist = hist.iloc[:i+1]
        analysis = analyze_stock(symbol, hist=sub_hist, use_groww=False)
        if analysis is None:
            continue
        signal = analysis['signal']
        close  = float(sub_hist['Close'].iloc[-1])

        if signal in ['✅ BUY', '🚀 STRONG BUY'] and not in_position:
            in_position, entry_price = True, close

        elif signal in ['⚠️ SELL', '❌ STRONG SELL'] and in_position:
            in_position = False
            ret = (close - entry_price) / entry_price
            trades.append(ret)
            equity.append(equity[-1] * (1 + ret))

    if in_position:
        ret = (float(hist['Close'].iloc[-1]) - entry_price) / entry_price
        trades.append(ret)
        equity.append(equity[-1] * (1 + ret))

    if not trades:
        return None

    total_return = equity[-1] - 1
    win_rate     = sum(1 for r in trades if r > 0) / len(trades)
    daily_ret    = pd.Series(equity).pct_change().dropna()
    sharpe       = daily_ret.mean() / daily_ret.std() * np.sqrt(252) if daily_ret.std() > 0 else 0

    return {
        'total_return': round(total_return * 100, 2),
        'num_trades':   len(trades),
        'win_rate':     round(win_rate * 100, 2),
        'sharpe_ratio': round(sharpe, 2),
    }


def print_backtest_report(symbol, results):
    print(f"\n{'─'*60}")
    print(f"📈 BACKTEST — {symbol.replace('.NS','')}")
    print(f"   Total Return:  {results['total_return']}%")
    print(f"   Trades:        {results['num_trades']}")
    print(f"   Win Rate:      {results['win_rate']}%")
    print(f"   Sharpe Ratio:  {results['sharpe_ratio']}")


# ═══════════════════════════════════════════════════════════════
#  VISUALIZATION
# ═══════════════════════════════════════════════════════════════

def plot_results(df, sector_df=None):
    fig = plt.figure(figsize=(22, 18))
    gs  = GridSpec(4, 3, figure=fig, hspace=0.35, wspace=0.3)

    # ── 1. Top 10 Scores ──
    ax1    = fig.add_subplot(gs[0, :])
    top10  = df.head(10)
    colors = ['darkgreen' if s>=75 else 'green' if s>=60 else 'orange' if s>=45 else 'red' for s in top10['score']]
    bars   = ax1.barh(range(len(top10)), top10['score'], color=colors, alpha=0.85, edgecolor='black', lw=1.2)
    for bar, row in zip(bars, top10.itertuples()):
        ax1.text(bar.get_width()+1, bar.get_y()+bar.get_height()/2,
                 f"{int(bar.get_width())}", va='center', fontsize=8)
    ax1.set_yticks(range(len(top10)))
    ax1.set_yticklabels([f"{r.symbol} ({r.sector})" for r in top10.itertuples()], fontsize=9)
    for v, col, lbl in [(75,'darkgreen','Strong Buy'),(60,'green','Buy'),(45,'orange','Hold')]:
        ax1.axvline(v, color=col, ls='--', alpha=0.5, label=lbl)
    ax1.set_title('🏆 TOP 10 CONVICTION SCORES', fontsize=13, fontweight='bold')
    ax1.legend(loc='lower right')
    ax1.invert_yaxis()
    ax1.grid(axis='x', alpha=0.3)

    # ── 2. Sector Avg Score ──
    ax2 = fig.add_subplot(gs[1, 0])
    if sector_df is not None and len(sector_df) > 0:
        s_colors = ['#2ecc71' if s>=60 else '#e74c3c' if s<45 else '#f39c12' for s in sector_df['Avg Score']]
        ax2.barh(sector_df['Sector'], sector_df['Avg Score'], color=s_colors, alpha=0.85, edgecolor='black', lw=1)
        ax2.set_title('🏢 SECTOR AVG SCORE', fontsize=11, fontweight='bold')
        ax2.axvline(60, color='green', ls='--', alpha=0.5)
        ax2.grid(axis='x', alpha=0.3)
        ax2.invert_yaxis()

    # ── 3. RSI Distribution ──
    ax3 = fig.add_subplot(gs[1, 1])
    counts, bins, patches = ax3.hist(df['rsi'], bins=15, color='purple', alpha=0.7, edgecolor='black')
    for i, patch in enumerate(patches):
        if bins[i] < 30: patch.set_facecolor('green')
        elif bins[i] > 70: patch.set_facecolor('red')
    ax3.axvline(30, color='green', ls='--', lw=2, label='Oversold')
    ax3.axvline(70, color='red',   ls='--', lw=2, label='Overbought')
    ax3.set_title('📈 RSI DISTRIBUTION', fontsize=11, fontweight='bold')
    ax3.legend(); ax3.grid(alpha=0.3)

    # ── 4. Volume vs Score ──
    ax4 = fig.add_subplot(gs[1, 2])
    sc  = ax4.scatter(df['volume_ratio'], df['score'], c=df['score'], cmap='RdYlGn',
                      s=150, alpha=0.8, edgecolors='black', lw=1.2)
    for _, row in df.iterrows():
        ax4.annotate(row['symbol'], (row['volume_ratio'], row['score']), fontsize=6, ha='center', va='bottom')
    ax4.axhline(60, color='green', ls='--', alpha=0.5)
    ax4.axvline(1.5, color='blue', ls='--', alpha=0.5)
    ax4.set_title('📊 VOLUME vs SCORE', fontsize=11, fontweight='bold')
    ax4.set_xlabel('Volume Ratio'); ax4.set_ylabel('Score')
    ax4.grid(alpha=0.3)
    plt.colorbar(sc, ax=ax4, label='Score')

    # ── 5. Signal Distribution ──
    ax5 = fig.add_subplot(gs[2, 0])
    sig_counts = df['signal'].value_counts()
    pie_colors = {'🚀 STRONG BUY':'darkgreen','✅ BUY':'green','➡️ HOLD':'orange',
                  '⚠️ SELL':'orangered','❌ STRONG SELL':'darkred'}
    pcols = [pie_colors.get(s,'gray') for s in sig_counts.index]
    wedges, texts, autos = ax5.pie(sig_counts.values, labels=sig_counts.index,
                                   autopct='%1.0f%%', startangle=90, colors=pcols)
    for a in autos: a.set_color('white'); a.set_fontsize(9); a.set_fontweight('bold')
    ax5.set_title('🎯 SIGNAL DISTRIBUTION', fontsize=11, fontweight='bold')

    # ── 6. Supply/Demand Score ──
    ax6 = fig.add_subplot(gs[2, 1])
    sd_scores = df['symbol'].apply(lambda _: 0)  # placeholder — extract below
    sd_vals = []
    for _, row in df.iterrows():
        try:   sd_vals.append(row['supply_demand']['sd_score'])
        except: sd_vals.append(0)
    sd_colors = ['green' if v>0 else 'red' if v<0 else 'gray' for v in sd_vals]
    ax6.bar(df['symbol'], sd_vals, color=sd_colors, alpha=0.8, edgecolor='black', lw=0.8)
    ax6.axhline(0, color='black', lw=1)
    ax6.set_title('🏗️ S&D ZONE SCORE', fontsize=11, fontweight='bold')
    ax6.set_xticklabels(df['symbol'], rotation=45, ha='right', fontsize=7)
    ax6.grid(axis='y', alpha=0.3)

    # ── 7. Order Flow Delta ──
    ax7 = fig.add_subplot(gs[2, 2])
    of_scores = []
    for _, row in df.iterrows():
        try:   of_scores.append(row['order_flow']['of_score'])
        except: of_scores.append(0)
    of_colors = ['#27ae60' if v>0 else '#e74c3c' for v in of_scores]
    ax7.barh(df['symbol'], of_scores, color=of_colors, alpha=0.85, edgecolor='black', lw=0.8)
    ax7.axvline(0, color='black', lw=1)
    ax7.set_title('💡 ORDER FLOW SCORE', fontsize=11, fontweight='bold')
    ax7.grid(axis='x', alpha=0.3)

    # ── 8. FVG + LiqSweep combined ──
    ax8 = fig.add_subplot(gs[3, :])
    fvg_bull, fvg_bear, ls_scores = [], [], []
    for _, row in df.iterrows():
        try:   fvg_bull.append(row['fair_value_gap']['total_bull_fvg'])
        except: fvg_bull.append(0)
        try:   fvg_bear.append(row['fair_value_gap']['total_bear_fvg'])
        except: fvg_bear.append(0)
        try:   ls_scores.append(row['liquidity_sweep']['ls_score'])
        except: ls_scores.append(0)

    x = np.arange(len(df))
    width = 0.28
    ax8.bar(x - width,   fvg_bull,  width, label='Bull FVG Count',  color='#27ae60', alpha=0.8)
    ax8.bar(x,           fvg_bear,  width, label='Bear FVG Count',  color='#e74c3c', alpha=0.8)
    ax8.bar(x + width,   ls_scores, width, label='Liq Sweep Score', color='#3498db', alpha=0.8)
    ax8.set_xticks(x)
    ax8.set_xticklabels(df['symbol'], rotation=45, ha='right', fontsize=7)
    ax8.axhline(0, color='black', lw=1)
    ax8.legend(fontsize=9)
    ax8.set_title('🕳️ FVG + 🌊 LIQUIDITY SWEEP BREAKDOWN', fontsize=11, fontweight='bold')
    ax8.grid(axis='y', alpha=0.3)

    plt.suptitle('NSE ADVANCED SCANNER v7.0 — MULTI-SOURCE + SMART MONEY ANALYSIS',
                 fontsize=15, fontweight='bold', y=0.99)
    plt.tight_layout()
    plt.show()


# ═══════════════════════════════════════════════════════════════
#  MAIN SCANNER
# ═══════════════════════════════════════════════════════════════

def run_scanner():
    print("🚀 NSE ADVANCED MULTI-SOURCE SCANNER v7.0")
    print("═"*110)
    print("📊 Sources: Groww + Finnhub + yfinance")
    print("🧠 Analytics: S&D Zones | Anchored VWAP | Volume Profile | Liquidity Sweep | FVG | Order Flow")
    print("🏢 NEW: Sector-wise performance breakdown")
    if not groww_enabled:
        print("⚠️  Groww quote unavailable — using yfinance for all stocks")
    print("═"*110)

    results = []
    for i, symbol in enumerate(NSE_UNIVERSE, 1):
        print(f"[{i:02d}/{len(NSE_UNIVERSE)}] {symbol.replace('.NS',''):15s}", end=" ")
        stock = analyze_stock(symbol)
        if stock:
            results.append(stock)
            avwap_bias = stock['anchored_vwap'].get('avwap_bias', '⚪')[:2]
            sd_bias    = stock['supply_demand']['sd_bias'][:2]
            fvg_bias   = stock['fair_value_gap']['fvg_bias'][:2]
            of_bias    = stock['order_flow']['of_bias'][:2]
            print(f"✅ Score:{stock['score']:3d} | {stock['signal'][:12]} | AVWAP:{avwap_bias} SD:{sd_bias} FVG:{fvg_bias} OF:{of_bias}")
        else:
            print("❌ No data")

    if not results:
        print("\n❌ No data available")
        return

    df = pd.DataFrame(results).sort_values('score', ascending=False)

    # ── Top 10 ──
    print("\n" + "═"*110)
    print("🏆 TOP OPPORTUNITIES")
    print("═"*110)
    display_cols = ['symbol', 'sector', 'score', 'signal', 'ltp', 'change_1d',
                    'rsi', 'volume_ratio', 'data_source', 'sentiment_score']
    print(df[display_cols].head(10).to_string(index=False))

    # ── Detailed reports for top 3 ──
    print("\n" + "═"*110)
    print("📋 TOP 3 DETAILED REPORTS")
    print("═"*110)
    for i in range(min(3, len(df))):
        print_detailed_report(df.iloc[i].to_dict())

    # ── Sector Report ──
    sector_df = print_sector_report(df)

    # ── Backtests ──
    print("\n" + "═"*110)
    print("🔍 BACKTEST RESULTS FOR TOP 3")
    print("═"*110)
    for i in range(min(3, len(df))):
        sym = df.iloc[i]['symbol'] + '.NS'
        bt  = backtest_stock(sym)
        if bt: print_backtest_report(sym, bt)
        else:  print(f"   No backtest data for {sym}")

    # ── Summary ──
    print("\n" + "═"*110)
    print("📊 SCAN SUMMARY")
    print("═"*110)
    print(f"Total Stocks Analyzed : {len(df)}")
    print(f"Data Sources          : yfinance={len(df[df['data_source']=='yfinance'])}, groww={len(df[df['data_source']=='groww'])}")
    print(f"Average Accuracy      : {df['data_accuracy'].mean():.1f}%")
    print(f"Average Score         : {df['score'].mean():.1f}")
    print(f"Stocks with News      : {len(df[df['news_count']>0])}")
    print(f"Average Volume Ratio  : {df['volume_ratio'].mean():.2f}x")
    print(f"Strong Buy Signals    : {len(df[df['signal']=='🚀 STRONG BUY'])}")
    print(f"Buy Signals           : {len(df[df['signal']=='✅ BUY'])}")
    print(f"Sell/Short Signals    : {len(df[df['signal'].isin(['⚠️ SELL','❌ STRONG SELL'])])}")
    print("═"*110)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M")

    # Flatten nested columns for CSV
    csv_df = df[['symbol','sector','score','signal','ltp','change_1d','change_5d',
                 'volume_ratio','rsi','macd','stoch','adx','sma_20','sma_50',
                 'bb_position','support','resistance','pivot','r1','r2','s1','s2',
                 'entry','stop_loss','target_1','target_2','risk_reward',
                 'data_source','data_accuracy','news_count','sentiment_score']].copy()
    csv_df.to_csv(f'nse_advanced_{timestamp}.csv', index=False)
    print(f"\n💾 Saved: nse_advanced_{timestamp}.csv")

    plot_results(df, sector_df)
    return df


if __name__ == "__main__":
    df = run_scanner()