import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime
import ta
import warnings

warnings.filterwarnings("ignore", category=FutureWarning)

# === CONFIG ===
TICKERS = [
    'INFY.NS', 'TCS.NS', 'HDFCBANK.NS', 'ICICIBANK.NS', 'RELIANCE.NS',
    'ASIANPAINT.NS', 'MARUTI.NS', 'BHARTIARTL.NS', 'NESTLEIND.NS', 'HINDUNILVR.NS'
]
SECTOR_MAP = {
    'INFY.NS': 'IT Services',
    'TCS.NS': 'IT Services',
    'HDFCBANK.NS': 'Banking & Finance',
    'ICICIBANK.NS': 'Banking & Finance',
    'RELIANCE.NS': 'Conglomerate',
    'ASIANPAINT.NS': 'Consumer Goods',
    'MARUTI.NS': 'Automobile',
    'BHARTIARTL.NS': 'Telecom',
    'NESTLEIND.NS': 'Consumer Goods',
    'HINDUNILVR.NS': 'Consumer Goods',
}
ROE_THRESHOLD = 0.15  # 15% healthy profitability

MACRO_INDIA_GDP_GROWTH = 7.2  # 2025 est. growth: strong
MACRO_INDIA_INFLATION = 5.4   # moderate, not worrisome
MACRO_GEO_POLITICAL_RISK = 30 # low to moderate (scale: 0-100)

# === FUNCTIONS ===

def fetch_financials(ticker):
    stock = yf.Ticker(ticker)
    roe = stock.info.get('returnOnEquity', None)
    sector = stock.info.get('sector', SECTOR_MAP.get(ticker, 'Unknown'))
    revenue = stock.info.get('totalRevenue', 0)
    profit = stock.info.get('grossProfits', 0)
    return {'sector': sector, 'roe': roe, 'revenue': revenue, 'profit': profit}

def fetch_price_data(ticker):
    return yf.download(ticker, period='1y', interval='1wk', progress=False, auto_adjust=True)

def calculate_technical(df):
    if df is None or df.empty:
        return None
    close, high, low = df['Close'], df['High'], df['Low']
    macd = close.ewm(span=12).mean() - close.ewm(span=26).mean()
    signal = macd.ewm(span=9).mean()
    rsi = ta.momentum.RSIIndicator(close, 14).rsi()
    adx = ta.trend.ADXIndicator(high, low, close, 14).adx()
    price_change_6m = (close.iloc[-1] - close.iloc[-24]) / close.iloc[-24] if len(close) >= 24 else None
    return {
        'macd': macd,
        'signal': signal,
        'rsi': rsi,
        'adx': adx,
        'price_change_6m': price_change_6m
    }

def assess_sector_performance(results):
    sectors = pd.DataFrame(results)
    if 'Sector' not in sectors or '6MChange' not in sectors: return sectors
    perf = sectors.groupby('Sector')['6MChange'].mean().sort_values(ascending=False)
    return perf.to_dict()

def generate_recommendation(ticker):
    df = fetch_price_data(ticker)
    fin = fetch_financials(ticker)
    tech = calculate_technical(df)
    if tech is None: return None

    roe = fin['roe']
    sector = fin['sector']
    revenue = fin['revenue']
    profit = fin['profit']
    rsi = tech['rsi'].iloc[-1]
    adx = tech['adx'].iloc[-1]
    macd = tech['macd'].iloc[-1]
    signal = tech['signal'].iloc[-1]
    momentum = tech['price_change_6m']

    # Recommendation logic
    buy_signal = (
        roe and roe > ROE_THRESHOLD and  # healthy profitability
        macd > signal and adx > 20 and   # strong technicals
        momentum and momentum > 0.10 and # sector price is rising
        MACRO_INDIA_GDP_GROWTH > 6.5 and # macro tailwind
        MACRO_GEO_POLITICAL_RISK < 50    # low-moderate risk
    )
    sell_signal = (
        roe and roe < 0.08 or            # weak ROE
        macd < signal and adx > 20 and
        momentum and momentum < -0.05    # declining or stagnant price
    )

    recommendation = 'BUY' if buy_signal else 'SELL' if sell_signal else 'HOLD'
    hold_months = 12 if recommendation == 'BUY' else 1 if recommendation == 'SELL' else 6
    signals = []
    if buy_signal: signals.append('Strong Technical & Fundamental Buy')
    if sell_signal: signals.append('Weak ROE/Sector Trend Sell')
    if rsi < 30: signals.append('RSI Oversold')
    if rsi > 70: signals.append('RSI Overbought')
    if MACRO_GEO_POLITICAL_RISK > 60: signals.append('Caution - Geo Risk High')

    return {
        'Ticker': ticker,
        'Sector': sector,
        'CurrentPrice': round(df['Close'].iloc[-1], 2),
        'ROE': round(roe, 3) if roe else None,
        'Revenue': revenue,
        'Profit': profit,
        'Signals': ", ".join(signals),
        '6MChange': round(momentum*100, 2) if momentum else None,
        'Recommendation': recommendation,
        'HoldMonths': hold_months
    }

# === MAIN SCAN ===
def main():
    print(f"Most Realistic Profitable Stocks List @ {datetime.now().strftime('%Y-%m-%d')}\n")
    results = [generate_recommendation(ticker) for ticker in TICKERS]
    filtered = [r for r in results if r]
    df = pd.DataFrame(filtered)

    print("\nTop Sectors by 6M Price Performance:")
    sector_perf = assess_sector_performance(filtered)
    for s, score in sector_perf.items():
        print(f"{s}: {score:.2f}%")

    print("\nStocks to BUY For 12+ months:")
    print(df.loc[df['Recommendation'] == 'BUY'][['Ticker','Sector','CurrentPrice','ROE','6MChange','Signals']])
    print("\nStocks to SELL or Avoid:")
    print(df.loc[df['Recommendation'] == 'SELL'][['Ticker','Sector','CurrentPrice','ROE','6MChange','Signals']])

    df.to_csv('realistic_india_stock_recommendations.csv', index=False)
    print("\nFull recommendations saved to 'realistic_india_stock_recommendations.csv'.")

if __name__ == "__main__":
    main()
