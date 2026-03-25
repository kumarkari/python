import pandas as pd
import numpy as np
import yfinance as yf
import ta
import matplotlib.pyplot as plt
from datetime import datetime
import warnings

warnings.filterwarnings('ignore')

NSE_UNIVERSE = [
    'RELIANCE.NS', 'TCS.NS', 'HDFCBANK.NS', 'INFY.NS', 'HINDUNILVR.NS',
    'ICICIBANK.NS', 'KOTAKBANK.NS', 'SBIN.NS', 'BHARTIARTL.NS', 'ASIANPAINT.NS',
    'LT.NS', 'AXISBANK.NS', 'MARUTI.NS', 'SUNPHARMA.NS', 'TITAN.NS'
]


def download_data(symbol):
    try:
        data = yf.download(symbol, period="6mo", interval="1d", progress=False)

        # Fix MultiIndex columns issue
        if isinstance(data.columns, pd.MultiIndex):
            data.columns = data.columns.get_level_values(0)

        # Ensure we have the required columns
        required_cols = ['Open', 'High', 'Low', 'Close', 'Volume']
        if not all(col in data.columns for col in required_cols):
            return pd.DataFrame()

        # Flatten any remaining multi-level structure
        data = data.copy()
        for col in data.columns:
            if data[col].ndim > 1:
                data[col] = data[col].squeeze()

        return data if len(data) > 50 else pd.DataFrame()
    except Exception as e:
        print(f"Error downloading {symbol}: {e}")
        return pd.DataFrame()


def detect_candlestick_patterns(hist):
    """Detect major candlestick patterns."""
    patterns = []

    o = hist['Open'].values
    h = hist['High'].values
    l = hist['Low'].values
    c = hist['Close'].values

    if len(c) < 3:
        return patterns

    # Get last 3 candles
    for i in range(-3, 0):
        body = abs(c[i] - o[i])
        range_hl = h[i] - l[i]
        upper_shadow = h[i] - max(c[i], o[i])
        lower_shadow = min(c[i], o[i]) - l[i]

        # Doji
        if body < (range_hl * 0.1):
            patterns.append("Doji")

        # Hammer (bullish reversal)
        if body > 0 and lower_shadow > (body * 2) and upper_shadow < (body * 0.3) and c[i] > o[i]:
            patterns.append("Hammer (Bullish)")

        # Shooting Star (bearish reversal)
        if body > 0 and upper_shadow > (body * 2) and lower_shadow < (body * 0.3) and c[i] < o[i]:
            patterns.append("Shooting Star (Bearish)")

        # Engulfing patterns
        if i >= -2:
            prev_body = abs(c[i - 1] - o[i - 1])
            # Bullish Engulfing
            if c[i] > o[i] and c[i - 1] < o[i - 1] and body > prev_body * 1.2:
                patterns.append("Bullish Engulfing")
            # Bearish Engulfing
            if c[i] < o[i] and c[i - 1] > o[i - 1] and body > prev_body * 1.2:
                patterns.append("Bearish Engulfing")

    # Morning Star (3-candle bullish)
    if len(c) >= 3:
        if (c[-3] < o[-3] and  # First candle bearish
                abs(c[-2] - o[-2]) < abs(c[-3] - o[-3]) * 0.3 and  # Small middle
                c[-1] > o[-1] and c[-1] > (c[-3] + o[-3]) / 2):  # Third bullish
            patterns.append("Morning Star (Strong Bullish)")

    # Evening Star (3-candle bearish)
    if len(c) >= 3:
        if (c[-3] > o[-3] and  # First candle bullish
                abs(c[-2] - o[-2]) < abs(c[-3] - o[-3]) * 0.3 and  # Small middle
                c[-1] < o[-1] and c[-1] < (c[-3] + o[-3]) / 2):  # Third bearish
            patterns.append("Evening Star (Strong Bearish)")

    return list(set(patterns))  # Remove duplicates


