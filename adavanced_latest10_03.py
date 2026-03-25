"""
╔═══════════════════════════════════════════════════════════════════════════════════════╗
║      NSE ADVANCED SCANNER v11.0  —  SCREENER.IN + PEER ANALYSIS + FULL REPORT       ║
║  Screener.in | Tickertape | MoneyControl News | NSE Order Book | Complete Narrative  ║
╚═══════════════════════════════════════════════════════════════════════════════════════╝

NEW in v11.0:
  ★ Screener.in scraper   — Real BSE/NSE financials: P/E, P/B, ROE, ROCE, D/E, Sales
                             Growth, Profit Growth, OPM, EPS, Promoter Holding, FII/DII,
                             Pledged Shares, Working Capital, Piotroski Score
  ★ Tickertape fallback   — Secondary free source for fundamentals when Screener fails
  ★ Peer Comparison       — Rank each stock vs all sector peers on every metric
  ★ Order Book proxy      — NSE bid/ask depth, delivery%, F&O OI, Put/Call Ratio
  ★ News Aggregator       — MoneyControl RSS + Screener.in news + Google Finance RSS
                             + Finnhub → combined sentiment + positive/negative flags
  ★ Full Investment Report — Why buy/sell, technicals, entry/exit, risks, peer rank,
                             news summary, order book signal — in plain English
  ★ Risk Assessment        — Volatility, Beta, max drawdown, liquidity risk, event risk
  ★ Analyst Consensus      — Scraped from Tickertape free tier
"""

import pandas as pd
import numpy as np
import yfinance as yf
import ta
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from datetime import datetime, timedelta
import warnings, requests, os, json, re, time
from xml.etree import ElementTree
from bs4 import BeautifulSoup

try:
    from growwapi import GrowwAPI
    GROWW_AVAILABLE = True
except ImportError:
    GROWW_AVAILABLE = False

warnings.filterwarnings('ignore')

# ═══════════════════════════════════════════════════════════════
#  CONFIGURATION
# ═══════════════════════════════════════════════════════════════
GROWW_KEY    = "eyJraWQiOiJaTUtjVXciLCJhbGciOiJFUzI1NiJ9.eyJleHAiOjI1NTYwNzk1MDQsImlhdCI6MTc2NzY3OTUwNCwibmJmIjoxNzY3Njc5NTA0LCJzdWIiOiJ7XCJ0b2tlblJlZklkXCI6XCIyMDhiY2RjZi0zNjNkLTRhOWMtYjM2Yy04MzMwYzliYWI4NTJcIixcInZlbmRvckludGVncmF0aW9uS2V5XCI6XCJlMzFmZjIzYjA4NmI0MDZjODg3NGIyZjZkODQ5NTMxM1wiLFwidXNlckFjY291bnRJZFwiOlwiYjlkOTZmZDctMDU4MS00ZWZkLWI0OTYtY2JhODQ5N2JiMWIzXCIsXCJkZXZpY2VJZFwiOlwiZTAxODFmM2MtNGRkZS01MTExLThhYmYtZTZjMTA4NmNhNzNiXCIsXCJzZXNzaW9uSWRcIjpcImExZTFkODIyLTYwYzItNDk4Zi1iOWNjLTZkODI1OGVlYzdlOVwiLCJhZGRpdGlvbmFsRGF0YSI6Inp1NC9NZzltdjE2WXdmb0gvS0EwYk93QWNzME53eVZMSlVoeGZnZ1kycmRSTkczdTlLa2pWZDNoWjU1ZStNZERhWXBOVi9UOUxIRmtQejFFQisybTdRPT0iLCJyb2xlIjoiYXV0aC10b3RwIiwic291cmNlSXBBZGRyZXNzIjoiMTYzLjExNi4yMTkuMzQsMTcyLjY5LjE3OS4yMDAsMzUuMjQxLjIzLjEyMyIsInR3b0ZhRXhwaXJ5VHMiOjI1NTYwNzk1MDQyMDB9IiwiaXNzIjoiYXBleC1hdXRoLXByb2QtYXBwIn0.JZ2s4gjK80tPFTqblVQVXS-oeFPougbBv4f9ygfU4l4D86yu91DcTpY1QjsvuHhZhhnHrXdZQVeQPkeykO23mQ"
GROWW_SECRET = "N_Kje-Ckf%aR-rx1&I(sOxP_MhW_(Xov"
FINNHUB_KEY  = "d59bjapr01qnj71j1fa0"

OUTPUT_DIR = "nse_reports_v11"
os.makedirs(OUTPUT_DIR, exist_ok=True)

BEST_PARAMS = {
    'rsi_oversold':32,'rsi_overbought':68,'adx_trending':28,'adx_strong':40,
    'vol_ratio_min':1.4,'vol_ratio_strong':2.2,'bb_oversold':18,'bb_overbought':82,
    'macd_min_diff':0.0,'stoch_oversold':22,'stoch_overbought':78,
    'score_buy_thresh':62,'score_strong_buy':76,'score_sell_thresh':40,'score_strong_sell':28,
    'min_rr':1.8,'atr_sl_mult':1.5,'atr_t1_mult':2.5,'atr_t2_mult':4.0,
}

# ── HTTP headers to avoid bot blocks ────────────────────────────
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.5',
    'Accept-Encoding': 'gzip, deflate, br',
    'Connection': 'keep-alive',
    'Upgrade-Insecure-Requests': '1',
}

# ═══════════════════════════════════════════════════════════════
#  SECTOR / UNIVERSE
# ═══════════════════════════════════════════════════════════════
SECTOR_STOCKS = {
    'Banking':          ['HDFCBANK.NS','ICICIBANK.NS','KOTAKBANK.NS','SBIN.NS','AXISBANK.NS',
                         'CANBK.NS','BANKBARODA.NS','INDUSINDBK.NS','FEDERALBNK.NS','BANDHANBNK.NS'],
    'IT':               ['TCS.NS','INFY.NS','WIPRO.NS','HCLTECH.NS','TECHM.NS',
                         'LTIM.NS','MPHASIS.NS','PERSISTENT.NS','COFORGE.NS'],
    'Energy':           ['RELIANCE.NS','ONGC.NS','BPCL.NS','IOC.NS','HINDPETRO.NS',
                         'ADANIGREEN.NS','TATAPOWER.NS','NTPC.NS','POWERGRID.NS'],
    'Pharma':           ['SUNPHARMA.NS','DRREDDY.NS','CIPLA.NS','DIVISLAB.NS','BIOCON.NS',
                         'LUPIN.NS','ALKEM.NS','AUROPHARMA.NS'],
    'Auto':             ['MARUTI.NS','TATAMOTORS.NS','M&M.NS','BAJAJ-AUTO.NS','HEROMOTOCO.NS',
                         'EICHERMOT.NS','ASHOKLEY.NS','TVSMOTOR.NS'],
    'FMCG':             ['HINDUNILVR.NS','ITC.NS','NESTLEIND.NS','BRITANNIA.NS','DABUR.NS',
                         'MARICO.NS','GODREJCP.NS','COLPAL.NS'],
    'Infrastructure':   ['LT.NS','ULTRACEMCO.NS','GRASIM.NS','SHREECEM.NS','ACC.NS',
                         'ADANIPORTS.NS','IRFC.NS','RVNL.NS'],
    'Metals':           ['TATASTEEL.NS','JSWSTEEL.NS','HINDALCO.NS','VEDL.NS','SAIL.NS',
                         'HINDCOPPER.NS','NATIONALUM.NS','NMDC.NS'],
    'Consumer Durables':['TITAN.NS','HAVELLS.NS','VOLTAS.NS','BLUESTARCO.NS',
                         'VGUARD.NS','CROMPTON.NS'],
    'Healthcare':       ['APOLLOHOSP.NS','MAXHEALTH.NS','FORTIS.NS','KIMS.NS'],
    'Telecom':          ['BHARTIARTL.NS','INDUSTOWER.NS','TATACOMM.NS'],
    'Finance/NBFC':     ['BAJFINANCE.NS','BAJAJFINSV.NS','CHOLAFIN.NS','MUTHOOTFIN.NS',
                         'MANAPPURAM.NS','LICHSGFIN.NS'],
    'Paints':           ['ASIANPAINT.NS','BERGEPAINT.NS','KANSAINER.NS'],
    'Commodities':      ['MCX.NS','GOLDIAM.NS'],
    'Retail':           ['DMART.NS','TRENT.NS','NYKAA.NS'],
}

NSE_UNIVERSE = []
SECTOR_MAP   = {}
for sec, stocks in SECTOR_STOCKS.items():
    for s in stocks:
        if s not in NSE_UNIVERSE:
            NSE_UNIVERSE.append(s)
        SECTOR_MAP[s] = sec

# Sector benchmarks
SECTOR_PE_BENCH  = {'Banking':15,'IT':28,'Energy':12,'Pharma':35,'Auto':22,'FMCG':50,
                    'Infrastructure':20,'Metals':10,'Consumer Durables':55,'Healthcare':40,
                    'Telecom':25,'Finance/NBFC':20,'Paints':60,'Commodities':12,'Retail':80}
SECTOR_ROE_BENCH = {'Banking':14,'IT':25,'Energy':12,'Pharma':18,'Auto':15,'FMCG':35,
                    'Infrastructure':12,'Metals':10,'Consumer Durables':20,'Healthcare':15,
                    'Telecom':10,'Finance/NBFC':16,'Paints':25,'Commodities':12,'Retail':12}
GEO_SECTOR_IMPACT = {
    'Energy':           {'tension':+1,'oil_spike':+2,'trade_war': 0,'unrest':-1},
    'Banking':          {'tension':-1,'oil_spike':-1,'trade_war':-1,'unrest':-2},
    'IT':               {'tension':-1,'oil_spike': 0,'trade_war':-2,'unrest': 0},
    'Pharma':           {'tension':+1,'oil_spike': 0,'trade_war':+1,'unrest': 0},
    'Auto':             {'tension':-1,'oil_spike':-2,'trade_war':-2,'unrest':-1},
    'FMCG':             {'tension':+1,'oil_spike':-1,'trade_war': 0,'unrest':-1},
    'Infrastructure':   {'tension': 0,'oil_spike':-1,'trade_war': 0,'unrest':-1},
    'Metals':           {'tension':+1,'oil_spike': 0,'trade_war':-1,'unrest': 0},
    'Consumer Durables':{'tension': 0,'oil_spike':-1,'trade_war':-1,'unrest':-1},
    'Healthcare':       {'tension':+1,'oil_spike': 0,'trade_war': 0,'unrest': 0},
    'Telecom':          {'tension': 0,'oil_spike': 0,'trade_war': 0,'unrest': 0},
    'Finance/NBFC':     {'tension':-1,'oil_spike':-1,'trade_war':-1,'unrest':-2},
    'Paints':           {'tension': 0,'oil_spike':-1,'trade_war': 0,'unrest': 0},
    'Commodities':      {'tension':+1,'oil_spike':+1,'trade_war':-1,'unrest': 0},
    'Retail':           {'tension': 0,'oil_spike':-1,'trade_war':-1,'unrest':-1},
}

# Groww init
groww_client = None; groww_enabled = False
if GROWW_AVAILABLE:
    try:
        token = GrowwAPI.get_access_token(api_key=GROWW_KEY, secret=GROWW_SECRET)
        groww_client = GrowwAPI(token)
        try: groww_client.get_holdings(); groww_enabled=True; print("✅ Groww Connected")
        except: print("✅ Groww Connected (Limited)")
    except Exception as e: print(f"⚠️ Groww Failed: {e}")

_fund_cache = {}  # cache fundamentals per session


# ═══════════════════════════════════════════════════════════════
#  ★ SCREENER.IN  — Primary fundamentals source (free, no key)
# ═══════════════════════════════════════════════════════════════

def scrape_screener(symbol_raw):
    """
    Scrape Screener.in company page for all key fundamentals.
    Screener.in is 100% free and the most reliable source for Indian stocks.
    symbol_raw : e.g. 'HDFCBANK' or 'HDFCBANK.NS'
    """
    symbol = symbol_raw.replace('.NS','').replace('.BO','').upper()
    # Try consolidated first, then standalone
    for suffix in ['', '?consolidated=true']:
        try:
            url = f"https://www.screener.in/company/{symbol}/{suffix}"
            resp = requests.get(url, headers=HEADERS, timeout=20)
            if resp.status_code == 200 and 'company' in resp.url:
                return _parse_screener_page(resp.text, symbol)
        except Exception:
            pass
    return None


