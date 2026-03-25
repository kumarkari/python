import pandas as pd
import numpy as np
import yfinance as yf
import ta
import matplotlib.pyplot as plt
from datetime import datetime
import warnings
import requests
from growwapi import GrowwAPI
from textblob import TextBlob  # For additional sentiment analysis on news

warnings.filterwarnings('ignore')

# API CONFIGURATION
GROWW_KEY = "eyJraWQiOiJaTUtjVXciLCJhbGciOiJFUzI1NiJ9.eyJleHAiOjI1NTYwNzk1MDQsImlhdCI6MTc2NzY3OTUwNCwibmJmIjoxNzY3Njc5NTA0LCJzdWIiOiJ7XCJ0b2tlblJlZklkXCI6XCIyMDhiY2RjZi0zNjNkLTRhOWMtYjM2Yy04MzMwYzliYWI4NTJcIixcInZlbmRvckludGVncmF0aW9uS2V5XCI6XCJlMzFmZjIzYjA4NmI0MDZjODg3NGIyZjZkODQ5NTMxM1wiLFwidXNlckFjY291bnRJZFwiOlwiYjlkOTZmZDctMDU4MS00ZWZkLWI0OTYtY2JhODQ5N2JiMWIzXCIsXCJkZXZpY2VJZFwiOlwiZTAxODFmM2MtNGRkZS01MTExLThhYmYtZTZjMTA4NmNhNzNiXCIsXCJzZXNzaW9uSWRcIjpcImExZTFkODIyLTYwYzItNDk4Zi1iOWNjLTZkODI1OGVlYzdlOVwiLFwiYWRkaXRpb25hbERhdGFcIjpcIno1NC9NZzltdjE2WXdmb0gvS0EwYk93QWNzME53eVZMSlVoeGZnZ1kycmRSTkczdTlLa2pWZDNoWjU1ZStNZERhWXBOVi9UOUxIRmtQejFFQisybTdRPT1cIixcInJvbGVcIjpcImF1dGgtdG90cFwiLFwic291cmNlSXBBZGRyZXNzXCI6XCIxNjMuMTE2LjIxOS4zNCwxNzIuNjkuMTc5LjIwMCwzNS4yNDEuMjMuMTIzXCIsXCJ0d29GYUV4cGlyeVRzXCI6MjU1NjA3OTUwNDIwMH0iLCJpc3MiOiJhcGV4LWF1dGgtcHJvZC1hcHAifQ.JZ2s4gjK80tPFTqblVQVXS-oeFPougbBv4f9ygfU4l4D86yu91DcTpY1QjsvuHhZhhnHrXdZQVeQPkeykO23mQ"
GROWW_SECRET = "N_Kje-Ckf%aR-rx1&I(sOxP_MhW_(Xov"
FINNHUB_KEY = "d59bjapr01qnj71j1fa0"

# Symbol mapping NSE to Groww
SYMBOL_MAP = {
     'RELIANCE.NS': 'RELIANCE', 'TCS.NS': 'TCS', 'HDFCBANK.NS': 'HDFCBANK',
     'INFY.NS': 'INFY', 'HINDUNILVR.NS': 'HINDUNILVR', 'ICICIBANK.NS': 'ICICIBANK',
     'KOTAKBANK.NS': 'KOTAKBANK', 'SBIN.NS': 'SBIN', 'BHARTIARTL.NS': 'BHARTIARTL',
     'ASIANPAINT.NS': 'ASIANPAINT', 'LT.NS': 'LT', 'AXISBANK.NS': 'AXISBANK',
    'MARUTI.NS': 'MARUTI', 'SUNPHARMA.NS': 'SUNPHARMA', 'TITAN.NS': 'TITAN',
    'MEESHO.NS' : 'MEESHO LIMITED', 'HINDCOPPER.NS':'HINDUSTAN COPPER','TATSILV.NS': 'SILVER','CANBK.NS':'CANARA BANK',
    'NEPHROCARE.NS' : 'Nephro Care India','RUBICON.NS':'RUBICON RESEARCH LIMITED','NEPHROPLUS.NS':'Nephrocare Health Services',
    'ZYDUSWELL.NS':'Zydus Wellness','CGCL.NS':'Capri Global Capita'
}

NSE_UNIVERSE = list(SYMBOL_MAP.keys())

# Initialize Groww API
groww_client = None
groww_enabled = True
try:
    token = GrowwAPI.get_access_token(api_key=GROWW_KEY, secret=GROWW_SECRET)
    groww_client = GrowwAPI(token)

    # Test the connection with a sample query
    try:
        test = groww_client.get_holdings()
        groww_enabled = True
        print("✅ Groww API Connected & Verified")
    except:
        groww_enabled = False
        print("✅ Groww API Connected (Limited access - quote data may not be available)")
except Exception as e:
    print(f"⚠️ Groww API Failed: {e}")
    groww_enabled = False


