"""
╔══════════════════════════════════════════════════════════════════════════════════════════╗
║         INDIAN INDEX ANALYZER v1.0  —  BANKNIFTY | NIFTY50 | SENSEX | MIDCAP          ║
║   Technicals | Futures OI | Options PCR | FII/DII | VIX | Sentiment | Entry Timing    ║
╚══════════════════════════════════════════════════════════════════════════════════════════╝

FEATURES:
  ★ Multi-Index Coverage     — Nifty50, BankNifty, Sensex, Nifty Midcap100, FinNifty,
                                Nifty IT, Nifty Auto, Nifty Pharma, Nifty Metal
  ★ Technical Analysis       — RSI, MACD, ADX, Bollinger Bands, Stochastics, EMA stack,
                                Supertrend, Ichimoku Cloud, VWAP, Williams %R, CCI
  ★ Options Intelligence     — PCR (Put/Call Ratio), Max Pain, IV%, Skew,
                                OI buildup/unwinding, Unusual options activity
  ★ Futures Data             — OI, OI change%, Rollover%, Premium/Discount to spot,
                                Cost of Carry, Basis trend
  ★ FII/DII Flow Analysis    — Cash market + F&O segment combined, net flow trend,
                                Index futures long/short ratio
  ★ Market Sentiment         — India VIX interpretation, Fear/Greed score, Advance/Decline,
                                NIFTY vs global indices divergence
  ★ Breadth Indicators       — New 52W Highs/Lows, Above-200MA%, Sector rotation signals
  ★ Intraday Timing          — Best time-of-day windows based on historical pattern,
                                Pre/post expiry behaviour, Monthly seasonality
  ★ Support/Resistance       — Multi-timeframe levels, Weekly/Monthly pivots,
                                OI-based max pain, Psychological levels
  ★ Investment-Grade Report  — 10-section report with plain-English explanation of
                                every signal and exactly WHY to buy/sell/wait
  ★ Risk Dashboard           — Global risk (US VIX, DXY, crude, Fed signals),
                                Domestic risk (RBI policy, earnings season, elections)
  ★ Chart Export             — Price + Volume + RSI + MACD + ADX + OI overlay
"""

import pandas as pd
import numpy as np
import yfinance as yf
import ta
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import matplotlib.patches as mpatches
from datetime import datetime, timedelta
import warnings, requests, os, json, re, time
from xml.etree import ElementTree
from bs4 import BeautifulSoup

warnings.filterwarnings('ignore')

# ═══════════════════════════════════════════════════════════════
#  CONFIGURATION
# ═══════════════════════════════════════════════════════════════

FINNHUB_KEY = "d59bjapr01qnj71j1fa0"
OUTPUT_DIR  = "index_reports_v1"
os.makedirs(OUTPUT_DIR, exist_ok=True)

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.5',
    'Connection': 'keep-alive',
}

# ══════════════════════════════════════════════════════════════
#  NSE DATA LAYER — BROWSER SESSION + ALTERNATIVE SOURCES
# ══════════════════════════════════════════════════════════════
#
#  WHY THIS IS HARD:
#  NSE uses Akamai Bot Manager which injects JavaScript-generated
#  cookies (bm_sz, bm_sv, ak_bmsc). Plain requests.Session() cannot
#  execute JavaScript, so it never gets these cookies → 403 Forbidden.
#
#  SOLUTION STRATEGY (3 layers, tried in order):
#  1. Selenium/undetected-chromedriver — spawns a real Chrome browser,
#     gets all cookies automatically. Best quality, requires Chrome.
#  2. requests + full cookie payload from a manual browser copy —
#     user can paste their browser cookies into NSE_MANUAL_COOKIES below.
#  3. Alternative public APIs (Upstox, Sensibull-like sources, RSS) —
#     no NSE dependency at all; used as fallback.
# ══════════════════════════════════════════════════════════════

# ── OPTION A: Paste your NSE browser cookies here ─────────────
# How to get them:
#   1. Open Chrome → go to https://www.nseindia.com
#   2. Press F12 → Network tab → refresh → click any /api/ request
#   3. Right-click the request → Copy → Copy as cURL
#   4. From the cURL command, copy the Cookie: header value
#   5. Paste the ENTIRE cookie string below (between the quotes)
#   Leave as empty string '' to skip manual cookies and use auto-detection.
NSE_MANUAL_COOKIES = ''   # e.g. 'nsit=Abc123; nseappid=xyz; bm_sz=...; ak_bmsc=...'

_nse_session_cache = {'session': None, 'ts': 0, 'method': None}

def _parse_cookie_string(cookie_str):
    """Parse 'key=val; key2=val2' into a dict."""
    cookies = {}
    for part in cookie_str.split(';'):
        part = part.strip()
        if '=' in part:
            k, _, v = part.partition('=')
            cookies[k.strip()] = v.strip()
    return cookies


def _get_nse_session(force_refresh=False):
    """
    Return a requests.Session with valid NSE cookies via 3-layer approach.
    Layer 1: Manual cookies pasted by user (most reliable)
    Layer 2: Selenium undetected-chromedriver (auto browser)
    Layer 3: Plain requests with extended warm-up (may fail on Akamai)
    """
    now = time.time()
    if not force_refresh and _nse_session_cache['session'] and (now - _nse_session_cache['ts']) < 480:
        return _nse_session_cache['session']

    BASE_HEADERS = {
        'User-Agent':      'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                           '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
        'Accept-Language': 'en-US,en;q=0.9,en-IN;q=0.8',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection':      'keep-alive',
        'DNT':             '1',
    }

    s = requests.Session()
    s.headers.update(BASE_HEADERS)

    # ── Layer 1: Manual cookies (highest priority) ────────────
    if NSE_MANUAL_COOKIES.strip():
        print("    🍪 Using manual NSE cookies from NSE_MANUAL_COOKIES", flush=True)
        cookie_dict = _parse_cookie_string(NSE_MANUAL_COOKIES)
        for k, v in cookie_dict.items():
            s.cookies.set(k, v, domain='.nseindia.com')
        s.headers.update({
            'Accept':          'application/json, text/plain, */*',
            'Referer':         'https://www.nseindia.com/',
            'X-Requested-With':'XMLHttpRequest',
        })
        _nse_session_cache.update({'session': s, 'ts': now, 'method': 'manual_cookies'})
        return s

    # ── Layer 2: Selenium with undetected-chromedriver ────────
   # //* try:
   #      import undetected_chromedriver as uc
   #      import selenium.webdriver.support.ui as ui
   #      from selenium.webdriver.support import expected_conditions as EC
   #
   #      print("    🌐 Launching Chrome via undetected-chromedriver for NSE cookies...", flush=True)
   #      options = uc.ChromeOptions()
   #      options.add_argument('--headless=new')
   #      options.add_argument('--no-sandbox')
   #      options.add_argument('--disable-dev-shm-usage')
   #      options.add_argument('--disable-blink-features=AutomationControlled')
   #      options.add_argument('--window-size=1280,800')
   #
   #      driver = uc.Chrome(options=options, use_subprocess=True)
   #      try:
   #          driver.get('https://www.nseindia.com')
   #          time.sleep(4)   # wait for Akamai JS to finish and set cookies
   #          driver.get('https://www.nseindia.com/market-data/live-equity-market')
   #          time.sleep(2)
   #
   #          # Extract all cookies from browser into requests session
   #          for cookie in driver.get_cookies():
   #              s.cookies.set(cookie['name'], cookie['value'], domain='.nseindia.com')
   #
   #          print(f"    ✅ Got {len(driver.get_cookies())} NSE cookies via Chrome", flush=True)
   #      finally:
   #          driver.quit()
   #
   #      s.headers.update({
   #          'Accept':          'application/json, text/plain, */*',
   #          'Referer':         'https://www.nseindia.com/',
   #          'X-Requested-With':'XMLHttpRequest',
   #      })
   #      _nse_session_cache.update({'session': s, 'ts': now, 'method': 'selenium'})
   #      return s
   #
   #  except ImportError:
   #      pass   # undetected_chromedriver not installed — fall through
   #  except Exception as e:
   #      print(f"    ⚠️  Chrome session failed: {e}", flush=True) *//

    # ── Layer 3: Plain requests warm-up (may be blocked by Akamai) ──
    print("    ℹ️  Using plain requests session for NSE (may be blocked by Akamai)", flush=True)
    s.headers.update({
        'Accept':          'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Upgrade-Insecure-Requests': '1',
        'Sec-Fetch-Dest':  'document',
        'Sec-Fetch-Mode':  'navigate',
        'Sec-Fetch-Site':  'none',
        'Sec-Fetch-User':  '?1',
    })
    warm_urls = [
        'https://www.nseindia.com',
        'https://www.nseindia.com/market-data/live-equity-market',
        'https://www.nseindia.com/option-chain',
    ]
    for url in warm_urls:
        try:
            s.get(url, timeout=12)
            time.sleep(1.5)
        except Exception:
            pass

    s.headers.update({
        'Accept':          'application/json, text/plain, */*',
        'Referer':         'https://www.nseindia.com/',
        'X-Requested-With':'XMLHttpRequest',
    })
    _nse_session_cache.update({'session': s, 'ts': now, 'method': 'plain_requests'})
    return s


def _test_nse_session(session):
    """
    Quick test: try a known cheap NSE endpoint.
    Returns True if session has valid cookies.
    """
    try:
        r = session.get('https://www.nseindia.com/api/marketStatus', timeout=8)
        return r.status_code == 200 and 'marketState' in r.text
    except Exception:
        return False


def _get_valid_nse_session():
    """
    Get a session and validate it. If invalid, force-refresh once.
    Returns (session, is_valid) tuple.
    """
    s = _get_nse_session()
    if _test_nse_session(s):
        return s, True
    # Try refresh
    s = _get_nse_session(force_refresh=True)
    return s, _test_nse_session(s)


# ── Alternative FII/DII data sources ─────────────────────────
def _fetch_fii_dii_alternative():
    """
    Fetch FII/DII data from alternative sources when NSE API is blocked.
    Sources tried:
      1. moneycontrol.com API (public)
      2. Google Finance RSS (FII activity signals from news)
      3. NSE direct Excel download (works without browser cookies)
    """
    result = {'fii_cash_net': None, 'dii_cash_net': None, 'source': None}

    # Source 1: NSE provides CSV/Excel downloads that don't need cookies
    try:
        today = datetime.now().strftime('%d-%m-%Y')
        # NSE bulk deal / institutional activity CSV (public endpoint)
        url = f"https://archives.nseindia.com/content/fo/fii_stats_{datetime.now().strftime('%d%m%Y')}.xls"
        r = requests.get(url, headers=HEADERS, timeout=15)
        if r.status_code == 200 and len(r.content) > 500:
            # Try to parse as CSV-like
            import io
            try:
                df = pd.read_html(io.BytesIO(r.content))[0]
                result['source'] = 'NSE_archive'
                # Extract net values if columns match
            except Exception:
                pass
    except Exception:
        pass

    # Source 2: Moneycontrol FII/DII data via their public API
    try:
        mc_headers = {**HEADERS, 'Referer': 'https://www.moneycontrol.com/'}
        r = requests.get(
            'https://www.moneycontrol.com/mccode/ajax/ajax_fiidiiactivities.php',
            headers=mc_headers, timeout=12
        )
        if r.status_code == 200:
            data = r.json()
            if isinstance(data, list) and data:
                latest = data[0]
                fii_buy = float(str(latest.get('fiiBuyValue', '0')).replace(',', '') or 0)
                fii_sell= float(str(latest.get('fiiSellValue','0')).replace(',', '') or 0)
                dii_buy = float(str(latest.get('diiBuyValue', '0')).replace(',', '') or 0)
                dii_sell= float(str(latest.get('diiSellValue','0')).replace(',', '') or 0)
                result['fii_cash_net'] = round(fii_buy - fii_sell, 2)
                result['dii_cash_net'] = round(dii_buy - dii_sell, 2)
                result['source'] = 'moneycontrol'
    except Exception:
        pass

    # Source 3: BSE institutional data (different from NSE but correlated)
    if result['fii_cash_net'] is None:
        try:
            bse_url = 'https://api.bseindia.com/BseIndiaAPI/api/FIIDIIData/w'
            r = requests.get(bse_url, headers={**HEADERS, 'Referer': 'https://www.bseindia.com/'}, timeout=12)
            if r.status_code == 200:
                data = r.json()
                if data:
                    row = data[0] if isinstance(data, list) else data
                    result['fii_cash_net'] = float(str(row.get('FIINetPurchase', row.get('fiiNet', '0'))).replace(',', '') or 0)
                    result['dii_cash_net'] = float(str(row.get('DIINetPurchase', row.get('diiNet', '0'))).replace(',', '') or 0)
                    result['source'] = 'BSE'
        except Exception:
            pass

    return result


# ── Alternative Options data source ──────────────────────────
def _fetch_options_alternative(index_name, spot_price):
    """
    Fetch approximate options data from alternative sources.
    Sources: Sensibull public API, Opstra free tier, Yahoo Finance options.
    Returns partial options_data dict or empty dict.
    """
    result = {}
    sym_yf_map = {'NIFTY50': '^NSEI', 'BANKNIFTY': '^NSEBANK', 'SENSEX': '^BSESN'}
    yf_sym = sym_yf_map.get(index_name)

    # Yahoo Finance options (gives CE/PE data for Indian indices via yf)
    if yf_sym and spot_price:
        try:
            ticker = yf.Ticker(yf_sym)
            exp_dates = ticker.options
            if exp_dates:
                # Use nearest expiry
                chain = ticker.option_chain(exp_dates[0])
                calls = chain.calls; puts = chain.puts
                if not calls.empty and not puts.empty:
                    total_call_oi = float(calls['openInterest'].sum())
                    total_put_oi  = float(puts['openInterest'].sum())
                    if total_call_oi > 0:
                        result['pcr']          = round(total_put_oi / total_call_oi, 3)
                        result['ce_oi_total']   = total_call_oi
                        result['pe_oi_total']   = total_put_oi
                        result['ce_oi_change']  = 0
                        result['pe_oi_change']  = 0
                        result['data_available']= True
                        result['source']        = 'yahoo_finance_options'

                        # OI walls from Yahoo
                        atm_calls = calls[abs(calls['strike'] - spot_price) < spot_price * 0.05]
                        atm_puts  = puts[abs(puts['strike']  - spot_price) < spot_price * 0.05]
                        if not atm_calls.empty:
                            result['atm_iv'] = round(float(atm_calls['impliedVolatility'].median() * 100), 1)
                        # Top CE OI strikes = resistance
                        top_ce = calls.nlargest(4, 'openInterest')['strike'].tolist()
                        top_pe = puts.nlargest(4, 'openInterest')['strike'].tolist()
                        result['resistance_oi'] = [float(s) for s in top_ce if float(s) > spot_price]
                        result['support_oi']    = [float(s) for s in top_pe if float(s) < spot_price]
                        result['unusual_activity'] = False
        except Exception:
            pass

    return result


INDEX_UNIVERSE = {
    'NIFTY50': {
        'yf_symbol':    '^NSEI',
        'yf_fallback':  'NIFTY50.NS',
        'futures_sym':  'NIFTY',
        'description':  'Nifty 50 — Top 50 NSE large-caps, benchmark index',
        'lot_size':      25,
        'expiry_type':  'monthly',
        'sector':       'Broad Market',
    },
    'BANKNIFTY': {
        'yf_symbol':    '^NSEBANK',
        'yf_fallback':  'NIFTY_BANK.NS',
        'futures_sym':  'BANKNIFTY',
        'description':  'Bank Nifty — 12 most liquid banking stocks',
        'lot_size':      15,
        'expiry_type':  'weekly',
        'sector':       'Banking',
    },
    'SENSEX': {
        'yf_symbol':    '^BSESN',
        'yf_fallback':  None,
        'futures_sym':  'SENSEX',
        'description':  'S&P BSE Sensex — 30 large-cap BSE stocks',
        'lot_size':      10,
        'expiry_type':  'weekly',
        'sector':       'Broad Market',
    },
    'MIDCAP': {
        'yf_symbol':    '^NSMIDCP',
        'yf_fallback':  'NIFTY_MIDCAP_100.NS',
        'futures_sym':  None,
        'description':  'Nifty Midcap 100 — Mid-cap barometer',
        'lot_size':      None,
        'expiry_type':  None,
        'sector':       'Mid Cap',
    },
    'FINNIFTY': {
        'yf_symbol':    '^CNXFIN',
        'yf_fallback':  'NIFTY_FIN_SERVICE.NS',
        'futures_sym':  'FINNIFTY',
        'description':  'Nifty Financial Services — Banks + NBFCs',
        'lot_size':      40,
        'expiry_type':  'weekly',
        'sector':       'Finance',
    },
    'NIFTYIT': {
        'yf_symbol':    '^CNXIT',
        'yf_fallback':  'NIFTY_IT.NS',
        'futures_sym':  None,
        'description':  'Nifty IT — Technology sector index',
        'lot_size':      None,
        'expiry_type':  None,
        'sector':       'IT',
    },
    'NIFTYAUTO': {
        'yf_symbol':    '^CNXAUTO',
        'yf_fallback':  'NIFTY_AUTO.NS',
        'futures_sym':  None,
        'description':  'Nifty Auto — Automobile sector',
        'lot_size':      None,
        'expiry_type':  None,
        'sector':       'Auto',
    },
    'NIFTYPHARMA': {
        'yf_symbol':    '^CNXPHARMA',
        'yf_fallback':  'NIFTY_PHARMA.NS',
        'futures_sym':  None,
        'description':  'Nifty Pharma — Pharmaceutical sector',
        'lot_size':      None,
        'expiry_type':  None,
        'sector':       'Pharma',
    },
    'NIFTYMETAL': {
        'yf_symbol':    '^CNXMETAL',
        'yf_fallback':  'NIFTY_METAL.NS',
        'futures_sym':  None,
        'description':  'Nifty Metal — Metals & Mining sector',
        'lot_size':      None,
        'expiry_type':  None,
        'sector':       'Metals',
    },
}

# Global macro instruments
MACRO_INSTRUMENTS = {
    'INDIA_VIX':     '^INDIAVIX',
    'US_VIX':        '^VIX',
    'DXY':           'UUP',          # Invesco DB USD Bullish ETF — reliable proxy for DXY
    'CRUDE_OIL':     'BZ=F',
    'GOLD':          'GC=F',
    'US10Y_YIELD':   '^TNX',
    'SGX_NIFTY':     '^NSEI',      # proxy (actual SGX discontinued)
    'USD_INR':       'INR=X',
    'DOW_JONES':     '^DJI',
    'NASDAQ':        '^IXIC',
    'HANG_SENG':     '^HSI',
    'NIKKEI':        '^N225',
}

# Technical parameter thresholds (battle-tested for Indian indices)
TP = {
    'rsi_oversold':      35,
    'rsi_overbought':    65,
    'adx_trending':      25,
    'adx_strong':        40,
    'bb_oversold':       15,
    'bb_overbought':     85,
    'stoch_oversold':    20,
    'stoch_overbought':  80,
    'vix_calm':          14,
    'vix_elevated':      20,
    'vix_panic':         28,
    'pcr_bullish':       1.2,      # PCR > 1.2 → contrarian bullish
    'pcr_bearish':       0.7,      # PCR < 0.7 → too many calls → bearish
    'vol_ratio_strong':  1.8,
    'score_buy':         62,
    'score_strong_buy':  75,
    'score_sell':        40,
    'score_strong_sell': 28,
    'atr_sl_mult':       1.5,
    'atr_t1_mult':       2.0,
    'atr_t2_mult':       3.5,
}