def _parse_screener_page(html, symbol):
    """Parse Screener.in HTML and extract all financial ratios."""
    soup = BeautifulSoup(html, 'html.parser')
    data = {'source': 'screener.in', 'symbol': symbol}

    # ── Key Ratios (top summary bar) ────────────────────────────
    ratio_section = soup.find('section', id='top-ratios')
    if ratio_section:
        for li in ratio_section.find_all('li'):
            label_el = li.find('span', class_='name')
            value_el = li.find('span', class_='nowrap') or li.find('span', class_='number')
            if label_el and value_el:
                label = label_el.get_text(strip=True).lower()
                raw   = value_el.get_text(strip=True).replace(',','').replace('%','').replace('₹','').strip()
                try:
                    val = float(raw)
                except:
                    val = raw
                if 'market cap' in label:        data['market_cap_cr']    = val
                elif 'current price' in label:   data['ltp_screener']     = val
                elif 'high / low' in label:
                    parts = str(raw).split('/')
                    if len(parts)==2:
                        try: data['week52_high']=float(parts[0].strip()); data['week52_low']=float(parts[1].strip())
                        except: pass
                elif 'stock p/e' in label:       data['pe_ratio']         = val
                elif 'book value' in label:      data['book_value']       = val
                elif 'dividend yield' in label:  data['dividend_yield']   = val
                elif 'roce' in label:            data['roce_pct']         = val
                elif 'roe' in label:             data['roe_pct']          = val
                elif 'face value' in label:      data['face_value']       = val
                elif 'p/b' in label:             data['pb_ratio']         = val
                elif 'eps' in label:             data['eps_ttm']          = val

    # ── About / description ──────────────────────────────────────
    about = soup.find('div', class_='about')
    if about:
        data['company_description'] = about.get_text(strip=True)[:500]

    # ── Peer comparison table ────────────────────────────────────
    peers_section = soup.find('section', id='peers')
    peers = []
    if peers_section:
        table = peers_section.find('table')
        if table:
            headers_row = table.find('thead')
            h_cols = []
            if headers_row:
                h_cols = [th.get_text(strip=True) for th in headers_row.find_all('th')]
            for row in table.find('tbody').find_all('tr') if table.find('tbody') else []:
                cells = [td.get_text(strip=True).replace(',','') for td in row.find_all('td')]
                if cells and len(cells) >= 3:
                    peer = {'name': cells[0]}
                    for idx, col in enumerate(h_cols[1:], 1):
                        if idx < len(cells):
                            try: peer[col] = float(cells[idx])
                            except: peer[col] = cells[idx]
                    peers.append(peer)
    data['peers'] = peers[:8]

    # ── Quarterly results ────────────────────────────────────────
    quarterly = soup.find('section', id='quarters')
    q_data = []
    if quarterly:
        table = quarterly.find('table')
        if table:
            rows = table.find_all('tr')
            if rows:
                q_headers = [th.get_text(strip=True) for th in rows[0].find_all('th')]
                for row in rows[1:6]:
                    cells = [td.get_text(strip=True).replace(',','') for td in row.find_all('td')]
                    if cells and len(cells) > 1:
                        label = cells[0]
                        vals  = {}
                        for idx, qh in enumerate(q_headers[1:], 1):
                            if idx < len(cells):
                                try: vals[qh] = float(cells[idx])
                                except: vals[qh] = cells[idx]
                        q_data.append({'metric': label, 'values': vals})
    data['quarterly_results'] = q_data

    # ── Annual P&L ───────────────────────────────────────────────
    annual = soup.find('section', id='profit-loss')
    annual_data = {}
    if annual:
        table = annual.find('table')
        if table:
            rows = table.find_all('tr')
            if rows:
                a_headers = [th.get_text(strip=True) for th in rows[0].find_all('th')]
                years = a_headers[1:]  # e.g. ['Mar 2021','Mar 2022',...]
                for row in rows[1:]:
                    cells = [td.get_text(strip=True).replace(',','') for td in row.find_all('td')]
                    if not cells: continue
                    label = cells[0].lower()
                    vals  = []
                    for idx in range(1, min(len(cells), len(years)+1)):
                        try: vals.append(float(cells[idx]))
                        except: vals.append(None)
                    if 'sales' in label or 'revenue' in label: annual_data['revenue_annual'] = vals
                    elif 'net profit' in label:                annual_data['net_profit_annual'] = vals
                    elif 'operating profit' in label:          annual_data['op_profit_annual'] = vals
                    elif 'eps' in label:                       annual_data['eps_annual'] = vals
                annual_data['years'] = years
    data['annual_pl'] = annual_data

    # ── Balance Sheet ────────────────────────────────────────────
    bs = soup.find('section', id='balance-sheet')
    bs_data = {}
    if bs:
        table = bs.find('table')
        if table:
            rows = table.find_all('tr')
            if rows:
                for row in rows[1:]:
                    cells = [td.get_text(strip=True).replace(',','') for td in row.find_all('td')]
                    if not cells or len(cells) < 2: continue
                    label = cells[0].lower()
                    try: latest = float(cells[-1])
                    except: continue
                    if 'borrowings' in label:       bs_data['total_borrowings'] = latest
                    elif 'reserves' in label:       bs_data['reserves'] = latest
                    elif 'total assets' in label:   bs_data['total_assets'] = latest
                    elif 'equity capital' in label: bs_data['equity_capital'] = latest
    data['balance_sheet'] = bs_data

    # ── Cash Flow ────────────────────────────────────────────────
    cf = soup.find('section', id='cash-flow')
    cf_data = {}
    if cf:
        table = cf.find('table')
        if table:
            rows = table.find_all('tr')
            for row in rows[1:]:
                cells = [td.get_text(strip=True).replace(',','') for td in row.find_all('td')]
                if not cells or len(cells) < 2: continue
                label = cells[0].lower()
                try: latest = float(cells[-1])
                except: continue
                if 'operating' in label:  cf_data['cfo'] = latest
                elif 'investing' in label:cf_data['cfi'] = latest
                elif 'financing' in label:cf_data['cff'] = latest
    data['cash_flow'] = cf_data

    # ── Shareholding ─────────────────────────────────────────────
    sh = soup.find('section', id='shareholding')
    sh_data = {}
    if sh:
        for row in sh.find_all('tr'):
            cells = [td.get_text(strip=True).replace('%','') for td in row.find_all('td')]
            if len(cells) >= 2:
                label = cells[0].lower()
                try: latest = float(cells[-1])
                except: continue
                if 'promoter' in label:    sh_data['promoter_pct'] = latest
                elif 'fii' in label:       sh_data['fii_pct']      = latest
                elif 'dii' in label:       sh_data['dii_pct']      = latest
                elif 'public' in label:    sh_data['public_pct']   = latest
    data['shareholding'] = sh_data
    data['promoter_pct'] = sh_data.get('promoter_pct')
    data['fii_pct']      = sh_data.get('fii_pct')
    data['dii_pct']      = sh_data.get('dii_pct')

    # ── Compute growth rates from annual data ────────────────────
    rev = annual_data.get('revenue_annual', [])
    np_ = annual_data.get('net_profit_annual', [])
    eps_ann = annual_data.get('eps_annual', [])

    def cagr(vals, years=3):
        clean = [v for v in vals if v and v > 0]
        if len(clean) >= 2:
            n = min(years, len(clean)-1)
            try: return round(((clean[-1]/clean[-1-n])**(1/n)-1)*100, 1)
            except: return None
        return None

    data['revenue_growth_3y']  = cagr(rev, 3)
    data['profit_growth_3y']   = cagr(np_, 3)
    data['revenue_growth_1y']  = cagr(rev, 1)
    data['profit_growth_1y']   = cagr(np_, 1)
    data['eps_growth_3y']      = cagr(eps_ann, 3)

    # ── Debt/Equity computed ─────────────────────────────────────
    bs = data.get('balance_sheet', {})
    borr = bs.get('total_borrowings'); eq = bs.get('equity_capital'); res = bs.get('reserves')
    if borr is not None and eq is not None and res is not None:
        net_worth = eq + res
        data['debt_equity'] = round(borr / net_worth, 2) if net_worth > 0 else None
    else:
        data['debt_equity'] = None

    # ── Operating Profit Margin ──────────────────────────────────
    op = annual_data.get('op_profit_annual', [])
    rv = annual_data.get('revenue_annual', [])
    if op and rv and rv[-1] and rv[-1] > 0:
        data['opm_pct'] = round(op[-1] / rv[-1] * 100, 1)
    else:
        data['opm_pct'] = None

    # ── Piotroski F-Score (9-point quality check) ────────────────
    data['piotroski'] = _compute_piotroski(data)

    return data


def _compute_piotroski(d):
    """
    Piotroski F-Score 0-9.  Each criterion = 1 point.
    >= 7 = Strong,  4-6 = Average,  <= 3 = Weak
    """
    score = 0
    roe    = d.get('roe_pct', 0) or 0
    roce   = d.get('roce_pct', 0) or 0
    rg     = d.get('revenue_growth_1y', 0) or 0
    pg     = d.get('profit_growth_1y', 0) or 0
    de     = d.get('debt_equity', 1) or 1
    opm    = d.get('opm_pct', 0) or 0
    cfo    = d.get('cash_flow', {}).get('cfo', 0) or 0
    promo  = d.get('promoter_pct', 0) or 0

    if roe > 0:    score += 1   # Positive ROE
    if rg > 0:     score += 1   # Revenue growing
    if pg > 0:     score += 1   # Profit growing
    if cfo > 0:    score += 1   # Positive operating cash flow
    if opm > 10:   score += 1   # Decent operating margin
    if de < 1.0:   score += 1   # Low leverage
    if roce > 15:  score += 1   # Good capital efficiency
    if promo > 40: score += 1   # High promoter confidence
    if rg > 10 and pg > 10: score += 1  # Both growing fast
    return min(score, 9)


def get_screener_fundamentals(symbol):
    """Main entry: try Screener.in, fallback to yfinance, merge best data."""
    sym_clean = symbol.replace('.NS','').upper()
    cache_key = f"fund_{sym_clean}"
    if cache_key in _fund_cache:
        return _fund_cache[cache_key]

    result = {}

    # ── Try Screener.in ─────────────────────────────────────────
    screener_data = scrape_screener(sym_clean)
    if screener_data:
        result.update(screener_data)

    # ── yfinance supplement (fills gaps screener may miss) ───────
    try:
        ticker = yf.Ticker(symbol)
        info   = ticker.info or {}
        def yf_get(key): return info.get(key)

        yf_data = {
            'pe_ratio':         yf_get('trailingPE') or yf_get('forwardPE'),
            'pb_ratio':         yf_get('priceToBook'),
            'roe_pct':          round(yf_get('returnOnEquity')*100,1) if yf_get('returnOnEquity') else None,
            'revenue_growth':   round(yf_get('revenueGrowth')*100,1)  if yf_get('revenueGrowth')  else None,
            'earnings_growth':  round(yf_get('earningsGrowth')*100,1) if yf_get('earningsGrowth') else None,
            'profit_margin':    round(yf_get('profitMargins')*100,1)  if yf_get('profitMargins')  else None,
            'dividend_yield':   round(yf_get('dividendYield')*100,1)  if yf_get('dividendYield')  else 0.0,
            'insider_pct':      round(yf_get('heldPercentInsiders')*100,1) if yf_get('heldPercentInsiders') else None,
            'inst_pct':         round(yf_get('heldPercentInstitutions')*100,1) if yf_get('heldPercentInstitutions') else None,
            'beta':             round(yf_get('beta'),2) if yf_get('beta') else None,
            'market_cap_cr':    round(yf_get('marketCap')/1e7,0) if yf_get('marketCap') else None,
            'ev_ebitda':        round(yf_get('enterpriseToEbitda'),1) if yf_get('enterpriseToEbitda') else None,
            'eps_ttm':          yf_get('trailingEps'),
            'eps_forward':      yf_get('forwardEps'),
            'target_price':     round(yf_get('targetMeanPrice'),2) if yf_get('targetMeanPrice') else None,
            'analyst_count':    yf_get('numberOfAnalystOpinions') or 0,
            'recommendation':   yf_get('recommendationKey') or '',
            'fcf':              yf_get('freeCashflow'),
            'ltp_yf':           yf_get('currentPrice') or yf_get('regularMarketPrice'),
            'week52_high':      yf_get('fiftyTwoWeekHigh'),
            'week52_low':       yf_get('fiftyTwoWeekLow'),
            'short_ratio':      yf_get('shortRatio'),
            'shares_outstanding': yf_get('sharesOutstanding'),
        }
        # Merge: screener values take priority (more accurate for Indian stocks)
        for k, v in yf_data.items():
            if v is not None and k not in result:
                result[k] = v
    except Exception:
        pass

    # ── Computed derived metrics ─────────────────────────────────
    ltp = result.get('ltp_screener') or result.get('ltp_yf')
    mc  = result.get('market_cap_cr')
    fcf = result.get('fcf')
    if fcf and mc and mc > 0:
        result['fcf_yield'] = round(fcf / (mc * 1e7) * 100, 2)

    tp  = result.get('target_price')
    if tp and ltp and ltp > 0:
        result['upside_to_target'] = round((tp - ltp) / ltp * 100, 1)

    if ltp:
        bv = result.get('book_value')
        if bv and bv > 0:
            result['pb_ratio'] = result.get('pb_ratio') or round(ltp / bv, 2)

    h52 = result.get('week52_high'); l52 = result.get('week52_low')
    if h52 and l52 and h52 != l52 and ltp:
        result['week52_pos'] = round((ltp - l52) / (h52 - l52) * 100, 1)

    # ── Fundamental Score ────────────────────────────────────────
    result['fundamental_score'] = _compute_fundamental_score(result, SECTOR_MAP.get(symbol+'.NS' if '.NS' not in symbol else symbol, 'Unknown'))
    result['fundamental_grade'] = _fundamental_grade(result['fundamental_score'])
    result['piotroski'] = result.get('piotroski', _compute_piotroski(result))

    _fund_cache[cache_key] = result
    return result


def _compute_fundamental_score(d, sector):
    pe_bench  = SECTOR_PE_BENCH.get(sector, 25)
    roe_bench = SECTOR_ROE_BENCH.get(sector, 15)
    score = 50

    pe  = d.get('pe_ratio');   pb  = d.get('pb_ratio')
    roe = d.get('roe_pct');    rce = d.get('roce_pct')
    rg  = d.get('revenue_growth_3y') or d.get('revenue_growth')
    pg  = d.get('profit_growth_3y')  or d.get('earnings_growth')
    opm = d.get('opm_pct')    or d.get('profit_margin')
    de  = d.get('debt_equity')
    fcf = d.get('fcf_yield')
    pro = d.get('promoter_pct') or d.get('insider_pct')
    div = d.get('dividend_yield', 0) or 0
    rec = d.get('recommendation', '')
    up  = d.get('upside_to_target')
    pio = d.get('piotroski', 5)

    # P/E
    if pe:
        if   pe < 0:             score -= 15
        elif pe < pe_bench*0.7:  score += 12
        elif pe < pe_bench*0.9:  score += 7
        elif pe > pe_bench*1.5:  score -= 10
        elif pe > pe_bench*1.2:  score -= 5
    # P/B
    if pb:
        if   pb < 1.0: score += 10
        elif pb < 2.5: score += 5
        elif pb > 7.0: score -= 8
        elif pb > 4.5: score -= 4
    # ROE
    if roe:
        if   roe < 0:               score -= 12
        elif roe >= roe_bench*1.5:  score += 12
        elif roe >= roe_bench:      score += 7
        elif roe >= roe_bench*0.7:  score += 2
        else:                       score -= 5
    # ROCE bonus
    if rce and rce >= 20:  score += 5
    elif rce and rce >= 15: score += 2
    # Revenue growth
    if rg:
        if   rg >= 20: score += 10
        elif rg >= 12: score += 6
        elif rg >= 5:  score += 2
        elif rg <  0:  score -= 8
        else:          score -= 3
    # Profit growth
    if pg:
        if   pg >= 25: score += 10
        elif pg >= 15: score += 6
        elif pg >= 5:  score += 2
        elif pg < 0:   score -= 10
    # OPM
    if opm:
        if   opm >= 20: score += 8
        elif opm >= 12: score += 4
        elif opm < 0:   score -= 10
        elif opm < 5:   score -= 3
    # D/E
    if de is not None:
        if   de < 0.3:  score += 8
        elif de < 0.7:  score += 4
        elif de > 2.0:  score -= 10
        elif de > 1.2:  score -= 5
    # FCF
    if fcf:
        if   fcf >= 5: score += 8
        elif fcf >= 2: score += 4
        elif fcf < 0:  score -= 8
    # Promoter holding
    if pro:
        if   pro >= 55: score += 8
        elif pro >= 40: score += 4
        elif pro < 20:  score -= 5
    # Dividend
    if div > 0:
        if div >= 3: score += 5
        elif div >= 1.5: score += 2
    # Analyst
    if rec in ['buy','strongBuy']:   score += 6
    elif rec in ['sell','strongSell']: score -= 6
    if up:
        if   up >= 20: score += 8
        elif up >= 10: score += 4
        elif up <  0:  score -= 6
    # Piotroski bonus
    if   pio >= 7: score += 8
    elif pio >= 5: score += 3
    elif pio <= 2: score -= 8

    return max(0, min(100, round(score)))