def get_groww_data(symbol):
    """Fetch live data from Groww - with fallback strategy."""
    if not groww_client or not groww_enabled:
        return None

    try:
        groww_symbol = SYMBOL_MAP.get(symbol)
        if not groww_symbol:
            return None

        search_formats = [
            f"NSEEQUITY-{groww_symbol}",
            f"NSE-{groww_symbol}",
            groww_symbol
        ]

        quote = None
        for search_id in search_formats:
            try:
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
            'prev_close': float(quote.get('close') or quote.get('previousClose') or ltp)
        }
    except Exception:
        return None


def get_finnhub_news(symbol, include_geo=False):
    """Fetch latest news from Finnhub, optionally including geopolitical."""
    try:
        url = f"https://finnhub.io/api/v1/company-news"
        params = {
            'symbol': symbol,
            'from': (datetime.now() - pd.Timedelta(days=1)).strftime('%Y-%m-%d'),
            'to': datetime.now().strftime('%Y-%m-%d'),
            'token': FINNHUB_KEY
        }

        response = requests.get(url, params=params, timeout=10)
        if response.status_code == 200:
            news = response.json()
            if news and len(news) > 0:
                news_list = [{
                    'headline': item.get('headline', '')[:100],
                    'summary': item.get('summary', '')[:200],
                    'source': item.get('source', ''),
                    'datetime': datetime.fromtimestamp(item.get('datetime', 0))
                } for item in news[:5]]
                if include_geo:
                    geo_news = [n for n in news_list if any(
                        k in n['headline'].lower() or k in n['summary'].lower()
                        for k in ['geopolitical', 'war', 'trade', 'sanction', 'election', 'conflict'])]
                    return geo_news or news_list
                return news_list

        stock_symbol = symbol.replace('.NS', '')
        params['symbol'] = stock_symbol
        response = requests.get(url, params=params, timeout=10)
        if response.status_code == 200:
            news = response.json()
            if news and len(news) > 0:
                return [{'headline': f"Market News: {item.get('headline', '')[:80]}",
                         'summary': '', 'source': item.get('source', ''),
                         'datetime': datetime.now()} for item in news[:5]]
    except Exception as e:
        print(f"[News Error: {str(e)[:20]}]", end=" ")
    return []


def get_finnhub_sentiment(symbol):
    """Get sentiment analysis from news and social."""
    try:
        url = f"https://finnhub.io/api/v1/news-sentiment"
        params = {'symbol': symbol, 'token': FINNHUB_KEY}

        response = requests.get(url, params=params, timeout=10)
        news_sent = 50
        if response.status_code == 200:
            data = response.json()
            if 'sentiment' in data and 'bullishPercent' in data['sentiment']:
                bullish = data['sentiment']['bullishPercent']
                news_sent = round(bullish * 100, 1)

        stock_symbol = symbol.replace('.NS', '')
        params['symbol'] = stock_symbol
        response = requests.get(url, params=params, timeout=10)
        if response.status_code == 200:
            data = response.json()
            if 'sentiment' in data and 'bullishPercent' in data['sentiment']:
                bullish = data['sentiment']['bullishPercent']
                news_sent = round(bullish * 100, 1)

        url_social = f"https://finnhub.io/api/v1/stock/social-sentiment"
        params_social = {
            'symbol': stock_symbol,
            'from': (datetime.now() - pd.Timedelta(days=1)).strftime('%Y-%m-%d'),
            'to': datetime.now().strftime('%Y-%m-%d'),
            'token': FINNHUB_KEY
        }
        response_social = requests.get(url_social, params=params_social, timeout=10)
        if response_social.status_code == 200:
            data_social = response_social.json()
            twitter_mention = data_social.get('twitter', []) + data_social.get('reddit', [])
            if twitter_mention:
                social_score = np.mean([m.get('score', 0) for m in twitter_mention])
                social_sent = round(50 + (social_score * 50), 1)
            else:
                social_sent = 50
        else:
            social_sent = 50

        avg_sent = (news_sent + social_sent) / 2
        return {'sentiment_score': avg_sent, 'sentiment': avg_sent}
    except:
        pass

    return {'sentiment_score': 0, 'sentiment': 50}


def get_fo_snapshot(symbol):
    """
    Minimal F&O context placeholder.
    Replace this with real NSE / nsepython calls later.
    """
    try:
        fo = {
            "fut_price": None,
            "fut_oi": None,
            "total_call_oi": None,
            "total_put_oi": None,
            "total_call_vol": None,
            "total_put_vol": None,
            "atm_call_iv": None,
            "atm_put_iv": None
        }
        return fo
    except Exception:
        return None


def download_data(symbol, period="1d", interval="5m"):
    """Download intraday data from yfinance with retry."""
    for attempt in range(3):
        try:
            data = yf.download(symbol, period=period, interval=interval, progress=False)

            if isinstance(data.columns, pd.MultiIndex):
                data.columns = data.columns.get_level_values(0)

            required_cols = ['Open', 'High', 'Low', 'Close', 'Volume']
            if not all(col in data.columns for col in required_cols):
                return pd.DataFrame()

            data = data.copy()
            for col in data.columns:
                if data[col].ndim > 1:
                    data[col] = data[col].squeeze()

            return data if len(data) > 10 else pd.DataFrame()
        except Exception as e:
            print(f"Retry {attempt+1} for {symbol}: {str(e)[:50]}")
    return pd.DataFrame()