def detect_chart_patterns(hist):
    """Detect major chart patterns."""
    patterns = []
    close = hist['Close'].values
    high = hist['High'].values
    low = hist['Low'].values

    if len(close) < 20:
        return patterns

    recent_close = close[-20:]
    recent_high = high[-20:]
    recent_low = low[-20:]

    # Head and Shoulders
    peaks = []
    for i in range(1, len(recent_high) - 1):
        if recent_high[i] > recent_high[i - 1] and recent_high[i] > recent_high[i + 1]:
            peaks.append((i, recent_high[i]))

    if len(peaks) >= 3:
        if peaks[1][1] > peaks[0][1] and peaks[1][1] > peaks[2][1]:
            patterns.append("Head & Shoulders (Bearish)")

    # Inverse Head and Shoulders
    troughs = []
    for i in range(1, len(recent_low) - 1):
        if recent_low[i] < recent_low[i - 1] and recent_low[i] < recent_low[i + 1]:
            troughs.append((i, recent_low[i]))

    if len(troughs) >= 3:
        if troughs[1][1] < troughs[0][1] and troughs[1][1] < troughs[2][1]:
            patterns.append("Inv Head & Shoulders (Bullish)")

    # Double Top
    if len(peaks) >= 2:
        if abs(peaks[-1][1] - peaks[-2][1]) < peaks[-1][1] * 0.02:
            patterns.append("Double Top (Bearish)")

    # Double Bottom
    if len(troughs) >= 2:
        if abs(troughs[-1][1] - troughs[-2][1]) < troughs[-1][1] * 0.02:
            patterns.append("Double Bottom (Bullish)")

    # Ascending Triangle (bullish)
    resistance_level = np.max(recent_high[-10:])
    lows_trend = np.polyfit(range(10), recent_low[-10:], 1)
    if lows_trend[0] > 0 and np.std(recent_high[-10:]) < resistance_level * 0.02:
        patterns.append("Ascending Triangle (Bullish)")

    # Descending Triangle (bearish)
    support_level = np.min(recent_low[-10:])
    highs_trend = np.polyfit(range(10), recent_high[-10:], 1)
    if highs_trend[0] < 0 and np.std(recent_low[-10:]) < support_level * 0.02:
        patterns.append("Descending Triangle (Bearish)")

    # Cup and Handle (bullish)
    if len(close) >= 40:
        left_peak = np.max(close[-40:-25])
        bottom = np.min(close[-30:-10])
        right_peak = np.max(close[-15:-5])
        handle_low = np.min(close[-5:])

        if (abs(left_peak - right_peak) < left_peak * 0.05 and
                bottom < left_peak * 0.85 and
                handle_low > bottom and handle_low < right_peak):
            patterns.append("Cup & Handle (Bullish)")

    # Flag Pattern (continuation)
    if len(close) >= 15:
        pole_start = close[-15]
        pole_end = close[-10]
        flag_trend = np.polyfit(range(5), close[-5:], 1)

        # Bullish Flag
        if pole_end > pole_start * 1.05 and flag_trend[0] < 0:
            patterns.append("Bullish Flag (Continuation)")
        # Bearish Flag
        if pole_end < pole_start * 0.95 and flag_trend[0] > 0:
            patterns.append("Bearish Flag (Continuation)")

    return patterns


