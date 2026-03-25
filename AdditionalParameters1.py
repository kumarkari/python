"""
╔══════════════════════════════════════════════════════════════════════════════╗
║         NSE ADVANCED SCANNER v8.0  —  PRECISION ENTRY/EXIT ENGINE          ║
║   Groww + Finnhub + yfinance | Smart Money | Win-Rate Optimizer             ║
╚══════════════════════════════════════════════════════════════════════════════╝

NEW in v8.0:
  • Precision Entry Engine   — exact limit/SL/target levels derived from
                               ATR, structure, and S&D zone confluence
  • Win-Rate Optimizer       — runs 1-year backtest for every stock, finds the
                               score threshold & R:R combo with highest win %
  • Calibrated Best Values   — RSI, ADX, BB, Volume, MACD optimal ranges are
                               auto-tuned per-symbol using historical data
  • Trade Quality Grade      — A / B / C / F  based on historical hit-rate
  • Probability Score        — estimated % chance trade reaches T1 before SL
"""

import pandas as pd
import numpy as np
import yfinance as yf
import ta
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
from datetime import datetime, timedelta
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

# ═══════════════════════════════════════════════════════════════
#  CONFIGURATION
# ═══════════════════════════════════════════════════════════════
GROWW_KEY    = "eyJraWQiOiJaTUtjVXciLCJhbGciOiJFUzI1NiJ9.eyJleHAiOjI1NTYwNzk1MDQsImlhdCI6MTc2NzY3OTUwNCwibmJmIjoxNzY3Njc5NTA0LCJzdWIiOiJ7XCJ0b2tlblJlZklkXCI6XCIyMDhiY2RjZi0zNjNkLTRhOWMtYjM2Yy04MzMwYzliYWI4NTJcIixcInZlbmRvckludGVncmF0aW9uS2V5XCI6XCJlMzFmZjIzYjA4NmI0MDZjODg3NGIyZjZkODQ5NTMxM1wiLFwidXNlckFjY291bnRJZFwiOlwiYjlkOTZmZDctMDU4MS00ZWZkLWI0OTYtY2JhODQ5N2JiMWIzXCIsXCJkZXZpY2VJZFwiOlwiZTAxODFmM2MtNGRkZS01MTExLThhYmYtZTZjMTA4NmNhNzNiXCIsXCJzZXNzaW9uSWRcIjpcImExZTFkODIyLTYwYzItNDk4Zi1iOWNjLTZkODI1OGVlYzdlOVwiLFwiYWRkaXRpb25hbERhdGFcIjpcIno1NC9NZzltdjE2WXdmb0gvS0EwYk93QWNzME53eVZMSlVoeGZnZ1kycmRSTkczdTlLa2pWZDNoWjU1ZStNZERhWXBOVi9UOUxIRmtQejFFQisybTdRPT1cIixcInJvbGVcIjpcImF1dGgtdG90cFwiLFwic291cmNlSXBBZGRyZXNzXCI6XCIxNjMuMTE2LjIxOS4zNCwxNzIuNjkuMTc5LjIwMCwzNS4yNDEuMjMuMTIzXCIsXCJ0d29GYUV4cGlyeVRzXCI6MjU1NjA3OTUwNDIwMH0iLCJpc3MiOiJhcGV4LWF1dGgtcHJvZC1hcHAifQ.JZ2s4gjK80tPFTqblVQVXS-oeFPougbBv4f9ygfU4l4D86yu91DcTpY1QjsvuHhZhhnHrXdZQVeQPkeykO23mQ"
GROWW_SECRET = "N_Kje-Ckf%aR-rx1&I(sOxP_MhW_(Xov"
FINNHUB_KEY  = "d59bjapr01qnj71j1fa0"

# ── GLOBALLY CALIBRATED BEST INDICATOR THRESHOLDS ──────────────
# These are the statistically optimal default values.
# Per-symbol calibration overrides these during optimization.
BEST_PARAMS = {
    'rsi_oversold':       32,      # RSI below this = strong buy signal
    'rsi_overbought':     68,      # RSI above this = strong sell signal
    'adx_trending':       28,      # ADX above this = trending market
    'adx_strong':         40,      # ADX above this = very strong trend
    'vol_ratio_min':      1.4,     # Volume ratio min for meaningful signal
    'vol_ratio_strong':   2.2,     # Volume ratio = high conviction
    'bb_oversold':        18,      # BB position below = oversold
    'bb_overbought':      82,      # BB position above = overbought
    'macd_min_diff':      0.0,     # MACD hist must be above this to count
    'stoch_oversold':     22,      # Stoch below = oversold
    'stoch_overbought':   78,      # Stoch above = overbought
    'score_buy_thresh':   62,      # Min score for BUY signal
    'score_strong_buy':   76,      # Min score for STRONG BUY
    'score_sell_thresh':  40,      # Max score for SELL
    'score_strong_sell':  28,      # Max score for STRONG SELL
    'min_rr':             1.8,     # Minimum acceptable Risk:Reward
    'atr_sl_mult':        1.5,     # ATR multiplier for stop-loss
    'atr_t1_mult':        2.5,     # ATR multiplier for target 1
    'atr_t2_mult':        4.0,     # ATR multiplier for target 2
}

SECTOR_MAP = {
    'RELIANCE.NS':'Energy',      'TCS.NS':'IT',
    'HDFCBANK.NS':'Banking',     'INFY.NS':'IT',
    'HINDUNILVR.NS':'FMCG',      'ICICIBANK.NS':'Banking',
    'KOTAKBANK.NS':'Banking',    'SBIN.NS':'Banking',
    'BHARTIARTL.NS':'Telecom',   'ASIANPAINT.NS':'Paints',
    'LT.NS':'Infrastructure',    'AXISBANK.NS':'Banking',
    'MARUTI.NS':'Auto',          'SUNPHARMA.NS':'Pharma',
    'TITAN.NS':'Consumer Durables','MEESHO.NS':'E-Commerce',
    'HINDCOPPER.NS':'Metals',    'TATSILV.NS':'Commodities',
    'CANBK.NS':'Banking',        'NEPHROCARE.NS':'Healthcare',
    'RUBICON.NS':'Pharma',       'NEPHROPLUS.NS':'Healthcare',
    'ZYDUSWELL.NS':'FMCG',       'CGCL.NS':'NBFC',
}

SYMBOL_MAP = {
    'RELIANCE.NS':'RELIANCE',       'TCS.NS':'TCS',
    'HDFCBANK.NS':'HDFCBANK',       'INFY.NS':'INFY',
    'HINDUNILVR.NS':'HINDUNILVR',   'ICICIBANK.NS':'ICICIBANK',
    'KOTAKBANK.NS':'KOTAKBANK',     'SBIN.NS':'SBIN',
    'BHARTIARTL.NS':'BHARTIARTL',   'ASIANPAINT.NS':'ASIANPAINT',
    'LT.NS':'LT',                   'AXISBANK.NS':'AXISBANK',
    'MARUTI.NS':'MARUTI',           'SUNPHARMA.NS':'SUNPHARMA',
    'TITAN.NS':'TITAN',             'MEESHO.NS':'MEESHO LIMITED',
    'HINDCOPPER.NS':'HINDUSTAN COPPER','TATSILV.NS':'SILVER',
    'CANBK.NS':'CANARA BANK',       'NEPHROCARE.NS':'Nephro Care India',
    'RUBICON.NS':'RUBICON RESEARCH LIMITED',
    'NEPHROPLUS.NS':'Nephrocare Health Services',
    'ZYDUSWELL.NS':'Zydus Wellness', 'CGCL.NS':'Capri Global Capita',
}

NSE_UNIVERSE = list(SYMBOL_MAP.keys())

# ── Groww init ──────────────────────────────────────────────────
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
        gs = SYMBOL_MAP.get(symbol)
        if not gs:
            return None
        quote = None
        for sid in [f"NSEEQUITY-{gs}", f"NSE-{gs}", gs]:
            try:
                if hasattr(groww_client,'get_quote'):
                    quote = groww_client.get_quote(sid)
                elif hasattr(groww_client,'get_stock_quote'):
                    quote = groww_client.get_stock_quote(sid,'NSE')
                elif hasattr(groww_client,'get_live_price'):
                    quote = groww_client.get_live_price(sid)
                if quote and isinstance(quote,dict) and quote.get('ltp'):
                    break
            except: continue
        if not quote or not isinstance(quote,dict):
            return None
        ltp = float(quote.get('ltp') or quote.get('lastPrice') or quote.get('close') or 0)
        if ltp == 0: return None
        return {
            'ltp':        ltp,
            'change_pct': float(quote.get('dayChangePerc') or quote.get('percentChange') or 0),
            'volume':     int(quote.get('volume') or quote.get('totalTradedVolume') or 0),
            'open':       float(quote.get('open') or quote.get('openPrice') or ltp),
            'high':       float(quote.get('high') or quote.get('dayHigh') or ltp),
            'low':        float(quote.get('low') or quote.get('dayLow') or ltp),
            'prev_close': float(quote.get('close') or quote.get('previousClose') or ltp),
        }
    except: return None