def _fundamental_grade(score):
    if score >= 78: return 'A+'
    elif score >= 68: return 'A'
    elif score >= 58: return 'B+'
    elif score >= 48: return 'B'
    elif score >= 38: return 'C'
    else: return 'F'


# ═══════════════════════════════════════════════════════════════
#  ★ NEWS AGGREGATOR (MoneyControl + Google Finance + Finnhub)
# ═══════════════════════════════════════════════════════════════

def get_stock_news(symbol):
    """
    Fetch news from 3 sources, tag each item POSITIVE/NEGATIVE/NEUTRAL,
    extract key event flags (result, dividend, buyback, FII activity, etc.)
    """
    sym_clean = symbol.replace('.NS','').upper()
    all_news  = []

    # 1. Google Finance RSS
    try:
        q = requests.utils.quote(f"{sym_clean} NSE")
        url = f"https://news.google.com/rss/search?q={q}&hl=en-IN&gl=IN&ceid=IN:en"
        r   = requests.get(url, headers=HEADERS, timeout=12)
        if r.status_code == 200:
            root  = ElementTree.fromstring(r.content)
            for item in root.findall('.//item')[:6]:
                title = item.findtext('title','')[:120]
                pub   = item.findtext('pubDate','')
                link  = item.findtext('link','')
                all_news.append({'headline': title, 'source': 'Google Finance',
                                 'date': pub[:16], 'url': link})
    except Exception:
        pass

    # 2. Finnhub
    try:
        r = requests.get("https://finnhub.io/api/v1/company-news",
                         params={'symbol':symbol,'from':(datetime.now()-timedelta(days=30)).strftime('%Y-%m-%d'),
                                 'to':datetime.now().strftime('%Y-%m-%d'),'token':FINNHUB_KEY}, timeout=10)
        if r.status_code == 200:
            for item in r.json()[:5]:
                all_news.append({'headline': item.get('headline','')[:120],
                                 'source':   item.get('source','Finnhub'),
                                 'date':     datetime.fromtimestamp(item.get('datetime',0)).strftime('%Y-%m-%d'),
                                 'url':      item.get('url','')})
    except Exception:
        pass

    # 3. MoneyControl RSS
    try:
        mc_q = requests.utils.quote(sym_clean)
        mc_url = f"https://www.moneycontrol.com/rss/buzzingstocks.xml"
        r = requests.get(mc_url, headers=HEADERS, timeout=10)
        if r.status_code == 200:
            root = ElementTree.fromstring(r.content)
            for item in root.findall('.//item')[:10]:
                title = item.findtext('title','')
                if sym_clean.lower() in title.lower() or sym_clean[:4].lower() in title.lower():
                    all_news.append({'headline': title[:120], 'source': 'MoneyControl',
                                     'date': item.findtext('pubDate','')[:16], 'url':''})
    except Exception:
        pass

    # ── Sentiment tagging ────────────────────────────────────────
    pos_kw   = ['beats','record','profit','growth','strong','buy','upgrade','highest','revenue surge',
                'dividend','buyback','expansion','acquisition','contract win','order','raised target',
                'outperform','positive','rally','delivered','milestone','approval','nod']
    neg_kw   = ['miss','loss','decline','fall','drop','sell','downgrade','lowest','fraud','penalty',
                'default','lawsuit','raid','investigation','recall','ban','margin pressure','debt',
                'write-off','below estimate','concern','slowdown','warning','negative','risk']
    event_kw = {'result_season': ['q1','q2','q3','q4','results','quarterly','earnings','pat','ebitda'],
                'dividend':      ['dividend','interim dividend','special dividend'],
                'buyback':       ['buyback','share repurchase'],
                'fii_activity':  ['fii','foreign','institutional buy','block deal'],
                'regulatory':    ['sebi','rbi','ministry','government','policy','regulation'],
                'capex':         ['capex','capacity','plant','expansion','order','contract'],
                'management':    ['ceo','md','management','board','promoter','stake']}

    tagged_news = []
    for n in all_news:
        hl = n['headline'].lower()
        sentiment = 'NEUTRAL'
        pos_hits  = sum(1 for k in pos_kw if k in hl)
        neg_hits  = sum(1 for k in neg_kw if k in hl)
        if   pos_hits > neg_hits: sentiment = 'POSITIVE 🟢'
        elif neg_hits > pos_hits: sentiment = 'NEGATIVE 🔴'

        flags = [ev for ev, kws in event_kw.items() if any(k in hl for k in kws)]
        tagged_news.append({**n, 'sentiment': sentiment, 'event_flags': flags})

    # ── Summary ──────────────────────────────────────────────────
    pos_count  = sum(1 for n in tagged_news if 'POSITIVE' in n['sentiment'])
    neg_count  = sum(1 for n in tagged_news if 'NEGATIVE' in n['sentiment'])
    all_flags  = []
    for n in tagged_news: all_flags.extend(n.get('event_flags',[]))

    overall_sentiment = ('BULLISH 🟢' if pos_count > neg_count + 1
                         else 'BEARISH 🔴' if neg_count > pos_count + 1
                         else 'MIXED ⚪')
    return {
        'news':              tagged_news[:8],
        'pos_count':         pos_count,
        'neg_count':         neg_count,
        'overall_sentiment': overall_sentiment,
        'event_flags':       list(set(all_flags)),
        'total_items':       len(tagged_news),
    }


# ═══════════════════════════════════════════════════════════════
#  ★ ORDER BOOK PROXY (NSE API + F&O Data)
# ═══════════════════════════════════════════════════════════════

def get_order_book_data(symbol):
    """
    Fetches NSE quote including:
    - Bid/Ask spread, top 5 bid/ask quantities
    - Delivery percentage (proxy for conviction)
    - F&O: Put/Call ratio, Open Interest change
    """
    sym_clean = symbol.replace('.NS','').upper()
    ob_data = {
        'delivery_pct':    None,
        'bid_ask_spread':  None,
        'total_buy_qty':   None,
        'total_sell_qty':  None,
        'buy_sell_ratio':  None,
        'oi_change_pct':   None,
        'pcr':             None,
        'fno_signal':      'N/A',
        'delivery_signal': 'N/A',
    }
    session = requests.Session()
    session.headers.update(HEADERS)

    # ── NSE Quote API ────────────────────────────────────────────
    try:
        # Set cookies first
        session.get("https://www.nseindia.com", timeout=10)
        time.sleep(0.5)
        url   = f"https://www.nseindia.com/api/quote-equity?symbol={sym_clean}"
        resp  = session.get(url, timeout=12)
        if resp.status_code == 200:
            d = resp.json()
            td = d.get('tradeInfo', {})
            ob_data['delivery_pct'] = td.get('deliveryToTradedQuantity')

            mkt = d.get('marketDeptOrderBook', {})
            buys  = mkt.get('buy',  [])
            sells = mkt.get('sell', [])
            total_buy  = sum(b.get('quantity',0) for b in buys[:5])
            total_sell = sum(s.get('quantity',0) for s in sells[:5])
            ob_data['total_buy_qty']  = total_buy
            ob_data['total_sell_qty'] = total_sell
            ob_data['buy_sell_ratio'] = round(total_buy/total_sell,2) if total_sell > 0 else None

            if buys and sells:
                best_bid = buys[0].get('price',0)
                best_ask = sells[0].get('price',0)
                if best_bid and best_ask:
                    ob_data['bid_ask_spread'] = round(best_ask - best_bid, 2)
    except Exception:
        pass

    # ── F&O Open Interest (NSE API) ──────────────────────────────
    try:
        url  = f"https://www.nseindia.com/api/quote-derivative?symbol={sym_clean}"
        resp = session.get(url, timeout=12)
        if resp.status_code == 200:
            d = resp.json()
            stocks_data = d.get('stocks', [])
            put_oi = 0; call_oi = 0; oi_list = []
            for s in stocks_data:
                mt = s.get('metadata', {})
                oi = mt.get('openInterest', 0) or 0
                oi_chg = mt.get('changeinOpenInterest', 0) or 0
                opt_type = mt.get('optionType', '')
                if opt_type == 'PE': put_oi  += oi
                elif opt_type == 'CE': call_oi += oi
                oi_list.append(oi_chg)

            if call_oi > 0:
                ob_data['pcr'] = round(put_oi / call_oi, 2)
            avg_oi_chg = np.mean(oi_list) if oi_list else 0
            ob_data['oi_change_pct'] = round(float(avg_oi_chg), 0)

            # Interpret PCR
            pcr = ob_data['pcr']
            if pcr:
                if   pcr > 1.3: ob_data['fno_signal'] = 'BULLISH (High PCR=puts heavy=contrarian buy)'
                elif pcr < 0.7: ob_data['fno_signal'] = 'BEARISH (Low PCR=calls heavy=market expects fall)'
                else:           ob_data['fno_signal'] = 'NEUTRAL PCR'
    except Exception:
        pass

    # Delivery signal
    deliv = ob_data.get('delivery_pct')
    if deliv:
        try:
            dv = float(str(deliv).replace('%',''))
            if   dv >= 60: ob_data['delivery_signal'] = f'HIGH CONVICTION ✅ ({dv:.0f}% delivery)'
            elif dv >= 40: ob_data['delivery_signal'] = f'MODERATE ({dv:.0f}% delivery)'
            else:          ob_data['delivery_signal'] = f'SPECULATIVE ⚠️ ({dv:.0f}% delivery — intraday dominant)'
        except: pass

    # Buy/Sell ratio signal
    bsr = ob_data.get('buy_sell_ratio')
    if bsr:
        ob_data['ob_signal'] = ('MORE BUYERS 🟢' if bsr > 1.2 else 'MORE SELLERS 🔴' if bsr < 0.8 else 'BALANCED ⚪')
    else:
        ob_data['ob_signal'] = 'N/A'

    return ob_data


# ═══════════════════════════════════════════════════════════════
#  PEER COMPARISON
# ═══════════════════════════════════════════════════════════════

def compute_peer_ranks(symbol, all_results_df):
    """
    Rank the stock vs all peers in the same sector on key metrics.
    Returns a dict: metric → {value, rank, total, percentile, flag}
    """
    sector = SECTOR_MAP.get(symbol, 'Unknown')
    peers  = all_results_df[all_results_df['sector'] == sector].copy()
    sym_clean = symbol.replace('.NS','')

    if len(peers) < 2:
        return {}

    metrics = {
        'combined_score':   ('higher', 'Overall Score'),
        'fundamental_score':('higher', 'Fundamental Score'),
        'pe_ratio':         ('lower',  'P/E Ratio'),
        'roe_pct':          ('higher', 'ROE %'),
        'revenue_growth_3y':('higher', 'Revenue CAGR 3Y'),
        'profit_growth_3y': ('higher', 'Profit CAGR 3Y'),
        'debt_equity':      ('lower',  'Debt/Equity'),
        'opm_pct':          ('higher', 'Oper. Profit Margin'),
        'promoter_pct':     ('higher', 'Promoter Holding'),
        'dividend_yield':   ('higher', 'Dividend Yield'),
    }

    ranks = {}
    for col, (direction, label) in metrics.items():
        if col not in peers.columns: continue
        series = peers[col].dropna()
        if len(series) < 2: continue
        my_row = peers[peers['symbol'] == sym_clean]
        if my_row.empty: continue
        my_val = my_row[col].values[0]
        if pd.isna(my_val): continue

        if direction == 'higher':
            rank = int((series > my_val).sum()) + 1
        else:
            rank = int((series < my_val).sum()) + 1

        total = len(series)
        pct   = round((1 - (rank-1)/total) * 100, 0)
        flag  = ('🏆 TOP QUARTILE' if pct >= 75 else
                 '✅ ABOVE AVERAGE' if pct >= 50 else
                 '⚠️ BELOW AVERAGE' if pct >= 25 else
                 '❌ BOTTOM QUARTILE')
        ranks[col] = {
            'label':      label,
            'value':      my_val,
            'rank':       rank,
            'total':      total,
            'percentile': pct,
            'flag':       flag,
        }
    return ranks

# ═══════════════════════════════════════════════════════════════
#  GEOPOLITICAL RISK (condensed from v10)
# ═══════════════════════════════════════════════════════════════
_geo_cache = {}

def fetch_google_news_rss(query="India geopolitical tension military", max_items=10):
    try:
        url = f"https://news.google.com/rss/search?q={requests.utils.quote(query)}&hl=en-IN&gl=IN&ceid=IN:en"
        r   = requests.get(url, headers=HEADERS, timeout=15)
        if r.status_code != 200: return None
        root  = ElementTree.fromstring(r.content)
        items = root.findall('.//item')[:max_items]
        headlines = [i.findtext('title','')[:100] for i in items]
        risk_kw_h = ['war','attack','strike','missile','nuclear','sanctions','crisis','invasion','border clash']
        risk_kw_m = ['tension','standoff','protest','unrest','tariff','ban','dispute','inflation']
        risk_kw_l = ['peace','ceasefire','diplomacy','trade deal','growth','rally']
        score = 50
        for h in headlines:
            hl = h.lower()
            if any(k in hl for k in risk_kw_h):  score += 6
            if any(k in hl for k in risk_kw_m):  score += 3
            if any(k in hl for k in risk_kw_l):  score -= 4
        hl_text = ' '.join(headlines).lower()
        flags = {
            'india_border_tension': any(k in hl_text for k in ['india pakistan','india china','loc','galwan']),
            'oil_shock':            any(k in hl_text for k in ['oil price','crude','opec','brent']),
            'trade_war':            any(k in hl_text for k in ['us tariff','china tariff','trade war']),
            'domestic_unrest':      any(k in hl_text for k in ['farmer protest','strike','bandh','riot']),
        }
        for k, adj in [('india_border_tension',15),('oil_shock',10),('trade_war',8),('domestic_unrest',5)]:
            if flags[k]: score += adj
        return {'source':'GoogleNewsRSS','risk_score':round(min(100,max(0,score)),1),
                'headlines':headlines[:5],'flags':flags}
    except: return None


def get_geopolitical_risk():
    if 'gpr' in _geo_cache:
        ct, cd = _geo_cache['gpr']
        if (datetime.now()-ct).seconds < 1800: return cd
    gnews = fetch_google_news_rss()
    gpr_score = gnews['risk_score'] if gnews else 50
    flags     = gnews.get('flags',{}) if gnews else {}
    risk_level= ('CRITICAL 🔴' if gpr_score>=75 else 'HIGH 🟠' if gpr_score>=60
                 else 'MEDIUM 🟡' if gpr_score>=40 else 'LOW 🟢')
    result = {'gpr_score':round(gpr_score,1),'risk_level':risk_level,
              'sources_used':['GoogleNewsRSS'] if gnews else [],
              'flags':flags,'headlines':gnews.get('headlines',[]) if gnews else []}
    _geo_cache['gpr'] = (datetime.now(), result)
    return result


