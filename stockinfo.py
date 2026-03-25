import yfinance as yf
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import warnings

warnings.filterwarnings('ignore')


def get_fundamentals(symbol):
    """Dynamic fundamentals for any ticker"""
    ticker = yf.Ticker(f"{symbol}.NS")
    info = ticker.info

    pe = info.get('trailingPE', 25)
    pb = info.get('priceToBook', 10)
    roe = info.get('returnOnEquity', 0) * 100 if info.get('returnOnEquity') else 0
    div_yield = info.get('dividendYield', 0) * 100 if info.get('dividendYield') else 0

    return {
        'PE': pe, 'PB': pb, 'ROE': roe, 'Div_Yield': div_yield, 'Sector_PE': 30
    }


def calculate_dynamic_sr(df):
    """🔧 DYNAMIC S/R for ANY ticker"""
    recent_df = df.tail(60)
    high = recent_df['High'].max()
    low = recent_df['Low'].min()
    close = recent_df['Close'].iloc[-1]

    pivot = (high + low + close) / 3
    resistance = round(pivot + (high - low) * 0.618, 0)
    support = round(pivot - (high - low) * 0.618, 0)

    return support, resistance


def calculate_entry_exit(df):
    """🎯 DYNAMIC ENTRY/EXIT"""
    current_price = df['Close'].iloc[-1]
    ema20 = df['EMA20'].iloc[-1]
    support, resistance = calculate_dynamic_sr(df)

    entry_long = round(max(ema20 * 0.995, support * 1.01), 0)
    target1 = round(resistance, 0)
    target2 = round(resistance * 1.04, 0)
    stop_loss = round(min(support * 0.985, ema20 * 0.97), 0)

    risk = current_price - stop_loss
    reward = target1 - current_price
    rr_ratio = round(reward / risk, 2) if risk > 0 else 0

    return {
        'Entry_Long': entry_long, 'Target1': target1, 'Target2': target2,
        'Stop_Loss': stop_loss, 'Risk_Reward': rr_ratio,
        'Support': support, 'Resistance': resistance
    }


def calculate_confidence_score(df, fundamentals, levels):
    """🎯 COMPREHENSIVE CONFIDENCE SCORE (0-100)"""
    current = df.iloc[-1]
    score = 0
    reasons = []

    # EMA Alignment (30 points)
    if current['EMA20'] > current['EMA50'] > current['EMA200']:
        score += 30
        reasons.append("✅ EMA Bull Stack")
    elif current['EMA20'] > current['EMA50']:
        score += 20
        reasons.append("📈 EMA20>EMA50")

    # Price Action (25 points)
    if current['Close'] > current['EMA20']:
        score += 15
        reasons.append("💰 Price>EMA20")
    if current['Close'] > levels['Support'] and current['Close'] < levels['Resistance'] * 1.02:
        score += 10
        reasons.append("🎯 S/R Zone")

    # Volume (15 points)
    vol_ma = df['Volume'].rolling(20).mean().iloc[-1]
    if current['Volume'] > vol_ma * 1.2:
        score += 15
        reasons.append("🔥 Volume Surge")
    elif current['Volume'] > vol_ma:
        score += 8
        reasons.append("📊 Volume OK")

    # MACD Momentum (15 points)
    if current['MACD'] > current['Signal_Line']:
        score += 15
        reasons.append("⚡ MACD Bullish")

    # RSI (10 points) - Simple calculation
    delta = df['Close'].diff()
    gain = delta.where(delta > 0, 0).rolling(14).mean().iloc[-1]
    loss = (-delta.where(delta < 0, 0)).rolling(14).mean().iloc[-1]
    rs = gain / loss if loss != 0 else 100
    rsi = 100 - (100 / (1 + rs))

    if 45 < rsi < 75:
        score += 10
        reasons.append(f"⚖️ RSI {rsi:.0f} Healthy")

    # Fundamentals (5 points)
    if fundamentals['PE'] < 40:
        score += 5
        reasons.append("💹 Fair Valuation")

    return min(100, score), reasons, round(rsi, 1)


def definitive_signals(df, confidence, fundamentals, levels):
    """🔥 FINAL BUY/SELL DECISION"""
    signals = {'BUY': 0, 'SELL': 0, 'Final': 'HOLD'}

    # Technical weight (70%)
    signals['BUY'] += confidence[0] * 0.7

    # Fundamental adjustment (30%)
    pe = fundamentals['PE']
    if pe < 30:
        signals['BUY'] += 15
    elif pe > 60:
        signals['SELL'] += 20

    if signals['BUY'] >= 65:
        signals['Final'] = '🟢 STRONG BUY'
    elif signals['BUY'] >= 50:
        signals['Final'] = '🟡 BUY ON DIP'
    elif signals['SELL'] >= 40:
        signals['Final'] = '🔴 SELL'

    return signals


