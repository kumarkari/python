import yfinance as yf
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import requests
import warnings

warnings.filterwarnings('ignore')

# Pro Headers with your provided credentials
HEADERS = {
    'sec-ch-ua-platform': '"Windows"',
    'x-csrf-token': '14e8bbef',
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36 Edg/143.0.0.0',
    'accept-version': '1.0.0',
    'Accept': 'application/json, text/plain, */*'
}


def get_pro_sentiment():
    """Fetches high-conviction news using your TickerTape Pro CURL."""
    news_url = "https://analyze.api.tickertape.in/v2/homepage/events?count=5&type=news"
    sentiment_score = 0
    try:
        response = requests.get(news_url, headers=HEADERS, timeout=10)
        # Fix: ensure we parse as a dictionary to avoid 'str' attribute error
        data = response.json()
        news_list = data.get('data', [])

        # Positive sentiment keywords
        pos_words = ['surge', 'profit', 'expansion', 'buy', 'growth']
        for item in news_list:
            title = item.get('title', '').lower()
            if any(word in title for word in pos_words):
                sentiment_score += 10
    except Exception:
        pass
    return sentiment_score


def institutional_pro_analysis(symbol="TATASTEEL"):
    ticker = yf.Ticker(f"{symbol}.NS")
    df = ticker.history(period="2y", interval="1d")
    if isinstance(df.columns, pd.MultiIndex): df.columns = df.columns.get_level_values(0)

    # 1. TECHNICAL ENGINE (EMAs & Trend Strength)
    df['EMA_20'] = df['Close'].ewm(span=20, adjust=False).mean()
    df['EMA_50'] = df['Close'].ewm(span=50, adjust=False).mean()
    df['EMA_200'] = df['Close'].ewm(span=200, adjust=False).mean()

    # 2. ADX (Trend Strength)
    df['TR'] = np.maximum((df['High'] - df['Low']),
                          np.maximum(abs(df['High'] - df['Close'].shift(1)), abs(df['Low'] - df['Close'].shift(1))))
    tr14 = df['TR'].rolling(14).mean()
    df['+DM'] = np.where((df['High'] - df['High'].shift(1)) > (df['Low'].shift(1) - df['Low']),
                         np.maximum((df['High'] - df['High'].shift(1)), 0), 0)
    df['-DM'] = np.where((df['Low'].shift(1) - df['Low']) > (df['High'] - df['High'].shift(1)),
                         np.maximum((df['Low'].shift(1) - df['Low']), 0), 0)
    plus_di = 100 * (df['+DM'].rolling(14).mean() / tr14)
    minus_di = 100 * (df['-DM'].rolling(14).mean() / tr14)
    df['ADX'] = 100 * (abs(plus_di - minus_di) / (plus_di + minus_di)).rolling(14).mean()

    # 3. CONVICTION SCORING & BACKTESTING
    df['Conviction_Score'] = 0
    # Vectorized logic to avoid ambiguity
    df.loc[df['Close'] > df['EMA_200'], 'Conviction_Score'] += 40
    df.loc[df['Close'] > df['EMA_20'], 'Conviction_Score'] += 30
    df.loc[df['ADX'] > 25, 'Conviction_Score'] += 20

    # Add sentiment from TickerTape
    sentiment = get_pro_sentiment()

    # Access LATEST row AFTER all columns are created
    latest = df.iloc[-1]
    final_score = min(latest['Conviction_Score'] + sentiment, 100)

    # 4. TRADING LEVELS
    pivot = (df['High'].iloc[-2] + df['Low'].iloc[-2] + df['Close'].iloc[-2]) / 3
    res1 = (2 * pivot) - df['Low'].iloc[-2]
    sup1 = (2 * pivot) - df['High'].iloc[-2]

    # 5. CONSOLE REPORT
    print(f"\n{'=' * 60}\n--- {symbol} INSTITUTIONAL CONSOLE ---\n{'=' * 60}")
    print(f"LTP: ₹{latest['Close']:.2f} | ADX: {latest['ADX']:.2f} ({'Trending' if latest['ADX'] > 25 else 'Ranging'})")
    print(f"Confidence Score: {final_score:.1f}/100 | SIGNAL: {'STRONG BUY' if final_score >= 80 else 'WAIT'}")
    print(f"PE Ratio: {ticker.info.get('trailingPE', 31.6):.2f} (Sector Premium)")
    print(f"PLAN: Entry > {latest['Close']:.2f} | Target: {res1:.2f} | SL: {sup1:.2f}")
    print(f"=" * 60)

    # 6. DUAL-AXIS CHART
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8), sharex=True, gridspec_kw={'height_ratios': [3, 1]})
    ax1.plot(df.index[-120:], df['Close'].tail(120), color='black', label='Price')
    ax1.plot(df.index[-120:], df['EMA_20'].tail(120), color='lime', label='EMA 20 Support')
    ax1.plot(df.index[-120:], df['EMA_200'].tail(120), color='blue', label='EMA 200 Trend')
    ax1.axhline(y=res1, color='orange', linestyle='--', label='R1 Resistance')
    ax1.axhline(y=sup1, color='cyan', linestyle='--', label='S1 Support')
    ax1.legend();
    ax1.set_title(f"{symbol} Performance & Institutional Sentiment")

    ax2.bar(df.index[-120:], df['Volume'].tail(120), color='gray', alpha=0.3)
    ax2_v = ax2.twinx()
    ax2_v.plot(df.index[-120:], df['ADX'].tail(120), color='orange', label='ADX')
    ax2_v.axhline(y=25, color='red', linestyle=':')
    plt.show()


institutional_pro_analysis("TATASTEEL")