def geo_sector_adjustment(sector, gpr_data):
    impact = GEO_SECTOR_IMPACT.get(sector, {'tension':0,'oil_spike':0,'trade_war':0,'unrest':0})
    flags  = gpr_data.get('flags',{})
    gpr    = gpr_data.get('gpr_score',50)
    intensity = (gpr-50)/50
    adj  = impact['tension']*intensity*8
    if flags.get('oil_shock'):       adj += impact['oil_spike']*6
    if flags.get('trade_war'):       adj += impact['trade_war']*6
    if flags.get('domestic_unrest'): adj += impact['unrest']*5
    return round(adj,1)


# ═══════════════════════════════════════════════════════════════
#  MACRO / SECTOR BOOM (condensed from v10)
# ═══════════════════════════════════════════════════════════════

SECTOR_PROXIES = {
    'Banking':'NSEBANK','IT':'TCS.NS','Energy':'RELIANCE.NS','Pharma':'SUNPHARMA.NS',
    'Auto':'MARUTI.NS','FMCG':'HINDUNILVR.NS','Infrastructure':'LT.NS','Metals':'TATASTEEL.NS',
    'Consumer Durables':'TITAN.NS','Healthcare':'APOLLOHOSP.NS','Telecom':'BHARTIARTL.NS',
    'Finance/NBFC':'BAJFINANCE.NS','Paints':'ASIANPAINT.NS','Commodities':'MCX.NS','Retail':'DMART.NS',
}

def detect_sector_boom():
    print("  🔭 Sector Boom Detection...", end=" ", flush=True)
    try:
        nf  = yf.download('^NSEI', period='6mo', interval='1d', progress=False)
        nfc = nf['Close'].squeeze() if not nf.empty else pd.Series([100])
    except: nfc = pd.Series([100])

    macro = {}
    for ticker, key in [('BZ=F','oil'),('INR=X','inr'),('^INDIAVIX','vix'),('GC=F','gold')]:
        try:
            d = yf.download(ticker, period='3mo', interval='1d', progress=False)
            if not d.empty:
                c_ = d['Close'].squeeze()
                macro[key+'_price'] = round(float(c_.iloc[-1]),2)
                macro[key+'_chg']   = round((float(c_.iloc[-1])/float(c_.iloc[-22])-1)*100,1) if len(c_)>22 else 0
        except: pass

    sector_scores = {}
    for sector, proxy in SECTOR_PROXIES.items():
        try:
            d = yf.download(proxy, period='6mo', interval='1d', progress=False)
            if d.empty: sector_scores[sector]=50; continue
            c_ = d['Close'].squeeze()
            r1m = float((c_.iloc[-1]/c_.iloc[-22]-1)*100) if len(c_)>22 else 0
            r3m = float((c_.iloc[-1]/c_.iloc[-66]-1)*100) if len(c_)>66 else 0
            nf1m = float((nfc.iloc[-1]/nfc.iloc[-22]-1)*100) if len(nfc)>22 else 0
            nf3m = float((nfc.iloc[-1]/nfc.iloc[-66]-1)*100) if len(nfc)>66 else 0
            rs1m = r1m - nf1m; rs3m = r3m - nf3m
            s = 50 + min(20,max(-20,rs1m*2)) + min(15,max(-15,rs3m*1))
            # Macro tweaks
            oil_chg = macro.get('oil_chg',0)
            inr_chg = macro.get('inr_chg',0)
            if sector=='Energy' and oil_chg>5:     s+=8
            if sector in ('Auto','Paints') and oil_chg>5: s-=5
            if sector in ('IT','Pharma') and inr_chg>1.5: s+=5
            sector_scores[sector] = max(0,min(100,round(s)))
        except: sector_scores[sector] = 50

    ranked = sorted(sector_scores.items(), key=lambda x:x[1], reverse=True)
    print("Done ✅")
    return {'sector_scores':sector_scores,'ranked':ranked,
            'top_sectors':[s for s,_ in ranked[:4]],'avoid_sectors':[s for s,_ in ranked[-3:]],
            'macro':macro}


# ═══════════════════════════════════════════════════════════════
#  DATA FETCH + TECHNICAL HELPERS
# ═══════════════════════════════════════════════════════════════

def get_groww_data(symbol):
    if not groww_client or not groww_enabled: return None
    try:
        gs = symbol.replace('.NS','')
        quote = None
        for sid in [f"NSEEQUITY-{gs}", f"NSE-{gs}", gs]:
            try:
                if hasattr(groww_client,'get_quote'):         quote=groww_client.get_quote(sid)
                elif hasattr(groww_client,'get_stock_quote'): quote=groww_client.get_stock_quote(sid,'NSE')
                elif hasattr(groww_client,'get_live_price'):  quote=groww_client.get_live_price(sid)
                if quote and isinstance(quote,dict) and quote.get('ltp'): break
            except: continue
        if not quote or not isinstance(quote,dict): return None
        ltp = float(quote.get('ltp') or quote.get('lastPrice') or 0)
        if ltp==0: return None
        return {'ltp':ltp,'change_pct':float(quote.get('dayChangePerc') or 0),
                'volume':int(quote.get('volume') or 0)}
    except: return None


def download_data(symbol, period="1y"):
    try:
        d=yf.download(symbol,period=period,interval="1d",progress=False)
        if isinstance(d.columns,pd.MultiIndex): d.columns=d.columns.get_level_values(0)
        if not all(c in d.columns for c in ['Open','High','Low','Close','Volume']): return pd.DataFrame()
        d=d.copy()
        for col in d.columns:
            if d[col].ndim>1: d[col]=d[col].squeeze()
        return d if len(d)>50 else pd.DataFrame()
    except: return pd.DataFrame()


def calculate_atr(hist, p=14):
    h=hist['High'].squeeze(); l=hist['Low'].squeeze(); c=hist['Close'].squeeze()
    tr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1)
    return round(float(tr.rolling(p).mean().iloc[-1]),4)


def calculate_vwap(hist):
    typ=(hist['High']+hist['Low']+hist['Close'])/3
    return (typ*hist['Volume']).cumsum()/hist['Volume'].cumsum()


def detect_candlestick_patterns(hist):
    patterns=[]; o,h,l,c=hist['Open'].values,hist['High'].values,hist['Low'].values,hist['Close'].values
    if len(c)<3: return patterns
    for i in range(-3,0):
        body=abs(c[i]-o[i]); rng=max(h[i]-l[i],1e-9)
        us=h[i]-max(c[i],o[i]); ls=min(c[i],o[i])-l[i]
        if body<rng*0.1: patterns.append("Doji")
        if body>0 and ls>body*2 and us<body*0.3 and c[i]>o[i]: patterns.append("Hammer ↑")
        if body>0 and us>body*2 and ls<body*0.3 and c[i]<o[i]: patterns.append("Shooting Star ↓")
        if i>=-2:
            pb=abs(c[i-1]-o[i-1])
            if c[i]>o[i] and c[i-1]<o[i-1] and body>pb*1.2: patterns.append("Bullish Engulfing ↑")
            if c[i]<o[i] and c[i-1]>o[i-1] and body>pb*1.2: patterns.append("Bearish Engulfing ↓")
    if len(c)>=3:
        if c[-3]<o[-3] and abs(c[-2]-o[-2])<abs(c[-3]-o[-3])*0.3 and c[-1]>o[-1]: patterns.append("Morning Star ↑")
        if c[-3]>o[-3] and abs(c[-2]-o[-2])<abs(c[-3]-o[-3])*0.3 and c[-1]<o[-1]: patterns.append("Evening Star ↓")
    return list(set(patterns))


def detect_chart_patterns(hist):
    patterns=[]; close,high,low=hist['Close'].values,hist['High'].values,hist['Low'].values
    if len(close)<20: return patterns
    rh,rl=high[-20:],low[-20:]
    peaks  =[(i,rh[i]) for i in range(1,len(rh)-1) if rh[i]>rh[i-1] and rh[i]>rh[i+1]]
    troughs=[(i,rl[i]) for i in range(1,len(rl)-1) if rl[i]<rl[i-1] and rl[i]<rl[i+1]]
    if len(peaks)>=2 and abs(peaks[-1][1]-peaks[-2][1])<peaks[-1][1]*0.02: patterns.append("Double Top ↓")
    if len(troughs)>=2 and abs(troughs[-1][1]-troughs[-2][1])<troughs[-1][1]*0.02: patterns.append("Double Bottom ↑")
    if len(peaks)>=3 and peaks[1][1]>peaks[0][1] and peaks[1][1]>peaks[2][1]: patterns.append("H&S ↓")
    if len(troughs)>=3 and troughs[1][1]<troughs[0][1] and troughs[1][1]<troughs[2][1]: patterns.append("Inv H&S ↑")
    rl_t=np.polyfit(range(10),rl[-10:],1)
    if rl_t[0]>0 and np.std(rh[-10:])<np.max(rh[-10:])*0.02: patterns.append("Ascending Triangle ↑")
    return patterns


def calculate_support_resistance(hist, ltp):
    r=hist.tail(60); high=float(r['High'].max()); low=float(r['Low'].min())
    close=float(r['Close'].iloc[-1]); pivot=(high+low+close)/3
    r1,r2=(2*pivot)-low,pivot+(high-low); s1,s2=(2*pivot)-high,pivot-(high-low)
    ns=max([s for s in [s1,s2,low] if s<ltp],default=s2)
    nr=min([rv for rv in [r1,r2,high] if rv>ltp],default=r2)
    return {'support':round(ns,2),'resistance':round(nr,2),'pivot':round(pivot,2),
            'r1':round(r1,2),'r2':round(r2,2),'s1':round(s1,2),'s2':round(s2,2)}


def detect_supply_demand_zones(hist, ltp, lookback=60):
    df=hist.tail(lookback).copy()
    closes,highs,lows=df['Close'].values,df['High'].values,df['Low'].values
    ranges=highs-lows; avg_range=max(np.mean(ranges),1e-9)
    demand_zones,supply_zones=[],[]
    for i in range(2,len(df)-2):
        if ranges[i]>avg_range*0.6: continue
        if i+2<len(df):
            up=closes[i+2]-closes[i]; dn=closes[i]-closes[i+2]
            exp=ranges[i+1]+ranges[i+2]
            if up>avg_range*1.5 and exp>avg_range*2:
                demand_zones.append({'top':round(highs[i],2),'bottom':round(lows[i],2),
                    'mid':round((highs[i]+lows[i])/2,2),'fresh':lows[-5:].min()>lows[i]})
            if dn>avg_range*1.5 and exp>avg_range*2:
                supply_zones.append({'top':round(highs[i],2),'bottom':round(lows[i],2),
                    'mid':round((highs[i]+lows[i])/2,2),'fresh':highs[-5:].max()<highs[i]})
    demand_zones=sorted([z for z in demand_zones if z['top']<ltp],key=lambda x:abs(ltp-x['top']))[:3]
    supply_zones=sorted([z for z in supply_zones if z['bottom']>ltp],key=lambda x:abs(ltp-x['bottom']))[:3]
    sd_score  = 0
    nd=any(abs(ltp-z['top'])/ltp<0.02 for z in demand_zones)
    ns_=any(abs(ltp-z['bottom'])/ltp<0.02 for z in supply_zones)
    if nd:  sd_score+=15
    if ns_: sd_score-=15
    return {'demand_zones':demand_zones,'supply_zones':supply_zones,
            'near_demand':nd,'near_supply':ns_,'sd_score':sd_score}


def detect_fair_value_gaps(hist, ltp):
    df=hist.tail(60).copy(); h,l,c=df['High'].values,df['Low'].values,df['Close'].values
    bull_fvg,bear_fvg=[],[]; fvg_score=0
    for i in range(1,len(df)-1):
        if l[i+1]>h[i-1]: bull_fvg.append({'top':round(l[i+1],2),'bottom':round(h[i-1],2),
            'mid':round((l[i+1]+h[i-1])/2,2),'unfilled':ltp>l[i+1]})
        if h[i+1]<l[i-1]: bear_fvg.append({'top':round(l[i-1],2),'bottom':round(h[i+1],2),
            'mid':round((l[i-1]+h[i+1])/2,2),'unfilled':ltp<h[i+1]})
    ub=sorted([g for g in bull_fvg if g['unfilled'] and g['top']<ltp],key=lambda x:abs(ltp-x['top']))[:2]
    ue=sorted([g for g in bear_fvg if g['unfilled'] and g['bottom']>ltp],key=lambda x:abs(ltp-x['bottom']))[:2]
    if any(g['bottom']<=ltp<=g['top'] for g in ub): fvg_score+=10
    if any(g['bottom']<=ltp<=g['top'] for g in ue): fvg_score-=10
    if ub and abs(ltp-ub[0]['top'])/ltp<0.015: fvg_score+=6
    if ue and abs(ltp-ue[0]['bottom'])/ltp<0.015: fvg_score-=6
    return {'bullish_fvg':ub,'bearish_fvg':ue,'fvg_score':fvg_score,
            'in_bull_fvg':any(g['bottom']<=ltp<=g['top'] for g in ub)}


def analyze_order_flow(hist):
    df=hist.tail(30).copy(); c,o,h,l,v=df['Close'].values,df['Open'].values,df['High'].values,df['Low'].values,df['Volume'].values
    rng=np.where(h-l==0,1e-9,h-l); delta=((c-o)/rng)*v; cum_delta=np.cumsum(delta)
    slope=float(np.polyfit(range(min(10,len(cum_delta))),cum_delta[-10:] if len(cum_delta)>=10 else cum_delta,1)[0])
    avg_v=np.mean(v); avg_b=np.mean(np.abs(c-o))
    absorb=[i for i in range(len(v)) if v[i]>avg_v*1.5 and abs(c[i]-o[i])<avg_b*0.5]
    s=0; s+=(10 if slope>0 else -10)
    recent_absorb=[{'idx':i,'bullish':c[i]>=o[i],'vol':int(v[i])} for i in absorb if i>=len(v)-5]
    if any(a['bullish'] for a in recent_absorb): s+=7
    if any(not a['bullish'] for a in recent_absorb): s-=7
    return {'of_score':s,'delta_slope':round(slope,2),'recent_absorption':recent_absorb,
            'delta_trend':'↑ RISING' if slope>0 else '↓ FALLING',
            'absorption_count':len(absorb)}


def calculate_anchored_vwap(hist):
    df=hist.copy(); df['typ']=(df['High']+df['Low']+df['Close'])/3; df['tpv']=df['typ']*df['Volume']
    ltp=float(df['Close'].iloc[-1]); res={}; score=0
    def vwap_from(idx):
        sub=df.iloc[idx:]
        return round(float((sub['tpv'].cumsum()/sub['Volume'].cumsum()).iloc[-1]),2) if len(sub)>1 else np.nan
    ytd=df[df.index>=f"{datetime.now().year}-01-01"]
    if len(ytd)>0:
        res['ytd_vwap']=vwap_from(df.index.get_loc(ytd.index[0]))
        if ltp>res['ytd_vwap']: score+=8
    hw=df.index.get_loc(df['High'].idxmax())
    if hw<len(df)-5:
        res['post_high_vwap']=vwap_from(hw)
        if ltp>res.get('post_high_vwap',0): score+=5
    sw=df.index.get_loc(df.tail(60)['Low'].idxmin())
    res['swing_vwap']=vwap_from(sw)
    if ltp>res['swing_vwap']: score+=7
    res['avwap_score']=score
    return res