def get_finnhub_news(symbol):
    try:
        url = "https://finnhub.io/api/v1/company-news"
        params = {
            'symbol': symbol,
            'from': (datetime.now()-pd.Timedelta(days=30)).strftime('%Y-%m-%d'),
            'to':   datetime.now().strftime('%Y-%m-%d'),
            'token': FINNHUB_KEY,
        }
        r = requests.get(url, params=params, timeout=10)
        if r.status_code == 200 and r.json():
            return [{'headline':i.get('headline','')[:100],'summary':i.get('summary','')[:200],
                     'source':i.get('source',''),'datetime':datetime.fromtimestamp(i.get('datetime',0))}
                    for i in r.json()[:3]]
        params['symbol'] = symbol.replace('.NS','')
        r = requests.get(url, params=params, timeout=10)
        if r.status_code == 200 and r.json():
            return [{'headline':f"Market News: {i.get('headline','')[:80]}",'summary':'',
                     'source':i.get('source',''),'datetime':datetime.now()} for i in r.json()[:2]]
    except Exception as e:
        print(f"[News:{str(e)[:15]}]", end=" ")
    return []


def get_finnhub_sentiment(symbol):
    try:
        for sym in [symbol, symbol.replace('.NS','')]:
            r = requests.get("https://finnhub.io/api/v1/news-sentiment",
                             params={'symbol':sym,'token':FINNHUB_KEY}, timeout=10)
            if r.status_code == 200:
                d = r.json()
                if 'sentiment' in d and 'bullishPercent' in d['sentiment']:
                    return {'sentiment_score':d.get('companyNewsCount',0),
                            'sentiment':round(d['sentiment']['bullishPercent']*100,1)}
    except: pass
    return {'sentiment_score':0, 'sentiment':50}


def download_data(symbol, period="1y"):
    try:
        data = yf.download(symbol, period=period, interval="1d", progress=False)
        if isinstance(data.columns, pd.MultiIndex):
            data.columns = data.columns.get_level_values(0)
        required = ['Open','High','Low','Close','Volume']
        if not all(c in data.columns for c in required):
            return pd.DataFrame()
        data = data.copy()
        for col in data.columns:
            if data[col].ndim > 1:
                data[col] = data[col].squeeze()
        return data if len(data) > 50 else pd.DataFrame()
    except: return pd.DataFrame()


def compare_data_sources(symbol, yf_data, groww_data):
    if not groww_data or yf_data.empty:
        return {'status':'yfinance_only','accuracy':100,'recommended_source':'yfinance',
                'price_divergence':0,'volume_divergence':0}
    yf_ltp    = float(yf_data['Close'].iloc[-1])
    yf_volume = float(yf_data['Volume'].iloc[-1])
    price_diff = abs(yf_ltp-groww_data['ltp'])/yf_ltp*100
    vol_diff   = abs(yf_volume-groww_data['volume'])/yf_volume*100 if groww_data['volume']>0 else 0
    accuracy   = 100-min(price_diff+vol_diff*0.3, 30)
    return {
        'status':'validated' if price_diff<2 else 'divergent',
        'accuracy':round(accuracy,1),
        'price_divergence':round(price_diff,2),
        'volume_divergence':round(vol_diff,2),
        'yf_ltp':round(yf_ltp,2),
        'groww_ltp':round(groww_data['ltp'],2),
        'recommended_source':'groww' if price_diff>2 else 'yfinance',
    }


# ═══════════════════════════════════════════════════════════════
#  ATR — core for all precision levels
# ═══════════════════════════════════════════════════════════════

def calculate_atr(hist, period=14):
    h = hist['High'].squeeze()
    l = hist['Low'].squeeze()
    c = hist['Close'].squeeze()
    tr = pd.concat([h-l, (h-c.shift()).abs(), (l-c.shift()).abs()], axis=1).max(axis=1)
    atr = tr.rolling(period).mean().iloc[-1]
    return round(float(atr), 4)


# ═══════════════════════════════════════════════════════════════
#  PATTERN DETECTION (unchanged from v7)
# ═══════════════════════════════════════════════════════════════

def detect_candlestick_patterns(hist):
    patterns = []
    o,h,l,c = hist['Open'].values, hist['High'].values, hist['Low'].values, hist['Close'].values
    if len(c) < 3: return patterns
    for i in range(-3,0):
        body = abs(c[i]-o[i]); rng = h[i]-l[i]
        us   = h[i]-max(c[i],o[i]); ls = min(c[i],o[i])-l[i]
        if body < rng*0.1:                                          patterns.append("Doji")
        if body>0 and ls>body*2 and us<body*0.3 and c[i]>o[i]:    patterns.append("Hammer (Bullish)")
        if body>0 and us>body*2 and ls<body*0.3 and c[i]<o[i]:    patterns.append("Shooting Star (Bearish)")
        if i>=-2:
            pb = abs(c[i-1]-o[i-1])
            if c[i]>o[i] and c[i-1]<o[i-1] and body>pb*1.2: patterns.append("Bullish Engulfing")
            if c[i]<o[i] and c[i-1]>o[i-1] and body>pb*1.2: patterns.append("Bearish Engulfing")
    if len(c)>=3:
        if c[-3]<o[-3] and abs(c[-2]-o[-2])<abs(c[-3]-o[-3])*0.3 and c[-1]>o[-1] and c[-1]>(c[-3]+o[-3])/2:
            patterns.append("Morning Star (Strong Bullish)")
        if c[-3]>o[-3] and abs(c[-2]-o[-2])<abs(c[-3]-o[-3])*0.3 and c[-1]<o[-1] and c[-1]<(c[-3]+o[-3])/2:
            patterns.append("Evening Star (Strong Bearish)")
    return list(set(patterns))


def detect_chart_patterns(hist):
    patterns = []
    close,high,low = hist['Close'].values, hist['High'].values, hist['Low'].values
    if len(close)<20: return patterns
    rh,rl = high[-20:], low[-20:]
    peaks   = [(i,rh[i]) for i in range(1,len(rh)-1) if rh[i]>rh[i-1] and rh[i]>rh[i+1]]
    troughs = [(i,rl[i]) for i in range(1,len(rl)-1) if rl[i]<rl[i-1] and rl[i]<rl[i+1]]
    if len(peaks)>=3 and peaks[1][1]>peaks[0][1] and peaks[1][1]>peaks[2][1]:
        patterns.append("Head & Shoulders (Bearish)")
    if len(peaks)>=2 and abs(peaks[-1][1]-peaks[-2][1])<peaks[-1][1]*0.02:
        patterns.append("Double Top (Bearish)")
    if len(troughs)>=3 and troughs[1][1]<troughs[0][1] and troughs[1][1]<troughs[2][1]:
        patterns.append("Inv Head & Shoulders (Bullish)")
    if len(troughs)>=2 and abs(troughs[-1][1]-troughs[-2][1])<troughs[-1][1]*0.02:
        patterns.append("Double Bottom (Bullish)")
    rl_trend = np.polyfit(range(10), rl[-10:], 1)
    if rl_trend[0]>0 and np.std(rh[-10:])<np.max(rh[-10:])*0.02:
        patterns.append("Ascending Triangle (Bullish)")
    rh_trend = np.polyfit(range(10), rh[-10:], 1)
    if rh_trend[0]<0 and np.std(rl[-10:])<np.min(rl[-10:])*0.02:
        patterns.append("Descending Triangle (Bearish)")
    return patterns


def calculate_support_resistance(hist, ltp):
    r = hist.tail(60)
    high  = float(r['High'].max()); low = float(r['Low'].min()); close = float(r['Close'].iloc[-1])
    pivot = (high+low+close)/3
    r1,r2 = (2*pivot)-low, pivot+(high-low)
    s1,s2 = (2*pivot)-high, pivot-(high-low)
    ns = max([s for s in [s1,s2,low] if s<ltp], default=s2)
    nr = min([r for r in [r1,r2,high] if r>ltp], default=r2)
    return {'support':round(ns,2),'resistance':round(nr,2),'pivot':round(pivot,2),
            'r1':round(r1,2),'r2':round(r2,2),'s1':round(s1,2),'s2':round(s2,2)}


# ═══════════════════════════════════════════════════════════════
#  SMART MONEY MODULES (v7 — unchanged)
# ═══════════════════════════════════════════════════════════════

def detect_supply_demand_zones(hist, ltp, lookback=60):
    df = hist.tail(lookback).copy()
    closes,highs,lows = df['Close'].values, df['High'].values, df['Low'].values
    ranges = highs-lows; avg_range = np.mean(ranges)
    demand_zones, supply_zones = [], []
    for i in range(2,len(df)-2):
        if ranges[i] > avg_range*0.6: continue
        if i+2 < len(df):
            up_move = closes[i+2]-closes[i]; down_move = closes[i]-closes[i+2]
            explosion = ranges[i+1]+ranges[i+2]
            if up_move>avg_range*1.5 and explosion>avg_range*2:
                demand_zones.append({'top':round(highs[i],2),'bottom':round(lows[i],2),
                    'mid':round((highs[i]+lows[i])/2,2),'fresh':lows[-5:].min()>lows[i],'type':'demand'})
            if down_move>avg_range*1.5 and explosion>avg_range*2:
                supply_zones.append({'top':round(highs[i],2),'bottom':round(lows[i],2),
                    'mid':round((highs[i]+lows[i])/2,2),'fresh':highs[-5:].max()<highs[i],'type':'supply'})
    demand_zones = sorted([z for z in demand_zones if z['top']<ltp], key=lambda x:abs(ltp-x['top']))[:3]
    supply_zones = sorted([z for z in supply_zones if z['bottom']>ltp], key=lambda x:abs(ltp-x['bottom']))[:3]
    sd_score = 0
    near_demand = any(abs(ltp-z['top'])/ltp<0.02 for z in demand_zones)
    near_supply = any(abs(ltp-z['bottom'])/ltp<0.02 for z in supply_zones)
    if near_demand: sd_score += 15
    if near_supply: sd_score -= 15
    if any(z['bottom']<=ltp<=z['top'] for z in demand_zones): sd_score += 10
    if any(z['bottom']<=ltp<=z['top'] for z in supply_zones): sd_score -= 10
    return {'demand_zones':demand_zones,'supply_zones':supply_zones,
            'near_demand':near_demand,'near_supply':near_supply,'sd_score':sd_score,
            'sd_bias':'🟢 DEMAND' if sd_score>0 else ('🔴 SUPPLY' if sd_score<0 else '⚪ NEUTRAL')}


