import pandas as pd
import numpy as np
import yfinance as yf
import ta
import matplotlib.pyplot as plt
from datetime import datetime, timedelta
import warnings
import requests
from growwapi import GrowwAPI

warnings.filterwarnings('ignore')

# API CONFIGURATION
GROWW_KEY = "eyJraWQiOiJaTUtjVXciLCJhbGciOiJFUzI1NiJ9.eyJleHAiOjI1NTYwNzk1MDQsImlhdCI6MTc2NzY3OTUwNCwibmJmIjoxNzY3Njc5NTA0LCJzdWIiOiJ7XCJ0b2tlblJlZklkXCI6XCIyMDhiY2RjZi0zNjNkLTRhOWMtYjM2Yy04MzMwYzliYWI4NTJcIixcInZlbmRvckludGVncmF0aW9uS2V5XCI6XCJlMzFmZjIzYjA4NmI0MDZjODg3NGIyZjZkODQ5NTMxM1wiLFwidXNlckFjY291bnRJZFwiOlwiYjlkOTZmZDctMDU4MS00ZWZkLWI0OTYtY2JhODQ5N2JiMWIzXCIsXCJkZXZpY2VJZFwiOlwiZTAxODFmM2MtNGRkZS01MTExLThhYmYtZTZjMTA4NmNhNzNiXCIsXCJzZXNzaW9uSWRcIjpcImExZTFkODIyLTYwYzItNDk4Zi1iOWNjLTZkODI1OGVlYzdlOVwiLFwiYWRkaXRpb25hbERhdGFcIjpcIno1NC9NZzltdjE2WXdmb0gvS0EwYk93QWNzME53eVZMSlVoeGZnZ1kycmRSTkczdTlLa2pWZDNoWjU1ZStNZERhWXBOVi9UOUxIRmtQejFFQisybTdRPT1cIixcInJvbGVcIjpcImF1dGgtdG90cFwiLFwic291cmNlSXBBZGRyZXNzXCI6XCIxNjMuMTE2LjIxOS4zNCwxNzIuNjkuMTc5LjIwMCwzNS4yNDEuMjMuMTIzXCIsXCJ0d29GYUV4cGlyeVRzXCI6MjU1NjA3OTUwNDIwMH0iLCJpc3MiOiJhcGV4LWF1dGgtcHJvZC1hcHAifQ.JZ2s4gjK80tPFTqblVQVXS-oeFPougbBv4f9ygfU4l4D86yu91DcTpY1QjsvuHhZhhnHrXdZQVeQPkeykO23mQ"
GROWW_SECRET = "N_Kje-Ckf%aR-rx1&I(sOxP_MhW_(Xov"
FINNHUB_KEY = "d59bjapr01qnj71j1fa0"

SYMBOL_MAP = {
    'RELIANCE.NS': 'RELIANCE', 'TCS.NS': 'TCS', 'HDFCBANK.NS': 'HDFCBANK',
    'INFY.NS': 'INFY', 'HINDUNILVR.NS': 'HINDUNILVR', 'ICICIBANK.NS': 'ICICIBANK',
    'KOTAKBANK.NS': 'KOTAKBANK', 'SBIN.NS': 'SBIN', 'BHARTIARTL.NS': 'BHARTIARTL',
    'ASIANPAINT.NS': 'ASIANPAINT', 'LT.NS': 'LT', 'AXISBANK.NS': 'AXISBANK',
    'MARUTI.NS': 'MARUTI', 'SUNPHARMA.NS': 'SUNPHARMA', 'TITAN.NS': 'TITAN'
}

NSE_UNIVERSE = list(SYMBOL_MAP.keys())

# Initialize Groww API
groww_client = None
try:
    token = GrowwAPI.get_access_token(api_key=GROWW_KEY, secret=GROWW_SECRET)
    groww_client = GrowwAPI(token)
    print("✅ Groww API Connected")
except:
    print("⚠️ Groww API unavailable - using yfinance")


def download_data(symbol, period="5d", interval="5m"):
    """
    FIXED: Download 5 days of data (was 1 day)
    Reason: Need enough candles for 50-period SMA
    """
    for attempt in range(2):
        try:
            data = yf.download(symbol, period=period, interval=interval, progress=False)

            if isinstance(data.columns, pd.MultiIndex):
                data.columns = data.columns.get_level_values(0)

            required_cols = ['Open', 'High', 'Low', 'Close', 'Volume']
            if not all(col in data.columns for col in required_cols):
                continue

            data = data.copy()
            for col in data.columns:
                if data[col].ndim > 1:
                    data[col] = data[col].squeeze()

            if len(data) > 50:  # Ensure enough data
                return data
        except Exception as e:
            if attempt == 0:
                continue
    return pd.DataFrame()


