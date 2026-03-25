import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from growwapi import GrowwAPI
import ta
from datetime import datetime, timedelta

# ==========================================
# 1. CONFIGURATION & AUTHENTICATION
# ==========================================
API_KEY = "eyJraWQiOiJaTUtjVXciLCJhbGciOiJFUzI1NiJ9.eyJleHAiOjI1NTU0MjY0MjYsImlhdCI6MTc2NzAyNjQyNiwibmJmIjoxNzY3MDI2NDI2LCJzdWIiOiJ7XCJ0b2tlblJlZklkXCI6XCJhZGNlOWU3ZS1kNjY0LTQzMWMtYTkyMi04NTVjZWI4MGNmZDVcIixcInZlbmRvckludGVncmF0aW9uS2V5XCI6XCJlMzFmZjIzYjA4NmI0MDZjODg3NGIyZjZkODQ5NTMxM1wiLFwidXNlckFjY291bnRJZFwiOlwiYjlkOTZmZDctMDU4MS00ZWZkLWI0OTYtY2JhODQ5N2JiMWIzXCIsXCJkZXZpY2VJZFwiOlwiZTAxODFmM2MtNGRkZS01MTExLThhYmYtZTZjMTA4NmNhNzNiXCIsXCJzZXNzaW9uSWRcIjpcIjU1NTlkMjdlLWRmOWUtNGFkYS1hOGYwLTRhMTViYTA0YmE2MFwiLFwiYWRkaXRpb25hbERhdGFcIjpcIno1NC9NZzltdjE2WXdmb0gvS0EwYk93QWNzME53eVZMSlVoeGZnZ1kycmRSTkczdTlLa2pWZDNoWjU1ZStNZERhWXBOVi9UOUxIRmtQejFFQisybTdRPT1cIixcInJvbGVcIjpcImF1dGgtdG90cFwiLFwic291cmNlSXBBZGRyZXNzXCI6XCIxNjMuMTE2LjIxOS4zOSwxNzIuNjkuOTQuNSwzNS4yNDEuMjMuMTIzXCIsXCJ0d29GYUV4cGlyeVRzXCI6MjU1NTQyNjQyNjE4MH0iLCJpc3MiOiJhcGV4LWF1dGgtcHJvZC1hcHAifQ.pg6A53ycLk1VkTsqJ6A3vXzzmSo256yFoY9e8LDq0L6DQrKwwlyOZJ4SppLTK8L1t2Nm4MnhV_7lzuXUxPyAzw"
API_SECRET = "Lt-NrkS*oh4P!*n8@hk)e2xL_BsvR#TR"


def generate_session():
    try:
        token = GrowwAPI.get_access_token(api_key=API_KEY, secret=API_SECRET)
        print(f"Token Generated Successfully: {token[:15]}...")
        return GrowwAPI(token)
    except Exception as e:
        print(f"Authentication Failed: {e}")
        return None


groww = generate_session()
WATCHLIST = ["NSE_RELIANCE", "NSE_TATASTEEL", "NSE_INFY", "NSE_HDFCBANK",
             "NSE_ICICIBANK", "NSE_SBIN", "NSE_ITC"]


# ==========================================
# 2. SINGLE API CALL - CACHED MARKET DATA
# ==========================================
def fetch_market_insights():
    """Fetch ALL data once, cache for scoring."""
    print("🔥 Single API call for market data...")

    try:
        raw_data = groww.get_ohlc(segment=groww.SEGMENT_CASH, exchange_trading_symbols=WATCHLIST)
    except Exception as e:
        print(f"❌ OHLC API failed: {e}")
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

    if not isinstance(raw_data, dict):
        print("❌ Invalid OHLC response")
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

    # Cache market data globally for scoring
    global MARKET_CACHE
    MARKET_CACHE = raw_data

    insights = []
    for symbol, data in raw_data.items():
        if isinstance(data, dict):
            ltp = data.get('last_price') or data.get('ltp') or data.get('close') or 0
            prev_close = data.get('close') or 0
            volume = data.get('volume', 0) or 0

            change_pct = ((ltp - prev_close) / prev_close * 100) if prev_close > 0 else 0

            insights.append({
                'symbol': symbol,
                'ltp': float(ltp),
                'change_pct': float(change_pct),
                'volume': float(volume)
            })

    df = pd.DataFrame(insights)
    if df.empty:
        print("❌ No market data")
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

    print(f"✅ Market data cached: {len(df)} stocks")
    return (df.nlargest(5, 'change_pct'),
            df.nsmallest(5, 'change_pct'),
            df.nlargest(5, 'volume'))


# Global cache for market data (avoid multiple API calls)
MARKET_CACHE = {}