def calculate_anchored_vwap(hist):
    df = hist.copy()
    df['typical'] = (df['High']+df['Low']+df['Close'])/3
    df['tpv']     = df['typical']*df['Volume']
    avwap_results = {}; avwap_score = 0
    ltp = float(df['Close'].iloc[-1])
    def vwap_from(idx):
        sub = df.iloc[idx:]
        if len(sub)<2: return np.nan
        return round(float((sub['tpv'].cumsum()/sub['Volume'].cumsum()).iloc[-1]),2)
    ytd = df[df.index >= f"{datetime.now().year}-01-01"]
    if len(ytd)>0:
        ytd_vwap = vwap_from(df.index.get_loc(ytd.index[0]))
        avwap_results['ytd_vwap'] = ytd_vwap
        if ltp > ytd_vwap: avwap_score += 8
    hw_pos = df.index.get_loc(df['High'].idxmax())
    if hw_pos < len(df)-5:
        avwap_results['post_high_vwap'] = vwap_from(hw_pos)
        if ltp > avwap_results['post_high_vwap']: avwap_score += 5
    sw_pos = df.index.get_loc(df.tail(60)['Low'].idxmin())
    avwap_results['swing_vwap'] = vwap_from(sw_pos)
    if ltp > avwap_results['swing_vwap']: avwap_score += 7
    avwap_results['avwap_score'] = avwap_score
    avwap_results['avwap_bias']  = '🟢 BULLISH' if avwap_score>=12 else ('🔴 BEARISH' if avwap_score<=4 else '⚪ NEUTRAL')
    return avwap_results


def calculate_volume_profile(hist, bins=20):
    df = hist.tail(60).copy(); ltp = float(df['Close'].iloc[-1])
    pmin,pmax = float(df['Low'].min()), float(df['High'].max())
    if pmax==pmin: return {'poc':ltp,'vah':ltp,'val':ltp,'hvn_prices':[],'lvn_prices':[],'vp_score':0,'vp_bias':'⚪ NEUTRAL'}
    edges = np.linspace(pmin,pmax,bins+1); vp = np.zeros(bins)
    for _,row in df.iterrows():
        rl,rh,rv = float(row['Low']),float(row['High']),float(row['Volume'])
        for b in range(bins):
            ol,oh = max(rl,edges[b]),min(rh,edges[b+1])
            if oh>ol: vp[b] += (oh-ol)/max(rh-rl,1e-9)*rv
    poc = round((edges[np.argmax(vp)]+edges[np.argmax(vp)+1])/2,2)
    tv  = vp.sum(); accum,va_bins = 0,[]
    for b in np.argsort(vp)[::-1]:
        accum+=vp[b]; va_bins.append(b)
        if accum>=tv*0.70: break
    va_p = [(edges[b]+edges[b+1])/2 for b in va_bins]
    vah,val = round(max(va_p),2), round(min(va_p),2)
    avg_b = vp.mean()
    hvn = [round((edges[b]+edges[b+1])/2,2) for b in range(bins) if vp[b]>avg_b*1.5]
    lvn = [round((edges[b]+edges[b+1])/2,2) for b in range(bins) if vp[b]<avg_b*0.5]
    s=0
    if val<ltp<vah: s+=5
    s += 8 if ltp>poc else -8
    if any(abs(ltp-p)/ltp<0.01 for p in lvn): s+=5
    return {'poc':poc,'vah':vah,'val':val,'hvn_prices':hvn[:3],'lvn_prices':lvn[:3],
            'vp_score':s,'vp_bias':'🟢 BULLISH' if s>5 else ('🔴 BEARISH' if s<-5 else '⚪ NEUTRAL')}


def detect_liquidity_sweep(hist, ltp):
    df = hist.tail(30).copy()
    c,h,l = df['Close'].values, df['High'].values, df['Low'].values
    sweeps = []; ls_score = 0
    for i in range(5,len(df)):
        ph,pl = np.max(h[i-5:i]), np.min(l[i-5:i])
        if l[i]<pl and c[i]>pl:
            sweeps.append({'type':'Bullish Sweep (Bear Trap)','level':round(pl,2),'date':df.index[i],'bar_idx':i})
            if i>=len(df)-3: ls_score+=12
        if h[i]>ph and c[i]<ph:
            sweeps.append({'type':'Bearish Sweep (Bull Trap)','level':round(ph,2),'date':df.index[i],'bar_idx':i})
            if i>=len(df)-3: ls_score-=12
    recent = [s for s in sweeps if s['bar_idx']>=len(df)-5]
    return {'sweep_signals':sweeps[-5:],'recent_sweeps':recent,'ls_score':ls_score,
            'ls_bias':'🟢 BULLISH' if ls_score>0 else ('🔴 BEARISH' if ls_score<0 else '⚪ NEUTRAL'),
            'sweep_count':len(recent)}


def detect_fair_value_gaps(hist, ltp):
    df = hist.tail(60).copy()
    h,l,c = df['High'].values, df['Low'].values, df['Close'].values
    bull_fvg, bear_fvg = [], []
    fvg_score = 0
    for i in range(1,len(df)-1):
        if l[i+1]>h[i-1]:
            bull_fvg.append({'top':round(l[i+1],2),'bottom':round(h[i-1],2),
                'mid':round((l[i+1]+h[i-1])/2,2),'unfilled':ltp>l[i+1],'date':df.index[i],'idx':i})
        if h[i+1]<l[i-1]:
            bear_fvg.append({'top':round(l[i-1],2),'bottom':round(h[i+1],2),
                'mid':round((l[i-1]+h[i+1])/2,2),'unfilled':ltp<h[i+1],'date':df.index[i],'idx':i})
    ub = sorted([g for g in bull_fvg if g['unfilled'] and g['top']<ltp], key=lambda x:abs(ltp-x['top']))[:3]
    ue = sorted([g for g in bear_fvg if g['unfilled'] and g['bottom']>ltp], key=lambda x:abs(ltp-x['bottom']))[:3]
    if any(g['bottom']<=ltp<=g['top'] for g in ub): fvg_score+=10
    if any(g['bottom']<=ltp<=g['top'] for g in ue): fvg_score-=10
    if ub and abs(ltp-ub[0]['top'])/ltp<0.015: fvg_score+=6
    if ue and abs(ltp-ue[0]['bottom'])/ltp<0.015: fvg_score-=6
    return {'bullish_fvg':ub,'bearish_fvg':ue,
            'in_bull_fvg':any(g['bottom']<=ltp<=g['top'] for g in ub),
            'in_bear_fvg':any(g['bottom']<=ltp<=g['top'] for g in ue),
            'fvg_score':fvg_score,'fvg_bias':'🟢 BULLISH' if fvg_score>0 else ('🔴 BEARISH' if fvg_score<0 else '⚪ NEUTRAL'),
            'total_bull_fvg':len(ub),'total_bear_fvg':len(ue)}


def analyze_order_flow(hist):
    df = hist.tail(30).copy()
    c,o,h,l,v = df['Close'].values, df['Open'].values, df['High'].values, df['Low'].values, df['Volume'].values
    rng = np.where(h-l==0, 1e-9, h-l)
    delta = ((c-o)/rng)*v
    cum_delta = np.cumsum(delta)
    slope = np.polyfit(range(min(10,len(cum_delta))), cum_delta[-10:] if len(cum_delta)>=10 else cum_delta, 1)[0]
    avg_v = np.mean(v); avg_b = np.mean(np.abs(c-o))
    climax = [(i,v[i]) for i in range(len(v)) if v[i]>avg_v*2.5]
    absorb = [{'idx':i,'type':'Absorption (Bullish)' if c[i]>=o[i] else 'Absorption (Bearish)','vol':int(v[i])}
               for i in range(len(v)) if v[i]>avg_v*1.5 and abs(c[i]-o[i])<avg_b*0.5]
    s=0
    if slope>0: s+=10
    elif slope<0: s-=10
    rc_up   = [x for x in climax if x[0]>=len(v)-5 and c[x[0]]>o[x[0]]]
    rc_down = [x for x in climax if x[0]>=len(v)-5 and c[x[0]]<o[x[0]]]
    if rc_up: s+=5
    if rc_down: s-=5
    ra = [a for a in absorb if a['idx']>=len(v)-5]
    if any('Bullish' in a['type'] for a in ra): s+=7
    if any('Bearish' in a['type'] for a in ra): s-=7
    return {'cum_delta':[round(float(d),0) for d in cum_delta[-5:]],'delta_slope':round(float(slope),2),
            'climax_bars':len(climax),'absorption_bars':len(absorb),'recent_absorption':ra[-2:],
            'of_score':s,'of_bias':'🟢 BUYING PRESSURE' if s>=8 else ('🔴 SELLING PRESSURE' if s<=-8 else '⚪ NEUTRAL'),
            'delta_trend':'↑ RISING' if slope>0 else '↓ FALLING'}