def detect_additional_indicators(hist, close_series):
    """Detect additional technical confirmations."""
    confirmations = []

    # Ichimoku Cloud
    try:
        high_9 = hist['High'].rolling(9).max()
        low_9 = hist['Low'].rolling(9).min()
        tenkan = (high_9 + low_9) / 2

        high_26 = hist['High'].rolling(26).max()
        low_26 = hist['Low'].rolling(26).min()
        kijun = (high_26 + low_26) / 2

        if float(tenkan.iloc[-1]) > float(kijun.iloc[-1]):
            confirmations.append("Ichimoku: Bullish (Tenkan > Kijun)")
        else:
            confirmations.append("Ichimoku: Bearish (Tenkan < Kijun)")
    except:
        pass

    # Parabolic SAR
    try:
        psar = ta.trend.PSARIndicator(hist['High'], hist['Low'], hist['Close'])
        psar_val = float(psar.psar().iloc[-1])
        close_val = float(close_series.iloc[-1])

        if close_val > psar_val:
            confirmations.append("PSAR: Bullish (Price > SAR)")
        else:
            confirmations.append("PSAR: Bearish (Price < SAR)")
    except:
        pass

    # OBV (On Balance Volume)
    try:
        obv = ta.volume.OnBalanceVolumeIndicator(hist['Close'], hist['Volume'])
        obv_values = obv.on_balance_volume()
        obv_trend = float(obv_values.iloc[-1]) - float(obv_values.iloc[-10])

        if obv_trend > 0:
            confirmations.append("OBV: Accumulation (Bullish)")
        else:
            confirmations.append("OBV: Distribution (Bearish)")
    except:
        pass

    # CMF (Chaikin Money Flow)
    try:
        cmf = ta.volume.ChaikinMoneyFlowIndicator(hist['High'], hist['Low'],
                                                  hist['Close'], hist['Volume'])
        cmf_val = float(cmf.chaikin_money_flow().iloc[-1])

        if cmf_val > 0.05:
            confirmations.append("CMF: Strong Buying Pressure")
        elif cmf_val < -0.05:
            confirmations.append("CMF: Strong Selling Pressure")
    except:
        pass

    # MFI (Money Flow Index)
    try:
        mfi = ta.volume.MFIIndicator(hist['High'], hist['Low'],
                                     hist['Close'], hist['Volume'])
        mfi_val = float(mfi.money_flow_index().iloc[-1])

        if mfi_val < 20:
            confirmations.append("MFI: Oversold (<20)")
        elif mfi_val > 80:
            confirmations.append("MFI: Overbought (>80)")
    except:
        pass

    # ATR (Average True Range) - Volatility
    try:
        atr = ta.volatility.AverageTrueRange(hist['High'], hist['Low'], hist['Close'])
        atr_val = float(atr.average_true_range().iloc[-1])
        atr_pct = (atr_val / float(close_series.iloc[-1])) * 100

        if atr_pct > 3:
            confirmations.append(f"ATR: High Volatility ({atr_pct:.1f}%)")
        elif atr_pct < 1:
            confirmations.append(f"ATR: Low Volatility ({atr_pct:.1f}%)")
    except:
        pass

    # CCI (Commodity Channel Index)
    try:
        cci = ta.trend.CCIIndicator(hist['High'], hist['Low'], hist['Close'])
        cci_val = float(cci.cci().iloc[-1])

        if cci_val > 100:
            confirmations.append("CCI: Overbought (>100)")
        elif cci_val < -100:
            confirmations.append("CCI: Oversold (<-100)")
    except:
        pass

    # Williams %R
    try:
        wr = ta.momentum.WilliamsRIndicator(hist['High'], hist['Low'], hist['Close'])
        wr_val = float(wr.williams_r().iloc[-1])

        if wr_val > -20:
            confirmations.append("Williams %R: Overbought")
        elif wr_val < -80:
            confirmations.append("Williams %R: Oversold")
    except:
        pass

    return confirmations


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