def compare_data_sources(symbol, yf_data, groww_data):
    """Compare yfinance vs Groww data for accuracy."""
    if not groww_data or yf_data.empty:
        return {
            'status': 'yfinance_only',
            'accuracy': 100,
            'divergence': 0,
            'recommended_source': 'yfinance',
            'price_divergence': 0,
            'volume_divergence': 0
        }

    yf_ltp = float(yf_data['Close'].iloc[-1])
    yf_volume = float(yf_data['Volume'].iloc[-1])

    price_diff = abs(yf_ltp - groww_data['ltp']) / yf_ltp * 100

    vol_diff = 0
    if groww_data['volume'] > 0 and yf_volume > 0:
        vol_diff = abs(yf_volume - groww_data['volume']) / yf_volume * 100

    accuracy = 100 - min(price_diff + vol_diff * 0.3, 30)

    comparison = {
        'status': 'validated' if price_diff < 2 else 'divergent',
        'accuracy': round(accuracy, 1),
        'price_divergence': round(price_diff, 2),
        'volume_divergence': round(vol_diff, 2),
        'yf_ltp': round(yf_ltp, 2),
        'groww_ltp': round(groww_data['ltp'], 2),
        'recommended_source': 'groww' if price_diff > 2 else 'yfinance'
    }

    return comparison


def detect_candlestick_patterns(hist):
    """Detect major candlestick patterns."""
    patterns = []
    o, h, l, c = hist['Open'].values, hist['High'].values, hist['Low'].values, hist['Close'].values

    if len(c) < 3:
        return patterns

    for i in range(-3, 0):
        body = abs(c[i] - o[i])
        range_hl = h[i] - l[i]
        upper_shadow = h[i] - max(c[i], o[i])
        lower_shadow = min(c[i], o[i]) - l[i]

        if body < (range_hl * 0.1):
            patterns.append("Doji")
        if body > 0 and lower_shadow > (body * 2) and upper_shadow < (body * 0.3) and c[i] > o[i]:
            patterns.append("Hammer (Bullish)")
        if body > 0 and upper_shadow > (body * 2) and lower_shadow < (body * 0.3) and c[i] < o[i]:
            patterns.append("Shooting Star (Bearish)")

        if i >= -2:
            prev_body = abs(c[i - 1] - o[i - 1])
            if c[i] > o[i] and c[i - 1] < o[i - 1] and body > prev_body * 1.2:
                patterns.append("Bullish Engulfing")
            if c[i] < o[i] and c[i - 1] > o[i - 1] and body > prev_body * 1.2:
                patterns.append("Bearish Engulfing")

    if len(c) >= 3:
        if (c[-3] < o[-3] and abs(c[-2] - o[-2]) < abs(c[-3] - o[-3]) * 0.3 and
                c[-1] > o[-1] and c[-1] > (c[-3] + o[-3]) / 2):
            patterns.append("Morning Star (Strong Bullish)")

        if (c[-3] > o[-3] and abs(c[-2] - o[-2]) < abs(c[-3] - o[-3]) * 0.3 and
                c[-1] < o[-1] and c[-1] < (c[-3] + o[-3]) / 2):
            patterns.append("Evening Star (Strong Bearish)")

    return list(set(patterns))


def detect_chart_patterns(hist):
    """Detect major chart patterns."""
    patterns = []
    close, high, low = hist['Close'].values, hist['High'].values, hist['Low'].values

    if len(close) < 20:
        return patterns

    recent_close, recent_high, recent_low = close[-20:], high[-20:], low[-20:]

    peaks = [(i, recent_high[i]) for i in range(1, len(recent_high) - 1)
             if recent_high[i] > recent_high[i - 1] and recent_high[i] > recent_high[i + 1]]

    if len(peaks) >= 3 and peaks[1][1] > peaks[0][1] and peaks[1][1] > peaks[2][1]:
        patterns.append("Head & Shoulders (Bearish)")

    if len(peaks) >= 2 and abs(peaks[-1][1] - peaks[-2][1]) < peaks[-1][1] * 0.02:
        patterns.append("Double Top (Bearish)")

    troughs = [(i, recent_low[i]) for i in range(1, len(recent_low) - 1)
               if recent_low[i] < recent_low[i - 1] and recent_low[i] < recent_low[i + 1]]

    if len(troughs) >= 3 and troughs[1][1] < troughs[0][1] and troughs[1][1] < troughs[2][1]:
        patterns.append("Inv Head & Shoulders (Bullish)")

    if len(troughs) >= 2 and abs(troughs[-1][1] - troughs[-2][1]) < troughs[-1][1] * 0.02:
        patterns.append("Double Bottom (Bullish)")

    resistance_level = np.max(recent_high[-10:])
    lows_trend = np.polyfit(range(10), recent_low[-10:], 1)
    if lows_trend[0] > 0 and np.std(recent_high[-10:]) < resistance_level * 0.02:
        patterns.append("Ascending Triangle (Bullish)")

    support_level = np.min(recent_low[-10:])
    highs_trend = np.polyfit(range(10), recent_high[-10:], 1)
    if highs_trend[0] < 0 and np.std(recent_low[-10:]) < support_level * 0.02:
        patterns.append("Descending Triangle (Bearish)")

    return patterns