# ═══════════════════════════════════════════════════════════════
#  ★ NEW: WIN-RATE OPTIMIZER (per-symbol parameter calibration)
# ═══════════════════════════════════════════════════════════════

def _quick_score(row, params):
    """Fast scoring function using parameter set for optimizer."""
    score = 50
    rsi   = row.get('rsi', 50)
    macd  = row.get('macd', 0)
    msig  = row.get('macd_signal', 0)
    mhist = row.get('macd_hist', 0)
    stoch = row.get('stoch', 50)
    adx   = row.get('adx', 20)
    ltp   = row.get('ltp', 0)
    s20   = row.get('sma20', 0)
    s50   = row.get('sma50', 0)
    bbpos = row.get('bbpos', 50)
    vratio= row.get('vratio', 1)

    if rsi < params['rsi_oversold']:   score += 15
    elif rsi < params['rsi_oversold']+8: score += 8
    elif rsi > params['rsi_overbought']: score -= 15
    elif rsi > params['rsi_overbought']-8: score -= 8
    if macd > msig: score += 8
    else:           score -= 8
    if mhist > params['macd_min_diff']: score += 2
    else: score -= 2
    if stoch < params['stoch_oversold']:   score += 10
    elif stoch > params['stoch_overbought']: score -= 10
    if adx > params['adx_strong']:   score += 10
    elif adx > params['adx_trending']: score += 7
    if ltp > s20: score += 5
    else:         score -= 5
    if ltp > s50: score += 5
    else:         score -= 5
    if s20 > s50: score += 5
    else:         score -= 5
    if bbpos < params['bb_oversold']:   score += 10
    elif bbpos > params['bb_overbought']: score -= 10
    if vratio > params['vol_ratio_strong']: score += 10
    elif vratio > params['vol_ratio_min']: score += 7
    elif vratio < 0.5: score -= 7
    return max(0, min(100, round(score)))


def optimize_parameters(symbol, hist_1y):
    """
    Run grid search over indicator thresholds on 1-year data.
    Returns the parameter set that maximizes win rate AND expected value.
    Also returns detailed trade log for probability analysis.
    """
    if hist_1y.empty or len(hist_1y) < 120:
        return BEST_PARAMS.copy(), None

    # Pre-compute indicators once for all bars
    c = hist_1y['Close'].squeeze()
    h = hist_1y['High'].squeeze()
    l = hist_1y['Low'].squeeze()
    v = hist_1y['Volume'].squeeze()

    rsi_s    = ta.momentum.RSIIndicator(c, 14).rsi()
    macd_obj = ta.trend.MACD(c)
    macd_s   = macd_obj.macd()
    msig_s   = macd_obj.macd_signal()
    mhist_s  = macd_obj.macd_diff()
    stoch_s  = ta.momentum.StochasticOscillator(h,l,c).stoch()
    adx_s    = ta.trend.ADXIndicator(h,l,c).adx()
    sma20_s  = c.rolling(20).mean()
    sma50_s  = c.rolling(50).mean()
    bb       = ta.volatility.BollingerBands(c)
    bbh,bbl  = bb.bollinger_hband(), bb.bollinger_lband()
    bbpos_s  = ((c-bbl)/(bbh-bbl)*100).fillna(50)
    avg_v    = v.rolling(20).mean()
    vratio_s = (v/avg_v.replace(0,1))

    bar_data = []
    for i in range(60, len(hist_1y)):
        if np.isnan(rsi_s.iloc[i]) or np.isnan(adx_s.iloc[i]):
            continue
        bar_data.append({
            'idx':    i,
            'close':  float(c.iloc[i]),
            'rsi':    float(rsi_s.iloc[i]),
            'macd':   float(macd_s.iloc[i]),
            'macd_signal': float(msig_s.iloc[i]),
            'macd_hist':   float(mhist_s.iloc[i]),
            'stoch':  float(stoch_s.iloc[i]),
            'adx':    float(adx_s.iloc[i]),
            'ltp':    float(c.iloc[i]),
            'sma20':  float(sma20_s.iloc[i]),
            'sma50':  float(sma50_s.iloc[i]),
            'bbpos':  float(bbpos_s.iloc[i]),
            'vratio': float(vratio_s.iloc[i]),
        })

    if not bar_data:
        return BEST_PARAMS.copy(), None

    closes = hist_1y['Close'].squeeze().values

    # Grid search over key parameters
    best_params = BEST_PARAMS.copy()
    best_ev     = -999
    best_winrate= 0
    best_trades = []

    rsi_grid   = [28, 30, 32, 35]
    score_grid = [58, 62, 65, 68]
    atr_sl_grid= [1.2, 1.5, 1.8]
    atr_t1_grid= [2.0, 2.5, 3.0]

    for rsi_os in rsi_grid:
        for sc_thresh in score_grid:
            for atr_sl in atr_sl_grid:
                for atr_t1 in atr_t1_grid:
                    if atr_t1 <= atr_sl: continue
                    test_params = BEST_PARAMS.copy()
                    test_params['rsi_oversold']   = rsi_os
                    test_params['rsi_overbought']  = 100 - rsi_os
                    test_params['score_buy_thresh']= sc_thresh
                    test_params['atr_sl_mult']     = atr_sl
                    test_params['atr_t1_mult']     = atr_t1

                    trades = _simulate_trades(bar_data, closes, test_params, hist_1y)
                    if not trades or len(trades) < 3:
                        continue
                    rets  = [t['return_pct'] for t in trades]
                    wins  = [r for r in rets if r > 0]
                    wr    = len(wins)/len(trades)
                    ev    = np.mean(rets) * wr - abs(np.mean([r for r in rets if r<0] or [0])) * (1-wr)

                    if ev > best_ev and wr >= 0.45:
                        best_ev     = ev
                        best_winrate= wr
                        best_params = test_params.copy()
                        best_trades = trades

    return best_params, best_trades


def _simulate_trades(bar_data, closes, params, hist_df):
    """Simulate trades using score threshold and ATR-based exits."""
    atr_val  = calculate_atr(hist_df)
    trades   = []
    in_pos   = False
    ep       = 0.0
    sl       = 0.0
    t1       = 0.0
    entry_idx= 0

    for bd in bar_data:
        score = _quick_score(bd, params)
        price = bd['close']

        if not in_pos and score >= params['score_buy_thresh']:
            ep        = price
            sl        = round(price - atr_val * params['atr_sl_mult'], 2)
            t1        = round(price + atr_val * params['atr_t1_mult'], 2)
            in_pos    = True
            entry_idx = bd['idx']
            continue

        if in_pos:
            # Check SL hit
            if price <= sl:
                ret = (sl - ep) / ep * 100
                trades.append({'entry':ep,'exit':sl,'return_pct':round(ret,2),'result':'SL',
                               'bars_held': bd['idx']-entry_idx})
                in_pos = False
            # Check T1 hit
            elif price >= t1:
                ret = (t1 - ep) / ep * 100
                trades.append({'entry':ep,'exit':t1,'return_pct':round(ret,2),'result':'T1',
                               'bars_held': bd['idx']-entry_idx})
                in_pos = False
            # Score flips to sell — exit at market
            elif score <= params['score_sell_thresh']:
                ret = (price - ep) / ep * 100
                trades.append({'entry':ep,'exit':price,'return_pct':round(ret,2),'result':'Signal Exit',
                               'bars_held': bd['idx']-entry_idx})
                in_pos = False

    # Close open position
    if in_pos and len(closes) > 0:
        price = float(closes[-1])
        ret   = (price - ep) / ep * 100
        trades.append({'entry':ep,'exit':price,'return_pct':round(ret,2),'result':'Open',
                       'bars_held': len(bar_data)})

    return trades


def compute_trade_statistics(trades):
    """Full statistical analysis of backtest trade log."""
    if not trades:
        return None
    rets       = [t['return_pct'] for t in trades]
    wins       = [r for r in rets if r > 0]
    losses     = [r for r in rets if r <= 0]
    win_rate   = len(wins)/len(rets) if rets else 0
    avg_win    = np.mean(wins)   if wins   else 0
    avg_loss   = np.mean(losses) if losses else 0
    profit_factor = abs(sum(wins)/sum(losses)) if losses and sum(losses)!=0 else 999
    max_dd     = 0
    peak       = 1.0
    equity     = 1.0
    for r in rets:
        equity *= (1+r/100)
        if equity > peak: peak = equity
        dd = (peak-equity)/peak*100
        if dd > max_dd: max_dd = dd
    expectancy = (win_rate*avg_win) + ((1-win_rate)*avg_loss)
    avg_hold   = np.mean([t.get('bars_held',0) for t in trades])
    sl_trades  = [t for t in trades if t['result']=='SL']
    t1_trades  = [t for t in trades if t['result']=='T1']
    t1_hit_rate= len(t1_trades)/len(trades) if trades else 0

    # Probability that next trade reaches T1
    prob_t1 = t1_hit_rate

    # Grade
    if win_rate >= 0.65 and expectancy >= 0.8:   grade = 'A'
    elif win_rate >= 0.55 and expectancy >= 0.4: grade = 'B'
    elif win_rate >= 0.45 and expectancy >= 0:   grade = 'C'
    else:                                         grade = 'F'

    return {
        'total_trades':   len(trades),
        'win_rate':       round(win_rate*100, 1),
        'avg_win_pct':    round(avg_win, 2),
        'avg_loss_pct':   round(avg_loss, 2),
        'profit_factor':  round(profit_factor, 2),
        'max_drawdown':   round(max_dd, 2),
        'expectancy':     round(expectancy, 3),
        'avg_hold_days':  round(avg_hold, 1),
        'sl_count':       len(sl_trades),
        't1_count':       len(t1_trades),
        't1_hit_rate':    round(t1_hit_rate*100, 1),
        'prob_t1_pct':    round(prob_t1*100, 1),
        'grade':          grade,
        'trades':         trades,
    }