def analyze_stock(symbol):
    """Complete technical analysis with patterns."""
    hist = download_data(symbol)
    if hist.empty:
        return None

    # Ensure series are 1-dimensional
    close_series = hist['Close'].squeeze()
    volume_series = hist['Volume'].squeeze()
    high_series = hist['High'].squeeze()
    low_series = hist['Low'].squeeze()

    ltp = float(close_series.iloc[-1])

    # Price changes
    change_1d = float((close_series.iloc[-1] / close_series.iloc[-2] - 1) * 100) if len(close_series) > 1 else 0
    change_5d = float((close_series.iloc[-1] / close_series.iloc[-6] - 1) * 100) if len(close_series) > 5 else 0

    # Volume
    avg_vol = float(volume_series.tail(20).mean())
    vol_ratio = float(volume_series.iloc[-1] / avg_vol) if avg_vol > 0 else 1.0

    analysis = {
        'symbol': symbol.replace('.NS', ''),
        'ltp': round(ltp, 2),
        'change_1d': round(change_1d, 2),
        'change_5d': round(change_5d, 2),
        'volume_ratio': round(vol_ratio, 2)
    }

    # Detect Patterns
    analysis['candlestick_patterns'] = detect_candlestick_patterns(hist)
    analysis['chart_patterns'] = detect_chart_patterns(hist)
    analysis['additional_confirmations'] = detect_additional_indicators(hist, close_series)

    # RSI (14)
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

    # Moving Averages
    analysis['sma_20'] = round(float(close_series.rolling(20).mean().iloc[-1]), 2)
    analysis['sma_50'] = round(float(close_series.rolling(50).mean().iloc[-1]), 2)
    analysis['ema_12'] = round(float(close_series.ewm(span=12).mean().iloc[-1]), 2)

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
        analysis['bb_upper'] = analysis['bb_lower'] = ltp
        analysis['bb_position'] = 50.0

    # Support/Resistance
    sr = calculate_support_resistance(hist, ltp)
    analysis.update(sr)

    # Scoring
    score = 50

    # RSI Score
    if analysis['rsi'] < 30:
        score += 15
    elif analysis['rsi'] < 40:
        score += 10
    elif analysis['rsi'] > 70:
        score -= 15
    elif analysis['rsi'] > 60:
        score -= 10

    # MACD Score
    if analysis['macd'] > analysis['macd_signal']:
        score += 8
    else:
        score -= 8
    if analysis['macd_histogram'] > 0:
        score += 2
    else:
        score -= 2

    # Stochastic Score
    if analysis['stoch'] < 20:
        score += 10
    elif analysis['stoch'] < 30:
        score += 7
    elif analysis['stoch'] > 80:
        score -= 10
    elif analysis['stoch'] > 70:
        score -= 7

    # ADX Score
    if analysis['adx'] > 40:
        score += 10
    elif analysis['adx'] > 25:
        score += 7
    elif analysis['adx'] > 20:
        score += 4

    # MA Score
    if ltp > analysis['sma_20']:
        score += 5
    else:
        score -= 5
    if ltp > analysis['sma_50']:
        score += 5
    else:
        score -= 5
    if analysis['sma_20'] > analysis['sma_50']:
        score += 5
    else:
        score -= 5

    # BB Score
    if analysis['bb_position'] < 20:
        score += 10
    elif analysis['bb_position'] < 30:
        score += 7
    elif analysis['bb_position'] > 80:
        score -= 10
    elif analysis['bb_position'] > 70:
        score -= 7

    # Volume Score
    if vol_ratio > 2.0:
        score += 10
    elif vol_ratio > 1.5:
        score += 7
    elif vol_ratio > 1.2:
        score += 4
    elif vol_ratio < 0.5:
        score -= 7

    # Pattern Score
    bullish_patterns = ['Hammer', 'Bullish Engulfing', 'Morning Star', 'Inv Head',
                        'Double Bottom', 'Ascending', 'Cup & Handle', 'Bullish Flag']
    bearish_patterns = ['Shooting Star', 'Bearish Engulfing', 'Evening Star',
                        'Head & Shoulders', 'Double Top', 'Descending', 'Bearish Flag']

    all_patterns = analysis['candlestick_patterns'] + analysis['chart_patterns']
    for pattern in all_patterns:
        if any(bp in pattern for bp in bullish_patterns):
            score += 5
        elif any(bp in pattern for bp in bearish_patterns):
            score -= 5

    analysis['score'] = max(0, min(100, round(score)))

    # Signal
    if analysis['score'] >= 75:
        analysis['signal'] = '🚀 STRONG BUY'
    elif analysis['score'] >= 60:
        analysis['signal'] = '✅ BUY'
    elif analysis['score'] >= 45:
        analysis['signal'] = '➡️ HOLD'
    elif analysis['score'] >= 30:
        analysis['signal'] = '⚠️ SELL'
    else:
        analysis['signal'] = '❌ STRONG SELL'

    # Entry/Exit
    support, resistance = analysis['support'], analysis['resistance']

    if analysis['score'] >= 60:
        analysis['entry'] = round(ltp, 2)
        analysis['stop_loss'] = round(support * 0.98, 2)
        analysis['target_1'] = round(resistance * 0.95, 2)
        analysis['target_2'] = round(resistance, 2)
    elif analysis['score'] <= 40:
        analysis['entry'] = round(ltp, 2)
        analysis['stop_loss'] = round(resistance * 1.02, 2)
        analysis['target_1'] = round(support * 1.05, 2)
        analysis['target_2'] = round(support, 2)
    else:
        analysis['entry'] = ltp
        analysis['stop_loss'] = support
        analysis['target_1'] = resistance
        analysis['target_2'] = resistance

    analysis['risk_reward'] = round((analysis['target_1'] - analysis['entry']) /
                                    (analysis['entry'] - analysis['stop_loss']), 2) if analysis['entry'] != analysis[
        'stop_loss'] else 0

    # Generate Reasons
    reasons = []
    red_flags = []

    # Pattern analysis
    for pattern in analysis['candlestick_patterns']:
        if any(bp in pattern for bp in ['Hammer', 'Bullish', 'Morning']):
            reasons.append(f"🕯️ {pattern} detected")
        else:
            red_flags.append(f"🕯️ {pattern} detected")

    for pattern in analysis['chart_patterns']:
        if any(bp in pattern for bp in ['Inv Head', 'Double Bottom', 'Ascending', 'Cup', 'Bullish']):
            reasons.append(f"📊 {pattern} detected")
        else:
            red_flags.append(f"📊 {pattern} detected")

    # Additional confirmations
    for conf in analysis['additional_confirmations']:
        if 'Bullish' in conf or 'Accumulation' in conf or 'Oversold' in conf:
            reasons.append(f"✅ {conf}")
        elif 'Bearish' in conf or 'Distribution' in conf or 'Overbought' in conf:
            red_flags.append(f"⚠️ {conf}")

    if analysis['rsi'] < 30:
        reasons.append(f"RSI {analysis['rsi']:.1f} OVERSOLD - Strong reversal potential")
    elif analysis['rsi'] > 70:
        red_flags.append(f"RSI {analysis['rsi']:.1f} OVERBOUGHT - Correction risk")

    if analysis['macd'] > analysis['macd_signal']:
        reasons.append("MACD Bullish crossover - Uptrend confirmed")
    else:
        red_flags.append("MACD Bearish - Downtrend active")

    if ltp > analysis['sma_20'] > analysis['sma_50']:
        reasons.append("Price above SMA20 & SMA50 - Strong uptrend")
    elif ltp < analysis['sma_20'] < analysis['sma_50']:
        red_flags.append("Price below SMAs - Downtrend")

    if analysis['adx'] > 25:
        reasons.append(f"ADX {analysis['adx']:.1f} - STRONG trend")
    else:
        red_flags.append(f"ADX {analysis['adx']:.1f} - WEAK trend")

    if vol_ratio > 1.5:
        reasons.append(f"Volume SPIKE {vol_ratio:.1f}x - Strong interest")
    elif vol_ratio < 0.7:
        red_flags.append(f"LOW volume {vol_ratio:.1f}x - Weak participation")

    analysis['reasons'] = reasons
    analysis['red_flags'] = red_flags

    return analysis