def calculate_support_resistance(hist, ltp):
    """Calculate pivot-based support and resistance."""
    recent = hist.tail(60)
    high, low, close = float(recent['High'].max()), float(recent['Low'].min()), float(recent['Close'].iloc[-1])

    pivot = (high + low + close) / 3
    r1, r2 = (2 * pivot) - low, pivot + (high - low)
    s1, s2 = (2 * pivot) - high, pivot - (high - low)

    nearest_support = max([s for s in [s1, s2, low] if s < ltp], default=s2)
    nearest_resistance = min([r for r in [r1, r2, high] if r > ltp], default=r2)

    return {
        'support': round(nearest_support, 2), 'resistance': round(nearest_resistance, 2),
        'pivot': round(pivot, 2), 'r1': round(r1, 2), 'r2': round(r2, 2),
        's1': round(s1, 2), 's2': round(s2, 2)
    }


def get_fundamentals(symbol):
    """Fetch fundamental data using yfinance."""
    try:
        ticker = yf.Ticker(symbol)
        info = ticker.info
        return {
            'pe_ratio': info.get('trailingPE', None),
            'eps': info.get('trailingEps', None),
            'debt_to_equity': info.get('debtToEquity', None),
            'roe': info.get('returnOnEquity', None),
            'market_cap': info.get('marketCap', None)
        }
    except:
        return {}