def calculate_atr(hist, period=14):
    """
    NEW: Calculate Average True Range for dynamic stops
    Reason: Fixed 2% stops don't work for all volatility levels
    """
    try:
        high_low = hist['High'] - hist['Low']
        high_close = np.abs(hist['High'] - hist['Close'].shift())
        low_close = np.abs(hist['Low'] - hist['Close'].shift())

        ranges = pd.concat([high_low, high_close, low_close], axis=1)
        true_range = ranges.max(axis=1)
        atr = true_range.rolling(period).mean().iloc[-1]
        return float(atr)
    except:
        return 0


def get_session_change(hist, ltp):
    """
    NEW: Calculate today's session change (not daily change)
    Reason: For intraday, need CURRENT session move, not previous day
    """
    try:
        today = datetime.now().date()
        today_data = hist[hist.index.date == today]

        if len(today_data) > 0:
            session_open = float(today_data['Open'].iloc[0])
            session_change = ((ltp - session_open) / session_open) * 100
            return round(session_change, 2)
    except:
        pass
    return 0


def detect_candlestick_patterns(hist):
    """Detect major candlestick patterns."""
    patterns = []
    if len(hist) < 3:
        return patterns

    o = hist['Open'].values
    h = hist['High'].values
    l = hist['Low'].values
    c = hist['Close'].values

    for i in range(-3, 0):
        body = abs(c[i] - o[i])
        range_hl = h[i] - l[i]
        if range_hl == 0:
            continue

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

    return list(set(patterns))


def detect_chart_patterns(hist):
    """Detect major chart patterns."""
    patterns = []
    if len(hist) < 30:
        return patterns

    close = hist['Close'].values
    high = hist['High'].values
    low = hist['Low'].values

    recent_close = close[-30:]
    recent_high = high[-30:]
    recent_low = low[-30:]

    peaks = [(i, recent_high[i]) for i in range(1, len(recent_high) - 1)
             if recent_high[i] > recent_high[i - 1] and recent_high[i] > recent_high[i + 1]]

    if len(peaks) >= 2 and abs(peaks[-1][1] - peaks[-2][1]) < peaks[-1][1] * 0.02:
        patterns.append("Double Top (Bearish)")

    troughs = [(i, recent_low[i]) for i in range(1, len(recent_low) - 1)
               if recent_low[i] < recent_low[i - 1] and recent_low[i] < recent_low[i + 1]]

    if len(troughs) >= 2 and abs(troughs[-1][1] - troughs[-2][1]) < troughs[-1][1] * 0.02:
        patterns.append("Double Bottom (Bullish)")

    return patterns


def calculate_support_resistance(hist, ltp):
    """Calculate support and resistance levels."""
    try:
        recent = hist.tail(100)
        high = float(recent['High'].max())
        low = float(recent['Low'].min())
        close = float(recent['Close'].iloc[-1])

        pivot = (high + low + close) / 3
        r1 = (2 * pivot) - low
        r2 = pivot + (high - low)
        s1 = (2 * pivot) - high
        s2 = pivot - (high - low)

        nearest_support = max([s for s in [s1, s2, low] if s < ltp], default=s2)
        nearest_resistance = min([r for r in [r1, r2, high] if r > ltp], default=r2)

        return {
            'support': round(nearest_support, 2),
            'resistance': round(nearest_resistance, 2),
            'pivot': round(pivot, 2),
            'r1': round(r1, 2),
            'r2': round(r2, 2),
            's1': round(s1, 2),
            's2': round(s2, 2)
        }
    except:
        return {
            'support': ltp * 0.98,
            'resistance': ltp * 1.02,
            'pivot': ltp,
            'r1': ltp * 1.01,
            'r2': ltp * 1.02,
            's1': ltp * 0.99,
            's2': ltp * 0.98
        }


