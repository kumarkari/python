import pandas as pd
import numpy as np
import yfinance as yf
import os

def to_scalar(x):
    try:
        if isinstance(x, pd.Series):
            return x.iloc[-1].item()
        elif isinstance(x, np.ndarray):
            return x.flatten()[-1].item()
        return float(x)
    except:
        return float('nan')

def pct(x):
    return f"{round(x * 100, 2)}%" if isinstance(x, (int, float)) else "N/A"

def format_cash(value):
    if isinstance(value, (int, float)):
        if value >= 1e9:
            return f"{round(value / 1e7, 2)} Cr"
        elif value >= 1e6:
            return f"{round(value / 1e5, 2)} L"
        else:
            return f"{int(value)}"
    return "N/A"

# Technical indicators
def EMA(data, window):
    return data['Close'].ewm(span=window, adjust=False, min_periods=1).mean()

def SMA(data, window):
    return data['Close'].rolling(window=window, min_periods=1).mean()

def MACD(data):
    short = EMA(data, 12)
    long = EMA(data, 26)
    macd = short - long
    signal = macd.ewm(span=9, adjust=False).mean()
    return macd, signal

def RSI(data, window=14):
    delta = data['Close'].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.rolling(window).mean()
    avg_loss = loss.rolling(window).mean()
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))

def ADX(data, window=14):
    high = data['High']
    low = data['Low']
    close = data['Close']
    plus_dm = high.diff().where(high.diff() > low.diff(), 0).clip(lower=0)
    minus_dm = low.diff().where(low.diff() > high.diff(), 0).abs()
    tr1 = high - low
    tr2 = abs(high - close.shift(1))
    tr3 = abs(low - close.shift(1))
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.rolling(window).mean()
    plus_di = 100 * plus_dm.rolling(window).mean() / atr
    minus_di = 100 * minus_dm.rolling(window).mean() / atr
    dx = (abs(plus_di - minus_di) / (plus_di + minus_di)).replace([np.inf, -np.inf], np.nan) * 100
    return dx.rolling(window).mean()

def detect_patterns(data):
    patterns = []
    sma50 = SMA(data, 50)
    sma200 = SMA(data, 200)
    ema20 = EMA(data, 20)
    ema100 = EMA(data, 100)
    try:
        if sma50.iloc[-1] > sma200.iloc[-1]:
            patterns.append("Golden Cross")
    except: pass
    try:
        if ema20.iloc[-1] > ema100.iloc[-1]:
            patterns.append("EMA Crossover")
    except: pass
    return patterns

def fetch_fundamentals(ticker):
    try:
        info = yf.Ticker(ticker).info
        return {
            "PE Ratio": info.get("trailingPE"),
            "PEG Ratio": info.get("pegRatio") or "N/A",
            "ROE": info.get("returnOnEquity"),
            "Dividend Yield": info.get("dividendYield"),
            "EPS Growth": info.get("earningsQuarterlyGrowth"),
            "Operating Margin": info.get("operatingMargins"),
            "Debt to Equity": info.get("debtToEquity"),
            "Institutional Ownership": info.get("heldPercentInstitutions"),
            "Cash Reserves": info.get("totalCash"),
            "Revenue Growth YoY": info.get("revenueGrowth")
        }
    except:
        return {}

def fetch_data(ticker, period="2y", interval="1d"):
    try:
        df = yf.download(ticker, period=period, interval=interval, auto_adjust=True, progress=False)
        if df.empty or 'Close' not in df.columns:
            print(f"⚠️ {ticker}: Missing or bad data")
            return None
        return df[['Open', 'High', 'Low', 'Close', 'Volume']].dropna()
    except:
        return None