def analyze_stock(symbol, hist=None, use_groww=True):
    """Complete analysis with multi-source data validation. Optional hist for backtesting."""
    if hist is None:
        hist = download_data(symbol)
    if hist.empty:
        return None

    groww_data = get_groww_data(symbol) if use_groww else None

    news = get_finnhub_news(symbol, include_geo=True) if use_groww else []
    sentiment = get_finnhub_sentiment(symbol) if use_groww else {'sentiment_score': 0, 'sentiment': 50}

    news_text = ' '.join([n['headline'] + ' ' + n['summary'] for n in news])
    if news_text:
        blob = TextBlob(news_text)
        news_polarity = blob.sentiment.polarity
        sentiment['sentiment'] = (sentiment['sentiment'] + (50 + news_polarity * 50)) / 2

    fundamentals = get_fundamentals(symbol)

    comparison = compare_data_sources(symbol, hist, groww_data)

    close_series = hist['Close'].squeeze()
    volume_series = hist['Volume'].squeeze()
    high_series = hist['High'].squeeze()
    low_series = hist['Low'].squeeze()

    if comparison['recommended_source'] == 'groww' and groww_data:
        ltp = groww_data['ltp']
        change_1d = groww_data['change_pct']
        current_volume = groww_data['volume']
    else:
        ltp = float(close_series.iloc[-1])
        change_1d = float((close_series.iloc[-1] / close_series.iloc[-2] - 1) * 100) if len(close_series) > 1 else 0
        current_volume = float(volume_series.iloc[-1])

    change_5d = float((close_series.iloc[-1] / close_series.iloc[-6] - 1) * 100) if len(close_series) > 5 else 0
    avg_vol = float(volume_series.tail(20).mean())
    vol_ratio = float(current_volume / avg_vol) if avg_vol > 0 else 1.0

    analysis = {
        'symbol': symbol.replace('.NS', ''),
        'ltp': round(ltp, 2),
        'change_1d': round(change_1d, 2),
        'change_5d': round(change_5d, 2),
        'volume_ratio': round(vol_ratio, 2),
        'data_source': comparison['recommended_source'],
        'data_accuracy': comparison['accuracy'],
        'news_count': len(news),
        'sentiment_score': sentiment['sentiment'],
        'latest_news': news[:2] if news else [],
        'fundamentals': fundamentals
    }

    analysis['candlestick_patterns'] = detect_candlestick_patterns(hist)
    analysis['chart_patterns'] = detect_chart_patterns(hist)

    try:
        rsi_ind = ta.momentum.RSIIndicator(close_series, window=7)
        analysis['rsi'] = round(float(rsi_ind.rsi().iloc[-1]), 2)
    except:
        analysis['rsi'] = 50.0

    try:
        macd = ta.trend.MACD(close_series, window_slow=26, window_fast=12, window_sign=9)
        analysis['macd'] = round(float(macd.macd().iloc[-1]), 3)
        analysis['macd_signal'] = round(float(macd.macd_signal().iloc[-1]), 3)
        analysis['macd_histogram'] = round(float(macd.macd_diff().iloc[-1]), 3)
    except:
        analysis.update({'macd': 0, 'macd_signal': 0, 'macd_histogram': 0})

    try:
        stoch = ta.momentum.StochasticOscillator(high_series, low_series, close_series, window=14, smooth_window=3)
        analysis['stoch'] = round(float(stoch.stoch().iloc[-1]), 2)
    except:
        analysis['stoch'] = 50.0

    try:
        adx = ta.trend.ADXIndicator(high_series, low_series, close_series, window=14)
        analysis['adx'] = round(float(adx.adx().iloc[-1]), 2)
    except:
        analysis['adx'] = 20.0

    analysis['sma_20'] = round(float(close_series.rolling(20).mean().iloc[-1]), 2)
    analysis['sma_50'] = round(float(close_series.rolling(50).mean().iloc[-1]), 2)

    try:
        bb = ta.volatility.BollingerBands(close_series, window=20, window_dev=2)
        bb_upper = float(bb.bollinger_hband().iloc[-1])
        bb_lower = float(bb.bollinger_lband().iloc[-1])
        analysis['bb_upper'] = round(bb_upper, 2)
        analysis['bb_lower'] = round(bb_lower, 2)
        analysis['bb_position'] = round((ltp - bb_lower) / (bb_upper - bb_lower) * 100,
                                        1) if bb_upper > bb_lower else 50
    except:
        analysis['bb_position'] = 50.0

    sr = calculate_support_resistance(hist, ltp)
    analysis.update(sr)

    # F&O context
    fo = get_fo_snapshot(symbol)
    analysis["fo_data"] = fo
    analysis["fo_pcr"] = None
    if fo and fo.get("total_call_oi") and fo.get("total_put_oi"):
        try:
            analysis["fo_pcr"] = round(fo["total_put_oi"] / fo["total_call_oi"], 2)
        except ZeroDivisionError:
            analysis["fo_pcr"] = None

    score = 50

    if analysis['rsi'] < 30:
        score += 15
    elif analysis['rsi'] < 40:
        score += 10
    elif analysis['rsi'] > 70:
        score -= 15
    elif analysis['rsi'] > 60:
        score -= 10

    if analysis['macd'] > analysis['macd_signal']:
        score += 8
    else:
        score -= 4
    if analysis['macd_histogram'] > 0:
        score += 2
    else:
        score -= 1

    if analysis['stoch'] < 20:
        score += 10
    elif analysis['stoch'] > 80:
        score -= 8

    if analysis['adx'] > 40:
        score += 8
    elif analysis['adx'] > 25:
        score += 5

    bull_trend = analysis['sma_20'] > analysis['sma_50']
    if ltp > analysis['sma_20']:
        score += 5
    else:
        score -= 3
    if ltp > analysis['sma_50']:
        score += 5
    else:
        score -= 3
    if bull_trend:
        score += 5
    else:
        score -= 5

    if analysis['bb_position'] < 20:
        score += 8
    elif analysis['bb_position'] > 80:
        score -= 8

    if vol_ratio > 2.0:
        score += 8
    elif vol_ratio > 1.5:
        score += 5
    elif vol_ratio < 0.5:
        score -= 5

    if sentiment['sentiment'] > 60:
        score += 4
    elif sentiment['sentiment'] < 40:
        score -= 4

    bullish_patterns = ['Hammer', 'Bullish', 'Morning', 'Inv Head', 'Double Bottom', 'Ascending']
    bearish_patterns = ['Shooting', 'Bearish', 'Evening', 'Head & Shoulders', 'Double Top', 'Descending']

    all_patterns = analysis['candlestick_patterns'] + analysis['chart_patterns']
    for pattern in all_patterns:
        if any(bp in pattern for bp in bullish_patterns):
            score += 4
        elif any(bp in pattern for bp in bearish_patterns):
            score -= 4

    pe = fundamentals.get('pe_ratio') or 20
    roe = fundamentals.get('roe') or 0.1
    if pe and pe < 15:
        score += 5
    elif pe and pe > 40:
        score -= 3
    if roe and roe > 0.15:
        score += 5
    elif roe and roe < 0.05:
        score -= 3

    if fo and analysis["fo_pcr"] is not None:
        pcr = analysis["fo_pcr"]
        if 0.8 <= pcr <= 1.2:
            score += 2
        elif pcr > 1.4:
            score -= 3
        elif pcr < 0.6:
            score += 3

    analysis['score'] = max(0, min(100, round(score)))

    confidence = (analysis['score'] + analysis['data_accuracy'] +
                  (analysis['news_count'] * 10) + (sentiment['sentiment'] - 50)) / 4
    analysis['confidence'] = max(0, min(100, round(confidence)))

    if analysis['score'] >= 80:
        analysis['signal'] = '🚀 STRONG BUY'
    elif analysis['score'] >= 60:
        analysis['signal'] = '✅ BUY'
    elif analysis['score'] >= 45:
        analysis['signal'] = '➡️ HOLD'
    elif analysis['score'] >= 35:
        analysis['signal'] = '⚠️ SELL'
    else:
        analysis['signal'] = '❌ STRONG SELL'

    support, resistance = analysis['support'], analysis['resistance']
    s1, s2, r1, r2 = analysis['s1'], analysis['s2'], analysis['r1'], analysis['r2']

    if analysis['score'] >= 60:
        analysis['entry'] = round(ltp, 2)
        analysis['stop_loss'] = round(support * 0.98, 2)
        analysis['target_1'] = round(resistance, 2)
        analysis['target_2'] = round(r2, 2)
        risk = analysis['entry'] - analysis['stop_loss']
        reward = analysis['target_1'] - analysis['entry']
        analysis['risk_reward'] = round(reward / risk, 2) if risk > 0 else 0
    elif analysis['score'] <= 40:
        analysis['entry'] = round(ltp, 2)
        analysis['stop_loss'] = round(resistance * 1.02, 2)
        analysis['target_1'] = round(support, 2)
        analysis['target_2'] = round(s2, 2)
        risk = analysis['stop_loss'] - analysis['entry']
        reward = analysis['entry'] - analysis['target_1']
        analysis['risk_reward'] = round(reward / risk, 2) if risk > 0 else 0
    else:
        analysis['entry'] = ltp
        analysis['stop_loss'] = support
        analysis['target_1'] = resistance
        analysis['target_2'] = resistance
        risk = ltp - support
        reward = resistance - ltp
        analysis['risk_reward'] = round(reward / risk, 2) if risk > 0 else 0

    # Trade type and reason
    analysis["trade_type"] = "NEUTRAL"
    analysis["reason"] = ""

    strong_trend = bull_trend and analysis['rsi'] > 55 and ltp > analysis['sma_20']
    intraday_setup = (abs(analysis['change_1d']) > 1.0 and analysis['volume_ratio'] >= 1.5)

    if analysis['signal'] in ['🚀 STRONG BUY', '✅ BUY', '⚠️ SELL', '❌ STRONG SELL']:
        if intraday_setup:
            analysis["trade_type"] = "INTRADAY"
            analysis["reason"] = (
                f"High intraday move ({analysis['change_1d']:+.2f}%), "
                f"volume {analysis['volume_ratio']}x, "
                f"signal {analysis['signal']} with intraday indicator alignment."
            )
        elif strong_trend:
            analysis["trade_type"] = "LONGTERM"
            analysis["reason"] = (
                "Price above 20 & 50 SMA with positive trend structure, "
                f"favourable score and signal {analysis['signal']}."
            )
        else:
            analysis["trade_type"] = "SWING"
            analysis["reason"] = (
                f"Intermediate trend with signal {analysis['signal']}; "
                "better suited for few days to weeks."
            )

    return analysis