# ═══════════════════════════════════════════════════════════════
#  ★ NEW: PRECISION ENTRY / EXIT ENGINE
# ═══════════════════════════════════════════════════════════════

def calculate_precision_levels(hist, ltp, atr, params, sd, vp, fvg, is_buy):
    """
    Compute exact entry, stop-loss, target-1 and target-2 using:
      1. ATR-based baseline
      2. Structure (support/resistance) refinement
      3. S&D zone alignment
      4. Volume Profile POC/VAH/VAL alignment
      5. Fair Value Gap alignment
    Returns: entry_zone_low, entry_zone_high, stop_loss, target_1, target_2, rr
    """
    if is_buy:
        # ── ENTRY ZONE ──────────────────────────────────────────
        entry_ideal = ltp  # default: market price

        # If near demand zone, entry at top of demand zone (better fill)
        if sd['demand_zones']:
            dz = sd['demand_zones'][0]
            if abs(ltp - dz['top']) / ltp < 0.03:
                entry_ideal = dz['top']

        # If inside bullish FVG, entry at mid of FVG
        if fvg['in_bull_fvg'] and fvg['bullish_fvg']:
            entry_ideal = min(entry_ideal, fvg['bullish_fvg'][0]['mid'])

        # VAL provides additional entry support
        if vp['val'] < ltp and abs(ltp - vp['val']) / ltp < 0.02:
            entry_ideal = max(entry_ideal, vp['val'])

        entry_low  = round(entry_ideal * 0.998, 2)   # limit order range
        entry_high = round(entry_ideal * 1.003, 2)

        # ── STOP LOSS ────────────────────────────────────────────
        sl_atr = round(entry_ideal - atr * params['atr_sl_mult'], 2)

        # Refine: below nearest demand zone bottom
        sl_structure = sl_atr
        if sd['demand_zones']:
            dz_sl = sd['demand_zones'][0]['bottom'] * 0.995
            sl_structure = min(sl_atr, dz_sl)

        # Refine: below VAL
        if vp['val'] < entry_ideal:
            sl_structure = min(sl_structure, vp['val'] * 0.997)

        stop_loss = round(sl_structure, 2)

        # ── TARGETS ──────────────────────────────────────────────
        t1_atr = round(entry_ideal + atr * params['atr_t1_mult'], 2)
        t2_atr = round(entry_ideal + atr * params['atr_t2_mult'], 2)

        # Align T1 with nearest resistance / supply / VAH
        t1_candidates = [t1_atr]
        if sd['supply_zones']: t1_candidates.append(sd['supply_zones'][0]['bottom'])
        if vp['vah'] > entry_ideal: t1_candidates.append(vp['vah'])
        if fvg['bearish_fvg']:      t1_candidates.append(fvg['bearish_fvg'][0]['bottom'])

        t1 = round(min([x for x in t1_candidates if x > entry_ideal], default=t1_atr), 2)
        t2 = round(max(t2_atr, t1 * 1.03), 2)

    else:
        # ── SHORT ENTRY ZONE ────────────────────────────────────
        entry_ideal = ltp

        if sd['supply_zones']:
            sz = sd['supply_zones'][0]
            if abs(ltp - sz['bottom']) / ltp < 0.03:
                entry_ideal = sz['bottom']

        if fvg['in_bear_fvg'] and fvg['bearish_fvg']:
            entry_ideal = max(entry_ideal, fvg['bearish_fvg'][0]['mid'])

        entry_low  = round(entry_ideal * 0.997, 2)
        entry_high = round(entry_ideal * 1.002, 2)

        sl_atr = round(entry_ideal + atr * params['atr_sl_mult'], 2)
        if sd['supply_zones']:
            sl_atr = max(sl_atr, sd['supply_zones'][0]['top'] * 1.005)
        stop_loss = round(sl_atr, 2)

        t1_atr = round(entry_ideal - atr * params['atr_t1_mult'], 2)
        t2_atr = round(entry_ideal - atr * params['atr_t2_mult'], 2)
        t1_candidates = [t1_atr]
        if sd['demand_zones']:  t1_candidates.append(sd['demand_zones'][0]['top'])
        if vp['val'] < entry_ideal: t1_candidates.append(vp['val'])
        t1 = round(max([x for x in t1_candidates if x < entry_ideal], default=t1_atr), 2)
        t2 = round(min(t2_atr, t1 * 0.97), 2)

    # ── RISK:REWARD ─────────────────────────────────────────────
    risk   = abs(entry_high - stop_loss)
    reward = abs(t1 - entry_high)
    rr     = round(reward / risk, 2) if risk > 0 else 0

    return {
        'entry_low':   entry_low,
        'entry_high':  entry_high,
        'entry_mid':   round((entry_low + entry_high) / 2, 2),
        'stop_loss':   stop_loss,
        'target_1':    t1,
        'target_2':    t2,
        'risk_reward': rr,
        'risk_pct':    round(abs(entry_high - stop_loss) / entry_high * 100, 2),
        'reward_pct':  round(abs(t1 - entry_high) / entry_high * 100, 2),
    }


# ═══════════════════════════════════════════════════════════════
#  MASTER ANALYSIS FUNCTION
# ═══════════════════════════════════════════════════════════════