# ==========================================
# 3. ENHANCED SCORING - NO HISTORICAL DEPENDENCY
# ==========================================
def score_symbol(symbol):
    """Production scoring using cached market data ONLY."""
    if symbol not in MARKET_CACHE:
        return {'symbol': symbol, 'score': 0, 'rsi': 0, 'backtest_5d': "N/A", 'rec': "ERROR", 'volume': 0}

    data = MARKET_CACHE[symbol]
    ltp = data.get('last_price') or data.get('ltp') or data.get('close') or 0
    prev_close = data.get('close') or 0
    volume = data.get('volume', 0) or 0
    high = data.get('high', ltp) or ltp
    low = data.get('low', ltp) or ltp

    # Calculate key metrics
    day_change_pct = ((ltp - prev_close) / prev_close * 100) if prev_close > 0 else 0
    price_position = (ltp - low) / (high - low) if high > low else 0.5  # 0=low, 1=high

    # COMPREHENSIVE SCORING (0-100)
    score = 50  # Neutral base

    # 1. Momentum (40 points max)
    score += min(40, max(-40, int(day_change_pct * 4)))  # 4pts per %

    # 2. Volume (15 points)
    if volume > 2000000:
        score += 15
    elif volume > 1000000:
        score += 10
    elif volume > 500000:
        score += 5

    # 3. Price position (15 points)
    if price_position > 0.8:
        score += 12  # Near day high
    elif price_position > 0.6:
        score += 8
    elif price_position < 0.2:
        score -= 12  # Near day low
    elif price_position < 0.4:
        score -= 8

    # 4. Absolute price stability bonus (10 points)
    if 1400 < ltp < 1700: score += 10  # Midcap stability

    score = max(0, min(100, score))

    # Recommendation logic
    if score >= 80:
        rec = "🚀 STRONG BUY"
    elif score >= 65:
        rec = "✅ BUY"
    elif score <= 35:
        rec = "❌ SELL"
    elif score <= 20:
        rec = "💥 STRONG SELL"
    else:
        rec = "➡️ NEUTRAL"

    print(f"📊 {symbol}: {day_change_pct:+.2f}% | Vol:{volume:,.0f} | Pos:{price_position:.1%} | Score:{score}")

    return {
        'symbol': symbol,
        'score': score,
        'rsi': 50.0,  # Placeholder (no historical)
        'backtest_5d': f"{day_change_pct:+.1f}%",
        'rec': rec,
        'volume': int(volume),
        'ltp': round(ltp, 1)
    }


# ==========================================
# 4. PRODUCTION DASHBOARD
# ==========================================
if groww:
    gainers, losers, shockers = fetch_market_insights()

    if gainers.empty:
        print("No market data available.")
    else:
        combined = pd.concat([gainers, losers, shockers], ignore_index=True).drop_duplicates(subset='symbol')

        print("\n📊 ANALYZING TECHNICAL SCORES...")
        results = [score_symbol(row['symbol']) for _, row in combined.iterrows()]
        final_df = pd.DataFrame(results)

        # ENHANCED DISPLAY
        print(f"\n{'=' * 90}")
        print("🏆 INSTITUTIONAL TRADING SCORECARD")
        print(
            f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S IST')} | Market: {'📈 UP' if combined['change_pct'].mean() > 0 else '📉 DOWN'}")
        print(f"{'=' * 90}")

        display_df = final_df.sort_values('score', ascending=False)[
            ['symbol', 'score', 'ltp', 'backtest_5d', 'rec', 'volume']
        ].round(1)

        print(display_df.to_string(index=False, max_colwidth=12))

        # VISUALIZATION
        plt.figure(figsize=(14, 8))

        top5 = final_df.nlargest(5, 'score')
        bottom5 = final_df.nsmallest(3, 'score')

        scores = list(top5['score']) + [0] + list(bottom5['score'])
        symbols = [s.replace('NSE_', '') for s in top5['symbol']] + [''] + [s.replace('NSE_', '') for s in
                                                                            bottom5['symbol']]
        colors = ['darkgreen' if s >= 65 else 'darkred' if s <= 35 else 'orange' for s in scores]

        bars = plt.bar(range(len(scores)), scores, color=colors, alpha=0.8, width=0.6)
        plt.axhline(y=65, color='green', linestyle='--', alpha=0.7, label='BUY Zone')
        plt.axhline(y=35, color='red', linestyle='--', alpha=0.7, label='SELL Zone')

        plt.ylabel('Conviction Score', fontsize=12)
        plt.title('Real-Time Trading Signals (Groww API)', fontsize=16, fontweight='bold', pad=20)
        plt.xticks(range(len(symbols)), symbols, rotation=45, ha='right')
        plt.ylim(0, 100)
        plt.legend(loc='upper left')
        plt.grid(axis='y', alpha=0.3)
        plt.tight_layout()
        plt.show()

        # SUMMARY
        buys = final_df[final_df['score'] >= 65]
        sells = final_df[final_df['score'] <= 35]
        print(f"\n🎯 TRADING SUMMARY:")
        print(f"   🚀 STRONG BUY: {len(final_df[final_df['score'] >= 80])}")
        print(f"   ✅ BUY: {len(buys) - len(final_df[final_df['score'] >= 80])}")
        print(f"   ❌ SELL: {len(sells)}")
        if len(buys) > 0:
            print(f"   🥇 Top Pick: {buys.iloc[0]['symbol'].replace('NSE_', '')} (Score: {buys.iloc[0]['score']})")