def print_detailed_report(stock):
    """Print comprehensive analysis."""
    print("\n" + "=" * 100)
    print(f"📊 {stock['symbol']} - DETAILED ANALYSIS REPORT")
    print("=" * 100)

    print(f"\n💰 CURRENT PRICE: ₹{stock['ltp']:.2f}")
    print(f"📈 Changes: 1D: {stock['change_1d']:+.2f}% | 5D: {stock['change_5d']:+.2f}%")
    print(f"📊 Volume: {stock['volume_ratio']:.2f}x average")

    print(f"\n🎯 SIGNAL: {stock['signal']} (CONVICTION SCORE: {stock['score']}/100)")

    # Patterns
    if stock['candlestick_patterns']:
        print(f"\n🕯️ CANDLESTICK PATTERNS:")
        for p in stock['candlestick_patterns']:
            print(f"   • {p}")

    if stock['chart_patterns']:
        print(f"\n📊 CHART PATTERNS:")
        for p in stock['chart_patterns']:
            print(f"   • {p}")

    if stock['additional_confirmations']:
        print(f"\n✅ ADDITIONAL CONFIRMATIONS:")
        for c in stock['additional_confirmations']:
            print(f"   • {c}")

    print(f"\n💹 TRADING LEVELS:")
    print(f"   Entry:     ₹{stock['entry']:.2f}")
    print(
        f"   Stop Loss: ₹{stock['stop_loss']:.2f} ({((stock['stop_loss'] - stock['ltp']) / stock['ltp'] * 100):+.2f}%)")
    print(f"   Target 1:  ₹{stock['target_1']:.2f} ({((stock['target_1'] - stock['ltp']) / stock['ltp'] * 100):+.2f}%)")
    print(f"   Target 2:  ₹{stock['target_2']:.2f} ({((stock['target_2'] - stock['ltp']) / stock['ltp'] * 100):+.2f}%)")
    print(f"   R:R Ratio: 1:{stock['risk_reward']:.2f}")

    print(f"\n🎚️ SUPPORT & RESISTANCE:")
    print(
        f"   R2: ₹{stock['r2']:.2f} | R1: ₹{stock['r1']:.2f} | Pivot: ₹{stock['pivot']:.2f} | S1: ₹{stock['s1']:.2f} | S2: ₹{stock['s2']:.2f}")

    print(f"\n📊 TECHNICAL INDICATORS:")
    print(f"   RSI: {stock['rsi']:.2f} | MACD: {stock['macd']:.3f} vs {stock['macd_signal']:.3f}")
    print(f"   Stoch: {stock['stoch']:.2f} | ADX: {stock['adx']:.2f} | BB Position: {stock['bb_position']:.1f}%")

    print(f"\n✅ REASONS TO TRADE:")
    for r in stock['reasons'][:5]:
        print(f"   • {r}")

    if stock['red_flags']:
        print(f"\n⚠️ RED FLAGS:")
        for f in stock['red_flags'][:5]:
            print(f"   • {f}")

    print("=" * 100)