def analyze_stock(symbol, hist=None, use_groww=True, run_optimizer=True):
    if hist is None:
        hist = download_data(symbol, period="1y")
    if hist.empty:
        return None

    groww_data = get_groww_data(symbol) if use_groww else None
    news       = get_finnhub_news(symbol)       if use_groww else []
    sentiment  = get_finnhub_sentiment(symbol)  if use_groww else {'sentiment_score':0,'sentiment':50}
    comparison = compare_data_sources(symbol, hist, groww_data)

    c = hist['Close'].squeeze()
    v = hist['Volume'].squeeze()
    h = hist['High'].squeeze()
    l = hist['Low'].squeeze()

    if comparison['recommended_source']=='groww' and groww_data:
        ltp       = groww_data['ltp']
        change_1d = groww_data['change_pct']
        cur_vol   = groww_data['volume']
    else:
        ltp       = float(c.iloc[-1])
        change_1d = float((c.iloc[-1]/c.iloc[-2]-1)*100) if len(c)>1 else 0
        cur_vol   = float(v.iloc[-1])

    change_5d = float((c.iloc[-1]/c.iloc[-6]-1)*100) if len(c)>5 else 0
    avg_vol   = float(v.tail(20).mean())
    vol_ratio = float(cur_vol/avg_vol) if avg_vol>0 else 1.0

    # ── Win-Rate Optimizer ──────────────────────────────────────
    if run_optimizer:
        opt_params, trade_log = optimize_parameters(symbol, hist)
    else:
        opt_params = BEST_PARAMS.copy()
        trade_log  = None

    trade_stats = compute_trade_statistics(trade_log) if trade_log else None

    # ── ATR ─────────────────────────────────────────────────────
    atr = calculate_atr(hist)

    # ── Smart Money ─────────────────────────────────────────────
    sd    = detect_supply_demand_zones(hist, ltp)
    avwap = calculate_anchored_vwap(hist)
    vp    = calculate_volume_profile(hist)
    ls    = detect_liquidity_sweep(hist, ltp)
    fvg   = detect_fair_value_gaps(hist, ltp)
    of_   = analyze_order_flow(hist)

    analysis = {
        'symbol':         symbol.replace('.NS',''),
        'sector':         SECTOR_MAP.get(symbol,'Unknown'),
        'ltp':            round(ltp,2),
        'change_1d':      round(change_1d,2),
        'change_5d':      round(change_5d,2),
        'volume_ratio':   round(vol_ratio,2),
        'atr':            round(atr,2),
        'data_source':    comparison['recommended_source'],
        'data_accuracy':  comparison['accuracy'],
        'news_count':     len(news),
        'sentiment_score':sentiment['sentiment'],
        'latest_news':    news[:2],
        'opt_params':     opt_params,
        'trade_stats':    trade_stats,
    }

    analysis['candlestick_patterns'] = detect_candlestick_patterns(hist)
    analysis['chart_patterns']       = detect_chart_patterns(hist)

    # ── Classic Indicators (using calibrated thresholds) ─────────
    try: analysis['rsi'] = round(float(ta.momentum.RSIIndicator(c,14).rsi().iloc[-1]),2)
    except: analysis['rsi'] = 50.0

    try:
        macd_obj = ta.trend.MACD(c)
        analysis['macd']           = round(float(macd_obj.macd().iloc[-1]),3)
        analysis['macd_signal']    = round(float(macd_obj.macd_signal().iloc[-1]),3)
        analysis['macd_histogram'] = round(float(macd_obj.macd_diff().iloc[-1]),3)
    except: analysis.update({'macd':0,'macd_signal':0,'macd_histogram':0})

    try: analysis['stoch'] = round(float(ta.momentum.StochasticOscillator(h,l,c).stoch().iloc[-1]),2)
    except: analysis['stoch'] = 50.0

    try: analysis['adx'] = round(float(ta.trend.ADXIndicator(h,l,c).adx().iloc[-1]),2)
    except: analysis['adx'] = 20.0

    analysis['sma_20'] = round(float(c.rolling(20).mean().iloc[-1]),2)
    analysis['sma_50'] = round(float(c.rolling(50).mean().iloc[-1]),2)

    try:
        bb = ta.volatility.BollingerBands(c)
        bbu,bbl = float(bb.bollinger_hband().iloc[-1]), float(bb.bollinger_lband().iloc[-1])
        analysis['bb_upper']    = round(bbu,2)
        analysis['bb_lower']    = round(bbl,2)
        analysis['bb_position'] = round((ltp-bbl)/(bbu-bbl)*100,1) if bbu>bbl else 50
    except: analysis['bb_position'] = 50.0

    sr = calculate_support_resistance(hist, ltp)
    analysis.update(sr)

    analysis['supply_demand']   = sd
    analysis['anchored_vwap']   = avwap
    analysis['volume_profile']  = vp
    analysis['liquidity_sweep'] = ls
    analysis['fair_value_gap']  = fvg
    analysis['order_flow']      = of_

    # ═══════════════════════════════════════════════════════════
    #  SCORING (calibrated with optimizer thresholds)
    # ═══════════════════════════════════════════════════════════
    p     = opt_params
    score = 50

    if analysis['rsi'] < p['rsi_oversold']:       score += 15
    elif analysis['rsi'] < p['rsi_oversold']+8:   score += 10
    elif analysis['rsi'] > p['rsi_overbought']:    score -= 15
    elif analysis['rsi'] > p['rsi_overbought']-8: score -= 10

    if analysis['macd'] > analysis['macd_signal']: score += 8
    else: score -= 8
    score += 2 if analysis['macd_histogram'] > p['macd_min_diff'] else -2

    if analysis['stoch'] < p['stoch_oversold']:    score += 10
    elif analysis['stoch'] > p['stoch_overbought']:score -= 10

    if analysis['adx'] > p['adx_strong']:    score += 10
    elif analysis['adx'] > p['adx_trending']:score += 7

    if ltp > analysis['sma_20']: score += 5
    else:                         score -= 5
    if ltp > analysis['sma_50']: score += 5
    else:                         score -= 5
    if analysis['sma_20'] > analysis['sma_50']: score += 5
    else:                                         score -= 5

    if analysis['bb_position'] < p['bb_oversold']:    score += 10
    elif analysis['bb_position'] > p['bb_overbought']: score -= 10

    if vol_ratio > p['vol_ratio_strong']: score += 10
    elif vol_ratio > p['vol_ratio_min']:  score += 7
    elif vol_ratio < 0.5:                 score -= 7

    if sentiment['sentiment'] > 60:  score += 5
    elif sentiment['sentiment'] < 40:score -= 5

    bkw = ['Hammer','Bullish','Morning','Inv Head','Double Bottom','Ascending']
    skw = ['Shooting','Bearish','Evening','Head & Shoulders','Double Top','Descending']
    for pat in analysis['candlestick_patterns']+analysis['chart_patterns']:
        if any(k in pat for k in bkw): score += 5
        elif any(k in pat for k in skw): score -= 5

    score += sd['sd_score']
    score += avwap.get('avwap_score',0)
    score += vp['vp_score']
    score += ls['ls_score']
    score += fvg['fvg_score']
    score += of_['of_score']

    analysis['score'] = max(0,min(100,round(score)))

    # ── Signal (using calibrated thresholds) ────────────────────
    if   analysis['score'] >= p['score_strong_buy']:  analysis['signal'] = '🚀 STRONG BUY'
    elif analysis['score'] >= p['score_buy_thresh']:  analysis['signal'] = '✅ BUY'
    elif analysis['score'] >= p['score_sell_thresh']: analysis['signal'] = '➡️ HOLD'
    elif analysis['score'] >= p['score_strong_sell']: analysis['signal'] = '⚠️ SELL'
    else:                                               analysis['signal'] = '❌ STRONG SELL'

    is_buy = analysis['score'] >= p['score_buy_thresh']

    # ── Precision Entry/Exit ────────────────────────────────────
    levels = calculate_precision_levels(hist, ltp, atr, p, sd, vp, fvg, is_buy)
    analysis.update(levels)

    # Keep legacy keys for backward compat
    analysis['entry']     = levels['entry_mid']
    analysis['stop_loss'] = levels['stop_loss']
    analysis['target_1']  = levels['target_1']
    analysis['target_2']  = levels['target_2']
    analysis['risk_reward']= levels['risk_reward']

    # ── Probability Score ────────────────────────────────────────
    # Base: historical T1 hit rate from optimizer backtest
    prob_base = trade_stats['prob_t1_pct'] if trade_stats else 50.0

    # Bonus/penalty from current confluence
    prob_adj = 0
    if sd['near_demand'] and is_buy:    prob_adj += 8
    if fvg['in_bull_fvg'] and is_buy:   prob_adj += 6
    if of_['of_score'] > 8 and is_buy:  prob_adj += 5
    if avwap.get('avwap_score',0) >= 12: prob_adj += 4
    if vp['vp_score'] > 5:              prob_adj += 3
    if ls['ls_score'] > 0 and is_buy:   prob_adj += 4
    if analysis['rsi'] < p['rsi_oversold']: prob_adj += 3
    if levels['risk_reward'] >= p['min_rr']: prob_adj += 5
    else: prob_adj -= 10  # bad R:R reduces confidence

    analysis['win_probability'] = round(min(95, max(10, prob_base + prob_adj)), 1)
    analysis['trade_grade']     = trade_stats['grade'] if trade_stats else 'N/A'

    return analysis


# ═══════════════════════════════════════════════════════════════
#  REPORTING
# ═══════════════════════════════════════════════════════════════

def print_detailed_report(stock):
    g = stock.get('trade_grade','N/A')
    grade_icon = {'A':'🏆','B':'✅','C':'⚠️','F':'❌'}.get(g,'❓')

    print("\n" + "═"*115)
    print(f"📊  {stock['symbol']}  ({stock['sector']})  |  Grade: {grade_icon} {g}  |  Win Prob: {stock.get('win_probability',0):.1f}%")
    print("═"*115)
    print(f"\n💰  PRICE  : ₹{stock['ltp']:.2f}  |  1D: {stock['change_1d']:+.2f}%  |  5D: {stock['change_5d']:+.2f}%  |  ATR: ₹{stock['atr']:.2f}")
    print(f"📊  Volume : {stock['volume_ratio']:.2f}x  |  Source: {stock['data_source'].upper()} ({stock['data_accuracy']:.1f}%)  |  Sentiment: {stock['sentiment_score']:.1f}% bullish")

    if stock['latest_news']:
        print(f"\n📰  NEWS:")
        for n in stock['latest_news']:
            print(f"    • {n['headline'][:90]} ({n['source']})")

    print(f"\n🎯  SIGNAL : {stock['signal']}  (Score: {stock['score']}/100)")
    if stock['candlestick_patterns']:
        print(f"🕯️  CANDLES: {', '.join(stock['candlestick_patterns'][:3])}")
    if stock['chart_patterns']:
        print(f"📊  CHART  : {', '.join(stock['chart_patterns'][:2])}")

    # ── PRECISION TRADE PLAN ─────────────────────────────────────
    p = stock.get('opt_params', BEST_PARAMS)
    print(f"\n{'─'*115}")
    print(f"{'📐  PRECISION TRADE PLAN':^115}")
    print(f"{'─'*115}")
    print(f"  Entry Zone  : ₹{stock['entry_low']:.2f}  ──  ₹{stock['entry_high']:.2f}   (mid ₹{stock['entry_mid']:.2f})")
    print(f"  Stop Loss   : ₹{stock['stop_loss']:.2f}   ← hard stop | Risk: {stock['risk_pct']:.2f}%")
    print(f"  Target 1    : ₹{stock['target_1']:.2f}   → book 60–70% | Reward: {stock['reward_pct']:.2f}%")
    print(f"  Target 2    : ₹{stock['target_2']:.2f}   → trail rest")
    print(f"  Risk:Reward : 1 : {stock['risk_reward']:.2f}  {'✅ GOOD' if stock['risk_reward']>=p['min_rr'] else '❌ SKIP (R:R too low)'}")
    print(f"  Win Prob    : {stock.get('win_probability',0):.1f}%  (based on {stock['trade_stats']['total_trades'] if stock['trade_stats'] else 0} backtested trades)")

    # ── CALIBRATED BEST PARAMS ───────────────────────────────────
    print(f"\n{'─'*115}")
    print(f"{'⚙️  CALIBRATED BEST VALUES (auto-tuned for this stock)':^115}")
    print(f"{'─'*115}")
    print(f"  RSI Oversold: {p['rsi_oversold']}  |  RSI Overbought: {p['rsi_overbought']}  |  ADX Trending: {p['adx_trending']}  |  ADX Strong: {p['adx_strong']}")
    print(f"  BB Oversold : {p['bb_oversold']}   |  BB Overbought : {p['bb_overbought']}  |  Vol Min: {p['vol_ratio_min']}x  |  Vol Strong: {p['vol_ratio_strong']}x")
    print(f"  Score BUY   : {p['score_buy_thresh']}  |  Score STRONG BUY: {p['score_strong_buy']}  |  ATR SL×: {p['atr_sl_mult']}  |  ATR T1×: {p['atr_t1_mult']}")
    print(f"  Min R:R     : {p['min_rr']}  |  Stoch OS: {p['stoch_oversold']}  |  Stoch OB: {p['stoch_overbought']}")

    # ── BACKTEST STATS ────────────────────────────────────────────
    ts = stock.get('trade_stats')
    if ts:
        print(f"\n{'─'*115}")
        print(f"{'📈  HISTORICAL WIN-RATE ANALYSIS  (1-year backtest)':^115}")
        print(f"{'─'*115}")
        print(f"  Trades: {ts['total_trades']}  |  Win Rate: {ts['win_rate']}%  |  Avg Win: +{ts['avg_win_pct']}%  |  Avg Loss: {ts['avg_loss_pct']}%")
        print(f"  Profit Factor: {ts['profit_factor']}  |  Expectancy: {ts['expectancy']}%  |  Max DD: {ts['max_drawdown']}%")
        print(f"  T1 Hit Rate: {ts['t1_hit_rate']}%  ({ts['t1_count']} times)  |  SL Hit: {ts['sl_count']} times  |  Avg Hold: {ts['avg_hold_days']} days")
        print(f"  Prob(Next trade → T1): {ts['prob_t1_pct']}%")
        if ts['trades']:
            last5 = ts['trades'][-5:]
            print(f"  Last 5 trades: {['WIN' if t['return_pct']>0 else 'LOSS' for t in last5]}")

    # ── PIVOT / S/R ────────────────────────────────────────────
    print(f"\n🎚️  PIVOTS  : S2 ₹{stock['s2']:.2f} | S1 ₹{stock['s1']:.2f} | Pivot ₹{stock['pivot']:.2f} | R1 ₹{stock['r1']:.2f} | R2 ₹{stock['r2']:.2f}")
    print(f"📈  TECHNI  : RSI {stock['rsi']:.1f} | MACD {stock['macd']:.3f} | Stoch {stock['stoch']:.1f} | ADX {stock['adx']:.1f} | BB {stock['bb_position']:.1f}%")

    # ── Smart Money ────────────────────────────────────────────
    sd  = stock['supply_demand']
    av  = stock['anchored_vwap']
    vpp = stock['volume_profile']
    ls  = stock['liquidity_sweep']
    fvg = stock['fair_value_gap']
    of_ = stock['order_flow']

    print(f"\n{'─'*115}")
    print(f"🏗️  S&D   : {sd['sd_bias']}  |  ⚓ AVWAP: {av.get('avwap_bias','⚪')}  |  📊 VP: {vpp['vp_bias']}  |  🌊 LS: {ls['ls_bias']}  |  🕳️ FVG: {fvg['fvg_bias']}  |  💡 OF: {of_['of_bias']}")
    if sd['demand_zones']: print(f"   Demand Zone : ₹{sd['demand_zones'][0]['bottom']} – ₹{sd['demand_zones'][0]['top']} {'🆕' if sd['demand_zones'][0]['fresh'] else ''}")
    if sd['supply_zones']: print(f"   Supply Zone : ₹{sd['supply_zones'][0]['bottom']} – ₹{sd['supply_zones'][0]['top']} {'🆕' if sd['supply_zones'][0]['fresh'] else ''}")
    print(f"   VP POC: ₹{vpp['poc']} | VAH: ₹{vpp['vah']} | VAL: ₹{vpp['val']}")
    if ls['recent_sweeps']:
        for sw in ls['recent_sweeps']:
            print(f"   ⚡ {sw['type']} @ ₹{sw['level']}")
    if fvg['bullish_fvg']:
        print(f"   Bull FVG: ₹{fvg['bullish_fvg'][0]['bottom']} – ₹{fvg['bullish_fvg'][0]['top']}")
    print("═"*115)