def calculate_volume_profile(hist, bins=20):
    df=hist.tail(60).copy(); ltp=float(df['Close'].iloc[-1])
    pmin,pmax=float(df['Low'].min()),float(df['High'].max())
    if pmax==pmin: return {'poc':ltp,'vah':ltp,'val':ltp,'hvn_prices':[],'lvn_prices':[],'vp_score':0,
                           'vp_bins_edges':None,'vp_bins_vol':None}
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
    return {'poc':poc,'vah':vah,'val':val,'hvn_prices':hvn[:3],'lvn_prices':lvn[:3],
            'vp_score':s,'vp_bins_edges':edges,'vp_bins_vol':vp}


def detect_liquidity_sweep(hist, ltp):
    df=hist.tail(30).copy(); c,h,l=df['Close'].values,df['High'].values,df['Low'].values
    sweeps=[]; ls_score=0
    for i in range(5,len(df)):
        ph,pl=np.max(h[i-5:i]),np.min(l[i-5:i])
        if l[i]<pl and c[i]>pl:
            sweeps.append({'type':'Bullish Sweep','level':round(pl,2),'bar_idx':i})
            if i>=len(df)-3: ls_score+=12
        if h[i]>ph and c[i]<ph:
            sweeps.append({'type':'Bearish Sweep','level':round(ph,2),'bar_idx':i})
            if i>=len(df)-3: ls_score-=12
    recent=[s for s in sweeps if s['bar_idx']>=len(df)-5]
    return {'recent_sweeps':recent,'ls_score':ls_score}


# ═══════════════════════════════════════════════════════════════
#  MASTER ANALYZE FUNCTION
# ═══════════════════════════════════════════════════════════════

def analyze_stock(symbol, hist=None, gpr_data=None, sector_boom=None):
    if hist is None:
        hist = download_data(symbol, period="1y")
    if hist.empty:
        return None

    c=hist['Close'].squeeze(); v=hist['Volume'].squeeze()
    h_=hist['High'].squeeze();  l_=hist['Low'].squeeze()

    groww = get_groww_data(symbol)
    ltp   = groww['ltp'] if groww else float(c.iloc[-1])
    vol   = groww['volume'] if groww else float(v.iloc[-1])
    chg1d = groww['change_pct'] if groww else float((c.iloc[-1]/c.iloc[-2]-1)*100) if len(c)>1 else 0
    chg5d = float((c.iloc[-1]/c.iloc[-6]-1)*100) if len(c)>5 else 0
    avg_v = float(v.tail(20).mean()); vol_ratio = float(vol/avg_v) if avg_v>0 else 1.0
    atr   = calculate_atr(hist)
    sector= SECTOR_MAP.get(symbol,'Unknown')

    # ── Fundamentals (Screener.in primary) ──────────────────────
    fund = get_screener_fundamentals(symbol)

    # ── Smart Money ──────────────────────────────────────────────
    sd    = detect_supply_demand_zones(hist, ltp)
    avwap = calculate_anchored_vwap(hist)
    vp    = calculate_volume_profile(hist)
    ls    = detect_liquidity_sweep(hist, ltp)
    fvg   = detect_fair_value_gaps(hist, ltp)
    of_   = analyze_order_flow(hist)

    # ── Technical Indicators ─────────────────────────────────────
    stock = {
        'symbol': symbol.replace('.NS',''), 'sector': sector,
        'ltp': round(ltp,2), 'change_1d': round(chg1d,2), 'change_5d': round(chg5d,2),
        'volume_ratio': round(vol_ratio,2), 'atr': round(atr,2),
        'supply_demand': sd, 'anchored_vwap': avwap, 'volume_profile': vp,
        'liquidity_sweep': ls, 'fair_value_gap': fvg, 'order_flow': of_,
        'fundamentals': fund,
    }
    # Flatten fund keys at top level for CSV/DataFrame
    for k,vv in fund.items():
        if not isinstance(vv, (dict,list)):
            stock[k] = vv

    stock['candlestick_patterns'] = detect_candlestick_patterns(hist)
    stock['chart_patterns']       = detect_chart_patterns(hist)

    try: stock['rsi']=round(float(ta.momentum.RSIIndicator(c,14).rsi().iloc[-1]),2)
    except: stock['rsi']=50.0
    try:
        mo=ta.trend.MACD(c)
        stock['macd']=round(float(mo.macd().iloc[-1]),3)
        stock['macd_signal']=round(float(mo.macd_signal().iloc[-1]),3)
        stock['macd_histogram']=round(float(mo.macd_diff().iloc[-1]),3)
    except: stock.update({'macd':0,'macd_signal':0,'macd_histogram':0})
    try: stock['stoch']=round(float(ta.momentum.StochasticOscillator(h_,l_,c).stoch().iloc[-1]),2)
    except: stock['stoch']=50.0
    try: stock['adx']=round(float(ta.trend.ADXIndicator(h_,l_,c).adx().iloc[-1]),2)
    except: stock['adx']=20.0
    stock['sma_20']=round(float(c.rolling(20).mean().iloc[-1]),2)
    stock['sma_50']=round(float(c.rolling(50).mean().iloc[-1]),2)
    stock['sma_200']=round(float(c.rolling(200).mean().iloc[-1]),2) if len(c)>=200 else None
    try:
        bb=ta.volatility.BollingerBands(c)
        bbu,bbl=float(bb.bollinger_hband().iloc[-1]),float(bb.bollinger_lband().iloc[-1])
        stock['bb_upper']=round(bbu,2); stock['bb_lower']=round(bbl,2)
        stock['bb_position']=round((ltp-bbl)/(bbu-bbl)*100,1) if bbu>bbl else 50
        stock['bb_width']=round((bbu-bbl)/((bbu+bbl)/2)*100,2)
    except: stock['bb_position']=50.0; stock['bb_width']=0
    sr = calculate_support_resistance(hist, ltp)
    stock.update(sr)

    # Volatility metrics
    daily_rets = c.pct_change().dropna()
    stock['volatility_1y'] = round(float(daily_rets.std()*np.sqrt(252)*100),1)
    roll_max = c.rolling(252).max(); roll_min = c.rolling(252).min()
    stock['max_drawdown_1y'] = round(float(((c - roll_max)/roll_max).min()*100),1)

    # ── TECHNICAL SCORE (0–100) ──────────────────────────────────
    p=BEST_PARAMS; ts=50
    if stock['rsi']<p['rsi_oversold']:       ts+=15
    elif stock['rsi']<p['rsi_oversold']+8:   ts+=10
    elif stock['rsi']>p['rsi_overbought']:    ts-=15
    elif stock['rsi']>p['rsi_overbought']-8: ts-=10
    ts+=(8 if stock['macd']>stock['macd_signal'] else -8)
    ts+=(2 if stock['macd_histogram']>0 else -2)
    if stock['stoch']<p['stoch_oversold']:    ts+=10
    elif stock['stoch']>p['stoch_overbought']:ts-=10
    if stock['adx']>p['adx_strong']:          ts+=10
    elif stock['adx']>p['adx_trending']:      ts+=7
    ts+=(5 if ltp>stock['sma_20'] else -5)
    ts+=(5 if ltp>stock['sma_50'] else -5)
    ts+=(5 if stock['sma_20']>stock['sma_50'] else -5)
    if stock['bb_position']<p['bb_oversold']:    ts+=10
    elif stock['bb_position']>p['bb_overbought']: ts-=10
    if vol_ratio>p['vol_ratio_strong']:  ts+=10
    elif vol_ratio>p['vol_ratio_min']:   ts+=7
    elif vol_ratio<0.5:                  ts-=7
    for pat in stock['candlestick_patterns']+stock['chart_patterns']:
        if '↑' in pat: ts+=5
        elif '↓' in pat: ts-=5
    ts+=sd['sd_score']; ts+=avwap.get('avwap_score',0)
    ts+=vp['vp_score']; ts+=ls['ls_score']
    ts+=fvg['fvg_score']; ts+=of_['of_score']
    stock['tech_score'] = max(0,min(100,round(ts)))

    # ── GEO + SECTOR BOOM ────────────────────────────────────────
    geo_adj = geo_sector_adjustment(sector, gpr_data) if gpr_data else 0
    stock['geo_adjustment'] = geo_adj
    boom_v  = sector_boom['sector_scores'].get(sector,50) if sector_boom else 50
    boom_bonus = (boom_v - 50) * 0.3
    stock['sector_boom_score'] = round(boom_v,1)

    # ── COMBINED SCORE ───────────────────────────────────────────
    fscore = fund.get('fundamental_score', 50)
    geo_macro = min(100,max(0, 50 + geo_adj + boom_bonus))
    combined  = round(ts*0.40 + fscore*0.40 + geo_macro*0.20)
    stock['fundamental_score'] = fscore
    stock['fundamental_grade'] = fund.get('fundamental_grade','N/A')
    stock['combined_score']    = max(0,min(100,combined))

    # Signal
    cs = stock['combined_score']
    if   cs>=76: stock['signal']='🚀 STRONG BUY'
    elif cs>=62: stock['signal']='✅ BUY'
    elif cs>=40: stock['signal']='➡️ HOLD'
    elif cs>=28: stock['signal']='⚠️ SELL'
    else:         stock['signal']='❌ STRONG SELL'

    # ── Entry / Exit precision ───────────────────────────────────
    is_buy = cs >= 62
    entry_ideal = ltp
    if is_buy and sd['demand_zones'] and abs(ltp-sd['demand_zones'][0]['top'])/ltp<0.03:
        entry_ideal = sd['demand_zones'][0]['top']

    entry_low  = round(entry_ideal*0.998,2); entry_high = round(entry_ideal*1.003,2)
    sl_base    = round(entry_ideal - atr*p['atr_sl_mult'],2) if is_buy else round(entry_ideal + atr*p['atr_sl_mult'],2)
    if is_buy and sd['demand_zones']:
        sl_base = min(sl_base, sd['demand_zones'][0]['bottom']*0.995)
    t1 = round(entry_ideal + atr*p['atr_t1_mult'],2) if is_buy else round(entry_ideal - atr*p['atr_t1_mult'],2)
    t2 = round(entry_ideal + atr*p['atr_t2_mult'],2) if is_buy else round(entry_ideal - atr*p['atr_t2_mult'],2)
    if is_buy and sd.get('supply_zones'): t1 = min(t1, sd['supply_zones'][0]['bottom'])
    if is_buy and vp.get('vah',0) > entry_ideal: t1 = min(t1, vp['vah'])

    risk   = abs(entry_high - sl_base)
    reward = abs(t1 - entry_high)
    rr     = round(reward/risk,2) if risk>0 else 0

    stock.update({
        'entry':entry_ideal,'entry_low':entry_low,'entry_high':entry_high,
        'stop_loss':sl_base,'target_1':t1,'target_2':t2,'risk_reward':rr,
        'risk_pct':  round(abs(entry_high-sl_base)/entry_high*100,2),
        'reward_pct':round(abs(t1-entry_high)/entry_high*100,2),
    })

    # ── Long-term probability ────────────────────────────────────
    lt = fscore*0.5 + boom_bonus*0.3
    if fund.get('upside_to_target',0) and fund['upside_to_target']>15: lt+=10
    elif fund.get('upside_to_target',0) and fund['upside_to_target']>0: lt+=5
    lt += (ltp>stock['sma_50'])*5 + ((fund.get('roe_pct') or 0)>15)*5 + geo_adj*0.5
    stock['lt_score']      = round(min(100,max(0,lt)),1)
    stock['lt_probability']= ('HIGH 🟢' if lt>=65 else 'MEDIUM 🟡' if lt>=45 else 'LOW 🔴')

    return stock


# ═══════════════════════════════════════════════════════════════
#  ★  FULL INVESTMENT REPORT
# ═══════════════════════════════════════════════════════════════