# Historical intraday best windows for Indian indices (IST)
INTRADAY_WINDOWS = {
    'OPEN_BREAKOUT':   {'start': '09:15', 'end': '09:45', 'bias': 'volatile/directional', 'tip': 'Wait for first 15-min candle to form before entering'},
    'MORNING_TREND':   {'start': '10:00', 'end': '11:30', 'bias': 'trend continuation', 'tip': 'Best risk-reward window; direction usually set by 10:00'},
    'MIDDAY_CHOPPY':   {'start': '12:00', 'end': '13:30', 'bias': 'low volatility', 'tip': 'Avoid — choppy, low volume, false signals'},
    'AFTERNOON_TREND': {'start': '14:00', 'end': '15:00', 'bias': 'trend resumption', 'tip': 'European open influence; second-best entry window'},
    'CLOSING_RUSH':    {'start': '15:00', 'end': '15:30', 'bias': 'high volatility', 'tip': 'Expiry days especially volatile; close intraday positions here'},
}

# Monthly seasonality pattern for Nifty (historical average return %)
MONTHLY_SEASONALITY = {
    1: +1.2, 2: +0.8, 3: -0.3, 4: +1.5, 5: -0.2, 6: +0.9,
    7: +1.8, 8: -0.5, 9: -1.2, 10: +0.6, 11: +1.1, 12: +1.4,
}

# Psychological/round levels for major indices
PSYCH_LEVELS = {
    'NIFTY50':   [22000, 22500, 23000, 23500, 24000, 24500, 25000, 25500, 26000],
    'BANKNIFTY': [48000, 49000, 50000, 51000, 52000, 53000, 54000, 55000, 56000],
    'SENSEX':    [72000, 74000, 76000, 78000, 80000, 82000, 84000, 86000, 88000],
}


# ═══════════════════════════════════════════════════════════════
#  DATA FETCHING LAYER
# ═══════════════════════════════════════════════════════════════

_data_cache = {}
_tech_ltp_cache = {}   # index_name → spot price; used by options fallback

def download_index(symbol_yf, period="1y", interval="1d", fallback=None):
    """Download price data with caching, fallback symbol, and retry."""
    key = f"{symbol_yf}_{period}_{interval}"
    if key in _data_cache:
        return _data_cache[key]
    symbols_to_try = [symbol_yf] + ([fallback] if fallback else [])
    for sym in symbols_to_try:
        for attempt in range(2):   # 2 attempts per symbol
            try:
                df = yf.download(sym, period=period, interval=interval,
                                 progress=False, timeout=30)
                if isinstance(df.columns, pd.MultiIndex):
                    df.columns = df.columns.get_level_values(0)
                df = df.copy()
                for col in df.columns:
                    if df[col].ndim > 1:
                        df[col] = df[col].squeeze()
                if len(df) > 10:
                    _data_cache[key] = df
                    return df
            except Exception:
                time.sleep(1)
    return pd.DataFrame()


def fetch_macro_data():
    """Fetch all macro instruments simultaneously."""
    print("  📡 Fetching macro data...", end=" ", flush=True)
    macro = {}
    for name, sym in MACRO_INSTRUMENTS.items():
        try:
            df = download_index(sym, period="3mo", interval="1d")
            if not df.empty:
                c = df['Close'].squeeze()
                macro[name] = {
                    'current':  round(float(c.iloc[-1]), 2),
                    'prev':     round(float(c.iloc[-2]), 2),
                    'chg_1d':   round(float((c.iloc[-1]/c.iloc[-2]-1)*100), 2),
                    'chg_1w':   round(float((c.iloc[-1]/c.iloc[-6]-1)*100), 2)  if len(c)>5  else 0,
                    'chg_1m':   round(float((c.iloc[-1]/c.iloc[-22]-1)*100), 2) if len(c)>21 else 0,
                    'chg_3m':   round(float((c.iloc[-1]/c.iloc[-66]-1)*100), 2) if len(c)>65 else 0,
                    'high_52w': round(float(c.tail(252).max()), 2),
                    'low_52w':  round(float(c.tail(252).min()), 2),
                }
        except:
            macro[name] = {'current': None, 'chg_1d': 0, 'chg_1m': 0}
    print("Done ✅")
    return macro


def fetch_nse_fii_dii():
    """
    Fetch FII/DII cash market + F&O data.
    Layer 1: NSE API (needs valid browser cookies)
    Layer 2: Alternative sources (MoneyControl, BSE API, NSE archives)
    """
    fii_dii = {
        'fii_cash_net':         None,
        'dii_cash_net':         None,
        'fii_fno_net':          None,
        'fii_index_long':       None,
        'fii_index_short':      None,
        'fii_long_short_ratio': None,
        'data_date':            datetime.now().strftime('%Y-%m-%d'),
        'source':               'NSE',
        'data_available':       False,
    }

    session, is_valid = _get_valid_nse_session()

    if is_valid:
        # ── NSE Cash market ──────────────────────────────────────
        for endpoint in [
            'https://www.nseindia.com/api/fiidiiTradeReact',
            'https://www.nseindia.com/api/fii-dii-trading-activity',
        ]:
            try:
                r = session.get(endpoint, timeout=15)
                if r.status_code == 200:
                    data = r.json()
                    if data:
                        item = data[0] if isinstance(data, list) else data
                        fii_val = (item.get('fiiNetActivity') or item.get('fii_net_activity')
                                   or item.get('buyValue') or item.get('FII'))
                        dii_val = (item.get('diiNetActivity') or item.get('dii_net_activity')
                                   or item.get('DII'))
                        if fii_val is not None:
                            try:
                                fii_dii['fii_cash_net'] = float(str(fii_val).replace(',', '').replace(' ', '') or 0)
                                fii_dii['data_available'] = True
                            except: pass
                        if dii_val is not None:
                            try:
                                fii_dii['dii_cash_net'] = float(str(dii_val).replace(',', '').replace(' ', '') or 0)
                            except: pass
                        if fii_dii['data_available']:
                            fii_dii['source'] = 'NSE_API'
                            break
            except Exception:
                pass
            time.sleep(0.5)

        # ── NSE F&O Derivatives positions ────────────────────────
        for endpoint in [
            'https://www.nseindia.com/api/fii-derivatives-statistics',
            'https://www.nseindia.com/api/participant-wise-open-interest',
        ]:
            try:
                r = session.get(endpoint, timeout=15)
                if r.status_code == 200:
                    data = r.json()
                    rows = data.get('data', []) if isinstance(data, dict) else data
                    if rows:
                        for item in rows:
                            inst = str(item.get('instrumentType', '') or item.get('clientType', ''))
                            if 'Index Futures' in inst or 'FII' in inst.upper():
                                long_val  = (item.get('longContracts')  or item.get('long_contracts')
                                             or item.get('buyContracts') or item.get('longOI'))
                                short_val = (item.get('shortContracts') or item.get('short_contracts')
                                             or item.get('sellContracts') or item.get('shortOI'))
                                if long_val is not None:
                                    try:
                                        fii_dii['fii_index_long']  = float(str(long_val).replace(',', '') or 0)
                                        fii_dii['fii_index_short'] = float(str(short_val or 0).replace(',', '') or 0)
                                        s_val = fii_dii['fii_index_short']
                                        if s_val and s_val > 0:
                                            fii_dii['fii_long_short_ratio'] = round(fii_dii['fii_index_long'] / s_val, 2)
                                        fii_dii['data_available'] = True
                                        break
                                    except: pass
            except Exception:
                pass
            time.sleep(0.5)

    # ── Fallback: Alternative sources ────────────────────────────
    if not fii_dii['data_available'] or fii_dii['fii_cash_net'] is None:
        print("    ↩️  NSE FII/DII blocked — trying alternative sources...", flush=True)
        alt = _fetch_fii_dii_alternative()
        if alt.get('fii_cash_net') is not None:
            fii_dii['fii_cash_net']   = alt['fii_cash_net']
            fii_dii['dii_cash_net']   = alt.get('dii_cash_net')
            fii_dii['data_available'] = True
            fii_dii['source']         = alt.get('source', 'alternative')
            print(f"    ✅ FII data from {alt.get('source')}: FII={alt['fii_cash_net']:.0f} Cr", flush=True)

    if not fii_dii['data_available']:
        fii_dii['_note'] = ('All FII/DII data sources unavailable. '
                            'Paste NSE browser cookies into NSE_MANUAL_COOKIES or '
                            'install undetected-chromedriver: pip install undetected-chromedriver')
    return fii_dii



def fetch_options_data_nse(index_name):
    """
    Fetch options chain from NSE for PCR, Max Pain, IV analysis.

    Uses _get_nse_session() for proper cookie-seeded requests.
    Sets 'data_available' flag so the report can distinguish
    "no data" from "neutral reading".
    """
    options_data = {
        'pcr':              None,
        'max_pain':         None,
        'atm_iv':           None,
        'iv_skew':          None,
        'ce_oi_total':      None,
        'pe_oi_total':      None,
        'ce_oi_change':     None,
        'pe_oi_change':     None,
        'resistance_oi':    [],
        'support_oi':       [],
        'unusual_activity': False,
        'data_available':   False,
    }
    sym_map = {'NIFTY50': 'NIFTY', 'BANKNIFTY': 'BANKNIFTY', 'FINNIFTY': 'FINNIFTY', 'SENSEX': 'SENSEX'}
    nse_sym = sym_map.get(index_name)
    if not nse_sym:
        return options_data

    session = _get_nse_session()

    for attempt in range(2):
        try:
            url  = f"https://www.nseindia.com/api/option-chain-indices?symbol={nse_sym}"
            resp = session.get(url, timeout=20)

            if resp.status_code == 401 or resp.status_code == 403:
                # Cookie expired — refresh session and retry
                session = _get_nse_session(force_refresh=True)
                time.sleep(2)
                continue

            if resp.status_code != 200:
                break

            data    = resp.json()
            records = data.get('records', {}).get('data', [])
            if not records:
                break

            # ── Aggregate OI ─────────────────────────────────────
            ce_total_oi = 0; pe_total_oi = 0
            ce_total_chg = 0; pe_total_chg = 0
            strike_oi = {}
            iv_list   = []

            for rec in records:
                strike = rec.get('strikePrice', 0)
                ce = rec.get('CE') or {}
                pe = rec.get('PE') or {}
                ce_oi  = float(ce.get('openInterest', 0) or 0)
                pe_oi  = float(pe.get('openInterest', 0) or 0)
                ce_chg = float(ce.get('changeinOpenInterest', 0) or 0)
                pe_chg = float(pe.get('changeinOpenInterest', 0) or 0)
                ce_total_oi  += ce_oi
                pe_total_oi  += pe_oi
                ce_total_chg += ce_chg
                pe_total_chg += pe_chg
                strike_oi[strike] = {'ce_oi': ce_oi, 'pe_oi': pe_oi}
                for d in [ce, pe]:
                    iv = float(d.get('impliedVolatility', 0) or 0)
                    if 0 < iv < 200:
                        iv_list.append(iv)

            if ce_total_oi == 0 and pe_total_oi == 0:
                break   # data returned but all zeros — NSE still blocked

            options_data['ce_oi_total']  = ce_total_oi
            options_data['pe_oi_total']  = pe_total_oi
            options_data['ce_oi_change'] = ce_total_chg
            options_data['pe_oi_change'] = pe_total_chg
            options_data['data_available'] = True

            if ce_total_oi > 0:
                options_data['pcr'] = round(pe_total_oi / ce_total_oi, 3)
            if iv_list:
                options_data['atm_iv'] = round(float(np.median(iv_list)), 1)

            # ── Max Pain ─────────────────────────────────────────
            pain = {}
            for s in sorted(strike_oi.keys()):
                total_pain = sum(
                    max(0, s - k) * v['ce_oi'] + max(0, k - s) * v['pe_oi']
                    for k, v in strike_oi.items()
                )
                pain[s] = total_pain
            if pain:
                options_data['max_pain'] = min(pain, key=pain.get)

            # ── OI walls ─────────────────────────────────────────
            ce_sorted = sorted(strike_oi.items(), key=lambda x: x[1]['ce_oi'], reverse=True)
            options_data['resistance_oi'] = [s for s, _ in ce_sorted[:4]]
            pe_sorted = sorted(strike_oi.items(), key=lambda x: x[1]['pe_oi'], reverse=True)
            options_data['support_oi']    = [s for s, _ in pe_sorted[:4]]

            # ── IV Skew ───────────────────────────────────────────
            spot = data.get('records', {}).get('underlyingValue', 0)
            if spot:
                otm_call_iv = []; otm_put_iv = []
                for rec in records:
                    s2 = rec.get('strikePrice', 0)
                    ce_iv = float((rec.get('CE') or {}).get('impliedVolatility', 0) or 0)
                    pe_iv = float((rec.get('PE') or {}).get('impliedVolatility', 0) or 0)
                    if 0 < ce_iv < 200 and s2 > spot * 1.01: otm_call_iv.append(ce_iv)
                    if 0 < pe_iv < 200 and s2 < spot * 0.99: otm_put_iv.append(pe_iv)
                if otm_call_iv and otm_put_iv:
                    options_data['iv_skew'] = round(np.mean(otm_put_iv) - np.mean(otm_call_iv), 1)

            # ── Unusual activity ──────────────────────────────────
            for s2, v in strike_oi.items():
                if ce_total_oi > 0 and v['ce_oi'] / ce_total_oi > 0.20:
                    options_data['unusual_activity'] = True
                if pe_total_oi > 0 and v['pe_oi'] / pe_total_oi > 0.20:
                    options_data['unusual_activity'] = True

            break   # success — no need for second attempt

        except Exception:
            session = _get_nse_session(force_refresh=True)
            time.sleep(2)

    # ── Fallback: Yahoo Finance options ──────────────────────────
    if not options_data.get('data_available'):
        print(f"    ↩️  NSE options blocked for {index_name} — trying Yahoo Finance options...", flush=True)
        spot = _tech_ltp_cache.get(index_name)
        alt  = _fetch_options_alternative(index_name, spot)
        if alt.get('data_available'):
            options_data.update(alt)
            print(f"    ✅ Options from Yahoo Finance: PCR={alt.get('pcr','N/A')}", flush=True)

    return options_data



def fetch_futures_data(index_name):
    """
    Fetch nearest futures contract data from NSE for OI and premium.

    Uses _get_nse_session() for proper cookie-seeded requests.
    Sets 'data_available' flag; rollover_pct is only set when real data exists
    (not hardcoded to 50%).
    """
    futures = {
        'futures_price':  None,
        'spot_price':     None,
        'premium':        None,
        'premium_pct':    None,
        'oi':             None,
        'oi_change':      None,
        'oi_change_pct':  None,
        'rollover_pct':   None,   # None = data unavailable (was wrongly hardcoded 50%)
        'coc':            None,
        'bias':           'N/A',
        'data_available': False,
    }
    sym_map = {'NIFTY50': 'NIFTY', 'BANKNIFTY': 'BANKNIFTY', 'FINNIFTY': 'FINNIFTY'}
    nse_sym = sym_map.get(index_name)
    if not nse_sym:
        return futures

    session = _get_nse_session()

    for attempt in range(2):
        try:
            url  = f"https://www.nseindia.com/api/quote-derivative?symbol={nse_sym}"
            resp = session.get(url, timeout=20)

            if resp.status_code in (401, 403):
                session = _get_nse_session(force_refresh=True)
                time.sleep(2)
                continue

            if resp.status_code != 200:
                break

            data = resp.json()
            stocks = data.get('stocks', [])
            fut_records = [s for s in stocks
                           if (s.get('metadata', {}) or {}).get('instrumentType') == 'Index Futures']
            if not fut_records:
                break

            near = fut_records[0]
            meta = near.get('metadata', {}) or {}

            futures['futures_price'] = meta.get('lastPrice')
            futures['spot_price']    = data.get('underlyingValue')
            futures['oi']            = meta.get('openInterest')
            futures['oi_change']     = meta.get('changeinOpenInterest')

            # Validate we got real numbers, not None
            if futures['futures_price'] is None or futures['spot_price'] is None:
                break

            futures['data_available'] = True

            if futures['oi'] and futures['oi_change']:
                prev_oi = futures['oi'] - futures['oi_change']
                futures['oi_change_pct'] = round(futures['oi_change'] / prev_oi * 100, 2) if prev_oi > 0 else 0.0

            if futures['spot_price'] and futures['spot_price'] > 0:
                futures['premium']     = round(futures['futures_price'] - futures['spot_price'], 2)
                futures['premium_pct'] = round(futures['premium'] / futures['spot_price'] * 100, 3)
                exp_str = meta.get('expiryDate', '')
                try:
                    exp_dt       = datetime.strptime(exp_str, '%d-%b-%Y')
                    days_to_exp  = (exp_dt - datetime.now()).days
                    if days_to_exp > 0:
                        futures['coc'] = round(futures['premium_pct'] / days_to_exp * 365, 2)
                except Exception:
                    pass

            # Rollover only if far-month data exists
            if len(fut_records) >= 2:
                far    = fut_records[1]
                far_oi = float((far.get('metadata', {}) or {}).get('openInterest', 0) or 0)
                near_oi = float(futures['oi'] or 0)
                total  = near_oi + far_oi
                if total > 0:
                    futures['rollover_pct'] = round(far_oi / total * 100, 1)

            # Interpret bias
            prem  = futures.get('premium', 0) or 0
            oi_ch = futures.get('oi_change', 0) or 0
            if prem > 0 and oi_ch > 0:
                futures['bias'] = 'BULLISH (Premium + Rising OI = Long buildup)'
            elif prem > 0 and oi_ch < 0:
                futures['bias'] = 'CAUTIOUS (Premium + Falling OI = Short covering)'
            elif prem < 0 and oi_ch > 0:
                futures['bias'] = 'BEARISH (Discount + Rising OI = Short buildup)'
            elif prem < 0 and oi_ch < 0:
                futures['bias'] = 'CAUTIOUS (Discount + Falling OI = Long unwinding)'

            break   # success

        except Exception:
            session = _get_nse_session(force_refresh=True)
            time.sleep(2)

    return futures