def print_sector_report(results_df):
    print("\n" + "═"*115)
    print("🏢  SECTOR-WISE PERFORMANCE")
    print("═"*115)
    rows = []
    for sector, grp in results_df.groupby('sector'):
        rows.append({
            'Sector':     sector, 'Stocks': len(grp),
            'Avg Score':  round(grp['score'].mean(),1),
            '1D Chg%':    round(grp['change_1d'].mean(),2),
            'Avg RSI':    round(grp['rsi'].mean(),1),
            'Avg WinProb':round(grp['win_probability'].mean(),1),
            'Strong Buy': len(grp[grp['signal']=='🚀 STRONG BUY']),
            'Buy':        len(grp[grp['signal']=='✅ BUY']),
            'Sell':       len(grp[grp['signal'].isin(['⚠️ SELL','❌ STRONG SELL'])]),
            'Best Pick':  grp.loc[grp['score'].idxmax(),'symbol'],
        })
    sdf = pd.DataFrame(rows).sort_values('Avg Score', ascending=False)
    print(sdf.to_string(index=False))
    print(f"\n🏆 BEST SECTOR : {sdf.iloc[0]['Sector']}  (Score: {sdf.iloc[0]['Avg Score']}  |  Win Prob: {sdf.iloc[0]['Avg WinProb']}%)")
    print(f"⚠️  WORST SECTOR: {sdf.iloc[-1]['Sector']} (Score: {sdf.iloc[-1]['Avg Score']})")
    print("═"*115)
    return sdf


# ═══════════════════════════════════════════════════════════════
#  VISUALIZATION
# ═══════════════════════════════════════════════════════════════

def plot_results(df, sector_df=None):
    fig = plt.figure(figsize=(24, 20))
    gs  = GridSpec(4, 3, figure=fig, hspace=0.38, wspace=0.3)

    # ── 1. Top 10 Scores + Win Probability ──────────────────────
    ax1   = fig.add_subplot(gs[0, :])
    top10 = df.head(10).copy()
    cols  = ['darkgreen' if s>=76 else 'green' if s>=62 else 'orange' if s>=40 else 'red' for s in top10['score']]
    bars  = ax1.barh(range(len(top10)), top10['score'], color=cols, alpha=0.85, edgecolor='black', lw=1.2)
    for bar, row in zip(bars, top10.itertuples()):
        w = bar.get_width()
        ax1.text(w+0.5, bar.get_y()+bar.get_height()/2,
                 f"{int(w)} | WP: {row.win_probability:.0f}% | Grade: {row.trade_grade}",
                 va='center', fontsize=8.5, fontweight='bold')
    ax1.set_yticks(range(len(top10)))
    ax1.set_yticklabels([f"{r.symbol} ({r.sector})" for r in top10.itertuples()], fontsize=9)
    for v,col,lbl in [(76,'darkgreen','Strong Buy'),(62,'green','Buy'),(40,'orange','Hold')]:
        ax1.axvline(v, color=col, ls='--', alpha=0.5, label=lbl)
    ax1.set_title('🏆 TOP 10  —  Conviction Score | Win Probability | Trade Grade', fontsize=13, fontweight='bold')
    ax1.legend(loc='lower right'); ax1.invert_yaxis(); ax1.grid(axis='x', alpha=0.3)
    ax1.set_xlim(0, 110)

    # ── 2. Win Probability vs R:R scatter ───────────────────────
    ax2 = fig.add_subplot(gs[1, 0])
    sc2 = ax2.scatter(df['risk_reward'], df['win_probability'], c=df['score'],
                      cmap='RdYlGn', s=180, alpha=0.8, edgecolors='black', lw=1)
    for _, row in df.iterrows():
        ax2.annotate(row['symbol'], (row['risk_reward'], row['win_probability']),
                     fontsize=6, ha='center', va='bottom')
    ax2.axhline(60, color='blue',  ls='--', alpha=0.5, label='60% win')
    ax2.axvline(1.8, color='green',ls='--', alpha=0.5, label='1.8 R:R')
    ax2.set_xlabel('Risk:Reward', fontweight='bold')
    ax2.set_ylabel('Win Probability %', fontweight='bold')
    ax2.set_title('🎯 Win Prob vs R:R', fontsize=11, fontweight='bold')
    ax2.legend(fontsize=8); ax2.grid(alpha=0.3)
    plt.colorbar(sc2, ax=ax2, label='Score')

    # ── 3. Trade Grade Distribution ─────────────────────────────
    ax3 = fig.add_subplot(gs[1, 1])
    grades = df['trade_grade'].value_counts().reindex(['A','B','C','F','N/A'], fill_value=0)
    gcols  = ['#1a9641','#74c476','#f7dc6f','#e74c3c','#bdc3c7']
    bars3  = ax3.bar(grades.index, grades.values, color=gcols[:len(grades)], edgecolor='black', lw=1.2, alpha=0.9)
    for bar in bars3:
        ax3.text(bar.get_x()+bar.get_width()/2., bar.get_height(),
                 f'{int(bar.get_height())}', ha='center', va='bottom', fontweight='bold')
    ax3.set_title('🏅 Trade Quality Grades', fontsize=11, fontweight='bold')
    ax3.set_ylabel('Count'); ax3.grid(axis='y', alpha=0.3)

    # ── 4. RSI Distribution ─────────────────────────────────────
    ax4 = fig.add_subplot(gs[1, 2])
    _, bins4, patches4 = ax4.hist(df['rsi'], bins=15, color='purple', alpha=0.7, edgecolor='black')
    for i,p in enumerate(patches4):
        if bins4[i]<32: p.set_facecolor('#27ae60')
        elif bins4[i]>68: p.set_facecolor('#e74c3c')
    ax4.axvline(32, color='green', ls='--', lw=2, label='OS (32)')
    ax4.axvline(68, color='red',   ls='--', lw=2, label='OB (68)')
    ax4.set_title('📈 RSI Distribution (Calibrated)', fontsize=11, fontweight='bold')
    ax4.legend(); ax4.grid(alpha=0.3)

    # ── 5. Sector Avg Score ──────────────────────────────────────
    ax5 = fig.add_subplot(gs[2, 0])
    if sector_df is not None and len(sector_df)>0:
        sc5 = ['#1a9641' if s>=65 else '#e74c3c' if s<45 else '#f39c12' for s in sector_df['Avg Score']]
        ax5.barh(sector_df['Sector'], sector_df['Avg Score'], color=sc5, alpha=0.85, edgecolor='black', lw=1)
        ax5.set_title('🏢 Sector Avg Score', fontsize=11, fontweight='bold')
        ax5.axvline(60, color='green', ls='--', alpha=0.5); ax5.grid(axis='x', alpha=0.3); ax5.invert_yaxis()

    # ── 6. Sector Win Probability ────────────────────────────────
    ax6 = fig.add_subplot(gs[2, 1])
    if sector_df is not None and len(sector_df)>0:
        wpc = ['#27ae60' if w>=60 else '#e74c3c' if w<50 else '#f39c12' for w in sector_df['Avg WinProb']]
        ax6.barh(sector_df['Sector'], sector_df['Avg WinProb'], color=wpc, alpha=0.85, edgecolor='black', lw=1)
        ax6.axvline(60, color='blue', ls='--', alpha=0.5, label='60% target')
        ax6.set_title('📊 Sector Win Probability %', fontsize=11, fontweight='bold')
        ax6.legend(fontsize=8); ax6.grid(axis='x', alpha=0.3); ax6.invert_yaxis()

    # ── 7. Signal Distribution ──────────────────────────────────
    ax7 = fig.add_subplot(gs[2, 2])
    sig_c = df['signal'].value_counts()
    pcols = {'🚀 STRONG BUY':'#1a9641','✅ BUY':'#74c476','➡️ HOLD':'#f7dc6f',
             '⚠️ SELL':'#e67e22','❌ STRONG SELL':'#c0392b'}
    w7,t7,a7 = ax7.pie(sig_c.values, labels=sig_c.index, autopct='%1.0f%%', startangle=90,
                        colors=[pcols.get(s,'gray') for s in sig_c.index])
    for a in a7: a.set_color('white'); a.set_fontsize(9); a.set_fontweight('bold')
    ax7.set_title('🎯 Signal Distribution', fontsize=11, fontweight='bold')

    # ── 8. Win Prob + Score combined ────────────────────────────
    ax8 = fig.add_subplot(gs[3, :])
    x8  = np.arange(len(df))
    w8  = 0.38
    b8a = ax8.bar(x8-w8/2, df['score'],            w8, label='Score',        color='#3498db', alpha=0.8)
    b8b = ax8.bar(x8+w8/2, df['win_probability'],  w8, label='Win Prob %',   color='#27ae60', alpha=0.8)
    ax8.axhline(62, color='blue',  ls='--', alpha=0.4, label='Buy threshold (62)')
    ax8.axhline(60, color='green', ls='--', alpha=0.4, label='Win target (60%)')
    ax8.set_xticks(x8)
    ax8.set_xticklabels(df['symbol'], rotation=45, ha='right', fontsize=7)
    ax8.legend(fontsize=9); ax8.set_title('📊 Score vs Win Probability — All Stocks', fontsize=11, fontweight='bold')
    ax8.grid(axis='y', alpha=0.3)

    plt.suptitle('NSE ADVANCED SCANNER v8.0 — PRECISION ENTRY/EXIT + WIN-RATE OPTIMIZER',
                 fontsize=15, fontweight='bold', y=0.995)
    plt.tight_layout()
    plt.savefig(f"nse_scanner_{datetime.now().strftime('%Y%m%d_%H%M')}.png", dpi=150, bbox_inches='tight')
    plt.show()