def generate_full_report(stock, news_data, order_book, peer_ranks, sector_boom, gpr_data):
    """
    Complete investment-grade report explaining every dimension of the trade.
    Covers: fundamental story, technical setup, entry/exit plan, risks,
    peer comparison, news events, order book, why buy/sell in plain English.
    """
    sym    = stock['symbol']; sector = stock['sector']
    ltp    = stock['ltp'];    sig    = stock['signal']
    cs     = stock['combined_score']
    ts     = stock['tech_score']
    fs     = stock['fundamental_score']
    fund   = stock.get('fundamentals', stock)
    is_buy = cs >= 62

    W = 110  # report width
    SEP = '═' * W

    lines = [
        SEP,
        f"  NSE SCANNER v11.0  —  FULL INVESTMENT REPORT",
        f"  Stock   : {sym} ({sector})  |  Date : {datetime.now().strftime('%d %b %Y %H:%M')}",
        f"  Signal  : {sig}  |  LTP ₹{ltp}  |  Combined: {cs}/100  (Tech:{ts} | Fund:{fs} | Boom:{stock['sector_boom_score']:.0f})",
        SEP,
    ]

    # ──────────────────────────────────────────────────────────
    # SECTION 1: EXECUTIVE SUMMARY — Why buy/sell?
    # ──────────────────────────────────────────────────────────
    lines.append("\n  ┌─ SECTION 1: EXECUTIVE SUMMARY — WHY THIS CALL? " + "─"*55 + "┐")
    pe   = fund.get('pe_ratio'); roe = fund.get('roe_pct'); rg  = fund.get('revenue_growth_3y') or fund.get('revenue_growth')
    de   = fund.get('debt_equity'); pg = fund.get('profit_growth_3y') or fund.get('earnings_growth')
    pio  = fund.get('piotroski', 5); up  = fund.get('upside_to_target')
    pe_b = SECTOR_PE_BENCH.get(sector,25); roe_b = SECTOR_ROE_BENCH.get(sector,15)
    boom = sector_boom['sector_scores'].get(sector,50) if sector_boom else 50
    gpr  = gpr_data.get('gpr_score',50)
    geo_adj = stock.get('geo_adjustment',0)

    if is_buy:
        reasons = []
        if fs >= 65:
            reasons.append(f"strong fundamentals (score {fs}/100, grade {fund.get('fundamental_grade','?')})")
        if roe and roe >= roe_b:
            reasons.append(f"above-sector ROE of {roe}% vs sector avg {roe_b}%")
        if rg and rg >= 12:
            reasons.append(f"{rg}% revenue CAGR — top-line expanding")
        if pe and pe < pe_b * 0.85:
            reasons.append(f"P/E of {pe} is {round((1-pe/pe_b)*100):.0f}% discount to sector avg {pe_b}")
        if ts >= 62:
            reasons.append(f"technicals aligned (RSI:{stock['rsi']}, MACD {'bullish' if stock['macd_histogram']>0 else 'bearish'}, ADX:{stock['adx']})")
        if boom >= 60:
            reasons.append(f"{sector} sector showing outperformance momentum (Boom:{boom}/100)")
        if up and up >= 15:
            reasons.append(f"analyst consensus target implies {up}% upside from current levels")
        if pio >= 7:
            reasons.append(f"Piotroski F-Score of {pio}/9 confirms high financial quality")
        summary = "BUY RATIONALE: " + "; ".join(reasons[:5]) + "." if reasons else "Setup meets minimum buy criteria."
    else:
        reasons = []
        if fs < 45:
            reasons.append(f"weak fundamentals (score {fs}/100)")
        if pe and pe > pe_b * 1.5:
            reasons.append(f"overvalued — P/E {pe} is {round(pe/pe_b,1)}x sector average")
        if de and de > 1.5:
            reasons.append(f"high leverage — D/E ratio {de} is risky")
        if rg and rg < 0:
            reasons.append(f"revenue declining {rg}%")
        if ts < 40:
            reasons.append(f"technical breakdown — price below key moving averages")
        summary = "AVOID / SELL RATIONALE: " + "; ".join(reasons[:4]) + "." if reasons else "Insufficient buy criteria met."

    lines.append(f"  {summary}")
    lines.append(f"  └" + "─"*(W-3) + "┘")

    # ──────────────────────────────────────────────────────────
    # SECTION 2: FUNDAMENTAL DEEP DIVE
    # ──────────────────────────────────────────────────────────
    lines.append("\n  ┌─ SECTION 2: FUNDAMENTAL ANALYSIS " + "─"*68 + "┐")

    # Valuation
    pb = fund.get('pb_ratio'); ev_eb = fund.get('ev_ebitda'); mc = fund.get('market_cap_cr')
    roce = fund.get('roce_pct'); opm = fund.get('opm_pct'); div = fund.get('dividend_yield',0) or 0
    pro  = fund.get('promoter_pct'); fii = fund.get('fii_pct'); dii = fund.get('dii_pct')
    rec  = fund.get('recommendation',''); ac = fund.get('analyst_count',0); tp = fund.get('target_price')
    bv   = fund.get('book_value'); eps = fund.get('eps_ttm'); fcf_y = fund.get('fcf_yield')
    cr   = fund.get('current_ratio'); eps3 = fund.get('eps_growth_3y')

    lines.append(f"  {'─'*106}")
    lines.append(f"  VALUATION")
    pe_flag = ('✅ UNDERVALUED' if pe and pe<pe_b*0.8 else '⚠️ FAIR VALUE' if pe and pe<pe_b*1.2 else '❌ EXPENSIVE' if pe else '—')
    lines.append(f"    P/E Ratio       : {pe or 'N/A':>8}  {pe_flag}  (Sector avg: {pe_b})")
    pb_flag = ('✅ Below Book'  if pb and pb<1.5 else '⚠️ Fair' if pb and pb<3 else '❌ Expensive' if pb else '—')
    lines.append(f"    P/B Ratio       : {pb or 'N/A':>8}  {pb_flag}")
    lines.append(f"    EV/EBITDA       : {ev_eb or 'N/A':>8}  {'✅ Reasonable' if ev_eb and ev_eb<20 else '⚠️ High' if ev_eb and ev_eb>25 else '—'}")
    lines.append(f"    Market Cap (₹Cr): {mc or 'N/A':>8}  |  Book Value/Share: ₹{bv or 'N/A'}  |  EPS (TTM): ₹{eps or 'N/A'}")
    lines.append(f"  PROFITABILITY")
    roe_flag = ('🏆 Excellent' if roe and roe>=roe_b*1.5 else '✅ Good' if roe and roe>=roe_b else '⚠️ Below avg' if roe else '—')
    lines.append(f"    ROE             : {roe or 'N/A':>8}%  {roe_flag}  (Sector bench: {roe_b}%)")
    lines.append(f"    ROCE            : {roce or 'N/A':>8}%  {'✅' if roce and roce>=15 else '⚠️' if roce else '—'}")
    lines.append(f"    Operating Margin: {opm or 'N/A':>8}%  {'✅ Healthy' if opm and opm>=15 else '⚠️ Thin' if opm and opm<8 else '—'}")
    lines.append(f"    FCF Yield       : {fcf_y or 'N/A':>8}%  {'✅ Cash generative' if fcf_y and fcf_y>=3 else '⚠️ Negative FCF' if fcf_y and fcf_y<0 else '—'}")
    lines.append(f"  GROWTH (3-Year CAGR)")
    rg_flag = ('🚀 Strong' if rg and rg>=20 else '✅ Decent' if rg and rg>=10 else '⚠️ Slow' if rg and rg>=0 else '❌ Declining' if rg else '—')
    lines.append(f"    Revenue CAGR 3Y : {rg or 'N/A':>8}%  {rg_flag}")
    pg_flag = ('🚀 Strong' if pg and pg>=20 else '✅ Good' if pg and pg>=10 else '⚠️ Weak' if pg and pg>=0 else '❌ Declining' if pg else '—')
    lines.append(f"    Profit CAGR 3Y  : {pg or 'N/A':>8}%  {pg_flag}")
    lines.append(f"    EPS CAGR 3Y     : {eps3 or 'N/A':>8}%")
    lines.append(f"  BALANCE SHEET & SAFETY")
    de_flag = ('✅ Conservative' if de is not None and de<0.3 else '✅ Low' if de is not None and de<0.7 else '⚠️ Moderate' if de is not None and de<1.2 else '❌ High' if de is not None else '—')
    lines.append(f"    Debt/Equity     : {de if de is not None else 'N/A':>8}  {de_flag}")
    lines.append(f"    Current Ratio   : {cr or 'N/A':>8}  {'✅' if cr and cr>1.5 else '⚠️ Tight' if cr and cr<1 else '—'}")
    lines.append(f"    Piotroski Score : {pio:>8}/9  {'🏆 Strong' if pio>=7 else '✅ Average' if pio>=5 else '❌ Weak'}")
    lines.append(f"  SHAREHOLDING")
    pro_flag = ('🏆 Very High' if pro and pro>=60 else '✅ Good' if pro and pro>=40 else '⚠️ Low' if pro and pro<25 else '—')
    lines.append(f"    Promoter/Insider: {pro or 'N/A':>8}%  {pro_flag}  |  FII: {fii or 'N/A'}%  |  DII: {dii or 'N/A'}%")
    lines.append(f"    Dividend Yield  : {div:>8}%  {'✅' if div>=2 else '—'}")
    lines.append(f"  ANALYST CONSENSUS  ({ac} analysts)")
    lines.append(f"    Recommendation  : {rec.upper() or 'N/A':>12}  |  Target: ₹{tp or 'N/A'}  |  Upside: {up or 'N/A'}%  {'🚀' if up and up>=20 else '✅' if up and up>=10 else '⚠️' if up else ''}")
    lines.append(f"  └" + "─"*(W-3) + "┘")

    # ──────────────────────────────────────────────────────────
    # SECTION 3: TECHNICAL ANALYSIS + ENTRY/EXIT PLAN
    # ──────────────────────────────────────────────────────────
    lines.append("\n  ┌─ SECTION 3: TECHNICAL ANALYSIS & ENTRY/EXIT LEVELS " + "─"*50 + "┐")
    lines.append(f"  {'─'*106}")
    lines.append(f"  TREND & MOMENTUM")
    lines.append(f"    RSI (14)   : {stock['rsi']:>6}  {'✅ Oversold — likely bounce' if stock['rsi']<35 else '❌ Overbought' if stock['rsi']>68 else '➡️ Neutral zone'}")
    lines.append(f"    MACD       : {stock['macd']:>+8.3f}  Histogram: {stock['macd_histogram']:>+8.3f}  {'✅ MACD above signal — buy momentum' if stock['macd_histogram']>0 else '⚠️ MACD below signal — sell pressure'}")
    lines.append(f"    Stochastic : {stock['stoch']:>6}  {'✅ Oversold' if stock['stoch']<25 else '⚠️ Overbought' if stock['stoch']>75 else '➡️ Mid-range'}")
    lines.append(f"    ADX        : {stock['adx']:>6}  {'🔥 STRONG TREND' if stock['adx']>40 else '✅ Trending' if stock['adx']>25 else '⚠️ Ranging/choppy'}")
    lines.append(f"  MOVING AVERAGES")
    lines.append(f"    SMA 20     : ₹{stock['sma_20']:>10}  {'✅ Price Above' if ltp>stock['sma_20'] else '❌ Price Below'}")
    lines.append(f"    SMA 50     : ₹{stock['sma_50']:>10}  {'✅ Price Above (Bullish)' if ltp>stock['sma_50'] else '❌ Price Below (Bearish)'}")
    if stock['sma_200']:
        lines.append(f"    SMA 200    : ₹{stock['sma_200']:>10}  {'✅ Above 200d MA — Long-term uptrend' if ltp>stock['sma_200'] else '❌ Below 200d MA — Long-term downtrend'}")
    lines.append(f"    BB Position: {stock['bb_position']:>6}%  {'Near lower band — compressed, possible breakout' if stock['bb_position']<20 else 'Near upper band — extended' if stock['bb_position']>80 else 'Mid-band'}")
    lines.append(f"  VOLUME & ORDERFLOW")
    lines.append(f"    Volume Ratio: {stock['volume_ratio']:>5}x avg  {'🔥 HIGH CONVICTION' if stock['volume_ratio']>2 else '✅ Above avg' if stock['volume_ratio']>1.2 else '⚠️ Low interest'}")
    lines.append(f"    Order Flow  : Delta slope {stock['order_flow']['delta_slope']:>+8.2f}  {stock['order_flow']['delta_trend']}  |  Absorption bars: {stock['order_flow']['absorption_count']}")
    lines.append(f"  SMART MONEY STRUCTURES")
    sd_ = stock['supply_demand']
    if sd_['demand_zones']:
        dz = sd_['demand_zones'][0]
        lines.append(f"    Demand Zone : ₹{dz['bottom']}–₹{dz['top']}  {'(FRESH — first test)' if dz['fresh'] else '(Previously tested)'}  {'← Price near this zone!' if sd_['near_demand'] else ''}")
    if sd_['supply_zones']:
        sz = sd_['supply_zones'][0]
        lines.append(f"    Supply Zone : ₹{sz['bottom']}–₹{sz['top']}  {'(Resistance ahead)' if not sd_['near_supply'] else '← Price near SUPPLY — caution!'}")
    fvg_ = stock['fair_value_gap']
    if fvg_['bullish_fvg']:
        g = fvg_['bullish_fvg'][0]
        lines.append(f"    Bull FVG    : ₹{g['bottom']}–₹{g['top']}  (Imbalance zone, price likely to react)")
    if fvg_['bearish_fvg']:
        g = fvg_['bearish_fvg'][0]
        lines.append(f"    Bear FVG    : ₹{g['bottom']}–₹{g['top']}  (Supply imbalance above)")
    avwap_ = stock['anchored_vwap']
    if 'ytd_vwap' in avwap_:
        lines.append(f"    YTD VWAP    : ₹{avwap_['ytd_vwap']}  {'✅ Price above YTD VWAP — buyers in control' if ltp>avwap_['ytd_vwap'] else '❌ Price below YTD VWAP — sellers dominant'}")
    vp_ = stock['volume_profile']
    lines.append(f"    Vol Profile : POC ₹{vp_['poc']}  VAH ₹{vp_['vah']}  VAL ₹{vp_['val']}  {'✅ Above POC' if ltp>vp_['poc'] else '⚠️ Below POC'}")
    if stock['candlestick_patterns']:
        lines.append(f"    Candle Patterns: {', '.join(stock['candlestick_patterns'])}")
    if stock['chart_patterns']:
        lines.append(f"    Chart Patterns : {', '.join(stock['chart_patterns'])}")
    lines.append(f"\n  ENTRY / EXIT EXECUTION PLAN  ({'LONG BUY' if is_buy else 'SHORT SELL'})")
    lines.append(f"    {'─'*100}")
    lines.append(f"    Entry Zone   : ₹{stock['entry_low']}  –  ₹{stock['entry_high']}   ← Place LIMIT {'BUY' if is_buy else 'SHORT'} in this range")
    lines.append(f"                   Rationale: {'Near demand zone / above VWAP / at FVG fill' if is_buy else 'Near supply zone / below VWAP'}")
    lines.append(f"    Stop Loss    : ₹{stock['stop_loss']}   ← {'Below demand zone bottom + ATR buffer' if is_buy else 'Above supply zone top + ATR buffer'}")
    lines.append(f"                   Risk per share: ₹{round(abs(stock['entry_high']-stock['stop_loss']),2)}  |  Risk %: {stock['risk_pct']:.2f}%")
    lines.append(f"    Target 1 (T1): ₹{stock['target_1']}   ← SELL 60–70% here  |  Reward: {stock['reward_pct']:.2f}%")
    lines.append(f"    Target 2 (T2): ₹{stock['target_2']}   ← Trail stop on remaining 30-40%")
    lines.append(f"    Risk : Reward : 1 : {stock['risk_reward']}  {'✅ Excellent' if stock['risk_reward']>=2.5 else '✅ Good' if stock['risk_reward']>=1.8 else '⚠️ Below min threshold of 1.8'}")
    lines.append(f"    Suggested Vol: For ₹1L capital at 2% risk → {max(1,int(2000/abs(stock['entry_high']-stock['stop_loss']))) if abs(stock['entry_high']-stock['stop_loss'])>0 else 1} shares")
    lines.append(f"    Support       : ₹{stock['support']}  |  Resistance: ₹{stock['resistance']}  |  Pivot: ₹{stock['pivot']}")
    lines.append(f"  └" + "─"*(W-3) + "┘")

    # ──────────────────────────────────────────────────────────
    # SECTION 4: PEER COMPARISON
    # ──────────────────────────────────────────────────────────
    lines.append("\n  ┌─ SECTION 4: PEER COMPARISON WITHIN SECTOR " + "─"*60 + "┐")
    if peer_ranks:
        lines.append(f"  {'Metric':<28} {'Value':>10}  {'Rank':>6}  {'Percentile':>11}  Flag")
        lines.append(f"  {'─'*100}")
        for col, info in peer_ranks.items():
            val_str = f"{info['value']:.1f}" if isinstance(info['value'],float) else str(info['value'])
            lines.append(f"  {info['label']:<28} {val_str:>10}  #{info['rank']:>2}/{info['total']:<2}  {info['percentile']:>9.0f}%  {info['flag']}")
        # Peer summary
        top_count = sum(1 for v in peer_ranks.values() if v['percentile']>=75)
        bot_count = sum(1 for v in peer_ranks.values() if v['percentile']<=25)
        lines.append(f"\n  Peer Summary: {sym} is in TOP QUARTILE on {top_count}/{len(peer_ranks)} metrics vs sector peers.")
        if bot_count > 0:
            lines.append(f"  ⚠️ Bottom quartile on {bot_count} metrics — monitor these carefully.")
    else:
        lines.append("  Insufficient peer data for comparison.")
    lines.append(f"  └" + "─"*(W-3) + "┘")

    # ──────────────────────────────────────────────────────────
    # SECTION 5: NEWS & SENTIMENT
    # ──────────────────────────────────────────────────────────
    lines.append("\n  ┌─ SECTION 5: NEWS & SENTIMENT ANALYSIS " + "─"*64 + "┐")
    lines.append(f"  Overall Sentiment : {news_data.get('overall_sentiment','N/A')}  |  "
                 f"Positive: {news_data.get('pos_count',0)}  Negative: {news_data.get('neg_count',0)}")
    events = news_data.get('event_flags',[])
    if events:
        lines.append(f"  Key Events Detected: {', '.join(events)}")
    for n in news_data.get('news',[])[:6]:
        lines.append(f"  {n['sentiment'][:8]}  [{n['source'][:15]:<15}]  {n['date'][:10]}  {n['headline'][:75]}")
    # Narrative
    neg_count = news_data.get('neg_count',0); pos_count = news_data.get('pos_count',0)
    if neg_count >= 3:
        lines.append(f"  ⚠️ NEWS RISK: {neg_count} negative items detected — check for earnings miss, regulatory action or management issues")
    if 'result_season' in events:
        lines.append(f"  📋 EARNINGS EVENT: Quarterly result expected/recently announced — high volatility period")
    if 'capex' in events:
        lines.append(f"  🏗️ CAPEX NEWS: Expansion/order win detected — long-term positive")
    if 'fii_activity' in events:
        lines.append(f"  🏦 FII ACTIVITY: Foreign institutional activity — track for sustained directional bias")
    lines.append(f"  └" + "─"*(W-3) + "┘")

    # ──────────────────────────────────────────────────────────
    # SECTION 6: ORDER BOOK & F&O SIGNALS
    # ──────────────────────────────────────────────────────────
    lines.append("\n  ┌─ SECTION 6: ORDER BOOK & F&O ANALYSIS " + "─"*64 + "┐")
    bsr  = order_book.get('buy_sell_ratio'); pcr = order_book.get('pcr')
    deliv= order_book.get('delivery_pct');  oi_chg = order_book.get('oi_change_pct')
    spread = order_book.get('bid_ask_spread')
    lines.append(f"  ORDER BOOK DEPTH")
    lines.append(f"    Buy Qty (top 5)  : {order_book.get('total_buy_qty','N/A')}  |  Sell Qty (top 5): {order_book.get('total_sell_qty','N/A')}")
    lines.append(f"    Buy/Sell Ratio   : {bsr or 'N/A'}  →  {order_book.get('ob_signal','N/A')}")
    lines.append(f"    Bid-Ask Spread   : ₹{spread or 'N/A'}  {'✅ Tight (liquid)' if spread and spread<0.5 else '⚠️ Wide (illiquid)' if spread and spread>2 else ''}")
    lines.append(f"  DELIVERY & CONVICTION")
    lines.append(f"    Delivery %       : {deliv or 'N/A'}  →  {order_book.get('delivery_signal','N/A')}")
    lines.append(f"    Interpretation   : {'High delivery = real investors buying, not just traders' if deliv and float(str(deliv).replace('%',''))>=50 else 'Low delivery = mostly speculative/intraday activity' if deliv else 'N/A'}")
    lines.append(f"  F&O SIGNALS (Options)")
    lines.append(f"    Put/Call Ratio   : {pcr or 'N/A'}  →  {order_book.get('fno_signal','N/A')}")
    lines.append(f"    OI Change        : {oi_chg or 'N/A'}  {'(Rising OI with price rise = strong bull)' if oi_chg and oi_chg>0 else '(Falling OI = position unwinding)' if oi_chg and oi_chg<0 else ''}")
    lines.append(f"  └" + "─"*(W-3) + "┘")

    # ──────────────────────────────────────────────────────────
    # SECTION 7: RISK ASSESSMENT
    # ──────────────────────────────────────────────────────────
    lines.append("\n  ┌─ SECTION 7: RISK ASSESSMENT " + "─"*74 + "┐")
    vol_  = stock.get('volatility_1y',0); beta_ = fund.get('beta'); mdd = stock.get('max_drawdown_1y',0)
    lines.append(f"  MARKET RISK")
    lines.append(f"    Annual Volatility: {vol_:.1f}%  {'🔴 HIGH RISK' if vol_>35 else '🟡 MODERATE' if vol_>20 else '🟢 LOW RISK'}")
    lines.append(f"    Beta             : {beta_ or 'N/A'}  {'High market sensitivity' if beta_ and beta_>1.3 else 'Low market sensitivity' if beta_ and beta_<0.7 else 'Market-correlated'}")
    lines.append(f"    Max Drawdown 1Y  : {mdd:.1f}%  {'⚠️ Deep drawdown seen this year' if mdd<-30 else 'Manageable'}")
    lines.append(f"  FUNDAMENTAL RISK")
    lines.append(f"    Debt/Equity      : {de if de is not None else 'N/A'}  {'❌ HIGH LEVERAGE RISK' if de and de>2 else '⚠️ Watch debt levels' if de and de>1 else '✅ Manageable'}")
    lines.append(f"    Promoter Holding : {fund.get('promoter_pct','N/A')}%  {'⚠️ Low promoter confidence' if fund.get('promoter_pct') and fund['promoter_pct']<25 else '✅ Strong alignment'}")
    lines.append(f"    News Risk        : {neg_count} negative news items in last 30 days  {'⚠️ Elevated' if neg_count>=3 else '✅ Low'}")
    lines.append(f"  GEOPOLITICAL RISK")
    lines.append(f"    GPR Score        : {gpr:.0f}/100  {gpr_data.get('risk_level','')}")
    lines.append(f"    Sector Geo Impact: {geo_adj:+.1f} pts  ({'Tailwind' if geo_adj>0 else 'Headwind' if geo_adj<0 else 'Neutral'} for {sector})")
    lines.append(f"  TECHNICAL RISK")
    lines.append(f"    Stop Loss Distance: {stock['risk_pct']:.1f}% below entry  {'✅ Tight' if stock['risk_pct']<3 else '⚠️ Wide' if stock['risk_pct']>7 else 'Normal'}")
    lines.append(f"    BB Width (Squeeze): {stock.get('bb_width',0):.1f}%  {'⚠️ Squeeze — breakout imminent' if stock.get('bb_width',0)<2 else '—'}")
    lines.append(f"    Pattern Risk       : {', '.join([p for p in stock['chart_patterns'] if '↓' in p]) or 'No bearish patterns'}")
    lines.append(f"  └" + "─"*(W-3) + "┘")

    # ──────────────────────────────────────────────────────────
    # SECTION 8: SECTOR & MACRO CONTEXT
    # ──────────────────────────────────────────────────────────
    lines.append("\n  ┌─ SECTION 8: SECTOR & MACRO CONTEXT " + "─"*67 + "┐")
    lines.append(f"  {sector} sector Boom Score: {boom:.0f}/100  →  "
                 f"{'🚀 TOP PERFORMER — sector momentum strongly supports this pick' if boom>=70 else '📈 OUTPERFORMING — tailwind' if boom>=55 else '➡️ NEUTRAL sector' if boom>=45 else '⚠️ UNDERPERFORMING sector — headwind'}")
    top_s = sector_boom.get('top_sectors',[]) if sector_boom else []
    if sector in top_s:
        lines.append(f"  ✅ {sector} is in the TOP SECTORS list for next 3-6 months")
    avoid_s = sector_boom.get('avoid_sectors',[]) if sector_boom else []
    if sector in avoid_s:
        lines.append(f"  ❌ {sector} is in the AVOID list — consider reducing exposure")
    flags = gpr_data.get('flags',{})
    if flags.get('india_border_tension'):
        lines.append(f"  ⚡ India border tension elevated — {'positive for defence/energy' if sector in ('Energy','Metals') else 'negative for cyclicals'}")
    if flags.get('oil_shock'):
        lines.append(f"  ⚡ Oil price movement — {'tailwind for Energy' if sector=='Energy' else 'headwind for Auto/Paints/FMCG' if sector in ('Auto','Paints','FMCG') else 'monitor impact'}")
    if flags.get('trade_war'):
        lines.append(f"  ⚡ Trade war signals — {'headwind for IT/Auto exports' if sector in ('IT','Auto') else 'pharma may benefit from supply shifts' if sector=='Pharma' else 'watch macro'}")
    macro = sector_boom.get('macro',{}) if sector_boom else {}
    lines.append(f"  Brent Oil: ${macro.get('oil_price',0):.0f} ({macro.get('oil_chg',0):+.1f}% 1M)  |  "
                 f"USD/INR chg: {macro.get('inr_chg',0):+.1f}% 1M")
    lines.append(f"  └" + "─"*(W-3) + "┘")

    # ──────────────────────────────────────────────────────────
    # SECTION 9: FINAL VERDICT
    # ──────────────────────────────────────────────────────────
    lines.append("\n  ┌─ SECTION 9: FINAL VERDICT " + "─"*76 + "┐")
    lines.append(f"  {'█'*60}")
    lines.append(f"  SIGNAL   :  {sig}")
    lines.append(f"  COMBINED :  {cs}/100  (Tech:{ts} | Fund:{fs} | Boom:{stock['sector_boom_score']:.0f} | GPR Adj:{geo_adj:+.1f})")
    lines.append(f"  HORIZON  :  Intraday / Swing  AND  Long-Term  {stock['lt_probability']}")
    lines.append(f"  ENTRY    :  ₹{stock['entry_low']} – ₹{stock['entry_high']}")
    lines.append(f"  STOP LOSS:  ₹{stock['stop_loss']}  (Risk: {stock['risk_pct']:.1f}%)")
    lines.append(f"  TARGET 1 :  ₹{stock['target_1']}  (Reward: {stock['reward_pct']:.1f}%)  — Exit 60-70% position")
    lines.append(f"  TARGET 2 :  ₹{stock['target_2']}  — Trail SL on remaining")
    lines.append(f"  R:R RATIO:  1:{stock['risk_reward']}")
    lines.append(f"  {'█'*60}")
    lines.append(f"  {'─'*106}")
    lines.append(f"  ⚠️  DISCLAIMER: This report is for educational/informational purposes only.")
    lines.append(f"     Always consult a SEBI-registered advisor. Past performance ≠ future results.")
    lines.append(f"  └" + "─"*(W-3) + "┘")
    lines.append(SEP)

    return '\n'.join(lines)