def fetch_market_breadth():
    """
    Fetch Nifty500 components and compute breadth indicators.
    Uses a sample of large stocks as proxy for full breadth.
    """
    breadth = {
        'nifty500_above_200ma_pct': None,
        'nifty500_above_50ma_pct':  None,
        'advance_decline_ratio':    None,
        'new_52w_highs':            None,
        'new_52w_lows':             None,
        'breadth_signal':           'N/A',
    }

    # Sample of 50 Nifty500 stocks for proxy breadth (all verified active on Yahoo Finance)
    sample_stocks = [
        'RELIANCE.NS','TCS.NS','HDFCBANK.NS','INFY.NS','ICICIBANK.NS',
        'HINDUNILVR.NS','ITC.NS','SBIN.NS','BAJFINANCE.NS','BHARTIARTL.NS',
        'MARUTI.NS','TITAN.NS','ASIANPAINT.NS','SUNPHARMA.NS','WIPRO.NS',
        'AXISBANK.NS','KOTAKBANK.NS','LT.NS','HCLTECH.NS','NESTLEIND.NS',
        'TVSMOTOR.NS','M&M.NS','NTPC.NS','ADANIENT.NS','ONGC.NS',
        'POWERGRID.NS','TECHM.NS','JSWSTEEL.NS','TATASTEEL.NS','BPCL.NS',
        'EICHERMOT.NS','DRREDDY.NS','DIVISLAB.NS','BAJAJFINSV.NS','CIPLA.NS',
        'ADANIPORTS.NS','TRENT.NS','DABUR.NS','BRITANNIA.NS','APOLLOHOSP.NS',
        'INDUSINDBK.NS','BANDHANBNK.NS','MPHASIS.NS','PERSISTENT.NS','COFORGE.NS',
        'LUPIN.NS','AUROPHARMA.NS','BIOCON.NS','VEDL.NS','NMDC.NS',
    ]

    print("  📊 Computing market breadth (50-stock sample)...", end=" ", flush=True)
    above_200 = 0; above_50 = 0; advances = 0; declines = 0
    highs_52 = 0; lows_52 = 0; valid = 0

    for sym in sample_stocks:
        try:
            df = download_index(sym, period="1y", interval="1d")
            if df.empty or len(df) < 50:
                continue
            c     = df['Close'].squeeze()
            ltp_s = float(c.iloc[-1])
            prev  = float(c.iloc[-2])
            if ltp_s <= 0 or prev <= 0:
                continue
            ma200 = float(c.rolling(200).mean().iloc[-1]) if len(c) >= 200 else float(c.mean())
            ma50  = float(c.rolling(50).mean().iloc[-1])
            h52w  = float(c.tail(252).max())
            l52w  = float(c.tail(252).min())

            if ltp_s > ma200: above_200 += 1
            if ltp_s > ma50:  above_50  += 1
            if ltp_s > prev:  advances  += 1
            else:              declines  += 1
            if ltp_s >= h52w * 0.98: highs_52 += 1
            if ltp_s <= l52w * 1.02: lows_52  += 1
            valid += 1
        except:
            continue

    if valid > 0:
        breadth['nifty500_above_200ma_pct'] = round(above_200/valid*100, 1)
        breadth['nifty500_above_50ma_pct']  = round(above_50/valid*100, 1)
        breadth['advance_decline_ratio']    = round(advances/max(declines,1), 2)
        breadth['new_52w_highs']            = highs_52
        breadth['new_52w_lows']             = lows_52

        # Interpret breadth
        pct200 = breadth['nifty500_above_200ma_pct']
        if pct200 >= 65:
            breadth['breadth_signal'] = 'BULLISH BREADTH — Majority above 200MA, broad participation'
        elif pct200 >= 50:
            breadth['breadth_signal'] = 'POSITIVE BREADTH — More stocks trending up'
        elif pct200 >= 35:
            breadth['breadth_signal'] = 'MIXED BREADTH — Selective strength, watch leadership'
        else:
            breadth['breadth_signal'] = 'BEARISH BREADTH — Majority below 200MA, broad weakness'

    print("Done ✅")
    return breadth


def fetch_news_sentiment(index_name):
    """Fetch and score news sentiment for the index."""
    sym_map = {
        'NIFTY50':    'Nifty 50 India stock market',
        'BANKNIFTY':  'Bank Nifty India banking stocks',
        'SENSEX':     'Sensex BSE India',
        'FINNIFTY':   'Nifty Financial Services India',
        'NIFTYIT':    'Nifty IT India technology stocks',
    }
    query = sym_map.get(index_name, f'{index_name} India market')
    news  = []

    # Google Finance RSS
    try:
        url = f"https://news.google.com/rss/search?q={requests.utils.quote(query)}&hl=en-IN&gl=IN&ceid=IN:en"
        r   = requests.get(url, headers=HEADERS, timeout=12)
        if r.status_code == 200:
            root = ElementTree.fromstring(r.content)
            for item in root.findall('.//item')[:8]:
                news.append({
                    'headline': item.findtext('title', '')[:120],
                    'source':   'Google News',
                    'date':     item.findtext('pubDate', '')[:16],
                })
    except:
        pass

    # MoneyControl RSS
    try:
        r = requests.get("https://www.moneycontrol.com/rss/marketreports.xml", headers=HEADERS, timeout=10)
        if r.status_code == 200:
            root = ElementTree.fromstring(r.content)
            for item in root.findall('.//item')[:5]:
                title = item.findtext('title', '')
                news.append({'headline': title[:120], 'source': 'MoneyControl', 'date': item.findtext('pubDate', '')[:16]})
    except:
        pass

    # Sentiment tagging
    pos_kw = ['rally','gains','surge','bull','buy','strong','positive','record','high','growth',
              'recovery','upside','breakout','momentum','upgrade','beat','optimism']
    neg_kw = ['fall','drop','crash','bear','sell','weak','negative','loss','low','decline',
              'concern','breakdown','downside','downgrade','miss','worry','recession','tension']
    risk_kw= ['rbi','fed','rate','inflation','geopolit','war','election','gdp','ipo','expiry']

    tagged = []
    for n in news:
        hl  = n['headline'].lower()
        pos = sum(1 for k in pos_kw if k in hl)
        neg = sum(1 for k in neg_kw if k in hl)
        if pos > neg:       sentiment = '🟢 POSITIVE'
        elif neg > pos:     sentiment = '🔴 NEGATIVE'
        else:               sentiment = '⚪ NEUTRAL'
        flags = [k for k in risk_kw if k in hl]
        tagged.append({**n, 'sentiment': sentiment, 'flags': flags})

    pos_c = sum(1 for n in tagged if '🟢' in n['sentiment'])
    neg_c = sum(1 for n in tagged if '🔴' in n['sentiment'])
    score = round((pos_c - neg_c) / max(len(tagged), 1) * 50 + 50, 0)

    overall = ('BULLISH 🟢' if score >= 60 else 'BEARISH 🔴' if score <= 40 else 'MIXED ⚪')
    return {
        'news':             tagged[:8],
        'sentiment_score':  score,
        'overall':          overall,
        'pos_count':        pos_c,
        'neg_count':        neg_c,
    }


# ═══════════════════════════════════════════════════════════════
#  TECHNICAL ANALYSIS ENGINE
# ═══════════════════════════════════════════════════════════════

def calculate_all_technicals(hist):
    """Calculate 20+ technical indicators on index price data."""
    if hist.empty or len(hist) < 30:
        return {}

    c = hist['Close'].squeeze()
    h = hist['High'].squeeze()
    l = hist['Low'].squeeze()
    v = hist['Volume'].squeeze()
    o = hist['Open'].squeeze()
    ltp = float(c.iloc[-1])

    tech = {}
    tech['ltp']        = round(ltp, 2)
    tech['open']       = round(float(o.iloc[-1]), 2)
    tech['high_today'] = round(float(h.iloc[-1]), 2)
    tech['low_today']  = round(float(l.iloc[-1]), 2)
    tech['chg_1d']     = round(float((c.iloc[-1]/c.iloc[-2]-1)*100), 2)
    tech['chg_5d']     = round(float((c.iloc[-1]/c.iloc[-6]-1)*100), 2) if len(c)>5 else 0
    tech['chg_1m']     = round(float((c.iloc[-1]/c.iloc[-22]-1)*100), 2) if len(c)>21 else 0
    tech['chg_3m']     = round(float((c.iloc[-1]/c.iloc[-66]-1)*100), 2) if len(c)>65 else 0
    tech['chg_6m']     = round(float((c.iloc[-1]/c.iloc[-130]-1)*100), 2) if len(c)>129 else 0
    tech['chg_1y']     = round(float((c.iloc[-1]/c.iloc[-252]-1)*100), 2) if len(c)>251 else 0

    # ── Moving Averages ──────────────────────────────────────────
    tech['sma_20']  = round(float(c.rolling(20).mean().iloc[-1]), 2)
    tech['sma_50']  = round(float(c.rolling(50).mean().iloc[-1]), 2)
    tech['sma_100'] = round(float(c.rolling(100).mean().iloc[-1]), 2) if len(c)>=100 else None
    tech['sma_200'] = round(float(c.rolling(200).mean().iloc[-1]), 2) if len(c)>=200 else None
    tech['ema_9']   = round(float(c.ewm(span=9).mean().iloc[-1]), 2)
    tech['ema_21']  = round(float(c.ewm(span=21).mean().iloc[-1]), 2)
    tech['ema_50']  = round(float(c.ewm(span=50).mean().iloc[-1]), 2)
    tech['ema_200'] = round(float(c.ewm(span=200).mean().iloc[-1]), 2) if len(c)>=200 else None

    # MA signals
    tech['golden_cross'] = tech['sma_50'] > tech['sma_200'] if tech['sma_200'] else None
    tech['above_200sma'] = ltp > tech['sma_200'] if tech['sma_200'] else None
    tech['above_50sma']  = ltp > tech['sma_50']
    tech['above_20sma']  = ltp > tech['sma_20']

    # ── RSI ──────────────────────────────────────────────────────
    try:
        tech['rsi_14']  = round(float(ta.momentum.RSIIndicator(c, 14).rsi().iloc[-1]), 2)
        tech['rsi_9']   = round(float(ta.momentum.RSIIndicator(c, 9).rsi().iloc[-1]), 2)
        # RSI divergence — requires 20 bars min for meaningful signal
        # FIX: Old code used only 10 bars, producing excessive false divergences.
        # Standard practice is 20 bars. Also require price/RSI move to be material (>1%).
        if len(c) >= 22:
            price_now  = float(c.iloc[-1])
            price_20   = float(c.iloc[-21])
            rsi_series = ta.momentum.RSIIndicator(c, 14).rsi()
            rsi_now    = float(rsi_series.iloc[-1])
            rsi_20     = float(rsi_series.iloc[-21])
            price_up   = price_now > price_20 * 1.01   # price rose >1%
            price_dn   = price_now < price_20 * 0.99   # price fell >1%
            rsi_up     = rsi_now > rsi_20 + 2          # RSI rose meaningfully
            rsi_dn     = rsi_now < rsi_20 - 2          # RSI fell meaningfully
            if price_up and rsi_dn:
                tech['rsi_divergence'] = 'BEARISH DIV'
            elif price_dn and rsi_up:
                tech['rsi_divergence'] = 'BULLISH DIV'
            else:
                tech['rsi_divergence'] = 'NONE'
        else:
            tech['rsi_divergence'] = 'NONE'
    except:
        tech['rsi_14'] = 50; tech['rsi_9'] = 50; tech['rsi_divergence'] = 'N/A'

    # ── MACD ─────────────────────────────────────────────────────
    try:
        macd_obj            = ta.trend.MACD(c)
        tech['macd']        = round(float(macd_obj.macd().iloc[-1]), 2)
        tech['macd_signal'] = round(float(macd_obj.macd_signal().iloc[-1]), 2)
        tech['macd_hist']   = round(float(macd_obj.macd_diff().iloc[-1]), 2)
        tech['macd_prev_hist'] = round(float(macd_obj.macd_diff().iloc[-2]), 2)
        tech['macd_cross']  = (
            'BULLISH CROSS' if tech['macd_hist'] > 0 > tech['macd_prev_hist'] else
            'BEARISH CROSS' if tech['macd_hist'] < 0 < tech['macd_prev_hist'] else
            'ABOVE SIGNAL'  if tech['macd_hist'] > 0 else 'BELOW SIGNAL'
        )
    except:
        tech['macd'] = 0; tech['macd_hist'] = 0; tech['macd_cross'] = 'N/A'

    # ── ADX ──────────────────────────────────────────────────────
    try:
        adx_obj        = ta.trend.ADXIndicator(h, l, c)
        tech['adx']    = round(float(adx_obj.adx().iloc[-1]), 2)
        tech['di_pos'] = round(float(adx_obj.adx_pos().iloc[-1]), 2)
        tech['di_neg'] = round(float(adx_obj.adx_neg().iloc[-1]), 2)
        tech['trend_strength'] = (
            'VERY STRONG' if tech['adx'] > 50 else
            'STRONG'      if tech['adx'] > 40 else
            'TRENDING'    if tech['adx'] > 25 else
            'RANGING'
        )
    except:
        tech['adx'] = 20; tech['trend_strength'] = 'N/A'

    # ── Bollinger Bands ──────────────────────────────────────────
    try:
        bb           = ta.volatility.BollingerBands(c)
        tech['bb_upper']    = round(float(bb.bollinger_hband().iloc[-1]), 2)
        tech['bb_lower']    = round(float(bb.bollinger_lband().iloc[-1]), 2)
        tech['bb_mid']      = round(float(bb.bollinger_mavg().iloc[-1]), 2)
        bbu, bbl            = tech['bb_upper'], tech['bb_lower']
        tech['bb_position'] = round((ltp - bbl)/(bbu - bbl)*100, 1) if bbu > bbl else 50
        tech['bb_width']    = round((bbu - bbl)/tech['bb_mid']*100, 2) if tech['bb_mid'] > 0 else 0
        tech['bb_squeeze']  = tech['bb_width'] < 2.5  # Compression before breakout
    except:
        tech['bb_position'] = 50; tech['bb_width'] = 0; tech['bb_squeeze'] = False

    # ── Stochastic ───────────────────────────────────────────────
    try:
        so = ta.momentum.StochasticOscillator(h, l, c)
        tech['stoch_k']    = round(float(so.stoch().iloc[-1]), 2)
        tech['stoch_d']    = round(float(so.stoch_signal().iloc[-1]), 2)
        tech['stoch_cross']= 'BULLISH' if tech['stoch_k'] > tech['stoch_d'] else 'BEARISH'
    except:
        tech['stoch_k'] = 50; tech['stoch_d'] = 50

    # ── Williams %R ──────────────────────────────────────────────
    try:
        wr = ta.momentum.WilliamsRIndicator(h, l, c, 14)
        tech['williams_r'] = round(float(wr.williams_r().iloc[-1]), 2)
    except:
        tech['williams_r'] = -50

    # ── CCI ──────────────────────────────────────────────────────
    try:
        cci = ta.trend.CCIIndicator(h, l, c, 20)
        tech['cci'] = round(float(cci.cci().iloc[-1]), 2)
    except:
        tech['cci'] = 0

    # ── ATR & Volatility ─────────────────────────────────────────
    try:
        atr_obj   = ta.volatility.AverageTrueRange(h, l, c, 14)
        tech['atr'] = round(float(atr_obj.average_true_range().iloc[-1]), 2)
        tech['atr_pct'] = round(tech['atr']/ltp*100, 2)
    except:
        tech['atr'] = round(float((h - l).mean()), 2); tech['atr_pct'] = 0.5

    daily_rets          = c.pct_change().dropna()
    tech['volatility_20d'] = round(float(daily_rets.tail(20).std()*np.sqrt(252)*100), 1)
    tech['volatility_60d'] = round(float(daily_rets.tail(60).std()*np.sqrt(252)*100), 1) if len(daily_rets)>=60 else None

    # ── Volume Analysis ──────────────────────────────────────────
    avg_v20 = float(v.tail(20).mean())
    tech['volume_today']   = float(v.iloc[-1])
    tech['volume_ratio']   = round(float(v.iloc[-1])/avg_v20, 2) if avg_v20 > 0 else 1.0
    tech['volume_trend']   = 'RISING' if float(v.tail(5).mean()) > float(v.tail(20).mean()) else 'DECLINING'

    # ── OBV ──────────────────────────────────────────────────────
    try:
        obv      = ta.volume.OnBalanceVolumeIndicator(c, v)
        obv_vals = obv.on_balance_volume()
        obv_slope= float(np.polyfit(range(10), obv_vals.tail(10).values, 1)[0])
        tech['obv_trend'] = 'RISING ↑' if obv_slope > 0 else 'FALLING ↓'
    except:
        tech['obv_trend'] = 'N/A'

    # ── Supertrend (ATR-based with proper flip mechanism) ────────────
    # FIX: Old code only checked price > lower_band, which is almost
    # always true in any uptrend. Real Supertrend uses a state machine —
    # once it flips bearish, you must close ABOVE upper_band to flip back.
    try:
        atr_st   = ta.volatility.AverageTrueRange(h, l, c, 10).average_true_range()
        hl2      = (h + l) / 2
        upper_st = (hl2 + 3 * atr_st).values
        lower_st = (hl2 - 3 * atr_st).values
        c_vals   = c.values
        # State machine: track direction across all bars
        direction = 1  # 1 = bullish, -1 = bearish
        for i in range(1, len(c_vals)):
            if c_vals[i] > upper_st[i-1]:
                direction = 1
            elif c_vals[i] < lower_st[i-1]:
                direction = -1
        tech['supertrend'] = 'BULLISH 🟢' if direction == 1 else 'BEARISH 🔴'
        tech['supertrend_direction'] = direction
    except:
        tech['supertrend'] = 'N/A'
        tech['supertrend_direction'] = 0

    # ── Ichimoku Cloud ────────────────────────────────────────────────
    # FIX: ichimoku_a() and ichimoku_b() are projected 26 bars FORWARD
    # by the ta library. Reading .iloc[-1] gives the cloud for 26 bars
    # in the future. To compare current price vs CURRENT cloud, we must
    # read the cloud at iloc[-27] (present position after 26-bar shift).
    try:
        ich    = ta.trend.IchimokuIndicator(h, l)
        ten    = float(ich.ichimoku_conversion_line().iloc[-1])
        kij    = float(ich.ichimoku_base_line().iloc[-1])
        span_a_series = ich.ichimoku_a()
        span_b_series = ich.ichimoku_b()
        # Use -27 so we read the cloud at the CURRENT bar (26-bar displacement)
        cloud_idx = -27 if len(span_a_series) >= 27 else -1
        span_a = float(span_a_series.iloc[cloud_idx])
        span_b = float(span_b_series.iloc[cloud_idx])
        tech['ichimoku'] = {
            'tenkan':      round(ten, 2),
            'kijun':       round(kij, 2),
            'span_a':      round(span_a, 2),
            'span_b':      round(span_b, 2),
            'cloud_color': 'GREEN' if span_a > span_b else 'RED',
            'above_cloud': ltp > max(span_a, span_b),
            'below_cloud': ltp < min(span_a, span_b),
            'in_cloud':    min(span_a, span_b) <= ltp <= max(span_a, span_b),
            'tk_cross':    'BULLISH' if ten > kij else 'BEARISH',
        }
    except:
        tech['ichimoku'] = {}

    # ── VWAP ─────────────────────────────────────────────────────
    try:
        typ  = (h + l + c) / 3
        vwap = float((typ * v).cumsum().iloc[-1] / v.cumsum().iloc[-1])
        tech['vwap'] = round(vwap, 2)
        tech['above_vwap'] = ltp > vwap
    except:
        tech['vwap'] = None; tech['above_vwap'] = None

    # ── 52-Week position ──────────────────────────────────────────
    tech['week52_high'] = round(float(c.tail(252).max()), 2) if len(c)>=252 else round(float(c.max()), 2)
    tech['week52_low']  = round(float(c.tail(252).min()), 2) if len(c)>=252 else round(float(c.min()), 2)
    rng = tech['week52_high'] - tech['week52_low']
    tech['week52_position'] = round((ltp - tech['week52_low'])/rng*100, 1) if rng > 0 else 50

    # ── Max Drawdown ──────────────────────────────────────────────
    roll_max   = c.rolling(252).max()
    tech['max_drawdown_1y'] = round(float(((c - roll_max)/roll_max).min()*100), 1)

    # ── Candlestick Patterns ──────────────────────────────────────
    tech['candle_patterns'] = _detect_candles(hist)
    tech['chart_patterns']  = _detect_chart_patterns(hist)

    # ── Support / Resistance (Pivot Points) ──────────────────────
    h_r = float(h.tail(20).max()); l_r = float(l.tail(20).min()); c_r = float(c.iloc[-1])
    pivot = (h_r + l_r + c_r) / 3
    tech['pivot']  = round(pivot, 2)
    tech['r1']     = round(2*pivot - l_r, 2)
    tech['r2']     = round(pivot + (h_r - l_r), 2)
    tech['r3']     = round(h_r + 2*(pivot - l_r), 2)
    tech['s1']     = round(2*pivot - h_r, 2)
    tech['s2']     = round(pivot - (h_r - l_r), 2)
    tech['s3']     = round(l_r - 2*(h_r - pivot), 2)

    # Weekly Pivot
    if len(hist) >= 5:
        hw = float(h.tail(5).max()); lw = float(l.tail(5).min())
        tech['weekly_pivot'] = round((hw + lw + c_r)/3, 2)
        tech['weekly_r1']    = round(2*tech['weekly_pivot'] - lw, 2)
        tech['weekly_s1']    = round(2*tech['weekly_pivot'] - hw, 2)

    return tech