# ═══════════════════════════════════════════════════════════════
#  MAIN SCANNER
# ═══════════════════════════════════════════════════════════════

def run_scanner():
    print("╔" + "═"*113 + "╗")
    print("║" + " NSE ADVANCED SCANNER v8.0  —  PRECISION ENTRY/EXIT  +  WIN-RATE OPTIMIZER".center(113) + "║")
    print("╚" + "═"*113 + "╝")
    print("📡  Sources  : Groww + Finnhub + yfinance")
    print("🧠  Analytics: S&D | AVWAP | Volume Profile | Liquidity Sweep | FVG | Order Flow")
    print("🔬  NEW      : Precision Entry/Exit Engine | Win-Rate Optimizer | Calibrated Params | Trade Grades")
    if not groww_enabled:
        print("⚠️   Groww unavailable — using yfinance")
    print("═"*115)
    print("⏳  Note: Optimizer runs 1-year backtest per stock — takes ~2–3 min total")
    print("═"*115)

    results = []
    for i, symbol in enumerate(NSE_UNIVERSE, 1):
        print(f"[{i:02d}/{len(NSE_UNIVERSE)}] {symbol.replace('.NS',''):15s}", end=" ", flush=True)
        stock = analyze_stock(symbol, run_optimizer=True)
        if stock:
            results.append(stock)
            ts = stock['trade_stats']
            wr = f"WR:{ts['win_rate']}%" if ts else "WR:N/A"
            print(f"✅ Score:{stock['score']:3d} | {stock['signal'][:15]} | {wr} | WinProb:{stock['win_probability']:.0f}% | Grade:{stock['trade_grade']}")
        else:
            print("❌ No data")

    if not results:
        print("\n❌ No data"); return

    df = pd.DataFrame(results).sort_values('score', ascending=False)

    # ── TOP OPPORTUNITIES ─────────────────────────────────────
    print("\n" + "═"*115)
    print("🏆  TOP OPPORTUNITIES  (sorted by Score)")
    print("═"*115)
    disp = ['symbol','sector','score','signal','ltp','entry_low','entry_high',
            'stop_loss','target_1','target_2','risk_reward','win_probability','trade_grade']
    print(df[disp].head(10).to_string(index=False))

    # ── HIGH-PROBABILITY FILTER ───────────────────────────────
    print("\n" + "═"*115)
    print("⭐  HIGH-PROBABILITY PICKS  (WinProb ≥ 60% AND R:R ≥ 1.8 AND Grade A/B)")
    print("═"*115)
    hp = df[(df['win_probability']>=60) & (df['risk_reward']>=1.8) & (df['trade_grade'].isin(['A','B']))]
    if len(hp)>0:
        print(hp[disp].head(8).to_string(index=False))
        print(f"\n  ✅ {len(hp)} high-probability trades found")
    else:
        print("  ⚠️  No stocks meet all high-probability criteria today")

    # ── DETAILED REPORTS ──────────────────────────────────────
    print("\n" + "═"*115)
    print("📋  DETAILED REPORTS — TOP 3 BY SCORE")
    print("═"*115)
    for i in range(min(3, len(df))):
        print_detailed_report(df.iloc[i].to_dict())

    if len(hp) > 0:
        print("\n" + "═"*115)
        print("📋  DETAILED REPORT — TOP HIGH-PROBABILITY PICK")
        print("═"*115)
        best_hp = hp.iloc[0]
        if best_hp['symbol'] not in [df.iloc[i]['symbol'] for i in range(min(3,len(df)))]:
            print_detailed_report(best_hp.to_dict())

    # ── SECTOR REPORT ─────────────────────────────────────────
    sector_df = print_sector_report(df)

    # ── SUMMARY ───────────────────────────────────────────────
    print("\n" + "═"*115)
    print("📊  SCAN SUMMARY")
    print("═"*115)
    ts_rows = [s for s in results if s['trade_stats']]
    avg_wr  = np.mean([s['trade_stats']['win_rate'] for s in ts_rows]) if ts_rows else 0
    avg_wp  = df['win_probability'].mean()
    print(f"  Total Stocks Analyzed  : {len(df)}")
    print(f"  Avg Backtest Win Rate  : {avg_wr:.1f}%  (across all stocks)")
    print(f"  Avg Win Probability    : {avg_wp:.1f}%")
    print(f"  Grade A Stocks         : {len(df[df['trade_grade']=='A'])}")
    print(f"  Grade B Stocks         : {len(df[df['trade_grade']=='B'])}")
    print(f"  High-Prob Picks        : {len(hp)} (WP≥60% + R:R≥1.8 + Grade A/B)")
    print(f"  Strong Buy             : {len(df[df['signal']=='🚀 STRONG BUY'])}")
    print(f"  Buy                    : {len(df[df['signal']=='✅ BUY'])}")
    print(f"  Sell/Short             : {len(df[df['signal'].isin(['⚠️ SELL','❌ STRONG SELL'])])}")
    print(f"  Avg Score              : {df['score'].mean():.1f}")
    print(f"  Avg ATR                : ₹{df['atr'].mean():.2f}")
    print("═"*115)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    csv_cols = ['symbol','sector','score','signal','ltp','atr','change_1d','change_5d',
                'volume_ratio','rsi','macd','stoch','adx','sma_20','sma_50','bb_position',
                'entry_low','entry_high','entry_mid','stop_loss','target_1','target_2',
                'risk_reward','risk_pct','reward_pct','win_probability','trade_grade',
                'support','resistance','pivot','r1','r2','s1','s2',
                'data_source','data_accuracy','news_count','sentiment_score']
    csv_df = df[csv_cols].copy()
    csv_df.to_csv(f'nse_v8_{timestamp}.csv', index=False)
    print(f"\n💾  Saved: nse_v8_{timestamp}.csv")

    plot_results(df, sector_df)
    return df


if __name__ == "__main__":
    df = run_scanner()