def analyze(ticker):
    df = fetch_data(ticker)
    if df is None:
        return None

    close = to_scalar(df['Close'].iloc[-1])
    macd, signal = MACD(df)
    rsi = RSI(df)
    adx = ADX(df)
    patterns = detect_patterns(df)
    fundamentals = fetch_fundamentals(ticker)

    macd_val = to_scalar(macd)
    signal_val = to_scalar(signal)
    rsi_val = to_scalar(rsi)
    adx_val = to_scalar(adx)

    pe = fundamentals.get("PE Ratio")
    peg = fundamentals.get("PEG Ratio")
    roe = fundamentals.get("ROE")
    dy = fundamentals.get("Dividend Yield")

    eps_growth = pct(fundamentals.get("EPS Growth"))
    op_margin = pct(fundamentals.get("Operating Margin"))
    inst_own = pct(fundamentals.get("Institutional Ownership"))
    rev_growth = pct(fundamentals.get("Revenue Growth YoY"))
    debt_to_equity = f"{round(fundamentals.get('Debt to Equity'), 2)}x" if isinstance(fundamentals.get('Debt to Equity'), (int, float)) else "N/A"
    cash = format_cash(fundamentals.get("Cash Reserves"))

    indicators = []
    score = 0
    if macd_val > signal_val:
        indicators.append("MACD Bullish")
        score += 1
    if rsi_val < 30:
        indicators.append("RSI Oversold")
        score += 1
    if adx_val > 25:
        indicators.append("ADX Strong")
        score += 1
    if any(p in patterns for p in ["Golden Cross", "EMA Crossover"]):
        indicators.append("Trend Pattern")
        score += 1
    if pe is not None and pe < 30:
        indicators.append("Low PE")
        score += 1
    if isinstance(peg, (int, float)) and peg < 1.5:
        indicators.append("Attractive PEG")
        score += 1
    if roe is not None and roe > 0.15:
        indicators.append("High ROE")
        score += 1

    recommendation = "Buy" if score >= 3 else "Hold"
    buy_at = round(close * 0.98, 2)
    sell_at = round(close * 1.15, 2) if recommendation == "Buy" else round(close * 1.03, 2)

    print(f"{ticker}: {recommendation} | Price: {close:.2f} | Score: {score}")

    return {
        "Stock": ticker,
        "Recommendation": recommendation,
        "Current Price": round(close, 2),
        "Buy At": buy_at,
        "Sell At": sell_at,
        "Score": score,
        "Technical Indicators": ", ".join(indicators),
        "Patterns": ", ".join(patterns),
        "PE Ratio": pe,
        "PEG Ratio": peg,
        "ROE": pct(roe),
        "Dividend Yield": pct(dy),
        "EPS Growth": eps_growth,
        "Operating Margin": op_margin,
        "Debt to Equity": debt_to_equity,
        "Institutional Ownership": inst_own,
        "Cash Reserves": cash,
        "Revenue Growth YoY": rev_growth
    }

def main():
    tickers = ['INFY.NS', 'ITC.NS', 'ASIANPAINT.NS', 'BRITANNIA.NS', 'ICICIBANK.NS', 'HCLTECH.NS',
           'TCS.NS', 'LTIM.NS', 'TITAN.NS', 'DRREDDY.NS', 'HINDUNILVR.NS', 'SBIN.NS', 'TATACONSUM.NS', 'HDFCBANK.NS',
           'KOTAKBANK.NS', 'MARUTI.NS', 'BAJAJFINSV.NS', 'SBILIFE.NS', 'LT.NS', 'NESTLEIND.NS', 'AXISBANK.NS', 'CIPLA.NS',
           'BHARTIARTL.NS', 'HEROMOTOCO.NS', 'GRASIM.NS', 'DIVISLAB.NS', 'ADANIPORTS.NS', 'TECHM.NS', 'SUNPHARMA.NS', 'EICHERMOT.NS',
           'INDUSINDBK.NS', 'RELIANCE.NS', 'HDFCLIFE.NS', 'APOLLOHOSP.NS', 'M&M.NS', 'SHRIRAMFIN.NS', 'BAJFINANCE.NS', 'POWERGRID.NS',
           'ADANIENT.NS', 'BAJAJ-AUTO.NS', 'WIPRO.NS', 'ULTRACEMCO.NS', 'TATAMOTORS.NS', 'NTPC.NS', 'COALINDIA.NS', 'ONGC.NS', 'HINDALCO.NS',
           'BPCL.NS', 'JSWSTEEL.NS', 'TATASTEEL.NS']

    results = []
    for ticker in tickers:
        result = analyze(ticker)
        if result:
            results.append(result)

    if results:
        df = pd.DataFrame(results)
        df = df.sort_values(by="Score", ascending=False)
        filename = "longterm_stock_analysis_report.xlsx"
        df.to_excel(filename, index=False)
        print(f"\n✅ Results saved to: {os.path.abspath(filename)}")
    else:
        print("\n⚠️ No valid data to export.")

if __name__ == "__main__":
    main()