def analyze_stock(symbol, hist=None):
    """
    FIXED: Complete intraday analysis with all corrections
    """
    if hist is None:
        hist = download_data(symbol)

    if hist.empty or len(hist) < 60:
        return None

    close_series = hist['Close'].squeeze()
    volume_series = hist['Volume'].squeeze()
    high_series = hist['High'].squeeze()
    low_series = hist['Low'].squeeze()

    ltp = float(close_series.iloc[-1])

    # Price changes
    change_1d = float((close_series.iloc[-1] / close_series.iloc[-2] - 1) * 100) if len(close_series) > 1 else 0

    # FIXED: Get session change (today only)
    session_change = get_session_change(hist, ltp)

    # Volume
    avg_vol = float(volume_series.tail(20).mean())
    current_vol = float(volume_series.iloc[-1])
    vol_ratio = float(current_vol / avg_vol) if avg_vol > 0 else 1.0

    # ATR for dynamic stops
    atr = calculate_atr(hist)
    atr_pct = (atr / ltp * 100) if ltp > 0 else 0

    analysis = {
        'symbol': symbol.replace('.NS', ''),
        'ltp': round(ltp, 2),
        'change_1d': round(change_1d, 2),
        'session_change': session_change,
        'volume_ratio': round(vol_ratio, 2),
        'atr': round(atr, 2),
        'atr_pct': round(atr_pct, 2)
    }

    # Patterns
    analysis['candlestick_patterns'] = detect_candlestick_patterns(hist)
    analysis['chart_patterns'] = detect_chart_patterns(hist)

    # FIXED: RSI with 14-period (was 7)
    try:
        rsi_ind = ta.momentum.RSIIndicator(close_series, window=14)
        analysis['rsi'] = round(float(rsi_ind.rsi().iloc[-1]), 2)
    except:
        analysis['rsi'] = 50.0

    # MACD
    try:
        macd = ta.trend.MACD(close_series)
        analysis['macd'] = round(float(macd.macd().iloc[-1]), 3)
        analysis['macd_signal'] = round(float(macd.macd_signal().iloc[-1]), 3)
        analysis['macd_histogram'] = round(float(macd.macd_diff().iloc[-1]), 3)
    except:
        analysis.update({'macd': 0, 'macd_signal': 0, 'macd_histogram': 0})

    # Stochastic
    try:
        stoch = ta.momentum.StochasticOscillator(high_series, low_series, close_series)
        analysis['stoch'] = round(float(stoch.stoch().iloc[-1]), 2)
    except:
        analysis['stoch'] = 50.0

    # ADX
    try:
        adx = ta.trend.ADXIndicator(high_series, low_series, close_series)
        analysis['adx'] = round(float(adx.adx().iloc[-1]), 2)
    except:
        analysis['adx'] = 20.0

    # Moving Averages (now have enough data)
    analysis['sma_20'] = round(float(close_series.rolling(20).mean().iloc[-1]), 2)
    analysis['sma_50'] = round(float(close_series.rolling(50).mean().iloc[-1]), 2) if len(close_series) >= 50 else \
    analysis['sma_20']

    # Bollinger Bands
    try:
        bb = ta.volatility.BollingerBands(close_series)
        bb_upper = float(bb.bollinger_hband().iloc[-1])
        bb_lower = float(bb.bollinger_lband().iloc[-1])
        analysis['bb_upper'] = round(bb_upper, 2)
        analysis['bb_lower'] = round(bb_lower, 2)
        analysis['bb_position'] = round((ltp - bb_lower) / (bb_upper - bb_lower) * 100,
                                        1) if bb_upper > bb_lower else 50
    except:
        analysis['bb_position'] = 50.0

    # Support/Resistance
    sr = calculate_support_resistance(hist, ltp)
    analysis.update(sr)

    # ============================================
    # FIXED SCORING SYSTEM
    # ============================================
    score = 50

    # RSI (14-period is more reliable)
    if analysis['rsi'] < 30:
        score += 15
    elif analysis['rsi'] < 40:
        score += 10
    elif analysis['rsi'] > 70:
        score -= 15
    elif analysis['rsi'] > 65:
        score -= 10

    # MACD with histogram quality check
    if analysis['macd'] > analysis['macd_signal'] and analysis['macd_histogram'] > 0:
        score += 10  # Strong bullish
    elif analysis['macd'] > analysis['macd_signal'] and analysis['macd_histogram'] < 0:
        score += 3  # Weak bullish
    elif analysis['macd'] < analysis['macd_signal'] and analysis['macd_histogram'] < 0:
        score -= 10  # Strong bearish
    else:
        score -= 3  # Weak bearish

    # Stochastic
    if analysis['stoch'] < 20:
        score += 10
    elif analysis['stoch'] > 80:
        score -= 10

    # ADX (trend strength)
    if analysis['adx'] > 40:
        score += 10
    elif analysis['adx'] > 25:
        score += 6
    elif analysis['adx'] < 20:
        score -= 5

    # Trend alignment
    bull_trend = analysis['sma_20'] > analysis['sma_50']
    if ltp > analysis['sma_20']:
        score += 6
    else:
        score -= 6
    if ltp > analysis['sma_50']:
        score += 6
    else:
        score -= 6
    if bull_trend:
        score += 6
    else:
        score -= 6

    # Bollinger Bands
    if analysis['bb_position'] < 20:
        score += 10
    elif analysis['bb_position'] > 80:
        score -= 10

    # Volume
    if vol_ratio > 2.0:
        score += 10
    elif vol_ratio > 1.5:
        score += 7
    elif vol_ratio > 1.2:
        score += 4
    elif vol_ratio < 0.7:
        score -= 7

    # Patterns
    bullish_patterns = ['Hammer', 'Bullish', 'Double Bottom']
    bearish_patterns = ['Shooting', 'Bearish', 'Double Top']

    all_patterns = analysis['candlestick_patterns'] + analysis['chart_patterns']
    bullish_count = sum(1 for p in all_patterns if any(bp in p for bp in bullish_patterns))
    bearish_count = sum(1 for p in all_patterns if any(bp in p for bp in bearish_patterns))

    if bullish_count >= 2:
        score += 10  # Strong pattern confluence
    elif bullish_count == 1:
        score += 4

    if bearish_count >= 2:
        score -= 10
    elif bearish_count == 1:
        score -= 4

    analysis['score'] = max(0, min(100, round(score)))

    # ============================================
    # FIXED: Apply critical filters before assigning signal
    # ============================================
    if analysis['score'] >= 60:
        # Volume filter
        if vol_ratio < 1.2:
            analysis['score'] = min(analysis['score'], 59)

        # Trend filter
        if analysis['adx'] < 20:
            analysis['score'] = min(analysis['score'], 59)

        # Overbought filter
        if analysis['rsi'] > 70:
            analysis['score'] = min(analysis['score'], 59)

    # Signal assignment with RAISED thresholds
    if analysis['score'] >= 75:
        analysis['signal'] = '🚀 STRONG BUY'
    elif analysis['score'] >= 65:
        analysis['signal'] = '✅ BUY'
    elif analysis['score'] >= 45:
        analysis['signal'] = '➡️ HOLD'
    elif analysis['score'] >= 35:
        analysis['signal'] = '⚠️ SELL'
    else:
        analysis['signal'] = '❌ STRONG SELL'

    # ============================================
    # FIXED: Entry/Exit with ATR-based stops
    # ============================================
    support = analysis['support']
    resistance = analysis['resistance']

    if analysis['score'] >= 65:  # BUY
        analysis['entry'] = round(ltp, 2)
        analysis['stop_loss'] = round(ltp - (atr * 2), 2)  # 2x ATR
        analysis['target_1'] = round(ltp + (atr * 3), 2)  # 3x ATR
        analysis['target_2'] = round(resistance, 2)

        risk = analysis['entry'] - analysis['stop_loss']
        reward = analysis['target_1'] - analysis['entry']
        analysis['risk_reward'] = round(reward / risk, 2) if risk > 0 else 0

    elif analysis['score'] <= 40:  # SELL
        analysis['entry'] = round(ltp, 2)
        analysis['stop_loss'] = round(ltp + (atr * 2), 2)
        analysis['target_1'] = round(ltp - (atr * 3), 2)
        analysis['target_2'] = round(support, 2)

        risk = analysis['stop_loss'] - analysis['entry']
        reward = analysis['entry'] - analysis['target_1']
        analysis['risk_reward'] = round(reward / risk, 2) if risk > 0 else 0

    else:  # HOLD
        analysis['entry'] = ltp
        analysis['stop_loss'] = support
        analysis['target_1'] = resistance
        analysis['target_2'] = resistance
        analysis['risk_reward'] = 1.0

    # ============================================
    # FIXED: Proper intraday classification
    # ============================================
    today_candles = len(hist[hist.index.date == datetime.now().date()])

    intraday_setup = (
            abs(session_change) > 0.8 and  # Today's move
            vol_ratio >= 1.5 and  # High volume
            today_candles >= 10  # At least 50 min into session
    )

    strong_trend = bull_trend and analysis['adx'] > 25

    if analysis['signal'] in ['🚀 STRONG BUY', '✅ BUY']:
        if intraday_setup:
            analysis['trade_type'] = 'INTRADAY'
            analysis['timeframe'] = '1-3 hours'
        elif strong_trend and analysis['rsi'] < 60:
            analysis['trade_type'] = 'SWING'
            analysis['timeframe'] = '3-10 days'
        else:
            analysis['trade_type'] = 'POSITIONAL'
            analysis['timeframe'] = '2-4 weeks'
    else:
        analysis['trade_type'] = 'WAIT'
        analysis['timeframe'] = 'N/A'

    return analysis