def print_detailed_report(stock):
    """Print comprehensive analysis."""
    print("\n" + "=" * 100)
    print(f"📊 {stock['symbol']} - MULTI-SOURCE ANALYSIS REPORT")
    print("=" * 100)

    print(f"\n💰 PRICE: ₹{stock['ltp']:.2f} | Changes: 1D: {stock['change_1d']:+.2f}% | 5D: {stock['change_5d']:+.2f}%")
    print(
        f"📊 Volume: {stock['volume_ratio']:.2f}x | Data: {stock['data_source'].upper()} ({stock['data_accuracy']:.1f}% accurate)")
    print(f"📰 News: {stock['news_count']} articles | Sentiment: {stock['sentiment_score']:.1f}% bullish")

    if stock.get("fo_pcr") is not None:
        print(f"📑 F&O: PCR {stock['fo_pcr']}")

    if stock['latest_news']:
        print(f"\n📰 LATEST NEWS:")
        for news in stock['latest_news']:
            print(f"   • {news['headline'][:80]}... ({news['source']})")

    print(f"\n🎯 SIGNAL: {stock['signal']} (Score: {stock['score']}/100) | Confidence: {stock['confidence']}%")
    print(f"🕒 Trade Type: {stock.get('trade_type', 'N/A')} | Why: {stock.get('reason', '')}")

    if stock['candlestick_patterns']:
        print(f"\n🕯️ PATTERNS: {', '.join(stock['candlestick_patterns'][:3])}")
    if stock['chart_patterns']:
        print(f"📊 CHART: {', '.join(stock['chart_patterns'][:2])}")

    print(
        f"\n💹 LEVELS: Entry ₹{stock['entry']:.2f} | SL ₹{stock['stop_loss']:.2f} | T1 ₹{stock['target_1']:.2f} | T2 ₹{stock['target_2']:.2f} | R:R 1:{stock['risk_reward']:.2f}")
    print(f"🎚️ S/R: S1 ₹{stock['s1']:.2f} | Pivot ₹{stock['pivot']:.2f} | R1 ₹{stock['r1']:.2f}")
    print(f"📊 RSI {stock['rsi']:.1f} | MACD {stock['macd']:.3f} | Stoch {stock['stoch']:.1f} | ADX {stock['adx']:.1f}")
    print(f"📈 Fundamentals: PE {stock['fundamentals'].get('pe_ratio', 'N/A')} | EPS {stock['fundamentals'].get('eps', 'N/A')} | ROE {stock['fundamentals'].get('roe', 'N/A')}")
    print("=" * 100)