def _detect_candles(hist):
    """Detect key candlestick reversal patterns."""
    patterns = []
    if len(hist) < 3:
        return patterns
    o = hist['Open'].values; c = hist['Close'].values
    h = hist['High'].values; l = hist['Low'].values

    for i in range(-3, 0):
        body = abs(c[i]-o[i]); rng = max(h[i]-l[i], 1e-9)
        us   = h[i] - max(c[i], o[i])
        ls   = min(c[i], o[i]) - l[i]
        if body < rng * 0.1: patterns.append("Doji ↔")
        if body > 0 and ls > body*2 and us < body*0.3 and c[i] > o[i]: patterns.append("Hammer 🔨↑")
        if body > 0 and us > body*2 and ls < body*0.3 and c[i] < o[i]: patterns.append("Shooting Star 🌟↓")
        if i > -3:
            pb = abs(c[i-1]-o[i-1])
            if c[i]>o[i] and c[i-1]<o[i-1] and body>pb*1.2: patterns.append("Bullish Engulfing ↑")
            if c[i]<o[i] and c[i-1]>o[i-1] and body>pb*1.2: patterns.append("Bearish Engulfing ↓")
    if len(c) >= 3:
        if c[-3]<o[-3] and abs(c[-2]-o[-2])<abs(c[-3]-o[-3])*0.3 and c[-1]>o[-1]: patterns.append("Morning Star ↑")
        if c[-3]>o[-3] and abs(c[-2]-o[-2])<abs(c[-3]-o[-3])*0.3 and c[-1]<o[-1]: patterns.append("Evening Star ↓")
    return list(set(patterns))


def _detect_chart_patterns(hist):
    """Detect classic chart patterns."""
    patterns = []
    c = hist['Close'].values; h = hist['High'].values; l = hist['Low'].values
    if len(c) < 20:
        return patterns
    rh = h[-20:]; rl = l[-20:]
    peaks   = [(i,rh[i]) for i in range(1,len(rh)-1) if rh[i]>rh[i-1] and rh[i]>rh[i+1]]
    troughs = [(i,rl[i]) for i in range(1,len(rl)-1) if rl[i]<rl[i-1] and rl[i]<rl[i+1]]
    if len(peaks)>=2 and abs(peaks[-1][1]-peaks[-2][1])<peaks[-1][1]*0.015:   patterns.append("Double Top ↓")
    if len(troughs)>=2 and abs(troughs[-1][1]-troughs[-2][1])<troughs[-1][1]*0.015: patterns.append("Double Bottom ↑")
    if len(peaks)>=3 and peaks[-2][1]>peaks[-3][1] and peaks[-2][1]>peaks[-1][1]: patterns.append("Head & Shoulders ↓")
    if len(troughs)>=3 and troughs[-2][1]<troughs[-3][1] and troughs[-2][1]<troughs[-1][1]: patterns.append("Inv H&S ↑")
    if len(rl)>=10:
        sl = np.polyfit(range(10), rl[-10:], 1)[0]
        if sl > 0 and np.std(rh[-10:]) < np.max(rh[-10:])*0.015: patterns.append("Ascending Triangle ↑")
        if sl < 0 and np.std(rh[-10:]) < np.max(rh[-10:])*0.015: patterns.append("Descending Triangle ↓")
    return patterns


# ═══════════════════════════════════════════════════════════════
#  SCORING ENGINE
# ═══════════════════════════════════════════════════════════════

def compute_technical_score(tech, index_name):
    """Score technical setup from 0–100."""
    score = 50
    p     = TP

    # RSI
    rsi = tech.get('rsi_14', 50)
    if rsi < p['rsi_oversold']:       score += 18
    elif rsi < p['rsi_oversold']+8:   score += 10
    elif rsi > p['rsi_overbought']:   score -= 18
    elif rsi > p['rsi_overbought']-8: score -= 10

    # MACD
    mh = tech.get('macd_hist', 0)
    if   mh > 0: score += 10
    else:         score -= 10
    cross = tech.get('macd_cross', '')
    if 'BULLISH CROSS' in cross: score += 8
    elif 'BEARISH CROSS' in cross: score -= 8

    # ADX trend strength — FIX: must factor in DI direction
    # Old code: ADX>40 → +12 regardless of whether trend is UP or DOWN.
    # A strong downtrend (ADX=45, DI- > DI+) should score BEARISH, not bullish.
    adx = tech.get('adx', 20)
    di_pos = tech.get('di_pos', 0) or 0
    di_neg = tech.get('di_neg', 0) or 0
    trend_is_up = di_pos > di_neg    # True = uptrend, False = downtrend
    if adx > p['adx_strong']:
        score += 12 if trend_is_up else -12   # Strong trend — direction matters
    elif adx > p['adx_trending']:
        score += 7 if trend_is_up else -7     # Moderate trend — direction matters
    else:
        score -= 5    # Ranging market — penalise trend-following signals

    # MA alignment (bullish = price above EMA stack)
    if tech.get('above_200sma'):  score += 8
    if tech.get('above_50sma'):   score += 5
    if tech.get('above_20sma'):   score += 4
    if tech.get('golden_cross'):  score += 8

    # BB position and squeeze
    # FIX: Squeeze alone is not a bullish signal — direction depends on
    # whether price is above or below the BB midline.
    current_ltp = tech.get('ltp', 0) or 0
    bbp         = tech.get('bb_position', 50)
    bb_mid_val  = tech.get('bb_mid') or current_ltp
    if bbp < p['bb_oversold']:    score += 10
    elif bbp > p['bb_overbought']: score -= 10
    if tech.get('bb_squeeze'):
        # Squeeze breakout direction: bullish if price above midline, bearish if below
        if current_ltp > 0 and bb_mid_val > 0 and current_ltp > bb_mid_val:
            score += 5   # Squeeze with price above midline = upward breakout more likely
        else:
            score -= 5   # Squeeze with price below midline = downward breakout more likely

    # Stoch
    sk = tech.get('stoch_k', 50)
    if sk < p['stoch_oversold']:    score += 8
    elif sk > p['stoch_overbought']: score -= 8

    # Volume
    vr = tech.get('volume_ratio', 1)
    if vr > p['vol_ratio_strong']:  score += 8
    elif vr > 1.2:                   score += 4
    elif vr < 0.5:                   score -= 6

    # Supertrend
    st = tech.get('supertrend', '')
    if 'BULLISH' in st: score += 8
    elif 'BEARISH' in st: score -= 8

    # Ichimoku Cloud
    # FIX: Old code only checked above_cloud. Price inside the cloud is NEUTRAL
    # (consolidation, indecision) — should not score -5 like below cloud.
    ich = tech.get('ichimoku', {})
    if ich.get('above_cloud'):
        score += 8      # Clearly bullish — price above cloud
    elif ich.get('below_cloud'):
        score -= 8      # Clearly bearish — price below cloud
    elif ich.get('in_cloud'):
        score -= 2      # Inside cloud = indecision, slight negative bias
    # else: no ichimoku data — neutral
    if ich.get('tk_cross') == 'BULLISH': score += 4
    elif ich.get('tk_cross') == 'BEARISH': score -= 4

    # Williams %R
    wr = tech.get('williams_r', -50)
    if wr < -80: score += 8
    elif wr > -20: score -= 8

    # CCI
    cci = tech.get('cci', 0)
    if cci < -100: score += 6
    elif cci > 100: score -= 6

    # Candlestick + chart patterns
    for pat in tech.get('candle_patterns', []) + tech.get('chart_patterns', []):
        if '↑' in pat: score += 5
        elif '↓' in pat: score -= 5

    # RSI divergence
    if tech.get('rsi_divergence') == 'BULLISH DIV': score += 10
    elif tech.get('rsi_divergence') == 'BEARISH DIV': score -= 10

    # OBV
    if 'RISING' in tech.get('obv_trend', ''): score += 5
    elif 'FALLING' in tech.get('obv_trend', ''): score -= 5

    return max(0, min(100, round(score)))


def compute_sentiment_score(macro, options_data, fii_dii, breadth, news_sentiment):
    """Score market sentiment from 0–100."""
    score = 50

    # India VIX
    vix = macro.get('INDIA_VIX', {}).get('current')
    if vix:
        if vix < TP['vix_calm']:     score += 12
        elif vix < TP['vix_elevated']: score += 4
        elif vix > TP['vix_panic']:   score -= 18
        elif vix > TP['vix_elevated']: score -= 10

    # PCR
    pcr = options_data.get('pcr')
    if pcr:
        if pcr > TP['pcr_bullish']:  score += 10
        elif pcr < TP['pcr_bearish']: score -= 10

    # FII Flow
    # FIX: fii_net=0 means DATA UNAVAILABLE (NSE API blocked), NOT positive flow.
    # Old code: fii_net > 0 → +6, fii_net == 0 also landed in >= 0 branch → free +6.
    # New: treat None/0 as truly neutral — no bonus, no penalty.
    fii_net = fii_dii.get('fii_cash_net')  # Keep None if unavailable
    if fii_net is not None and fii_net != 0.0:
        if fii_net > 1000:   score += 12
        elif fii_net > 0:    score += 6
        elif fii_net < -1000: score -= 12
        elif fii_net < 0:    score -= 6
    # else: data unavailable or exactly zero → stay neutral, no change

    fii_lsr = fii_dii.get('fii_long_short_ratio', 1) or 1
    if fii_lsr > 1.2:   score += 8
    elif fii_lsr < 0.8:  score -= 8

    # DII flow
    dii_net = fii_dii.get('dii_cash_net', 0) or 0
    if dii_net > 500:  score += 6
    elif dii_net < -500: score -= 4

    # Market breadth
    pct200 = breadth.get('nifty500_above_200ma_pct')
    if pct200:
        if pct200 >= 65:  score += 10
        elif pct200 >= 50: score += 4
        elif pct200 < 35:  score -= 10
        elif pct200 < 50:  score -= 4

    adr = breadth.get('advance_decline_ratio', 1) or 1
    if adr > 2:     score += 8
    elif adr > 1.3: score += 4
    elif adr < 0.5: score -= 8
    elif adr < 0.7: score -= 4

    h52 = breadth.get('new_52w_highs', 0) or 0
    l52 = breadth.get('new_52w_lows', 0) or 0
    if h52 > l52 + 5: score += 6
    elif l52 > h52 + 5: score -= 6

    # Global cues
    us_vix = macro.get('US_VIX', {}).get('current')
    if us_vix:
        if us_vix < 15: score += 6
        elif us_vix > 30: score -= 12

    dow_chg = macro.get('DOW_JONES', {}).get('chg_1d', 0) or 0
    if dow_chg > 0.5:  score += 4
    elif dow_chg < -1:  score -= 6

    # News sentiment
    # FIX: Old multiplier 0.4 meant a 100% positive news run (ns=100)
    # added +20 pts. Sector indices (NIFTYAUTO, NIFTYPHARMA etc.) match
    # unrelated articles producing noisy sentiment. Cap the impact at ±8.
    ns = news_sentiment.get('sentiment_score', 50)
    news_count = news_sentiment.get('pos_count', 0) + news_sentiment.get('neg_count', 0)
    if news_count >= 3:   # Only trust sentiment if we have enough articles
        news_adj = max(-8, min(8, (ns - 50) * 0.3))
        score += news_adj
    # else: too few articles — sentiment unreliable, stay neutral

    # OI buildup
    ce_chg = options_data.get('ce_oi_change', 0) or 0
    pe_chg = options_data.get('pe_oi_change', 0) or 0
    if pe_chg > ce_chg: score += 5   # Puts being added → puts money on defense = bearish hedge but protective
    if ce_chg > pe_chg * 2: score -= 5  # Heavy call writing → ceiling

    # USD/INR
    inr_chg = macro.get('USD_INR', {}).get('chg_1d', 0) or 0
    if inr_chg > 0.5:  score -= 4   # Rupee weakening is bearish for FII
    elif inr_chg < -0.5: score += 4

    return max(0, min(100, round(score)))


def compute_futures_score(futures_data):
    """Score futures setup 0–100."""
    score = 50
    bias = futures_data.get('bias', '')
    if 'Long buildup' in bias:         score += 20
    elif 'Short covering' in bias:      score += 10
    elif 'Short buildup' in bias:       score -= 20
    elif 'Long unwinding' in bias:      score -= 10

    oi_chg = futures_data.get('oi_change_pct', 0) or 0
    prem   = futures_data.get('premium', 0) or 0
    coc    = futures_data.get('coc', 0) or 0
    roll   = futures_data.get('rollover_pct', 50) or 50

    if prem > 0 and oi_chg > 0:  score += 15
    elif prem > 0:                 score += 8
    elif prem < 0 and oi_chg > 0: score -= 15
    elif prem < 0:                 score -= 8

    if coc and coc > 8:   score += 5  # Strong cost of carry = bullish bias
    elif coc and coc < 0:  score -= 5  # Negative COC = bearish

    if roll > 70:  score += 5   # High rollover = commitment to direction
    elif roll < 30: score -= 3

    return max(0, min(100, round(score)))


def compute_combined_score(tech_score, sentiment_score, futures_score):
    """
    Weighted combination of all three dimensions.

    FIX (Bug 9): Old code allowed BUY purely from weighted average crossing 62,
    even if one dimension was firmly bearish (e.g. Tech=80, Sent=65, Fut=20).
    That would give combo=62 — a BUY — despite futures screaming bearish.

    New rule: Apply a CONFIRMATION GATE.
    - For a BUY signal (combo >= 62): at least 2 of 3 dimensions must be >= 55
    - For a STRONG BUY (combo >= 75): at least 2 of 3 must be >= 65
    - If the gate fails, cap the combined score at 61 (just below BUY threshold)
    - For SELL signal (combo <= 40): same gate applies downward
    """
    raw_combo = tech_score * 0.45 + sentiment_score * 0.35 + futures_score * 0.20
    combo = max(0, min(100, round(raw_combo)))

    # Confirmation gate for BUY
    if combo >= 62:
        bullish_count = sum(1 for s in [tech_score, sentiment_score, futures_score] if s >= 55)
        if bullish_count < 2:
            combo = 61   # Cap at just below BUY — report as NEUTRAL instead

    # Confirmation gate for SELL
    if combo <= 40:
        bearish_count = sum(1 for s in [tech_score, sentiment_score, futures_score] if s <= 45)
        if bearish_count < 2:
            combo = 41   # Cap at just above SELL threshold

    return combo


def get_timing_signal(tech, macro, index_name):
    """
    Determine the best action timing:
    - Intraday window recommendation
    - Pre/post expiry bias
    - Seasonal bias
    - Global session influence
    """
    now     = datetime.now()
    hour    = now.hour
    minute  = now.minute
    weekday = now.weekday()  # 0=Mon, 4=Fri
    month   = now.month
    day     = now.day

    timing = {}

    # Current intraday window
    current_time_str = f"{hour:02d}:{minute:02d}"
    timing['current_time'] = current_time_str
    for win_name, win in INTRADAY_WINDOWS.items():
        if win['start'] <= current_time_str <= win['end']:
            timing['current_window']   = win_name
            timing['window_bias']      = win['bias']
            timing['window_tip']       = win['tip']
            break
    else:
        if current_time_str < '09:15':
            timing['current_window'] = 'PRE_MARKET'
            timing['window_tip']     = 'Analyze SGX Nifty / Dow futures / global cues before open'
        elif current_time_str > '15:30':
            timing['current_window'] = 'POST_MARKET'
            timing['window_tip']     = 'Review positional setups for next session'
        else:
            timing['current_window'] = 'TRANSITIONAL'
            timing['window_tip']     = 'Between identified windows — exercise caution'

    # Expiry week signal (last Thursday of month for Nifty; every Thursday for BankNifty)
    timing['is_expiry_week'] = (weekday == 3 or (weekday == 4 and day >= 25))
    timing['expiry_note']    = (
        '⚡ EXPIRY WEEK: Expect elevated volatility. Max Pain levels critical. Theta decay accelerates for option buyers.'
        if timing['is_expiry_week'] else
        'Not expiry week — normal conditions'
    )

    # Monthly seasonality
    seas_chg = MONTHLY_SEASONALITY.get(month, 0)
    timing['monthly_seasonality'] = seas_chg
    timing['seasonal_bias']       = (f"📅 {now.strftime('%B')} historically {'+' if seas_chg>0 else ''}{seas_chg:.1f}% for Nifty. "
                                     f"{'Positive seasonal bias.' if seas_chg > 0 else 'Negative seasonal bias — exercise caution.' if seas_chg < 0 else 'Neutral month.'}")

    # Global session influence
    timing['us_market_open']    = (hour >= 19 and hour <= 22)    # US pre-market / open in IST
    timing['europe_market_open']= (hour >= 13 and hour <= 17)     # European session in IST
    timing['asia_correlation']  = (hour >= 9 and hour <= 11)       # Morning Asia correlation window

    # Best action window right now
    if current_time_str >= '10:00' and current_time_str <= '11:30':
        timing['best_action'] = '✅ OPTIMAL WINDOW — Best time to initiate positions (10:00–11:30 IST)'
    elif current_time_str >= '14:00' and current_time_str <= '15:00':
        timing['best_action'] = '✅ GOOD WINDOW — Afternoon trend resumption window (14:00–15:00 IST)'
    elif current_time_str >= '09:15' and current_time_str <= '09:45':
        timing['best_action'] = '⚠️ OPENING VOLATILITY — Wait for 15-min candle to form before entering'
    elif current_time_str >= '12:00' and current_time_str <= '13:30':
        timing['best_action'] = '⚠️ LOW-CONVICTION WINDOW — Midday chop, avoid new positions'
    elif current_time_str >= '15:00' and current_time_str <= '15:30':
        timing['best_action'] = '⚡ CLOSING RUSH — Close intraday positions; high volatility in last 30 min'
    elif current_time_str < '09:15':
        timing['best_action'] = '📡 PRE-MARKET — Monitor global cues; wait for market open'
    else:
        timing['best_action'] = '🕐 MONITOR — Not in an identified high-probability window'

    return timing


# ═══════════════════════════════════════════════════════════════
#  ENTRY / EXIT CALCULATOR
# ═══════════════════════════════════════════════════════════════