def print_detailed_report(stock):
    """Print comprehensive analysis."""
    print("\n" + "=" * 100)
    print(f"📊 {stock['symbol']} - INTRADAY ANALYSIS (FIXED VERSION)")
    print("=" * 100)

    print(f"\n💰 PRICE: ₹{stock['ltp']:.2f}")
    print(f"📈 Session Change: {stock['session_change']:+.2f}% | 1D Change: {stock['change_1d']:+.2f}%")
    print(f"📊 Volume: {stock['volume_ratio']:.2f}x | ATR: ₹{stock['atr']:.2f} ({stock['atr_pct']:.2f}%)")

    print(f"\n🎯 SIGNAL: {stock['signal']} (Score: {stock['score']}/100)")
    print(f"⏰ Type: {stock['trade_type']} | Timeframe: {stock['timeframe']}")

    if stock['candlestick_patterns'] or stock['chart_patterns']:
        print(f"\n🕯️ PATTERNS:")
        for p in (stock['candlestick_patterns'] + stock['chart_patterns'])[:3]:
            print(f"   • {p}")

    print(f"\n💹 TRADE PLAN:")
    print(f"   Entry:  ₹{stock['entry']:.2f}")
    print(f"   Stop:   ₹{stock['stop_loss']:.2f} ({((stock['stop_loss'] - stock['ltp']) / stock['ltp'] * 100):+.1f}%)")
    print(f"   Target1: ₹{stock['target_1']:.2f} ({((stock['target_1'] - stock['ltp']) / stock['ltp'] * 100):+.1f}%)")
    print(f"   Target2: ₹{stock['target_2']:.2f} ({((stock['target_2'] - stock['ltp']) / stock['ltp'] * 100):+.1f}%)")
    print(f"   R:R = 1:{stock['risk_reward']:.2f}")

    print(f"\n🎚️ LEVELS: S:{stock['support']:.0f} | Pivot:{stock['pivot']:.0f} | R:{stock['resistance']:.0f}")
    print(
        f"📊 INDICATORS: RSI:{stock['rsi']:.1f} | MACD:{stock['macd']:.2f} | ADX:{stock['adx']:.1f} | Stoch:{stock['stoch']:.1f}")
    print("=" * 100)