def backtest_stock(symbol):
    """Backtest the strategy over historical data."""
    hist = download_data(symbol, period="60d", interval="15m")
    if hist.empty or len(hist) < 100:
        return None

    positions = []
    trades = []
    equity = [1.0]
    in_position = False
    entry_price = 0

    for i in range(60, len(hist)):
        sub_hist = hist.iloc[:i+1]
        analysis = analyze_stock(symbol, hist=sub_hist, use_groww=False)
        if analysis is None:
            continue

        signal = analysis['signal']
        close = sub_hist['Close'].iloc[-1]

        if (signal in ['✅ BUY', '🚀 STRONG BUY']) and not in_position:
            in_position = True
            entry_price = close
            positions.append({'entry_date': sub_hist.index[-1], 'entry_price': entry_price})

        elif (signal in ['⚠️ SELL', '❌ STRONG SELL']) and in_position:
            in_position = False
            exit_price = close
            return_ = (exit_price - entry_price) / entry_price
            trades.append(return_)
            equity.append(equity[-1] * (1 + return_))

    if in_position:
        return_ = (hist['Close'].iloc[-1] - entry_price) / entry_price
        trades.append(return_)
        equity.append(equity[-1] * (1 + return_))

    if not trades:
        return None

    total_return = equity[-1] - 1
    num_trades = len(trades)
    win_rate = sum(1 for r in trades if r > 0) / num_trades if num_trades > 0 else 0
    daily_returns = pd.Series(equity).pct_change().dropna()
    sharpe = daily_returns.mean() / daily_returns.std() * np.sqrt(252) if daily_returns.std() > 0 else 0

    return {
        'total_return': round(total_return * 100, 2),
        'num_trades': num_trades,
        'win_rate': round(win_rate * 100, 2),
        'sharpe_ratio': round(sharpe, 2)
    }


def print_backtest_report(symbol, results):
    print("\n" + "=" * 100)
    print(f"📈 BACKTEST REPORT FOR {symbol.replace('.NS', '')}")
    print("=" * 100)
    print(f"Total Return: {results['total_return']}%")
    print(f"Number of Trades: {results['num_trades']}")
    print(f"Win Rate: {results['win_rate']}%")
    print(f"Sharpe Ratio: {results['sharpe_ratio']}")
    print("=" * 100)


def run_scanner():
    print("🚀 MULTI-SOURCE NSE INTRADAY SCANNER v7.0")
    print("=" * 100)
    print("📊 Groww + Finnhub + yfinance | Real-time News | Data Validation | Fundamentals | Geopolitical + F&O")
    if not groww_enabled:
        print("⚠️  Note: Groww quote data unavailable - using yfinance for all stocks")
    print("=" * 100)

    results = []
    for i, symbol in enumerate(NSE_UNIVERSE, 1):
        print(f"[{i}/{len(NSE_UNIVERSE)}] {symbol.replace('.NS', '')}...", end=" ")
        stock = analyze_stock(symbol)
        if stock:
            results.append(stock)
            print(f"✅ {stock['score']} ({stock['data_source'][:1].upper()}) {stock['signal']} [{stock['trade_type']}]")
        else:
            print("❌")

    if not results:
        print("\n❌ No data available")
        return

    df = pd.DataFrame(results).sort_values('score', ascending=False)

    print("\n" + "=" * 100)
    print("🏆 TOP OPPORTUNITIES")
    print("=" * 100)
    print(df[['symbol', 'score', 'signal', 'trade_type', 'ltp', 'change_1d', 'rsi',
              'data_source', 'sentiment_score', 'risk_reward', 'confidence']].head(
        10).to_string(index=False))

    print("\n" + "=" * 100)
    print("📋 TOP 3 DETAILED REPORTS")
    print("=" * 100)
    for i in range(min(3, len(df))):
        print_detailed_report(df.iloc[i])

    print("\n" + "=" * 100)
    print("🔍 BACKTEST RESULTS FOR TOP 3")
    print("=" * 100)
    for i in range(min(3, len(df))):
        sym = df.iloc[i]['symbol'] + '.NS'
        bt_results = backtest_stock(sym)
        if bt_results:
            print_backtest_report(sym, bt_results)
        else:
            print(f"No backtest data for {sym}")

    print("\n" + "=" * 100)
    print("📊 SCAN SUMMARY")
    print("=" * 100)
    print(f"Total Stocks Analyzed: {len(df)}")
    print(f"Data Sources: yfinance={len(df[df['data_source'] == 'yfinance'])}, groww={len(df[df['data_source'] == 'groww'])}")
    print(f"Average Accuracy: {df['data_accuracy'].mean():.1f}%")
    print(f"Stocks with News: {len(df[df['news_count'] > 0])}")
    print(f"Average Volume Ratio: {df['volume_ratio'].mean():.2f}x")
    print("=" * 100)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    df.to_csv(f'nse_intraday_{timestamp}.csv', index=False)
    print(f"\n💾 Saved: nse_intraday_{timestamp}.csv")

    plot_results(df)

    return df