def calculate_entry_exit(tech, options_data, futures_data, combined_score, index_name):
    """
    Precise entry, stop-loss and target levels combining:
    - ATR-based price levels
    - Options max pain / OI support-resistance
    - Pivot points
    - Psychological levels
    """
    ltp   = tech['ltp']
    atr   = tech['atr']
    is_buy= combined_score >= TP['score_buy']
    p     = TP

    entry = ltp
    # Pull entry toward nearest OI support (for buys) or resistance (for sells)
    oi_supports    = sorted([s for s in options_data.get('support_oi', []) if s < ltp], reverse=True)
    oi_resistances = sorted([s for s in options_data.get('resistance_oi', []) if s > ltp])

    if is_buy and oi_supports:
        nearest_sup = oi_supports[0]
        if abs(ltp - nearest_sup) / ltp < 0.008:   # within 0.8%
            entry = nearest_sup
    elif not is_buy and oi_resistances:
        nearest_res = oi_resistances[0]
        if abs(nearest_res - ltp) / ltp < 0.008:
            entry = nearest_res

    entry_low  = round(entry * 0.9985, 2)
    entry_high = round(entry * 1.0015, 2)

    # ── Stop Loss ─────────────────────────────────────────────────
    # PRIMARY: Always ATR-based. Pivot/OI only used if they are in the CORRECT direction.
    # BUY  → SL must be strictly BELOW entry_low
    # SELL → SL must be strictly ABOVE entry_high
    if is_buy:
        # Base SL: entry minus ATR buffer
        sl_atr = round(entry - atr * p['atr_sl_mult'], 2)
        # s1 pivot only valid if it sits BELOW entry (genuine support)
        s1_val = tech.get('s1')
        sl_piv = s1_val if (s1_val and s1_val < entry * 0.995) else sl_atr
        # OI support: highest OI put-wall strictly below entry
        valid_oi_sup = [s for s in oi_supports if s < entry * 0.995]
        sl_oi = max(valid_oi_sup) if valid_oi_sup else sl_atr
        # Take the lowest candidate (most conservative stop for buyer)
        stop = round(min(sl_atr, sl_piv, sl_oi), 2)
        # Hard safety: stop must be below entry_low
        if stop >= entry_low:
            stop = round(entry - atr * p['atr_sl_mult'], 2)
        if stop >= entry_low:                      # absolute fallback
            stop = round(entry_low * 0.985, 2)
    else:
        # Base SL: entry plus ATR buffer
        sl_atr = round(entry + atr * p['atr_sl_mult'], 2)
        # r1 pivot only valid if it sits ABOVE entry (genuine resistance)
        r1_val = tech.get('r1')
        sl_piv = r1_val if (r1_val and r1_val > entry * 1.005) else sl_atr
        # OI resistance: lowest OI call-wall strictly above entry
        valid_oi_res = [s for s in oi_resistances if s > entry * 1.005]
        sl_oi = min(valid_oi_res) if valid_oi_res else sl_atr
        # Take the highest candidate (most conservative stop for seller)
        stop = round(max(sl_atr, sl_piv, sl_oi), 2)
        # Hard safety: stop must be above entry_high
        if stop <= entry_high:
            stop = round(entry + atr * p['atr_sl_mult'], 2)
        if stop <= entry_high:                     # absolute fallback
            stop = round(entry_high * 1.015, 2)

    # ── Targets ───────────────────────────────────────────────────
    # T1 and T2 are always on the CORRECT side of entry
    # BUY  → targets ABOVE entry_high
    # SELL → targets BELOW entry_low
    max_pain = options_data.get('max_pain') or ltp
    if is_buy:
        t1 = round(entry + atr * p['atr_t1_mult'], 2)
        t2 = round(entry + atr * p['atr_t2_mult'], 2)
        # Cap T1 at nearest OI resistance (don't overshoot call wall)
        if oi_resistances:
            t1 = min(t1, oi_resistances[0])
        # Max pain magnet only if it's above entry
        if max_pain and max_pain > entry:
            t1 = min(t1, max_pain * 1.005)
        # Ensure T1 > entry_high always
        if t1 <= entry_high:
            t1 = round(entry + atr * p['atr_t1_mult'], 2)
        if t2 <= t1:
            t2 = round(entry + atr * p['atr_t2_mult'], 2)
    else:
        t1 = round(entry - atr * p['atr_t1_mult'], 2)
        t2 = round(entry - atr * p['atr_t2_mult'], 2)
        # Floor T1 at nearest OI support (don't overshoot put wall)
        if oi_supports:
            t1 = max(t1, oi_supports[0])
        # Max pain magnet only if it's below entry
        if max_pain and max_pain < entry:
            t1 = max(t1, max_pain * 0.995)
        # Ensure T1 < entry_low always
        if t1 >= entry_low:
            t1 = round(entry - atr * p['atr_t1_mult'], 2)
        if t2 >= t1:
            t2 = round(entry - atr * p['atr_t2_mult'], 2)

    risk   = abs(entry_high - stop)
    reward = abs(t1 - entry_high)
    rr     = round(reward / risk, 2) if risk > 0 else 0

    # Nearest psychological level
    psych = PSYCH_LEVELS.get(index_name, [])
    near_psych = None
    if psych:
        near_psych = min(psych, key=lambda x: abs(x - ltp))

    return {
        'is_buy':          is_buy,
        'entry':           round(entry, 2),
        'entry_low':       entry_low,
        'entry_high':      entry_high,
        'stop_loss':       round(stop, 2),
        'target_1':        round(t1, 2),
        'target_2':        round(t2, 2),
        'risk_pts':        round(risk, 2),
        'reward_pts':      round(reward, 2),
        'risk_pct':        round(risk / entry * 100, 2) if entry > 0 else 0,
        'reward_pct':      round(reward / entry * 100, 2) if entry > 0 else 0,
        'risk_reward':     rr,
        'near_psych_level':near_psych,
        'oi_support':      oi_supports[0] if oi_supports else None,
        'oi_resistance':   oi_resistances[0] if oi_resistances else None,
        'max_pain':        max_pain,
    }


# ═══════════════════════════════════════════════════════════════
#  MASTER ANALYSIS FUNCTION
# ═══════════════════════════════════════════════════════════════

def analyze_index(index_name, macro_data, fii_dii, breadth_data):
    """Full analysis of one index."""
    cfg = INDEX_UNIVERSE.get(index_name)
    if not cfg:
        return None

    print(f"\n  📈 Analyzing {index_name}...", end=" ", flush=True)

    # Price data — use fallback symbol if primary fails
    fallback_sym = cfg.get('yf_fallback')
    hist = download_index(cfg['yf_symbol'], period="1y", interval="1d", fallback=fallback_sym)
    if hist.empty:
        print("❌ No price data"); return None

    tech     = calculate_all_technicals(hist)
    ltp      = tech['ltp']
    _tech_ltp_cache[index_name] = ltp   # used by options Yahoo Finance fallback

    # Options & Futures
    options  = fetch_options_data_nse(index_name)
    futures  = fetch_futures_data(index_name)

    # News sentiment
    news     = fetch_news_sentiment(index_name)

    # Scores
    tech_score   = compute_technical_score(tech, index_name)
    sent_score   = compute_sentiment_score(macro_data, options, fii_dii, breadth_data, news)
    fut_score    = compute_futures_score(futures)
    combo_score  = compute_combined_score(tech_score, sent_score, fut_score)

    # Timing — FIX (Bug 10): Timing was reported but never reduced the score.
    # A BUY signal at 13:00 (midday chop) is dangerous. Apply a timing penalty.
    timing = get_timing_signal(tech, macro_data, index_name)
    timing_penalty = 0
    window = timing.get('current_window', '')
    if window == 'MIDDAY_CHOPPY':
        timing_penalty = -6   # Midday — avoid new positions, most false signals here
    elif window == 'CLOSING_RUSH':
        timing_penalty = -4   # Closing 30 mins — high volatility, spreads widen
    elif window == 'OPEN_BREAKOUT':
        timing_penalty = -3   # Opening — direction not confirmed yet
    elif window in ('MORNING_TREND', 'AFTERNOON_TREND'):
        timing_penalty = +3   # Ideal windows — slight confidence boost
    if timing_penalty != 0:
        combo_score = max(0, min(100, combo_score + timing_penalty))
        timing['timing_penalty_applied'] = timing_penalty
    else:
        timing['timing_penalty_applied'] = 0

    # Signal label
    if   combo_score >= 75: signal = '🚀 STRONG BUY'
    elif combo_score >= 62: signal = '✅ BUY'
    elif combo_score >= 40: signal = '➡️ WAIT/NEUTRAL'
    elif combo_score >= 28: signal = '⚠️ SELL / SHORT'
    else:                    signal = '❌ STRONG SELL'

    # Entry/Exit levels (calculated after final combo_score including timing penalty)
    levels = calculate_entry_exit(tech, options, futures, combo_score, index_name)

    print(f"✅  Combo:{combo_score} | Tech:{tech_score} | Sent:{sent_score} | Fut:{fut_score} | {signal}")

    return {
        'index_name':     index_name,
        'description':    cfg['description'],
        'ltp':            ltp,
        'signal':         signal,
        'combo_score':    combo_score,
        'tech_score':     tech_score,
        'sentiment_score':sent_score,
        'futures_score':  fut_score,
        'tech':           tech,
        'options':        options,
        'futures':        futures,
        'news':           news,
        'levels':         levels,
        'timing':         timing,
        'hist':           hist,
        'lot_size':       cfg['lot_size'],
        'expiry_type':    cfg['expiry_type'],
        'sector':         cfg['sector'],
    }


# ═══════════════════════════════════════════════════════════════
#  ★ FULL INVESTMENT REPORT (10 Sections)
# ═══════════════════════════════════════════════════════════════