def run_scanner():
    print("🚀 FIXED INTRADAY NSE SCANNER v8.0 (PRODUCTION)")
    print("=" * 100)
    print("✅ RSI 14-period | ✅ 5-day data | ✅ ATR stops | ✅ Session change")
    print("✅ Volume+ADX filters | ✅ Raised thresholds | ✅ Pattern confluence")
    print("=" * 100)

    results = []
    for i, symbol in enumerate(NSE_UNIVERSE, 1):
        print(f"[{i:2d}/{len(NSE_UNIVERSE)}] {symbol.replace('.NS', ''):<12}", end=" ")
        stock = analyze_stock(symbol)
        if stock:
            results.append(stock)
            print(f"✅ {stock['score']:3d} {stock['signal']:15s} [{stock['trade_type']}]")
        else:
            print("❌")

    if not results:
        print("\n❌ No data available")
        return

    df = pd.DataFrame(results).sort_values('score', ascending=False)

    print("\n" + "=" * 100)
    print("🏆 TOP INTRADAY OPPORTUNITIES")
    print("=" * 100)
    print(df[['symbol', 'score', 'signal', 'trade_type', 'session_change',
              'volume_ratio', 'rsi', 'adx', 'risk_reward']].head(10).to_string(index=False))

    print("\n" + "=" * 100)
    print("📋 TOP 3 DETAILED REPORTS")
    print("=" * 100)
    for i in range(min(3, len(df))):
        print_detailed_report(df.iloc[i])

    # Statistics
    print("\n" + "=" * 100)
    print("📊 SCAN STATISTICS")
    print("=" * 100)
    print(f"Total Analyzed: {len(df)}")
    print(f"Strong Buy: {len(df[df['score'] >= 75])}")
    print(f"Buy: {len(df[(df['score'] >= 65) & (df['score'] < 75)])}")
    print(f"Intraday Setups: {len(df[df['trade_type'] == 'INTRADAY'])}")
    print(f"Swing Setups: {len(df[df['trade_type'] == 'SWING'])}")
    print(f"Avg Score: {df['score'].mean():.1f}")
    print(f"Avg Volume: {df['volume_ratio'].mean():.2f}x")
    print(f"Avg R:R: 1:{df['risk_reward'].mean():.2f}")
    print("=" * 100)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    df.to_csv(f'nse_intraday_fixed_{timestamp}.csv', index=False)
    print(f"\n💾 Saved: nse_intraday_fixed_{timestamp}.csv")

    return df


if __name__ == "__main__":
    df = run_scanner()