# ═══════════════════════════════════════════════════════════════
#  ANNOTATED CHART (key panels only — kept clean)
# ═══════════════════════════════════════════════════════════════

def plot_master_chart(stock, hist, gpr_data, sector_boom, save_path=None):
    sym = stock['symbol']; ltp = stock['ltp']
    plot_hist = hist.tail(60).copy()
    if len(plot_hist) < 10:
        return None

    dates=plot_hist.index; n=len(dates); x=np.arange(n)
    c=plot_hist['Close'].squeeze(); h_=plot_hist['High'].squeeze()
    l_=plot_hist['Low'].squeeze();  v_=plot_hist['Volume'].squeeze()
    o_=plot_hist['Open'].squeeze()

    sma20=c.rolling(20).mean(); sma50=c.rolling(50).mean()
    vwap_v=calculate_vwap(plot_hist)
    bb=ta.volatility.BollingerBands(c)
    bb_u=bb.bollinger_hband(); bb_l=bb.bollinger_lband()
    rsi_=ta.momentum.RSIIndicator(c,14).rsi()
    macd_=ta.trend.MACD(c)
    macd_v=macd_.macd(); macd_sig=macd_.macd_signal(); macd_hist_=macd_.macd_diff()
    adx_=ta.trend.ADXIndicator(h_,l_,c)
    adx_v=adx_.adx(); dip=adx_.adx_pos(); dim=adx_.adx_neg()

    C={'bg':'#0d1117','txt':'#e6edf3','grid':'#21262d','up':'#3fb950','dn':'#f85149',
       'vol_up':'#1f6b29','vol_dn':'#7d2a28','sma20':'#58a6ff','sma50':'#ffa657',
       'vwap':'#bc8cff','bb':'#8b949e','entry':'#58a6ff','sl':'#f85149','t1':'#3fb950','t2':'#2ea043',
       'dem':'#1f6b29','sup':'#7d2a28'}

    fig=plt.figure(figsize=(26,32),facecolor=C['bg'])
    gs=gridspec.GridSpec(7,1,figure=fig,height_ratios=[5,1.8,1.5,1.5,1.5,1.2,0.8],
                          hspace=0.04,left=0.06,right=0.96,top=0.95,bottom=0.03)

    # Panel 1: Candlesticks
    ax1=fig.add_subplot(gs[0]); ax1.set_facecolor(C['bg'])
    ax1.tick_params(colors=C['txt'],labelsize=7)
    for sp in ax1.spines.values(): sp.set_color(C['grid'])
    ax1.grid(True,color=C['grid'],alpha=0.5,lw=0.5)
    for i in range(n):
        op=float(o_.iloc[i]); cl=float(c.iloc[i]); hi=float(h_.iloc[i]); lo=float(l_.iloc[i])
        col=C['up'] if cl>=op else C['dn']
        ax1.plot([x[i],x[i]],[lo,hi],color=col,lw=0.8,zorder=2)
        ax1.add_patch(plt.Rectangle((x[i]-0.35,min(op,cl)),0.7,abs(cl-op),color=col,zorder=3,alpha=0.9))
    ax1.plot(x,sma20.values,color=C['sma20'],lw=1.2,label='SMA20',zorder=4)
    ax1.plot(x,sma50.values,color=C['sma50'],lw=1.2,label='SMA50',zorder=4)
    ax1.plot(x,vwap_v.values,color=C['vwap'],lw=1.0,ls='--',label='VWAP',zorder=4)
    ax1.fill_between(x,bb_u.values,bb_l.values,alpha=0.08,color=C['bb'])
    ax1.plot(x,bb_u.values,color=C['bb'],lw=0.6,ls=':')
    ax1.plot(x,bb_l.values,color=C['bb'],lw=0.6,ls=':')
    sd_=stock['supply_demand']
    for dz in sd_['demand_zones']:
        ax1.axhspan(dz['bottom'],dz['top'],alpha=0.18,color=C['dem'],zorder=1)
        ax1.text(n*0.01,dz['top'],f"DEMAND ₹{dz['top']}",color='#3fb950',fontsize=6,va='bottom',fontweight='bold')
    for sz in sd_['supply_zones']:
        ax1.axhspan(sz['bottom'],sz['top'],alpha=0.18,color=C['sup'],zorder=1)
        ax1.text(n*0.01,sz['bottom'],f"SUPPLY ₹{sz['bottom']}",color='#f85149',fontsize=6,va='top',fontweight='bold')
    for val,lbl,col in [(stock['entry_high'],'ENTRY',C['entry']),(stock['stop_loss'],'SL',C['sl']),
                         (stock['target_1'],'T1',C['t1']),(stock['target_2'],'T2',C['t2']),(ltp,'LTP','white')]:
        ax1.axhline(val,color=col,lw=1.2,ls='--' if lbl!='LTP' else '-',alpha=0.9)
        ax1.annotate(f'  {lbl} ₹{val:.2f}',xy=(n-1,val),fontsize=7.5,color=col,fontweight='bold',va='center',
                      bbox=dict(boxstyle='round,pad=0.2',facecolor=C['bg'],edgecolor=col,alpha=0.8))
    ax1.fill_between(x,stock['entry_low'],stock['entry_high'],alpha=0.12,color=C['entry'])
    ax1.set_title(
        f"  {sym} ({stock['sector']})  |  LTP ₹{ltp}  |  {stock['signal']}  |  "
        f"Combined:{stock['combined_score']}/100  Tech:{stock['tech_score']}  Fund:{stock['fundamental_score']}  |  "
        f"Boom:{stock['sector_boom_score']:.0f}  GPR:{gpr_data.get('gpr_score',50):.0f}  |  LT:{stock['lt_probability']}",
        color=C['txt'],fontsize=9,fontweight='bold',loc='left',pad=6)
    ax1.legend(loc='upper left',fontsize=7,facecolor='#161b22',labelcolor=C['txt'],framealpha=0.8)
    ax1.set_ylabel('Price (₹)',color=C['txt'],fontsize=8); ax1.set_xlim(-1,n+1); ax1.set_xticks([])

    # Volume
    ax2=fig.add_subplot(gs[1],sharex=ax1); ax2.set_facecolor(C['bg'])
    ax2.tick_params(colors=C['txt'],labelsize=7)
    for sp in ax2.spines.values(): sp.set_color(C['grid'])
    vc=[C['vol_up'] if float(c.iloc[i])>=float(o_.iloc[i]) else C['vol_dn'] for i in range(n)]
    ax2.bar(x,v_.values,color=vc,alpha=0.85,width=0.7)
    ax2.plot(x,v_.rolling(20).mean().values,color='#ffa657',lw=1,ls='--')
    ax2.set_ylabel('Volume',color=C['txt'],fontsize=7); ax2.set_xticks([])

    # RSI
    ax3=fig.add_subplot(gs[2],sharex=ax1); ax3.set_facecolor(C['bg'])
    ax3.tick_params(colors=C['txt'],labelsize=7)
    for sp in ax3.spines.values(): sp.set_color(C['grid'])
    ax3.plot(x,rsi_.values,color='#58a6ff',lw=1.2)
    ax3.axhline(70,color='#f85149',lw=0.8,ls='--',alpha=0.7)
    ax3.axhline(30,color='#3fb950',lw=0.8,ls='--',alpha=0.7)
    ax3.axhline(50,color='#8b949e',lw=0.5,ls=':')
    ax3.fill_between(x,rsi_.values,70,where=(np.array(rsi_.values)>=70),alpha=0.2,color='#f85149')
    ax3.fill_between(x,rsi_.values,30,where=(np.array(rsi_.values)<=30),alpha=0.2,color='#3fb950')
    ax3.set_ylim(0,100); ax3.set_ylabel('RSI',color=C['txt'],fontsize=7); ax3.set_xticks([])

    # MACD
    ax4=fig.add_subplot(gs[3],sharex=ax1); ax4.set_facecolor(C['bg'])
    ax4.tick_params(colors=C['txt'],labelsize=7)
    for sp in ax4.spines.values(): sp.set_color(C['grid'])
    hc=[C['up'] if float(macd_hist_.iloc[i])>=0 else C['dn'] for i in range(n)]
    ax4.bar(x,macd_hist_.values,color=hc,alpha=0.7,width=0.6)
    ax4.plot(x,macd_v.values,color='#58a6ff',lw=1.0,label='MACD')
    ax4.plot(x,macd_sig.values,color='#ffa657',lw=1.0,label='Signal')
    ax4.axhline(0,color='#8b949e',lw=0.5)
    ax4.legend(loc='upper left',fontsize=6,facecolor='#161b22',labelcolor=C['txt'],framealpha=0.6)
    ax4.set_ylabel('MACD',color=C['txt'],fontsize=7); ax4.set_xticks([])

    # ADX
    ax5=fig.add_subplot(gs[4],sharex=ax1); ax5.set_facecolor(C['bg'])
    ax5.tick_params(colors=C['txt'],labelsize=7)
    for sp in ax5.spines.values(): sp.set_color(C['grid'])
    ax5.plot(x,adx_v.values,color='#ffa657',lw=1.2,label='ADX')
    ax5.plot(x,dip.values,color='#3fb950',lw=0.8,ls='--',label='DI+')
    ax5.plot(x,dim.values,color='#f85149',lw=0.8,ls='--',label='DI-')
    ax5.axhline(25,color='#8b949e',lw=0.5,ls=':'); ax5.axhline(40,color='#ffa657',lw=0.5,ls=':')
    ax5.legend(loc='upper left',fontsize=6,facecolor='#161b22',labelcolor=C['txt'],framealpha=0.6)
    ax5.set_ylabel('ADX',color=C['txt'],fontsize=7); ax5.set_xticks([])

    # Stochastic
    ax6=fig.add_subplot(gs[5],sharex=ax1); ax6.set_facecolor(C['bg'])
    ax6.tick_params(colors=C['txt'],labelsize=7)
    for sp in ax6.spines.values(): sp.set_color(C['grid'])
    try:
        so=ta.momentum.StochasticOscillator(h_,l_,c)
        sk=so.stoch(); sd__=so.stoch_signal()
        ax6.plot(x,sk.values,color='#58a6ff',lw=1.0,label='%K')
        ax6.plot(x,sd__.values,color='#ffa657',lw=1.0,ls='--',label='%D')
        ax6.fill_between(x,np.array(sk.values),80,where=(np.array(sk.values)>=80),alpha=0.2,color='#f85149')
        ax6.fill_between(x,np.array(sk.values),20,where=(np.array(sk.values)<=20),alpha=0.2,color='#3fb950')
    except: pass
    ax6.axhline(80,color='#f85149',lw=0.6,ls='--'); ax6.axhline(20,color='#3fb950',lw=0.6,ls='--')
    ax6.set_ylim(0,100)
    ax6.legend(loc='upper left',fontsize=6,facecolor='#161b22',labelcolor=C['txt'],framealpha=0.6)
    ax6.set_ylabel('Stoch',color=C['txt'],fontsize=7)
    tick_step=max(1,n//12); tick_locs=x[::tick_step]
    ax6.set_xticks(tick_locs)
    ax6.set_xticklabels([str(dates[i])[:10] for i in tick_locs],rotation=30,ha='right',color=C['txt'],fontsize=6)

    # GPR bar
    ax7=fig.add_subplot(gs[6]); ax7.set_facecolor(C['bg'])
    gpr_v=gpr_data.get('gpr_score',50)
    gpr_col='#f85149' if gpr_v>=65 else '#ffa657' if gpr_v>=40 else '#3fb950'
    ax7.barh(['GPR'],[gpr_v],color=gpr_col,alpha=0.85)
    ax7.barh(['GPR'],[100-gpr_v],left=[gpr_v],color='#21262d',alpha=0.5)
    ax7.set_xlim(0,100)
    ax7.text(gpr_v/2,0,f"GPR {gpr_v:.0f}/100 — {gpr_data.get('risk_level','')} | Geo adj: {stock['geo_adjustment']:+.1f}",
             color='white',fontsize=8,fontweight='bold',va='center',ha='center')
    ax7.set_xticks([0,25,50,75,100])
    ax7.tick_params(colors=C['txt'],labelsize=6)

    plt.suptitle(f"NSE v11.0 — {sym} | {datetime.now().strftime('%d %b %Y %H:%M')} | Screener.in Fundamentals + Full Technical + Order Book",
                 color=C['txt'],fontsize=10,fontweight='bold',y=0.97)
    if save_path is None:
        save_path=os.path.join(OUTPUT_DIR,f"{sym}_v11_{datetime.now().strftime('%Y%m%d_%H%M')}.png")
    plt.savefig(save_path,dpi=150,bbox_inches='tight',facecolor=fig.get_facecolor())
    plt.close()
    print(f"  📊 Chart: {save_path}")
    return save_path


# ═══════════════════════════════════════════════════════════════
#  MAIN SCANNER
# ═══════════════════════════════════════════════════════════════

def run_scanner():
    print("╔" + "═"*113 + "╗")
    print("║" + " NSE SCANNER v11.0  —  SCREENER.IN + FULL INVESTMENT REPORT + PEER ANALYSIS".center(113) + "║")
    print("╚" + "═"*113 + "╝")
    print(f"  📡  Universe: {len(NSE_UNIVERSE)} stocks | 15 sectors")
    print(f"  💼  Fundamentals: Screener.in (primary) + yfinance (supplement)")
    print(f"  📰  News: Google Finance + MoneyControl + Finnhub → Sentiment tagged")
    print(f"  📊  Order Book: NSE API bid/ask + delivery% + F&O PCR/OI")
    print(f"  🏆  Report: 9-section investment-grade report per top pick")
    print("═"*115)

    # Step 1: Sector Boom
    sector_boom = detect_sector_boom()

    # Step 2: Geo Risk
    gpr_data = get_geopolitical_risk()
    print(f"  🌍 GPR: {gpr_data['gpr_score']}/100  {gpr_data['risk_level']}")
    print("═"*115)

    # Step 3: Scan
    print(f"\n  Scanning {len(NSE_UNIVERSE)} stocks (~6-10 min due to Screener.in fundamentals)...")
    results = []
    for i, symbol in enumerate(NSE_UNIVERSE, 1):
        print(f"[{i:03d}/{len(NSE_UNIVERSE)}] {symbol.replace('.NS',''):15s}", end=" ", flush=True)
        try:
            stock = analyze_stock(symbol, gpr_data=gpr_data, sector_boom=sector_boom)
            if stock:
                results.append(stock)
                print(f"✅ Combo:{stock['combined_score']:3d} Tech:{stock['tech_score']:3d} "
                      f"Fund:{stock['fundamental_score']:3d} Pio:{stock.get('piotroski',0)}/9 | "
                      f"{stock['signal'][:14]} | Boom:{stock['sector_boom_score']:.0f}")
            else:
                print("❌ No data")
        except Exception as e:
            print(f"❌ {str(e)[:50]}")
        time.sleep(0.3)  # polite delay for Screener.in

    if not results:
        print("\n❌ No results"); return

    df = pd.DataFrame(results).sort_values('combined_score', ascending=False)

    # Step 4: Top table
    print("\n" + "═"*115)
    print("🏆  TOP OPPORTUNITIES")
    print("═"*115)
    cols = ['symbol','sector','combined_score','signal','ltp','tech_score','fundamental_score',
            'fundamental_grade','piotroski','sector_boom_score','pe_ratio','roe_pct',
            'revenue_growth_3y','debt_equity','entry_low','stop_loss','target_1','risk_reward','lt_probability']
    print(df[[c for c in cols if c in df.columns]].head(12).to_string(index=False))

    # Step 5: Long-term screener
    lt = df[
        (df['fundamental_score'] >= 55) &
        (df['combined_score'] >= 55) &
        (df['sector_boom_score'] >= 45) &
        (df.get('roe_pct', pd.Series([0]*len(df))).fillna(0) >= 10)
    ].copy()
    lt['lt_composite'] = (lt['fundamental_score']*0.4 + lt['tech_score']*0.25 +
                          lt['sector_boom_score']*0.2 + lt.get('lt_score',50)*0.15).round(1)
    lt = lt.sort_values('lt_composite', ascending=False)

    print(f"\n🎯  LONG-TERM 15%+ PICKS — {len(lt)} qualify")
    print("═"*115)
    if len(lt) > 0:
        print(lt[[c for c in cols if c in lt.columns]].head(10).to_string(index=False))

    # Step 6: Full reports for top 3
    top3 = lt.head(3) if len(lt) >= 3 else df.head(3)
    report_texts = []
    for _, row in top3.iterrows():
        sym_ns = row['symbol'] + '.NS'
        print(f"\n  📰 Fetching news, order book for {row['symbol']}...")
        news_data  = get_stock_news(sym_ns)
        order_book = get_order_book_data(sym_ns)
        peer_ranks = compute_peer_ranks(sym_ns, df)
        report_txt = generate_full_report(row.to_dict(), news_data, order_book, peer_ranks, sector_boom, gpr_data)
        print(report_txt)
        report_texts.append(report_txt)

        # Chart
        hist = download_data(sym_ns, period="1y")
        if not hist.empty:
            plot_master_chart(row.to_dict(), hist, gpr_data, sector_boom)

        # Save individual report to text file
        rpath = os.path.join(OUTPUT_DIR, f"{row['symbol']}_report_{datetime.now().strftime('%Y%m%d_%H%M')}.txt")
        with open(rpath,'w',encoding='utf-8') as f:
            f.write(report_txt)
        print(f"  💾 Report saved: {rpath}")

    # Step 7: Sector summary
    print("\n" + "═"*115)
    print("🏢  SECTOR BOOM RANKING")
    for sec, sc in sector_boom['ranked']:
        detail = sector_boom.get('sector_details', {}).get(sec, {})
        flag = '🚀' if sc>=70 else '📈' if sc>=55 else '➡️' if sc>=45 else '❌'
        peer_count = len([s for s in NSE_UNIVERSE if SECTOR_MAP.get(s)==sec])
        print(f"  {flag} {sec:25} Boom:{sc:5.0f}/100  |  Stocks in universe: {peer_count}")

    # Step 8: Save CSVs
    ts = datetime.now().strftime("%Y%m%d_%H%M")
    csv_cols=['symbol','sector','combined_score','signal','ltp','change_1d','atr',
              'tech_score','fundamental_score','fundamental_grade','piotroski',
              'sector_boom_score','geo_adjustment','lt_score','lt_probability',
              'pe_ratio','pb_ratio','roe_pct','roce_pct','revenue_growth_3y','profit_growth_3y',
              'opm_pct','debt_equity','fcf_yield','dividend_yield','promoter_pct','fii_pct',
              'target_price','upside_to_target','recommendation','analyst_count',
              'entry_low','entry_high','stop_loss','target_1','target_2','risk_reward',
              'risk_pct','reward_pct','volatility_1y','max_drawdown_1y',
              'support','resistance','rsi','macd','adx','stoch','volume_ratio']
    df[[c for c in csv_cols if c in df.columns]].to_csv(f'nse_v11_{ts}.csv', index=False)
    if len(lt)>0:
        lt[[c for c in csv_cols if c in lt.columns]].to_csv(f'nse_v11_longterm_{ts}.csv', index=False)
    print(f"\n💾  nse_v11_{ts}.csv  |  nse_v11_longterm_{ts}.csv  |  Reports in {OUTPUT_DIR}/")
    print("═"*115)

    return df, lt, sector_boom


if __name__ == "__main__":
    # pip install yfinance ta pandas numpy matplotlib requests beautifulsoup4
    # Optional: pip install growwapi mplfinance
    df, lt_picks, sector_boom = run_scanner()