def plot_results(df):
    """Create comprehensive visualization charts."""
    fig = plt.figure(figsize=(18, 14))
    gs = fig.add_gridspec(3, 2, hspace=0.3, wspace=0.3)

    ax1 = fig.add_subplot(gs[0, :])
    top10 = df.head(10)
    colors = ['darkgreen' if s >= 80 else 'green' if s >= 60 else 'orange' if s >= 45 else 'red'
              for s in top10['score']]
    bars = ax1.barh(range(len(top10)), top10['score'], color=colors, alpha=0.8,
                    edgecolor='black', linewidth=1.5)

    for i, (bar, row) in enumerate(zip(bars, top10.itertuples())):
        width = bar.get_width()
        ax1.text(width + 2, bar.get_y() + bar.get_height() / 2,
                 f"{int(width)}", ha='left', va='center', fontsize=9)

    ax1.set_yticks(range(len(top10)))
    ax1.set_yticklabels(top10['symbol'])
    ax1.axvline(80, color='darkgreen', ls='--', alpha=0.5, label='Strong Buy')
    ax1.axvline(60, color='green', ls='--', alpha=0.5, label='Buy')
    ax1.axvline(45, color='orange', ls='--', alpha=0.5, label='Hold')
    ax1.set_xlabel('Conviction Score', fontsize=11, fontweight='bold')
    ax1.set_title('🏆 TOP 10 CONVICTION SCORES', fontsize=14, fontweight='bold')
    ax1.legend(loc='lower right')
    ax1.invert_yaxis()
    ax1.grid(axis='x', alpha=0.3)

    ax2 = fig.add_subplot(gs[1, 0])
    counts, bins, patches = ax2.hist(df['rsi'], bins=15, color='purple', alpha=0.7, edgecolor='black')
    for i, patch in enumerate(patches):
        if bins[i] < 30:
            patch.set_facecolor('green')
        elif bins[i] > 70:
            patch.set_facecolor('red')
    ax2.axvline(30, color='green', ls='--', lw=2, label='Oversold')
    ax2.axvline(70, color='red', ls='--', lw=2, label='Overbought')
    ax2.set_xlabel('RSI', fontsize=10, fontweight='bold')
    ax2.set_ylabel('Count', fontsize=10, fontweight='bold')
    ax2.set_title('📈 RSI DISTRIBUTION', fontsize=12, fontweight='bold')
    ax2.legend()
    ax2.grid(alpha=0.3)

    ax3 = fig.add_subplot(gs[1, 1])
    scatter = ax3.scatter(df['volume_ratio'], df['score'], c=df['score'],
                          cmap='RdYlGn', s=200, alpha=0.7, edgecolors='black', linewidth=1.5)
    for _, row in df.iterrows():
        ax3.annotate(row['symbol'], (row['volume_ratio'], row['score']),
                     fontsize=7, ha='center', va='bottom', fontweight='bold')
    ax3.axhline(60, color='green', ls='--', alpha=0.5, label='Buy')
    ax3.axvline(1.5, color='blue', ls='--', alpha=0.5, label='High Volume')
    ax3.set_xlabel('Volume Ratio', fontsize=10, fontweight='bold')
    ax3.set_ylabel('Score', fontsize=10, fontweight='bold')
    ax3.set_title('📊 VOLUME vs CONVICTION', fontsize=12, fontweight='bold')
    ax3.legend()
    ax3.grid(alpha=0.3)
    plt.colorbar(scatter, ax=ax3, label='Score')

    ax4 = fig.add_subplot(gs[2, 0])
    signals = df['signal'].value_counts()
    colors_pie = {'🚀 STRONG BUY': 'darkgreen', '✅ BUY': 'green',
                  '➡️ HOLD': 'orange', '⚠️ SELL': 'orangered', '❌ STRONG SELL': 'darkred'}
    pie_colors = [colors_pie.get(sig, 'gray') for sig in signals.index]
    wedges, texts, autotexts = ax4.pie(signals.values, labels=signals.index, autopct='%1.1f%%',
                                       startangle=90, colors=pie_colors)
    for autotext in autotexts:
        autotext.set_color('white')
        autotext.set_fontsize(10)
        autotext.set_fontweight('bold')
    ax4.set_title('🎯 SIGNAL DISTRIBUTION', fontsize=12, fontweight='bold')

    ax5 = fig.add_subplot(gs[2, 1])
    source_data = df['data_source'].value_counts()
    bars = ax5.bar(source_data.index, source_data.values, color=['#4CAF50', '#2196F3'],
                   alpha=0.8, edgecolor='black', linewidth=1.5)
    for bar in bars:
        height = bar.get_height()
        ax5.text(bar.get_x() + bar.get_width() / 2., height,
                 f'{int(height)}', ha='center', va='bottom', fontweight='bold')
    ax5.set_ylabel('Stock Count', fontsize=10, fontweight='bold')
    ax5.set_title('📡 DATA SOURCE USAGE', fontsize=12, fontweight='bold')
    ax5.grid(axis='y', alpha=0.3)

    plt.suptitle('NSE MULTI-SOURCE INTRADAY SCANNER - COMPREHENSIVE ANALYSIS',
                 fontsize=16, fontweight='bold', y=0.98)

    plt.tight_layout()
    plt.show()

    return df


if __name__ == "__main__":
    df = run_scanner()