def generate_report(result, macro_data, fii_dii, breadth_data):
    """
    10-section investment-grade report explaining every signal,
    why the recommendation was made, and exact action plan.
    """
    idx   = result['index_name']
    ltp   = result['ltp']
    sig   = result['signal']
    cs    = result['combo_score']
    ts    = result['tech_score']
    ss    = result['sentiment_score']
    fs    = result['futures_score']
    tech  = result['tech']
    opts  = result['options']
    futs  = result['futures']
    lvl   = result['levels']
    news  = result['news']
    tim   = result['timing']
    desc  = result['description']
    is_buy= lvl['is_buy']

    W   = 115
    SEP = '═' * W

    lines = [
        SEP,
        f"  INDEX ANALYZER v1.0  —  COMPLETE INVESTMENT REPORT",
        f"  Index  : {idx}  ({desc})",
        f"  Date   : {datetime.now().strftime('%d %b %Y  %H:%M IST')}",
        f"  Signal : {sig}   |   LTP: {ltp:,.2f}",
        f"  Scores : Combined {cs}/100  |  Technical {ts}/100  |  Sentiment {ss}/100  |  Futures {fs}/100",
        SEP,
    ]

    # ─────────────────────────────────────────────────────────
    # SECTION 1: EXECUTIVE SUMMARY — WHY THIS CALL?
    # ─────────────────────────────────────────────────────────
    lines.append("\n  ┌─ SECTION 1: WHY THIS CALL? — PLAIN ENGLISH EXPLANATION " + "─"*51 + "┐")

    reasons = []; warnings = []
    rsi = tech.get('rsi_14', 50)
    adx = tech.get('adx', 20)
    mh  = tech.get('macd_hist', 0)
    vix_v = macro_data.get('INDIA_VIX', {}).get('current')
    pcr   = opts.get('pcr')
    fii_net = fii_dii.get('fii_cash_net', 0) or 0
    futs_bias = futs.get('bias', '')

    if is_buy:
        if rsi < TP['rsi_oversold']:
            reasons.append(f"RSI ({rsi}) is in oversold territory (<{TP['rsi_oversold']}) — historically a strong bounce trigger for Indian indices")
        if rsi > TP['rsi_oversold'] and rsi < 55 and mh > 0:
            reasons.append(f"RSI at {rsi} with MACD histogram positive ({mh:+.0f}) — momentum building without being overbought")
        if tech.get('golden_cross'):
            reasons.append(f"Golden Cross in place (50-SMA above 200-SMA) — structural bull market confirmed on long-term timeframe")
        if tech.get('above_200sma'):
            reasons.append(f"Price ({ltp:,.0f}) is above 200-SMA ({tech.get('sma_200',0):,.0f}) — long-term trend is UP; dip-buying is institutionally supported")
        if adx > TP['adx_trending']:
            reasons.append(f"ADX of {adx} indicates a {'strong' if adx>40 else 'moderate'} directional trend, not a range — trend following trades have higher win rate")
        if vix_v and vix_v < TP['vix_elevated']:
            reasons.append(f"India VIX at {vix_v:.1f} is {('below' if vix_v<TP['vix_calm'] else 'in calm')} zone — low fear premium = institutional confidence")
        if pcr and pcr > TP['pcr_bullish']:
            reasons.append(f"PCR of {pcr:.2f} (>{TP['pcr_bullish']}) = more puts vs calls = market is hedged/fearful = contrarian bullish signal (smart money buys when others hedge)")
        if fii_net > 0:
            reasons.append(f"FII net inflow of ₹{fii_net:,.0f} Cr in cash market — foreign institutions are buyers, providing directional conviction")
        if 'Long buildup' in futs_bias:
            reasons.append(f"Futures show LONG BUILDUP (premium + rising OI) — aggressive longs being added; directional bet confirmed")
        if tech.get('bb_squeeze'):
            reasons.append(f"Bollinger Band SQUEEZE detected (width {tech.get('bb_width',0):.1f}%) — low volatility compression before explosive directional move")
        if tech.get('supertrend') == 'BULLISH 🟢':
            reasons.append(f"Supertrend indicator is BULLISH — price is above the dynamic ATR-based support; trend is intact")
    else:
        if rsi > TP['rsi_overbought']:
            reasons.append(f"RSI ({rsi}) is overbought (>{TP['rsi_overbought']}) — momentum likely to reverse; historically signals 2–5% correction in Nifty within 5 sessions")
        if not tech.get('above_200sma') and tech.get('sma_200'):
            reasons.append(f"Price ({ltp:,.0f}) BELOW 200-SMA ({tech.get('sma_200',0):,.0f}) — structural downtrend; rallies are selling opportunities, not breakouts")
        if vix_v and vix_v > TP['vix_elevated']:
            reasons.append(f"India VIX at {vix_v:.1f} (elevated) — high fear premium = institutional uncertainty = market pricing in risk")
        if pcr and pcr < TP['pcr_bearish']:
            reasons.append(f"PCR of {pcr:.2f} (<{TP['pcr_bearish']}) = too many calls vs puts = market overconfident = contrarian bearish (everyone's bullish, smarter to be cautious)")
        if fii_net < 0:
            reasons.append(f"FII net SELLING of ₹{abs(fii_net):,.0f} Cr in cash market — primary drivers of Nifty are exiting; trend headwind")
        if 'Short buildup' in futs_bias:
            reasons.append(f"Futures show SHORT BUILDUP (discount + rising OI) — smart money placing directional shorts; dangerous to buy into")
        if mh < 0:
            reasons.append(f"MACD histogram negative and {'crossing below signal (fresh sell signal)' if 'BEARISH CROSS' in tech.get('macd_cross','') else 'declining'}")

    # Warnings
    if vix_v and vix_v > TP['vix_panic']:
        warnings.append(f"⚡ PANIC VIX ({vix_v:.1f} > {TP['vix_panic']}) — Consider this a contrarian opportunity IF fundamentals intact; use smaller position size")
    if tech.get('rsi_divergence') in ['BEARISH DIV', 'BULLISH DIV']:
        div_type = tech['rsi_divergence']
        warnings.append(f"⚡ RSI {div_type} detected — strong reversal signal; price and momentum are diverging")
    if opts.get('unusual_activity'):
        warnings.append(f"⚡ Unusual options activity detected — large concentrated OI buildup at single strike; big players positioning")
    if tim['is_expiry_week']:
        warnings.append(f"⚡ Expiry week — Max Pain ({opts.get('max_pain','N/A')}) acts as gravity; delta-neutral strategies work better than directional bets in final days")

    lines.append(f"  RECOMMENDATION: {sig}")
    lines.append(f"")
    lines.append(f"  WHY:")
    for i, r in enumerate(reasons[:6], 1):
        lines.append(f"  {i}. {r}")
    if warnings:
        lines.append(f"")
        lines.append(f"  ⚠️  KEY RISKS / WATCH-OUTS:")
        for w in warnings:
            lines.append(f"     {w}")
    lines.append(f"  └" + "─"*(W-3) + "┘")

    # ─────────────────────────────────────────────────────────
    # SECTION 2: TECHNICAL ANALYSIS (Score: {ts}/100)
    # ─────────────────────────────────────────────────────────
    lines.append(f"\n  ┌─ SECTION 2: TECHNICAL ANALYSIS  (Score: {ts}/100) " + "─"*58 + "┐")

    def flag(val, bull_thresh, bear_thresh, high_is_bull=True):
        if val is None: return '—'
        return ('✅' if (val > bull_thresh) == high_is_bull else '⚠️')

    lines.append(f"  TREND INDICATORS")
    lines.append(f"    RSI (14)       : {rsi:>8.1f}  {'✅ Oversold — bounce setup' if rsi<35 else '⚠️ Overbought — caution' if rsi>68 else '➡️ Neutral'}")
    lines.append(f"    RSI (9)        : {tech.get('rsi_9',50):>8.1f}  Short-term momentum")
    lines.append(f"    RSI Divergence : {'⚡ '+tech.get('rsi_divergence','NONE') if tech.get('rsi_divergence') not in ['NONE','N/A'] else '✅ No divergence'}")
    lines.append(f"    MACD           : {tech.get('macd',0):>+8.2f}  Hist: {tech.get('macd_hist',0):>+7.2f}  → {tech.get('macd_cross','N/A')}")
    lines.append(f"    ADX            : {adx:>8.1f}  {tech.get('trend_strength','N/A')}  |  DI+: {tech.get('di_pos',0):.1f}  DI-: {tech.get('di_neg',0):.1f}")
    lines.append(f"    Stochastic     : K:{tech.get('stoch_k',50):>6.1f}  D:{tech.get('stoch_d',50):>6.1f}  → {tech.get('stoch_cross','N/A')}  {'✅ Oversold' if tech.get('stoch_k',50)<25 else '⚠️ Overbought' if tech.get('stoch_k',50)>80 else ''}")
    lines.append(f"    Williams %R    : {tech.get('williams_r',-50):>8.1f}  {'✅ Oversold' if (tech.get('williams_r') or 0)<-80 else '⚠️ Overbought' if (tech.get('williams_r') or 0)>-20 else ''}")
    lines.append(f"    CCI (20)       : {tech.get('cci',0):>8.1f}  {'✅ Oversold zone' if (tech.get('cci') or 0)<-100 else '⚠️ Overbought zone' if (tech.get('cci') or 0)>100 else '➡️ Normal'}")
    lines.append(f"    Supertrend     : {tech.get('supertrend','N/A')}")
    lines.append(f"  MOVING AVERAGES (MA Alignment = {'🟢 BULLISH' if tech.get('above_200sma') and tech.get('above_50sma') and tech.get('above_20sma') else '🔴 BEARISH' if not tech.get('above_200sma') and not tech.get('above_50sma') else '🟡 MIXED'})")
    for ma_name, ma_val in [('EMA 9', tech.get('ema_9')), ('EMA 21', tech.get('ema_21')),
                             ('SMA 20', tech.get('sma_20')), ('SMA 50', tech.get('sma_50')),
                             ('SMA 100', tech.get('sma_100')), ('SMA 200', tech.get('sma_200')),
                             ('EMA 200', tech.get('ema_200'))]:
        if ma_val:
            dist_pct = round((ltp - ma_val)/ma_val*100, 2)
            status   = f"{'✅ Price ABOVE' if ltp > ma_val else '❌ Price BELOW'} ({dist_pct:+.2f}%)"
            lines.append(f"    {ma_name:<12}: {ma_val:>10,.2f}  {status}")
    lines.append(f"    Golden Cross  : {'✅ YES — 50SMA > 200SMA — Long-term BULLISH' if tech.get('golden_cross') else '❌ NO — Death cross or 200SMA above 50SMA'}")
    lines.append(f"  VOLATILITY & BANDS")
    lines.append(f"    ATR (14)       : {tech.get('atr',0):>8,.2f}  ({tech.get('atr_pct',0):.2f}% of price)  ← Daily range expectation")
    lines.append(f"    BB Upper       : {tech.get('bb_upper',0):>10,.2f}  |  BB Lower: {tech.get('bb_lower',0):,.2f}  |  Position: {tech.get('bb_position',50):.1f}%")
    lines.append(f"    BB Width (%)   : {tech.get('bb_width',0):>8.1f}%  {'⚠️ SQUEEZE — explosive move coming!' if tech.get('bb_squeeze') else '—'}")
    lines.append(f"    Volatility 20d : {tech.get('volatility_20d',0):>7.1f}% annualized  |  60d: {tech.get('volatility_60d') or 'N/A'}")
    lines.append(f"  ICHIMOKU CLOUD")
    ich = tech.get('ichimoku', {})
    if ich:
        lines.append(f"    Tenkan (9)     : {ich.get('tenkan',0):>10,.2f}  |  Kijun (26): {ich.get('kijun',0):,.2f}  → TK: {ich.get('tk_cross','N/A')}")
        lines.append(f"    Cloud Span A   : {ich.get('span_a',0):>10,.2f}  |  Span B: {ich.get('span_b',0):,.2f}  → Cloud: {ich.get('cloud_color','N/A')}")
        lines.append(f"    Above Cloud    : {'✅ YES — Bullish Ichimoku setup' if ich.get('above_cloud') else '❌ NO — Bearish / inside cloud'}")
    lines.append(f"  VOLUME")
    lines.append(f"    Volume Ratio   : {tech.get('volume_ratio',1):>8.2f}x  {'🔥 HIGH VOLUME CONVICTION' if tech.get('volume_ratio',1)>2 else '✅ Above average' if tech.get('volume_ratio',1)>1.2 else '⚠️ Below average — weak participation'}")
    lines.append(f"    Volume Trend   : {tech.get('volume_trend','N/A')}  |  OBV Trend: {tech.get('obv_trend','N/A')}")
    lines.append(f"  52-WEEK CONTEXT")
    lines.append(f"    52W High       : {tech.get('week52_high',0):>10,.2f}  |  52W Low: {tech.get('week52_low',0):,.2f}  |  Position: {tech.get('week52_position',50):.1f}%")
    lines.append(f"    Max Drawdown 1Y: {tech.get('max_drawdown_1y',0):>7.1f}%  {'⚠️ Deep drawdown year — risk of further selling' if (tech.get('max_drawdown_1y') or 0) < -25 else '✅ Manageable drawdown'}")
    if tech.get('candle_patterns'):
        lines.append(f"  CANDLESTICK PATTERNS: {', '.join(tech['candle_patterns'])}")
    if tech.get('chart_patterns'):
        lines.append(f"  CHART PATTERNS      : {', '.join(tech['chart_patterns'])}")
    lines.append(f"  └" + "─"*(W-3) + "┘")

    # ─────────────────────────────────────────────────────────
    # SECTION 3: OPTIONS INTELLIGENCE (Score: {ss}/100)
    # ─────────────────────────────────────────────────────────
    lines.append(f"\n  ┌─ SECTION 3: OPTIONS INTELLIGENCE " + "─"*74 + "┐")
    opts_available = opts.get('data_available', False)
    pcr = opts.get('pcr'); max_pain = opts.get('max_pain'); atm_iv = opts.get('atm_iv')
    ce_oi = opts.get('ce_oi_total'); pe_oi = opts.get('pe_oi_total')
    ce_chg = opts.get('ce_oi_change', 0) or 0
    pe_chg = opts.get('pe_oi_change', 0) or 0

    if not opts_available:
        lines.append(f"  ⚠️  DATA UNAVAILABLE — NSE options chain API did not return data for this run.")
        lines.append(f"     All PCR / Max Pain / OI levels below are N/A and should NOT be used for trading.")
        lines.append(f"     Retry during market hours (09:15–15:30 IST) for live options data.")
        lines.append(f"")

    if not pcr:
        pcr_interp = 'N/A — options data unavailable for this run'
    elif pcr > TP['pcr_bullish']:
        pcr_interp = f"🟢 BULLISH (PCR {pcr:.2f} > {TP['pcr_bullish']}) — Protective puts dominant = contrarian buy signal"
    elif pcr < TP['pcr_bearish']:
        pcr_interp = f"🔴 BEARISH (PCR {pcr:.2f} < {TP['pcr_bearish']}) — Calls heavy = market overconfident = caution"
    else:
        pcr_interp = f"⚪ NEUTRAL (PCR {pcr:.2f}) — Balanced put/call positioning"
    lines.append(f"  PUT/CALL RATIO (PCR)  : {pcr or 'N/A'}  →  {pcr_interp}")
    lines.append(f"  PCR EXPLANATION: PCR > {TP['pcr_bullish']} means more PUT writers (bearish hedgers) than CALL writers.")
    lines.append(f"    Contrarian reading: When everyone buys puts (fear), smart money often steps in to buy the index.")
    lines.append(f"    PCR < {TP['pcr_bearish']} means excess bullishness — a top signal.")
    lines.append(f"")
    lines.append(f"  MAX PAIN             : {max_pain or 'N/A'}  ← Index gravitates toward this price on expiry (where option writers profit most)")
    pain_dist = round((ltp - max_pain)/max_pain*100, 2) if max_pain else None
    if pain_dist is not None:
        lines.append(f"    Distance from max pain: {pain_dist:+.2f}%  — {'Expect upward pull toward max pain' if pain_dist < -1 else 'Expect downward pull toward max pain' if pain_dist > 1 else 'Near max pain — limited directional move on expiry'}")
    lines.append(f"")
    lines.append(f"  OPEN INTEREST (OI)")
    lines.append(f"    Total Call OI        : {int(ce_oi) if ce_oi is not None else 'N/A'}  |  Total Put OI: {int(pe_oi) if pe_oi is not None else 'N/A'}")
    if opts_available:
        lines.append(f"    Call OI Change       : {int(ce_chg):+,}  {'(Heavy call writing = RESISTANCE ceiling being built)' if ce_chg > 0 else '(Call writing unwinding = resistance weakening)'}")
        lines.append(f"    Put OI Change        : {int(pe_chg):+,}  {'(Heavy put writing = SUPPORT floor being built)' if pe_chg > 0 else '(Put writing unwinding = support weakening)'}")
    else:
        lines.append(f"    Call OI Change       : N/A  (data unavailable)")
        lines.append(f"    Put OI Change        : N/A  (data unavailable)")
    lines.append(f"")
    lines.append(f"  OI-BASED KEY LEVELS")
    res_oi_list = opts.get('resistance_oi') or []
    sup_oi_list = opts.get('support_oi') or []
    first_res = res_oi_list[0] if res_oi_list else 'N/A'
    first_sup = sup_oi_list[0] if sup_oi_list else 'N/A'
    lines.append(f"    OI Resistance levels (where call writers will defend): {res_oi_list if res_oi_list else 'N/A — data unavailable'}")
    lines.append(f"    → These are CEILING levels; index likely to struggle at first resistance: {first_res}")
    lines.append(f"    OI Support levels (where put writers will defend):      {sup_oi_list if sup_oi_list else 'N/A — data unavailable'}")
    lines.append(f"    → These are FLOOR levels; expect buying at first support: {first_sup}")
    lines.append(f"")
    lines.append(f"  IMPLIED VOLATILITY")
    # Fix: only show IV interpretation when real data exists; don't use fallback=30 to fake a reading
    if atm_iv is not None:
        iv_interp = ('Low IV — options cheap; buying premium is efficient' if atm_iv < 18 else
                     'Elevated IV — options expensive; selling premium more efficient' if atm_iv > 25 else
                     'Moderate IV — balanced premiums')
        lines.append(f"    ATM IV              : {atm_iv}%  →  {iv_interp}")
    else:
        lines.append(f"    ATM IV              : N/A  (options data unavailable — IV reading not reliable)")
    iv_skew = opts.get('iv_skew')
    if iv_skew is not None:
        skew_interp = ('Put skew (OTM puts more expensive) — market pricing downside risk' if iv_skew > 2 else
                       'Call skew (OTM calls more expensive) — bullish bias in options market' if iv_skew < -2 else
                       'Neutral IV skew — balanced market pricing')
        lines.append(f"    IV Skew (Put-Call)   : {iv_skew:+.1f}%  →  {skew_interp}")
    if opts.get('unusual_activity'):
        lines.append(f"  ⚡ UNUSUAL ACTIVITY: Single strike has >20% total OI — large player taking a concentrated position")
    lines.append(f"  └" + "─"*(W-3) + "┘")

    # ─────────────────────────────────────────────────────────
    # SECTION 4: FUTURES ANALYSIS (Score: {fs}/100)
    # ─────────────────────────────────────────────────────────
    lines.append(f"\n  ┌─ SECTION 4: FUTURES ANALYSIS  (Score: {fs}/100) " + "─"*59 + "┐")
    futs_available = futs.get('data_available', False)
    if not futs_available:
        lines.append(f"  ⚠️  DATA UNAVAILABLE — NSE futures API did not return data for this run.")
        lines.append(f"     Futures price, OI, premium, COC and rollover shown as N/A.")
        lines.append(f"     Futures score defaults to 50 (neutral) when data is unavailable.")
        lines.append(f"")

    lines.append(f"  Futures Price     : {futs.get('futures_price') or 'N/A'}   |   Spot: {futs.get('spot_price') or ltp}")
    prem     = futs.get('premium') or 0
    prem_pct = futs.get('premium_pct') or 0
    coc      = futs.get('coc')
    roll     = futs.get('rollover_pct')    # None when data unavailable (was wrongly hardcoded 50%)
    fut_oi   = futs.get('oi')
    fut_oi_chg = futs.get('oi_change_pct') or 0

    if futs_available:
        prem_interp = ('✅ PREMIUM (Futures > Spot) — buyers paying more for future delivery = bullish' if prem > 0 else
                       '⚠️ DISCOUNT (Futures < Spot) — sellers dominating futures = bearish pressure' if prem < 0 else 'At Par')
        lines.append(f"  Futures Premium   : {prem:>+8,.2f} ({prem_pct:+.3f}%)  →  {prem_interp}")
        lines.append(f"  Cost of Carry     : {coc or 'N/A'}% annualized  {'✅ Positive = Bullish carry' if coc and coc>0 else '⚠️ Negative = Bearish carry' if coc and coc<0 else ''}")
        lines.append(f"  Open Interest     : {fut_oi or 'N/A'}  |  OI Change: {fut_oi_chg:+.2f}%")
        roll_str = f"{roll}%  {'(High rollover = existing trend likely to continue)' if roll and roll>65 else '(Low rollover = position closing, direction unclear)'}" if roll is not None else 'N/A'
        lines.append(f"  Rollover %        : {roll_str}")
    else:
        lines.append(f"  Futures Premium   : N/A  (data unavailable)")
        lines.append(f"  Cost of Carry     : N/A  (data unavailable)")
        lines.append(f"  Open Interest     : N/A  (data unavailable)")
        lines.append(f"  Rollover %        : N/A  (NOT defaulted to 50% — actual data required)")

    lines.append(f"")
    lines.append(f"  FUTURES BIAS: {futs.get('bias', 'N/A — data unavailable')}")
    lines.append(f"")
    lines.append(f"  INTERPRETING FUTURES OI:")
    lines.append(f"    ► Price ↑ + OI ↑  = Long buildup  = BULLISH (fresh longs being added)")
    lines.append(f"    ► Price ↑ + OI ↓  = Short covering = Temporary relief, not sustainable")
    lines.append(f"    ► Price ↓ + OI ↑  = Short buildup  = BEARISH (fresh shorts being added)")
    lines.append(f"    ► Price ↓ + OI ↓  = Long unwinding = Weak hands exiting, indeterminate")
    lines.append(f"  └" + "─"*(W-3) + "┘")

    # ─────────────────────────────────────────────────────────
    # SECTION 5: FII / DII FLOW ANALYSIS
    # ─────────────────────────────────────────────────────────
    lines.append(f"\n  ┌─ SECTION 5: FII / DII FLOW ANALYSIS " + "─"*70 + "┐")
    fii_available = fii_dii.get('data_available', False)
    fii_net_raw = fii_dii.get('fii_cash_net')   # None = unavailable; 0.0 = genuinely zero
    dii_net_raw = fii_dii.get('dii_cash_net')
    fii_lsr = fii_dii.get('fii_long_short_ratio')
    fl = fii_dii.get('fii_index_long'); fs_ = fii_dii.get('fii_index_short')

    if not fii_available:
        lines.append(f"  ⚠️  DATA UNAVAILABLE — NSE FII/DII API did not return data for this run.")
        lines.append(f"     Values shown as N/A. These are NOT treated as buying or selling in the score.")
        lines.append(f"")

    def _fii_display(val, label):
        if val is None:
            return f"  {label:<22}: N/A  ⚪ DATA UNAVAILABLE (not counted in score)"
        elif val == 0.0:
            return f"  {label:<22}: ₹         0 Cr  ⚪ ZERO (no activity or API returned zero)"
        elif val > 0:
            return f"  {label:<22}: ₹{val:>10,.0f} Cr  🟢 BUYING"
        else:
            return f"  {label:<22}: ₹{val:>10,.0f} Cr  🔴 SELLING"

    lines.append(_fii_display(fii_net_raw, 'FII Cash Market Net'))
    lines.append(_fii_display(dii_net_raw, 'DII Cash Market Net'))
    if fii_net_raw is not None and dii_net_raw is not None:
        combined = fii_net_raw + dii_net_raw
        combined_label = '🟢 NET INFLOW' if combined > 0 else '🔴 NET OUTFLOW' if combined < 0 else '⚪ ZERO'
        lines.append(f"  {'Combined Net Flow':<22}: ₹{combined:>10,.0f} Cr  {combined_label}")
    else:
        lines.append(f"  {'Combined Net Flow':<22}: N/A")
    lines.append(f"")
    lines.append(f"  FII Index Futures:")
    lines.append(f"    Long Contracts  : {fl or 'N/A'}  |  Short Contracts: {fs_ or 'N/A'}")
    lines.append(f"    Long/Short Ratio: {fii_lsr or 'N/A'}  {'✅ LONGS dominant — FII bullish on index futures' if fii_lsr and fii_lsr>1.1 else '⚠️ SHORTS dominant — FII hedged/bearish on futures' if fii_lsr and fii_lsr<0.9 else ''}")
    lines.append(f"")
    lines.append(f"  WHY FII/DII FLOWS MATTER:")
    lines.append(f"    FIIs drive 20–25% of NSE turnover; sustained outflow causes index to fall 3–8%.")
    lines.append(f"    DII (mutual funds, LIC) counter-buy on dips — acts as domestic support for index.")
    lines.append(f"    When FIIs SELL but DIIs BUY → DII absorption; index consolidates, not crashes.")
    lines.append(f"    When both FII and DII SELL simultaneously → index under pressure; be cautious.")
    if fii_net < -1000 and dii_net > 500:
        lines.append(f"  📌 CURRENT SITUATION: FII selling but DII absorbing — expect limited downside, not a crash")
    elif fii_net > 1000:
        lines.append(f"  📌 CURRENT SITUATION: FII actively buying — primary bull driver intact")
    elif fii_net < -1500 and dii_net < 0:
        lines.append(f"  ⚠️ CURRENT SITUATION: Both FII and DII selling — elevated downside risk")
    lines.append(f"  └" + "─"*(W-3) + "┘")

    # ─────────────────────────────────────────────────────────
    # SECTION 6: MARKET SENTIMENT & VIX
    # ─────────────────────────────────────────────────────────
    lines.append(f"\n  ┌─ SECTION 6: MARKET SENTIMENT & INDIA VIX " + "─"*65 + "┐")
    vix_v  = macro_data.get('INDIA_VIX', {}).get('current')
    us_vix = macro_data.get('US_VIX', {}).get('current')

    vix_label = ('🟢 CALM / COMPLACENT' if vix_v and vix_v < TP['vix_calm'] else
                 '🟡 MODERATE' if vix_v and vix_v < TP['vix_elevated'] else
                 '🟠 ELEVATED FEAR' if vix_v and vix_v < TP['vix_panic'] else
                 '🔴 PANIC MODE' if vix_v else 'N/A')
    lines.append(f"  India VIX         : {vix_v or 'N/A'}  →  {vix_label}")
    lines.append(f"  US VIX (Fear Gauge): {us_vix or 'N/A'}  {'✅ US calm (<15)' if us_vix and us_vix<15 else '⚠️ US nervous (>25)' if us_vix and us_vix>25 else ''}")
    lines.append(f"")
    lines.append(f"  VIX INTERPRETATION FOR TRADERS:")
    lines.append(f"    VIX < 14  : Market complacent; options cheap; good time to BUY options")
    lines.append(f"    VIX 14–20 : Normal zone; balanced strategies work")
    lines.append(f"    VIX 20–28 : Fear elevated; SELL options (high premium); cautious directional bets")
    lines.append(f"    VIX > 28  : PANIC; historically best time to BUY index (contrarian); massive overselling")
    if vix_v:
        if vix_v > TP['vix_panic']:
            lines.append(f"  📌 STRATEGY IMPLICATION: VIX panic levels — statistically, Nifty rallies 4–8% in 20 sessions from these levels")
        elif vix_v < TP['vix_calm']:
            lines.append(f"  📌 STRATEGY IMPLICATION: Low VIX = options cheap; BUY calls/puts (not sell) for better risk-reward")
    lines.append(f"")
    lines.append(f"  MARKET BREADTH")
    lines.append(f"    Stocks > 200 SMA  : {breadth_data.get('nifty500_above_200ma_pct') or 'N/A'}%  {breadth_data.get('breadth_signal', '')}")
    lines.append(f"    Stocks > 50 SMA   : {breadth_data.get('nifty500_above_50ma_pct') or 'N/A'}%")
    lines.append(f"    Advance/Decline   : {breadth_data.get('advance_decline_ratio') or 'N/A'}  {'✅ Broad participation' if (breadth_data.get('advance_decline_ratio') or 1) > 1.5 else '⚠️ Narrow market' if (breadth_data.get('advance_decline_ratio') or 1) < 0.7 else ''}")
    lines.append(f"    52W Highs / Lows  : {breadth_data.get('new_52w_highs') or 'N/A'} / {breadth_data.get('new_52w_lows') or 'N/A'}")
    lines.append(f"  └" + "─"*(W-3) + "┘")

    # ─────────────────────────────────────────────────────────
    # SECTION 7: GLOBAL MACRO & CORRELATIONS
    # ─────────────────────────────────────────────────────────
    lines.append(f"\n  ┌─ SECTION 7: GLOBAL MACRO & CORRELATIONS " + "─"*67 + "┐")
    for name, label in [('CRUDE_OIL','Brent Crude ($/bbl)'), ('GOLD','Gold ($/oz)'),
                         ('DXY','USD ETF/DXY Proxy'),
                         ('US10Y_YIELD','US 10Y Yield (%)'), ('USD_INR','USD/INR'),
                         ('DOW_JONES','Dow Jones'), ('NASDAQ','Nasdaq'), ('NIKKEI','Nikkei 225')]:
        d = macro_data.get(name, {})
        if d.get('current'):
            chg1d = d.get('chg_1d', 0)
            chg1m = d.get('chg_1m', 0)
            impact = _macro_impact(name, chg1d, chg1m)
            lines.append(f"    {label:<22}: {d['current']:>10,.2f}  1D: {chg1d:>+6.2f}%  1M: {chg1m:>+6.2f}%  {impact}")
    lines.append(f"")
    lines.append(f"  MACRO IMPACT GUIDE:")
    lines.append(f"    Crude Oil ↑  → Negative for FMCG, Auto, Paint; Positive for Energy/ONGC/RELIANCE")
    lines.append(f"    Crude Oil ↓  → Positive for India macro (India imports 85% of oil needs)")
    lines.append(f"    DXY ↑        → Rupee weakens → FII outflow → Nifty negative (typically)")
    lines.append(f"    Gold ↑       → Defensive bid; markets nervous about equities")
    lines.append(f"    US 10Y Yield ↑ → More attractive US assets → FII exit emerging markets → India negative")
    lines.append(f"    USD/INR ↑   → Rupee depreciating → Higher import cost → RBI may hike → Negative")
    lines.append(f"    Nasdaq ↑    → Risk-on globally → FII flows to emerging markets → India positive")
    lines.append(f"  └" + "─"*(W-3) + "┘")

    # ─────────────────────────────────────────────────────────
    # SECTION 8: KEY SUPPORT & RESISTANCE LEVELS
    # ─────────────────────────────────────────────────────────
    lines.append(f"\n  ┌─ SECTION 8: KEY SUPPORT & RESISTANCE MAP " + "─"*65 + "┐")
    lines.append(f"  PIVOT POINT LEVELS (based on last 20-day high/low/close)")
    lines.append(f"    R3: {tech.get('r3',0):>10,.2f}  (Major resistance)")
    lines.append(f"    R2: {tech.get('r2',0):>10,.2f}")
    lines.append(f"    R1: {tech.get('r1',0):>10,.2f}  ← Nearest resistance")
    lines.append(f"    PP: {tech.get('pivot',0):>10,.2f}  ← Pivot (fair value zone)")
    lines.append(f"    S1: {tech.get('s1',0):>10,.2f}  ← Nearest support")
    lines.append(f"    S2: {tech.get('s2',0):>10,.2f}")
    lines.append(f"    S3: {tech.get('s3',0):>10,.2f}  (Major support)")
    lines.append(f"")
    lines.append(f"  WEEKLY PIVOTS")
    lines.append(f"    W-R1: {tech.get('weekly_r1',0):>8,.2f}  |  W-Pivot: {tech.get('weekly_pivot',0):,.2f}  |  W-S1: {tech.get('weekly_s1',0):,.2f}")
    lines.append(f"")
    lines.append(f"  OPTIONS-BASED OI LEVELS (real money positioning)")
    lines.append(f"    Call Wall (Resistance) : {opts.get('resistance_oi', [])[:3]}  ← Call writers defend these")
    lines.append(f"    Put Wall (Support)     : {opts.get('support_oi', [])[:3]}   ← Put writers defend these")
    lines.append(f"    Max Pain               : {opts.get('max_pain', 'N/A')}  ← Expiry gravitation point")
    lines.append(f"")
    lines.append(f"  CURRENT LTP: {ltp:,.2f}")
    if tech.get('r1') and tech.get('s1'):
        r1_dist = round((tech['r1'] - ltp)/ltp*100, 2)
        s1_dist = round((tech['s1'] - ltp)/ltp*100, 2)
        lines.append(f"    Nearest Resistance (R1): {tech['r1']:,.2f}  ({r1_dist:+.2f}% away)")
        lines.append(f"    Nearest Support (S1)   : {tech['s1']:,.2f}  ({s1_dist:+.2f}% away)")
    if lvl.get('near_psych_level'):
        psych_dist = round((lvl['near_psych_level'] - ltp)/ltp*100, 2)
        lines.append(f"    Nearest Psychological  : {lvl['near_psych_level']:,}  ({psych_dist:+.2f}% away)")
    lines.append(f"  └" + "─"*(W-3) + "┘")

    # ─────────────────────────────────────────────────────────
    # SECTION 9: INTRADAY TIMING & ENTRY PLAN
    # ─────────────────────────────────────────────────────────
    lines.append(f"\n  ┌─ SECTION 9: TIMING & ACTION PLAN " + "─"*74 + "┐")
    lines.append(f"  CURRENT TIME ({tim['current_time']} IST): {tim.get('best_action','')}")
    lines.append(f"  Active Window    : {tim.get('current_window','N/A')}  |  Bias: {tim.get('window_bias','')}")
    lines.append(f"  Window Tip       : {tim.get('window_tip','')}")
    lines.append(f"")
    lines.append(f"  INTRADAY HIGH-PROBABILITY WINDOWS:")
    for win_name, win in INTRADAY_WINDOWS.items():
        lines.append(f"    {win['start']}–{win['end']}  [{win['bias']:<22}]  {win['tip']}")
    lines.append(f"")
    lines.append(f"  EXPIRY CONTEXT : {tim.get('expiry_note','')}")
    lines.append(f"  SEASONALITY    : {tim.get('seasonal_bias','')}")
    lines.append(f"")
    lines.append(f"  ┌─ EXECUTION LEVELS ({'LONG / BUY' if is_buy else 'SHORT / SELL'})")
    lines.append(f"  │  Entry Zone    : {lvl['entry_low']:>10,.2f}  –  {lvl['entry_high']:,.2f}")
    lines.append(f"  │  Stop Loss     : {lvl['stop_loss']:>10,.2f}  (Risk: {lvl['risk_pts']:,.2f} pts = {lvl['risk_pct']:.2f}%)")
    lines.append(f"  │  Target 1 (60%): {lvl['target_1']:>10,.2f}  (Reward: {lvl['reward_pts']:,.2f} pts = {lvl['reward_pct']:.2f}%)")
    lines.append(f"  │  Target 2 (40%): {lvl['target_2']:>10,.2f}  (Trail SL on remaining)")
    lines.append(f"  │  Risk : Reward : 1 : {lvl['risk_reward']}  {'✅ Good' if lvl['risk_reward']>=1.8 else '⚠️ Below minimum'}")
    lines.append(f"  │")
    if result.get('lot_size'):
        risk_per_lot = round(lvl['risk_pts'] * result['lot_size'], 0)
        lines.append(f"  │  Per Lot ({result['lot_size']} units): Risk ₹{risk_per_lot:,.0f}  |  Reward T1: ₹{round(lvl['reward_pts']*result['lot_size'],0):,.0f}")
        lines.append(f"  │  For 2% capital risk on ₹5L: {max(1,int(10000/risk_per_lot)) if risk_per_lot>0 else 1} lots")
    lines.append(f"  │  OI Support Floor: {lvl.get('oi_support') or 'N/A'}  |  OI Resistance: {lvl.get('oi_resistance') or 'N/A'}")
    lines.append(f"  │  Max Pain Magnet : {lvl.get('max_pain') or 'N/A'}")
    lines.append(f"  └─────────────────────────────────────────────────────────────────────────────────────")
    lines.append(f"  └" + "─"*(W-3) + "┘")

    # ─────────────────────────────────────────────────────────
    # SECTION 10: FINAL SCORECARD & VERDICT
    # ─────────────────────────────────────────────────────────
    lines.append(f"\n  ┌─ SECTION 10: FINAL SCORECARD & VERDICT " + "─"*68 + "┐")
    lines.append(f"  {'█'*70}")
    lines.append(f"  SIGNAL          :  {sig}")
    lines.append(f"  COMBINED SCORE  :  {cs}/100")
    lines.append(f"")
    lines.append(f"  SCORE BREAKDOWN:")
    lines.append(f"    Technical (45%) :  {ts}/100  — {'🟢 Bullish setup' if ts>=62 else '🔴 Bearish setup' if ts<=40 else '⚪ Neutral'}")
    lines.append(f"    Sentiment (35%) :  {ss}/100  — {'🟢 Positive flow' if ss>=62 else '🔴 Negative flow' if ss<=40 else '⚪ Mixed'}")
    lines.append(f"    Futures  (20%)  :  {fs}/100  — {'🟢 Long buildup' if fs>=62 else '🔴 Short buildup' if fs<=40 else '⚪ Neutral'}")
    lines.append(f"")
    lines.append(f"  KEY LEVELS SUMMARY:")
    lines.append(f"    LTP     : {ltp:>10,.2f}")
    lines.append(f"    Entry   : {lvl['entry_low']:>10,.2f}  –  {lvl['entry_high']:,.2f}")
    lines.append(f"    SL      : {lvl['stop_loss']:>10,.2f}  ({lvl['risk_pct']:.1f}% risk)")
    lines.append(f"    T1      : {lvl['target_1']:>10,.2f}  ({lvl['reward_pct']:.1f}% reward) — Exit 60-70%")
    lines.append(f"    T2      : {lvl['target_2']:>10,.2f}  — Trail remaining position")
    lines.append(f"    R:R     : 1:{lvl['risk_reward']}")
    lines.append(f"")
    lines.append(f"  TOP SIGNALS SUMMARY:")
    signal_table = _build_signal_table(tech, opts, futs, fii_dii, macro_data, breadth_data)
    for row in signal_table:
        lines.append(f"    {row}")
    lines.append(f"  {'█'*70}")
    lines.append(f"  ⚠️  DISCLAIMER: For educational purposes only. Not SEBI-registered financial advice.")
    lines.append(f"     Derivatives trading involves substantial risk. Use strict position sizing.")
    lines.append(f"  └" + "─"*(W-3) + "┘")
    lines.append(SEP)

    # Append news section
    lines.append(f"\n  ┌─ RECENT NEWS & SENTIMENT  (Score: {news.get('sentiment_score',50)}/100) " + "─"*55 + "┐")
    lines.append(f"  Overall Sentiment: {news.get('overall','')}  |  Positive: {news.get('pos_count',0)}  Negative: {news.get('neg_count',0)}")
    for n in news.get('news', [])[:6]:
        lines.append(f"  {n['sentiment'][:10]:<12}  [{n['source'][:15]:<15}]  {n['date'][:10]}  {n['headline'][:70]}")
    lines.append(f"  └" + "─"*(W-3) + "┘")
    lines.append(SEP)

    return '\n'.join(lines)