def run_scanner():
    print("🚀 ADVANCED NSE PATTERN SCANNER v5.0")
    print("=" * 100)
    print("📊 20+ Indicators | Candlestick & Chart Patterns | Entry/Exit Levels")
    print("=" * 100)

    results = []
    for i, symbol in enumerate(NSE_UNIVERSE, 1):
        print(f"[{i}/{len(NSE_UNIVERSE)}] Analyzing {symbol.replace('.NS', '')}...", end=" ")
        stock = analyze_stock(symbol)
        if stock:
            results.append(stock)
            print(f"✅ Score: {stock['score']}/100 {stock['signal']}")
        else:
            print("❌ Failed")

    if not results:
        print("\n❌ No data. Try during market hours.")
        return

    df = pd.DataFrame(results).sort_values('score', ascending=False)

    # Summary
    print("\n" + "=" * 100)
    print("🏆 TOP OPPORTUNITIES")
    print("=" * 100)
    print(df[['symbol', 'score', 'signal', 'ltp', 'change_1d', 'rsi', 'volume_ratio']].head(10).to_string(index=False))

    # Top 3 Reports
    print("\n" + "=" * 100)
    print("📋 TOP 3 DETAILED REPORTS")
    print("=" * 100)
    for i in range(min(3, len(df))):
        print_detailed_report(df.iloc[i])

    # Export
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    df.to_csv(f'nse_patterns_{timestamp}.csv', index=False)
    print(f"\n💾 Full report: nse_patterns_{timestamp}.csv")

    # Visualizations
    plot_results(df)
    return df