def institutional_dashboard(symbol):
    ticker = yf.Ticker(f"{symbol}.NS")
    df = ticker.history(period="1y", interval="1d")

    if df.empty:
        print(f"No data for {symbol}")
        return

    print(f"📈 Analyzing {symbol}...")

    # ALL INDICATORS
    df['EMA20'] = df['Close'].ewm(span=20, adjust=False).mean()
    df['EMA50'] = df['Close'].ewm(span=50, adjust=False).mean()
    df['EMA200'] = df['Close'].ewm(span=200, adjust=False).mean()
    df['Volume_MA'] = df['Volume'].rolling(20).mean()

    # Bollinger Bands
    df['BB_Middle'] = df['Close'].rolling(20).mean()
    df['BB_Upper'] = df['BB_Middle'] + (df['Close'].rolling(20).std() * 2)
    df['BB_Lower'] = df['BB_Middle'] - (df['Close'].rolling(20).std() * 2)

    # MACD
    ema12 = df['Close'].ewm(span=12, adjust=False).mean()
    ema26 = df['Close'].ewm(span=26, adjust=False).mean()
    df['MACD'] = ema12 - ema26
    df['Signal_Line'] = df['MACD'].ewm(span=9, adjust=False).mean()

    # DYNAMIC ANALYSIS
    fundamentals = get_fundamentals(symbol)
    current_price = df['Close'].iloc[-1]
    levels = calculate_entry_exit(df)
    confidence_score, confidence_reasons, rsi = calculate_confidence_score(df, fundamentals, levels)
    signals = definitive_signals(df, (confidence_score,), fundamentals, levels)

    # MASTER DASHBOARD
    print(f"\n{'=' * 120}")
    print(f"🚀 {symbol} - COMPLETE DYNAMIC ANALYSIS + CONFIDENCE SCORE")
    print(f"{'=' * 120}")
    print(f"💰 Current: ₹{current_price:.1f}")

    print(f"\n📊 TECHNICALS:")
    print(
        f"   📈 EMAs: 20=₹{df['EMA20'].iloc[-1]:.0f} | 50=₹{df['EMA50'].iloc[-1]:.0f} | 200=₹{df['EMA200'].iloc[-1]:.0f}")
    print(f"   🛡️ DYNAMIC S/R: Support ₹{levels['Support']} | Resistance ₹{levels['Resistance']}")
    print(f"   📊 Volume: {df['Volume'].iloc[-1]:,.0f} vs MA {df['Volume_MA'].iloc[-1]:,.0f}")

    print(f"\n🎯 ENTRY/EXIT LEVELS:")
    print(f"   ✅ ENTRY LONG: ₹{levels['Entry_Long']}")
    print(f"   🎯 TARGET 1: ₹{levels['Target1']} (R:R {levels['Risk_Reward']})")
    print(f"   🎯 TARGET 2: ₹{levels['Target2']}")
    print(f"   🛑 STOP LOSS: ₹{levels['Stop_Loss']}")

    print(f"\n🎯 CONFIDENCE SCORE: {confidence_score}%")
    print(f"   Reasons: {', '.join(confidence_reasons[:3])}")  # Top 3 reasons

    print(f"\n💹 FUNDAMENTALS:")
    print(f"   📏 PE: {fundamentals['PE']:.1f}x | PB: {fundamentals['PB']:.1f}x | RSI: {rsi}")
    print(f"   💰 ROE: {fundamentals['ROE']:.0f}% | Div: {fundamentals['Div_Yield']:.1f}%")

    print(f"\n🚦 FINAL SIGNAL: {signals['Final']}")
    print(f"{'=' * 120}")

    # CHART - FULLY DYNAMIC
    fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(18, 14), sharex=True)

    ax1.plot(df.index, df['Close'], 'k-', lw=2.5, label='Price')
    ax1.plot(df.index, df['EMA20'], '#FF8C00', lw=2, label='EMA20')
    ax1.plot(df.index, df['EMA50'], '#FF0000', lw=2, label='EMA50')

    # ALL DYNAMIC LEVELS
    ax1.axhline(levels['Support'], color='#00FF00', ls='--', lw=2.5, alpha=0.9,
                label=f'Support ₹{levels["Support"]}')
    ax1.axhline(levels['Resistance'], color='#FF0000', ls='--', lw=2.5, alpha=0.9,
                label=f'Resistance ₹{levels["Resistance"]}')
    ax1.axhline(levels['Entry_Long'], color='lime', ls='-', lw=3, alpha=0.9,
                label=f'ENTRY ₹{levels["Entry_Long"]}')
    ax1.axhline(levels['Stop_Loss'], color='red', ls='-', lw=3, alpha=0.9,
                label=f'Stop ₹{levels["Stop_Loss"]}')

    ax1.set_title(
        f'{symbol} | {signals["Final"]} | Confidence {confidence_score}% | Entry ₹{levels["Entry_Long"]} | T1 ₹{levels["Target1"]}',
        fontsize=14, fontweight='bold')
    ax1.legend(loc='upper left')
    ax1.grid(True, alpha=0.3)

    colors = ['green' if c >= o else 'red' for c, o in zip(df['Close'], df['Open'])]
    ax2.bar(df.index, df['Volume'], color=colors, alpha=0.7)
    ax2.plot(df.index, df['Volume_MA'], 'purple', lw=1.5, label='Vol MA')
    ax2.set_ylabel('Volume')
    ax2.legend()
    ax2.grid(True, alpha=0.3)

    ax3.plot(df.index, df['MACD'], '#FF4444', label='MACD', lw=1.8)
    ax3.plot(df.index, df['Signal_Line'], '#4444FF', label='Signal', lw=1.8)
    ax3.bar(df.index, df['MACD'] - df['Signal_Line'], color='gray', alpha=0.4)
    ax3.axhline(0, color='black', ls='-', alpha=0.6)
    ax3.legend()
    ax3.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.show()


# Test with ANY ticker
if __name__ == "__main__":
    institutional_dashboard("MEESHO")