def _macro_impact(name, chg_1d, chg_1m):
    """One-liner macro impact on Indian markets."""
    impacts = {
        'CRUDE_OIL':   (f"⚠️ Oil rising — INR/macro pressure" if chg_1d > 1 else
                        f"✅ Oil falling — INR/macro positive" if chg_1d < -1 else "—"),
        'DXY':         (f"⚠️ Dollar strengthening — FII outflow risk" if chg_1d > 0.3 else
                        f"✅ Dollar weakening — FII inflow positive" if chg_1d < -0.3 else "—"),
        'USD_INR':     (f"⚠️ Rupee depreciating" if chg_1d > 0.3 else
                        f"✅ Rupee appreciating" if chg_1d < -0.3 else "—"),
        'US10Y_YIELD': (f"⚠️ US yields rising — EM outflow risk" if chg_1d > 0.05 else "—"),
        'DOW_JONES':   (f"✅ US market positive — global risk-on" if chg_1d > 0.5 else
                        f"⚠️ US market negative — risk-off signal" if chg_1d < -1 else "—"),
        'NASDAQ':      (f"✅ Tech rally — IT sector tailwind" if chg_1d > 1 else
                        f"⚠️ Tech selloff — IT sector headwind" if chg_1d < -1.5 else "—"),
        'GOLD':        (f"⚠️ Gold rising — defensive bid, risk-off" if chg_1d > 0.8 else "—"),
        'NIKKEI':      (f"✅ Asia positive — regional support" if chg_1d > 1 else
                        f"⚠️ Asia negative — regional headwind" if chg_1d < -1 else "—"),
    }
    return impacts.get(name, "")


def _build_signal_table(tech, opts, futs, fii_dii, macro, breadth):
    """Quick 10-signal summary table."""
    rows = []
    def s(cond, label, bull, bear):
        icon = '🟢' if cond else '🔴'
        desc = bull if cond else bear
        rows.append(f"{icon}  {label:<30}  {desc}")

    s(tech.get('rsi_14',50) < 65 and tech.get('rsi_14',50) > 35,
      'RSI (Momentum)',
      f"Neutral–Bullish zone ({tech.get('rsi_14',50):.0f})",
      f"{'Overbought' if tech.get('rsi_14',50)>65 else 'Oversold — Watch for bounce'}")

    s(tech.get('macd_hist',0) > 0, 'MACD (Trend Momentum)',
      'Positive histogram — Buy momentum', 'Negative histogram — Sell momentum')

    s(tech.get('above_200sma', True), 'Price vs 200 SMA',
      f"Above 200 SMA ({tech.get('sma_200',0):,.0f}) — BULLISH",
      f"Below 200 SMA ({tech.get('sma_200',0):,.0f}) — BEARISH")

    vix_v = macro.get('INDIA_VIX',{}).get('current')
    vix_str = f"{vix_v:.1f}" if vix_v else "N/A"
    s((vix_v or 99) < TP['vix_elevated'], 'India VIX',
      f"Low VIX ({vix_str}) — Risk appetite intact",
      f"High VIX ({vix_str}) — Fear elevated")

    pcr = opts.get('pcr')
    s(pcr is None or pcr > TP['pcr_bearish'], 'PCR (Options Sentiment)',
      f"PCR {pcr:.2f} — Protective puts present" if pcr else "PCR neutral",
      f"PCR {pcr:.2f} — Over-bullishness in calls" if pcr else "Low PCR bearish")

    fii_net = fii_dii.get('fii_cash_net',0) or 0
    s(fii_net >= 0, 'FII Cash Flow', f"FII Net: ₹{fii_net:+,.0f} Cr (Buying)", f"FII Net: ₹{fii_net:+,.0f} Cr (Selling)")

    fut_prem = futs.get('premium') or 0
    fut_bias = futs.get('bias') or 'N/A'
    s('Long buildup' in fut_bias or fut_prem > 0,
      'Futures Bias',
      fut_bias, fut_bias)

    s(tech.get('golden_cross', False), 'Golden Cross', '50SMA > 200SMA — Structural bull', '200SMA > 50SMA — Structural bear')

    pct200 = breadth.get('nifty500_above_200ma_pct', 50) or 50
    s(pct200 >= 50, 'Market Breadth', f"{pct200:.0f}% above 200MA — Broad participation", f"{pct200:.0f}% above 200MA — Narrow/weak")

    s('BULLISH' in (tech.get('supertrend','') or ''), 'Supertrend', 'Bullish Supertrend active', 'Bearish Supertrend active')

    return rows


# ═══════════════════════════════════════════════════════════════
#  CHART GENERATOR
# ═══════════════════════════════════════════════════════════════