def plot_results(df):
    fig = plt.figure(figsize=(18, 14))
    gs = fig.add_gridspec(3, 2, hspace=0.3, wspace=0.3)

    # 1. Top 10 Scores with Ticker Names
    ax1 = fig.add_subplot(gs[0, :])
    top10 = df.head(10)
    colors = ['darkgreen' if s >= 75 else 'green' if s >= 60 else 'orange' if s >= 45 else 'red' for s in
              top10['score']]
    bars = ax1.barh(range(len(top10)), top10['score'], color=colors, alpha=0.8, edgecolor='black', linewidth=1.5)

    # Add ticker names on bars
    for i, (bar, row) in enumerate(zip(bars, top10.itertuples())):
        width = bar.get_width()
        ax1.text(width - 3, bar.get_y() + bar.get_height() / 2,
                 f"{row.symbol}", ha='right', va='center', fontsize=10,
                 fontweight='bold', color='white')
        ax1.text(width + 2, bar.get_y() + bar.get_height() / 2,
                 f"{int(width)}", ha='left', va='center', fontsize=9)

    ax1.set_yticks(range(len(top10)))
    ax1.set_yticklabels([f"#{i + 1}" for i in range(len(top10))])
    ax1.axvline(75, color='darkgreen', ls='--', alpha=0.5, label='Strong Buy (75)')
    ax1.axvline(60, color='green', ls='--', alpha=0.5, label='Buy (60)')
    ax1.axvline(45, color='orange', ls='--', alpha=0.5, label='Hold (45)')
    ax1.set_xlabel('Conviction Score', fontsize=11, fontweight='bold')
    ax1.set_title('🏆 TOP 10 CONVICTION SCORES', fontsize=14, fontweight='bold', pad=15)
    ax1.legend(loc='lower right', fontsize=9)
    ax1.invert_yaxis()
    ax1.grid(axis='x', alpha=0.3)

    # 2. RSI Distribution
    ax2 = fig.add_subplot(gs[1, 0])
    counts, bins, patches = ax2.hist(df['rsi'], bins=20, color='purple', alpha=0.7, edgecolor='black')
    for i, patch in enumerate(patches):
        if bins[i] < 30:
            patch.set_facecolor('green')
        elif bins[i] > 70:
            patch.set_facecolor('red')
    ax2.axvline(30, color='green', ls='--', lw=2, label='Oversold (<30)')
    ax2.axvline(70, color='red', ls='--', lw=2, label='Overbought (>70)')
    ax2.axvline(50, color='gray', ls='-', lw=1, alpha=0.5, label='Neutral (50)')
    ax2.set_xlabel('RSI Value', fontsize=10, fontweight='bold')
    ax2.set_ylabel('Number of Stocks', fontsize=10, fontweight='bold')
    ax2.set_title('📈 RSI DISTRIBUTION', fontsize=12, fontweight='bold')
    ax2.legend(fontsize=8)
    ax2.grid(alpha=0.3)

    # 3. Volume vs Score Scatter
    ax3 = fig.add_subplot(gs[1, 1])
    scatter = ax3.scatter(df['volume_ratio'], df['score'], c=df['score'],
                          cmap='RdYlGn', s=200, alpha=0.7, edgecolors='black', linewidth=1.5)

    # Add ticker labels
    for _, row in df.iterrows():
        ax3.annotate(row['symbol'], (row['volume_ratio'], row['score']),
                     fontsize=7, ha='center', va='bottom', fontweight='bold')

    ax3.axhline(60, color='green', ls='--', alpha=0.5, label='Buy Threshold')
    ax3.axvline(1.5, color='blue', ls='--', alpha=0.5, label='High Volume')
    ax3.set_xlabel('Volume Ratio (vs 20-day avg)', fontsize=10, fontweight='bold')
    ax3.set_ylabel('Conviction Score', fontsize=10, fontweight='bold')
    ax3.set_title('📊 VOLUME vs CONVICTION', fontsize=12, fontweight='bold')
    ax3.legend(fontsize=8)
    ax3.grid(alpha=0.3)
    cbar = plt.colorbar(scatter, ax=ax3, label='Score')

    # 4. Signal Distribution Pie
    ax4 = fig.add_subplot(gs[2, 0])
    signals = df['signal'].value_counts()
    colors_pie = {'🚀 STRONG BUY': 'darkgreen', '✅ BUY': 'green',
                  '➡️ HOLD': 'orange', '⚠️ SELL': 'orangered', '❌ STRONG SELL': 'darkred'}
    pie_colors = [colors_pie.get(sig, 'gray') for sig in signals.index]
    wedges, texts, autotexts = ax4.pie(signals.values, labels=signals.index, autopct='%1.1f%%',
                                       startangle=90, colors=pie_colors, textprops={'fontweight': 'bold'})
    for autotext in autotexts:
        autotext.set_color('white')
        autotext.set_fontsize(10)
    ax4.set_title('🎯 SIGNAL DISTRIBUTION', fontsize=12, fontweight='bold', pad=15)

    # 5. Pattern Detection Summary
    ax5 = fig.add_subplot(gs[2, 1])
    pattern_counts = {'Bullish Candle': 0, 'Bearish Candle': 0,
                      'Bullish Chart': 0, 'Bearish Chart': 0}

    bullish_candle = ['Hammer', 'Bullish Engulfing', 'Morning Star']
    bearish_candle = ['Shooting Star', 'Bearish Engulfing', 'Evening Star']
    bullish_chart = ['Inv Head', 'Double Bottom', 'Ascending', 'Cup', 'Bullish Flag']
    bearish_chart = ['Head & Shoulders', 'Double Top', 'Descending', 'Bearish Flag']

    for _, row in df.iterrows():
        for p in row['candlestick_patterns']:
            if any(bc in p for bc in bullish_candle):
                pattern_counts['Bullish Candle'] += 1
            elif any(bc in p for bc in bearish_candle):
                pattern_counts['Bearish Candle'] += 1

        for p in row['chart_patterns']:
            if any(bc in p for bc in bullish_chart):
                pattern_counts['Bullish Chart'] += 1
            elif any(bc in p for bc in bearish_chart):
                pattern_counts['Bearish Chart'] += 1

    categories = list(pattern_counts.keys())
    values = list(pattern_counts.values())
    bar_colors = ['darkgreen', 'darkred', 'limegreen', 'orangered']

    bars = ax5.bar(categories, values, color=bar_colors, alpha=0.8, edgecolor='black', linewidth=1.5)
    for bar in bars:
        height = bar.get_height()
        ax5.text(bar.get_x() + bar.get_width() / 2., height,
                 f'{int(height)}', ha='center', va='bottom', fontweight='bold', fontsize=10)

    ax5.set_ylabel('Pattern Count', fontsize=10, fontweight='bold')
    ax5.set_title('🕯️ PATTERN DETECTION SUMMARY', fontsize=12, fontweight='bold', pad=15)
    ax5.set_xticklabels(categories, rotation=15, ha='right', fontsize=9)
    ax5.grid(axis='y', alpha=0.3)

    plt.suptitle('NSE ADVANCED PATTERN SCANNER - COMPREHENSIVE ANALYSIS',
                 fontsize=16, fontweight='bold', y=0.98)

    plt.tight_layout()
    plt.show()


if __name__ == "__main__":
    df = run_scanner()