def plot_index_chart(result, macro_data, save_path=None):
    """
    Multi-panel chart: Price + Volume + RSI + MACD + ADX + OI levels overlay.
    """
    idx  = result['index_name']
    hist = result['hist'].tail(90)
    if len(hist) < 10:
        return None

    tech = result['tech']
    opts = result['options']
    lvl  = result['levels']
    ltp  = result['ltp']
    c    = hist['Close'].squeeze()
    h    = hist['High'].squeeze()
    l    = hist['Low'].squeeze()
    v    = hist['Volume'].squeeze()
    o    = hist['Open'].squeeze()
    n    = len(c)
    x    = np.arange(n)
    dates= hist.index

    # Indicators
    sma20 = c.rolling(20).mean()
    sma50 = c.rolling(50).mean()
    ema200= c.ewm(span=200).mean()
    rsi_  = ta.momentum.RSIIndicator(c, 14).rsi()
    macd_ = ta.trend.MACD(c)
    macd_v, macd_sig_, macd_h_ = macd_.macd(), macd_.macd_signal(), macd_.macd_diff()
    adx_  = ta.trend.ADXIndicator(h, l, c)
    adx_v = adx_.adx(); dip = adx_.adx_pos(); dim = adx_.adx_neg()
    bb    = ta.volatility.BollingerBands(c)
    bb_u  = bb.bollinger_hband(); bb_l = bb.bollinger_lband()
    so    = ta.momentum.StochasticOscillator(h, l, c)
    stk   = so.stoch()

    C = {
        'bg':  '#0d1117', 'txt': '#e6edf3', 'grid': '#21262d',
        'up':  '#3fb950', 'dn':  '#f85149',
        'sma20':'#58a6ff','sma50':'#ffa657','ema200':'#bc8cff',
        'bb':  '#8b949e', 'vwap':'#79c0ff',
        'entry':'#58a6ff','sl':'#f85149','t1':'#3fb950','t2':'#2ea043',
        'res_oi':'#ff6e63','sup_oi':'#4caf50',
        'vol_up':'#1f6b29','vol_dn':'#7d2a28',
    }

    fig = plt.figure(figsize=(28, 36), facecolor=C['bg'])
    gs  = gridspec.GridSpec(7, 1, figure=fig,
                             height_ratios=[5.5, 1.5, 1.5, 1.5, 1.5, 1.2, 0.7],
                             hspace=0.03, left=0.05, right=0.95, top=0.96, bottom=0.03)

    # ── Panel 1: Price ──────────────────────────────────────────
    ax1 = fig.add_subplot(gs[0]); ax1.set_facecolor(C['bg'])
    ax1.tick_params(colors=C['txt'], labelsize=7)
    for sp in ax1.spines.values(): sp.set_color(C['grid'])
    ax1.grid(True, color=C['grid'], alpha=0.4, lw=0.5)

    # Candles
    for i in range(n):
        op_ = float(o.iloc[i]); cl_ = float(c.iloc[i])
        hi_ = float(h.iloc[i]); lo_ = float(l.iloc[i])
        col = C['up'] if cl_ >= op_ else C['dn']
        ax1.plot([x[i], x[i]], [lo_, hi_], color=col, lw=0.7)
        ax1.add_patch(plt.Rectangle((x[i]-0.35, min(op_, cl_)), 0.7, max(abs(cl_-op_), 0.01),
                                     color=col, zorder=3, alpha=0.9))

    ax1.plot(x, sma20.values,  color=C['sma20'],  lw=1.2, label='SMA20',  zorder=4)
    ax1.plot(x, sma50.values,  color=C['sma50'],  lw=1.2, label='SMA50',  zorder=4)
    ax1.plot(x, ema200.values, color=C['ema200'], lw=1.0, ls='--', label='EMA200', zorder=4, alpha=0.8)
    ax1.fill_between(x, bb_u.values, bb_l.values, alpha=0.06, color=C['bb'])
    ax1.plot(x, bb_u.values, color=C['bb'], lw=0.5, ls=':', alpha=0.7)
    ax1.plot(x, bb_l.values, color=C['bb'], lw=0.5, ls=':', alpha=0.7)

    # OI levels
    for oi_r in opts.get('resistance_oi', [])[:2]:
        if oi_r:
            ax1.axhline(oi_r, color=C['res_oi'], lw=1.0, ls='-.', alpha=0.7)
            ax1.text(n*0.01, oi_r, f'CE Wall ₹{oi_r:,}', color=C['res_oi'], fontsize=6.5, va='bottom', fontweight='bold')
    for oi_s in opts.get('support_oi', [])[:2]:
        if oi_s:
            ax1.axhline(oi_s, color=C['sup_oi'], lw=1.0, ls='-.', alpha=0.7)
            ax1.text(n*0.01, oi_s, f'PE Wall ₹{oi_s:,}', color=C['sup_oi'], fontsize=6.5, va='top', fontweight='bold')

    # Max Pain
    mp = opts.get('max_pain')
    if mp:
        ax1.axhline(mp, color='#e3b341', lw=1.2, ls=':', alpha=0.8)
        ax1.text(n*0.5, mp, f'Max Pain {mp:,}', color='#e3b341', fontsize=7, ha='center', va='bottom', fontweight='bold')

    # Entry/SL/Target lines
    for val, lbl, col in [
        (lvl['entry_high'], 'ENTRY', C['entry']),
        (lvl['stop_loss'],  'SL',    C['sl']),
        (lvl['target_1'],   'T1',    C['t1']),
        (lvl['target_2'],   'T2',    C['t2']),
        (ltp,               'LTP',   'white'),
    ]:
        ax1.axhline(val, color=col, lw=1.2 if lbl=='LTP' else 1.0, ls='-' if lbl=='LTP' else '--', alpha=0.9)
        ax1.annotate(f'  {lbl} {val:,.0f}', xy=(n-1, val), fontsize=7.5, color=col,
                      fontweight='bold', va='center',
                      bbox=dict(boxstyle='round,pad=0.2', facecolor=C['bg'], edgecolor=col, alpha=0.8))
    ax1.fill_between(x, lvl['entry_low'], lvl['entry_high'], alpha=0.10, color=C['entry'])

    ax1.set_title(
        f"  {idx}  |  LTP: {ltp:,.2f}  |  Signal: {result['signal']}  |  "
        f"Combined: {result['combo_score']}/100  (Tech:{result['tech_score']} | Sent:{result['sentiment_score']} | Fut:{result['futures_score']})  |  "
        f"India VIX: {(macro_data.get('INDIA_VIX',{}).get('current') or 'N/A')}  |  PCR: {opts.get('pcr','N/A')}",
        color=C['txt'], fontsize=9, fontweight='bold', loc='left', pad=6)
    ax1.legend(loc='upper left', fontsize=7, facecolor='#161b22', labelcolor=C['txt'], framealpha=0.8)
    ax1.set_ylabel('Price', color=C['txt'], fontsize=8)
    ax1.set_xlim(-1, n+2); ax1.set_xticks([])

    # ── Panel 2: Volume ──────────────────────────────────────────
    ax2 = fig.add_subplot(gs[1], sharex=ax1); ax2.set_facecolor(C['bg'])
    ax2.tick_params(colors=C['txt'], labelsize=7)
    for sp in ax2.spines.values(): sp.set_color(C['grid'])
    vc = [C['vol_up'] if float(c.iloc[i]) >= float(o.iloc[i]) else C['vol_dn'] for i in range(n)]
    ax2.bar(x, v.values, color=vc, alpha=0.85, width=0.7)
    ax2.plot(x, v.rolling(20).mean().values, color='#ffa657', lw=1.0, ls='--')
    ax2.set_ylabel('Volume', color=C['txt'], fontsize=7); ax2.set_xticks([])
    ax2.text(0.01, 0.85, f"Vol Ratio: {tech.get('volume_ratio',1):.2f}x  OBV: {tech.get('obv_trend','N/A')}",
             transform=ax2.transAxes, color=C['txt'], fontsize=7)

    # ── Panel 3: RSI ─────────────────────────────────────────────
    ax3 = fig.add_subplot(gs[2], sharex=ax1); ax3.set_facecolor(C['bg'])
    ax3.tick_params(colors=C['txt'], labelsize=7)
    for sp in ax3.spines.values(): sp.set_color(C['grid'])
    rsi_v = rsi_.values
    ax3.plot(x, rsi_v, color='#58a6ff', lw=1.2)
    ax3.axhline(70, color='#f85149', lw=0.8, ls='--', alpha=0.7)
    ax3.axhline(30, color='#3fb950', lw=0.8, ls='--', alpha=0.7)
    ax3.axhline(50, color='#8b949e', lw=0.5, ls=':')
    ax3.fill_between(x, rsi_v, 70, where=(rsi_v >= 70), alpha=0.2, color='#f85149')
    ax3.fill_between(x, rsi_v, 30, where=(rsi_v <= 30), alpha=0.2, color='#3fb950')
    ax3.set_ylim(0, 100); ax3.set_ylabel('RSI', color=C['txt'], fontsize=7); ax3.set_xticks([])
    ax3.text(0.01, 0.85, f"RSI(14): {tech.get('rsi_14',50):.1f}  |  Div: {tech.get('rsi_divergence','NONE')}",
             transform=ax3.transAxes, color=C['txt'], fontsize=7)

    # ── Panel 4: MACD ─────────────────────────────────────────────
    ax4 = fig.add_subplot(gs[3], sharex=ax1); ax4.set_facecolor(C['bg'])
    ax4.tick_params(colors=C['txt'], labelsize=7)
    for sp in ax4.spines.values(): sp.set_color(C['grid'])
    hvals = macd_h_.values
    hc = [C['up'] if v >= 0 else C['dn'] for v in hvals]
    ax4.bar(x, hvals, color=hc, alpha=0.7, width=0.6)
    ax4.plot(x, macd_v.values,    color='#58a6ff', lw=1.0, label='MACD')
    ax4.plot(x, macd_sig_.values, color='#ffa657', lw=1.0, label='Signal')
    ax4.axhline(0, color='#8b949e', lw=0.5)
    ax4.legend(loc='upper left', fontsize=6, facecolor='#161b22', labelcolor=C['txt'], framealpha=0.6)
    ax4.set_ylabel('MACD', color=C['txt'], fontsize=7); ax4.set_xticks([])
    ax4.text(0.01, 0.85, f"MACD: {tech.get('macd',0):+.0f}  Hist: {tech.get('macd_hist',0):+.0f}  {tech.get('macd_cross','')}",
             transform=ax4.transAxes, color=C['txt'], fontsize=7)

    # ── Panel 5: ADX ──────────────────────────────────────────────
    ax5 = fig.add_subplot(gs[4], sharex=ax1); ax5.set_facecolor(C['bg'])
    ax5.tick_params(colors=C['txt'], labelsize=7)
    for sp in ax5.spines.values(): sp.set_color(C['grid'])
    ax5.plot(x, adx_v.values, color='#ffa657', lw=1.2, label='ADX')
    ax5.plot(x, dip.values,   color='#3fb950', lw=0.8, ls='--', label='DI+')
    ax5.plot(x, dim.values,   color='#f85149', lw=0.8, ls='--', label='DI-')
    ax5.axhline(25, color='#8b949e', lw=0.5, ls=':')
    ax5.axhline(40, color='#ffa657', lw=0.5, ls=':')
    ax5.legend(loc='upper left', fontsize=6, facecolor='#161b22', labelcolor=C['txt'], framealpha=0.6)
    ax5.set_ylabel('ADX', color=C['txt'], fontsize=7); ax5.set_xticks([])
    ax5.text(0.01, 0.85, f"ADX: {tech.get('adx',0):.1f}  {tech.get('trend_strength','')}  DI+:{tech.get('di_pos',0):.0f} DI-:{tech.get('di_neg',0):.0f}",
             transform=ax5.transAxes, color=C['txt'], fontsize=7)

    # ── Panel 6: Stochastic ───────────────────────────────────────
    ax6 = fig.add_subplot(gs[5], sharex=ax1); ax6.set_facecolor(C['bg'])
    ax6.tick_params(colors=C['txt'], labelsize=7)
    for sp in ax6.spines.values(): sp.set_color(C['grid'])
    ax6.plot(x, stk.values,        color='#58a6ff', lw=1.0, label='%K')
    ax6.plot(x, so.stoch_signal().values, color='#ffa657', lw=1.0, ls='--', label='%D')
    stk_vals = stk.values
    ax6.fill_between(x, stk_vals, 80, where=(stk_vals >= 80), alpha=0.2, color='#f85149')
    ax6.fill_between(x, stk_vals, 20, where=(stk_vals <= 20), alpha=0.2, color='#3fb950')
    ax6.axhline(80, color='#f85149', lw=0.6, ls='--'); ax6.axhline(20, color='#3fb950', lw=0.6, ls='--')
    ax6.set_ylim(0, 100)
    ax6.legend(loc='upper left', fontsize=6, facecolor='#161b22', labelcolor=C['txt'], framealpha=0.6)
    ax6.set_ylabel('Stoch', color=C['txt'], fontsize=7)
    tick_step = max(1, n // 12)
    tick_locs = x[::tick_step]
    ax6.set_xticks(tick_locs)
    ax6.set_xticklabels([str(dates[i])[:10] for i in tick_locs], rotation=30, ha='right', color=C['txt'], fontsize=6)

    # ── Panel 7: Sentiment bar ────────────────────────────────────
    ax7 = fig.add_subplot(gs[6]); ax7.set_facecolor(C['bg'])
    scores = {
        'Tech': result['tech_score'],
        'Sent': result['sentiment_score'],
        'Fut':  result['futures_score'],
        'Combo':result['combo_score'],
    }
    bar_colors = ['#3fb950' if v >= 60 else '#f85149' if v <= 40 else '#ffa657' for v in scores.values()]
    bars_x = np.arange(len(scores))
    ax7.barh(list(scores.keys()), list(scores.values()), color=bar_colors, alpha=0.85)
    ax7.axvline(62, color='#3fb950', lw=1, ls='--', alpha=0.5)
    ax7.axvline(40, color='#f85149', lw=1, ls='--', alpha=0.5)
    ax7.set_xlim(0, 100)
    for i, (k, v) in enumerate(scores.items()):
        ax7.text(v+1, i, f"{v}", color='white', fontsize=8, va='center')
    ax7.tick_params(colors=C['txt'], labelsize=8)
    for sp in ax7.spines.values(): sp.set_color(C['grid'])
    ax7.set_xlabel('Score (0-100)', color=C['txt'], fontsize=7)

    plt.suptitle(
        f"INDEX ANALYZER v1.0 — {idx}  |  {datetime.now().strftime('%d %b %Y %H:%M IST')}  |  "
        f"Signal: {result['signal']}  |  VIX: {macro_data.get('INDIA_VIX',{}).get('current','N/A')}  "
        f"|  PCR: {opts.get('pcr','N/A')}  |  FII: ₹{(result.get('fii_net_approx',0) or 0):+,.0f}Cr",
        color=C['txt'], fontsize=10, fontweight='bold', y=0.97)

    if save_path is None:
        save_path = os.path.join(OUTPUT_DIR, f"{idx}_v1_{datetime.now().strftime('%Y%m%d_%H%M')}.png")
    plt.savefig(save_path, dpi=150, bbox_inches='tight', facecolor=fig.get_facecolor())
    plt.close()
    print(f"  📊 Chart saved: {save_path}")
    return save_path


# ═══════════════════════════════════════════════════════════════
#  MAIN RUNNER
# ═══════════════════════════════════════════════════════════════

def run_analyzer(indices_to_analyze=None, generate_charts=True):
    """
    Main entry point.
    indices_to_analyze: list of index names e.g. ['NIFTY50', 'BANKNIFTY']
                        or None for all.
    """
    print("╔" + "═"*112 + "╗")
    print("║" + " INDEX ANALYZER v1.0 — BANKNIFTY | NIFTY50 | SENSEX | FULL INVESTMENT REPORT".center(112) + "║")
    print("╚" + "═"*112 + "╝")
    print(f"  📡 Fetching macro, breadth, FII/DII, and options data...")

    # ── Step 1: Common data ──────────────────────────────────────
    macro_data  = fetch_macro_data()
    fii_dii     = fetch_nse_fii_dii()
    breadth     = fetch_market_breadth()

    # Print macro summary
    vix_v  = macro_data.get('INDIA_VIX', {}).get('current')
    us_vix = macro_data.get('US_VIX', {}).get('current')
    crude  = macro_data.get('CRUDE_OIL', {}).get('current')
    dxy    = macro_data.get('DXY', {}).get('current')
    inr    = macro_data.get('USD_INR', {}).get('current')
    print(f"\n  🌍 MACRO SNAPSHOT")
    print(f"    India VIX: {vix_v}  |  US VIX: {us_vix}  |  Brent Crude: ${crude}  |  DXY: {dxy}  |  USD/INR: {inr}")
    print(f"    FII Cash: ₹{fii_dii.get('fii_cash_net','N/A')} Cr  |  DII Cash: ₹{fii_dii.get('dii_cash_net','N/A')} Cr")
    print(f"    Market Breadth: {breadth.get('nifty500_above_200ma_pct','N/A')}% above 200MA  |  {breadth.get('breadth_signal','N/A')}")
    print("═"*113)

    # ── Step 2: Analyze each index ───────────────────────────────
    if indices_to_analyze is None:
        # Default: analyze the 3 most important indices
        indices_to_analyze = ['NIFTY50', 'BANKNIFTY', 'SENSEX', 'FINNIFTY', 'NIFTYIT']

    results = {}
    for idx_name in indices_to_analyze:
        if idx_name not in INDEX_UNIVERSE:
            print(f"  ⚠️ Unknown index: {idx_name}, skipping")
            continue
        result = analyze_index(idx_name, macro_data, fii_dii, breadth)
        if result:
            result['fii_net_approx'] = fii_dii.get('fii_cash_net', 0)
            results[idx_name] = result

    if not results:
        print("❌ No results obtained."); return None, None

    # ── Step 3: Summary table ────────────────────────────────────
    print("\n" + "═"*113)
    print("🏆  INDEX SIGNAL SUMMARY")
    print("═"*113)
    print(f"  {'Index':<15}  {'LTP':>12}  {'Signal':<20}  {'Combo':>6}  {'Tech':>5}  {'Sent':>5}  {'Fut':>5}  {'Entry':>12}  {'SL':>12}  {'T1':>12}  {'R:R':>5}")
    print(f"  {'-'*14}  {'-'*12}  {'-'*20}  {'-'*6}  {'-'*5}  {'-'*5}  {'-'*5}  {'-'*12}  {'-'*12}  {'-'*12}  {'-'*5}")
    for idx_name, r in results.items():
        lvl = r['levels']
        print(f"  {idx_name:<15}  {r['ltp']:>12,.2f}  {r['signal']:<20}  {r['combo_score']:>6}  "
              f"{r['tech_score']:>5}  {r['sentiment_score']:>5}  {r['futures_score']:>5}  "
              f"{lvl['entry']:>12,.2f}  {lvl['stop_loss']:>12,.2f}  {lvl['target_1']:>12,.2f}  {lvl['risk_reward']:>5}")

    # ── Step 4: Full reports ─────────────────────────────────────
    report_texts = {}
    ts_str = datetime.now().strftime('%Y%m%d_%H%M')
    for idx_name, result in results.items():
        print(f"\n{'═'*113}")
        print(f"  📋 GENERATING FULL REPORT: {idx_name}")
        print(f"{'═'*113}")
        try:
            report_txt = generate_report(result, macro_data, fii_dii, breadth)
            print(report_txt)
            report_texts[idx_name] = report_txt
            # Save report
            rpath = os.path.join(OUTPUT_DIR, f"{idx_name}_report_{ts_str}.txt")
            with open(rpath, 'w', encoding='utf-8') as f:
                f.write(report_txt)
            print(f"  💾 Report saved: {rpath}")
        except Exception as e:
            print(f"  ❌ Report generation failed for {idx_name}: {e}")
            import traceback; traceback.print_exc()

        # Chart
        if generate_charts:
            try:
                plot_index_chart(result, macro_data)
            except Exception as e:
                print(f"  ❌ Chart failed for {idx_name}: {e}")

    # ── Step 5: Consolidated CSV ──────────────────────────────────
    summary_rows = []
    for idx_name, r in results.items():
        lvl = r['levels']; tech = r['tech']; opts = r['options']; futs = r['futures']
        summary_rows.append({
            'index':            idx_name,
            'ltp':              r['ltp'],
            'signal':           r['signal'],
            'combo_score':      r['combo_score'],
            'tech_score':       r['tech_score'],
            'sentiment_score':  r['sentiment_score'],
            'futures_score':    r['futures_score'],
            'rsi_14':           tech.get('rsi_14'),
            'macd_hist':        tech.get('macd_hist'),
            'adx':              tech.get('adx'),
            'above_200sma':     tech.get('above_200sma'),
            'golden_cross':     tech.get('golden_cross'),
            'supertrend':       tech.get('supertrend'),
            'bb_position':      tech.get('bb_position'),
            'volume_ratio':     tech.get('volume_ratio'),
            'volatility_20d':   tech.get('volatility_20d'),
            'india_vix':        macro_data.get('INDIA_VIX', {}).get('current'),
            'pcr':              opts.get('pcr'),
            'max_pain':         opts.get('max_pain'),
            'atm_iv':           opts.get('atm_iv'),
            'futures_bias':     futs.get('bias'),
            'futures_premium':  futs.get('premium'),
            'futures_oi_change':futs.get('oi_change_pct'),
            'fii_cash_net':     fii_dii.get('fii_cash_net'),
            'dii_cash_net':     fii_dii.get('dii_cash_net'),
            'breadth_200ma_pct':breadth.get('nifty500_above_200ma_pct'),
            'entry_low':        lvl['entry_low'],
            'entry_high':       lvl['entry_high'],
            'stop_loss':        lvl['stop_loss'],
            'target_1':         lvl['target_1'],
            'target_2':         lvl['target_2'],
            'risk_reward':      lvl['risk_reward'],
            'risk_pct':         lvl['risk_pct'],
            'reward_pct':       lvl['reward_pct'],
            'resistance_r1':    tech.get('r1'),
            'support_s1':       tech.get('s1'),
            'pivot':            tech.get('pivot'),
            'week52_high':      tech.get('week52_high'),
            'week52_low':       tech.get('week52_low'),
            'week52_position':  tech.get('week52_position'),
        })

    df_summary = pd.DataFrame(summary_rows)
    csv_path = f'index_analysis_{ts_str}.csv'
    df_summary.to_csv(csv_path, index=False)
    print(f"\n💾  Summary CSV: {csv_path}")
    print(f"📂  Reports in: {OUTPUT_DIR}/")
    print("═"*113)

    return results, macro_data


# ═══════════════════════════════════════════════════════════════
#  ENTRY POINT
# ═══════════════════════════════════════════════════════════════

if __name__ == "__main__":
    """
    USAGE EXAMPLES:

    1. Analyze all major indices (default):
       python index_analyzer_v1.py

    2. Analyze only specific indices:
       Modify the list below.

    DEPENDENCIES:
    pip install yfinance ta pandas numpy matplotlib requests beautifulsoup4

    OUTPUT:
    - Console: Full 10-section investment report per index
    - Files: index_reports_v1/{INDEX}_report_YYYYMMDD_HHMM.txt
    - Charts: index_reports_v1/{INDEX}_v1_YYYYMMDD_HHMM.png
    - CSV:   index_analysis_YYYYMMDD_HHMM.csv
    """

    # Choose which indices to analyze:
    TARGET_INDICES = [
        'NIFTY50',      # Nifty 50 — Flagship benchmark
        'BANKNIFTY',    # Bank Nifty — Most traded F&O index
        'SENSEX',       # BSE Sensex — BSE benchmark
        'FINNIFTY',     # Nifty Financial Services — weekly expiry
        'NIFTYIT',      # IT sector rotation signal
        'NIFTYPHARMA',  # Pharma sector
        'NIFTYMETAL',   # Metals sector
        'NIFTYAUTO',    # Auto sector
        'MIDCAP',       # Midcap barometer
    ]

    results, macro = run_analyzer(
        indices_to_analyze=TARGET_INDICES,
        generate_charts=True,   # Set False to skip chart generation
    )

    # Quick access to individual results after run:
    if results:
        for idx, r in results.items():
            print(f"\n{idx}: {r['signal']} @ {r['ltp']:,.2f}  |  "
                  f"Entry: {r['levels']['entry_low']:,.2f}–{r['levels']['entry_high']:,.2f}  |  "
                  f"SL: {r['levels']['stop_loss']:,.2f}  |  T1: {r['levels']['target_1']:,.2f}")