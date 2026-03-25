import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime, timedelta, time as dtime
import ta
import os
import warnings

warnings.filterwarnings("ignore", category=FutureWarning)

# -------- CONFIG --------
TICKERS = ['INFY.NS', 'ITC.NS', 'ASIANPAINT.NS', 'BRITANNIA.NS', 'ICICIBANK.NS', 'HCLTECH.NS',
               'TCS.NS', 'LTIM.NS', 'TITAN.NS', 'DRREDDY.NS', 'HINDUNILVR.NS', 'SBIN.NS', 'TATACONSUM.NS', 'HDFCBANK.NS',
               'KOTAKBANK.NS', 'MARUTI.NS', 'BAJAJFINSV.NS', 'SBILIFE.NS', 'LT.NS', 'NESTLEIND.NS', 'AXISBANK.NS', 'CIPLA.NS',
               'BHARTIARTL.NS', 'HEROMOTOCO.NS', 'GRASIM.NS', 'DIVISLAB.NS', 'ADANIPORTS.NS', 'TECHM.NS', 'SUNPHARMA.NS', 'EICHERMOT.NS',
               'INDUSINDBK.NS', 'RELIANCE.NS', 'HDFCLIFE.NS', 'APOLLOHOSP.NS', 'M&M.NS', 'SHRIRAMFIN.NS', 'BAJFINANCE.NS', 'POWERGRID.NS',
               'ADANIENT.NS', 'BAJAJ-AUTO.NS', 'WIPRO.NS', 'ULTRACEMCO.NS', 'TMPV.NS', 'NTPC.NS', 'COALINDIA.NS', 'ONGC.NS', 'HINDALCO.NS',
               'BPCL.NS', 'JSWSTEEL.NS', 'TATASTEEL.NS']  # Use your full stock list here
TRADING_START = dtime(9, 15)
TRADING_END = dtime(15, 30)
INTERVAL_MINUTES = 30
OUTPUT_DIR = "trade_rec_logs"
os.makedirs(OUTPUT_DIR, exist_ok=True)
RECO_FILE = f'{OUTPUT_DIR}/recommendations_log.csv'


# -------- FUNCTIONS --------

def is_trading_time(dt):
    return TRADING_START <= dt.time() <= TRADING_END and dt.weekday() < 5

def get_current_price(ticker):
    try:
        info = yf.Ticker(ticker).history(period='1d', interval="1m")
        if not info.empty:
            return round(info['Close'].iloc[-1], 2)
    except Exception as e:
        print(f"Price fetch error for {ticker}: {e}")
    return None

def fetch_ohlcv(ticker, period='1d', interval='1m'):
    try:
        df = yf.download(ticker, period=period, interval=interval, progress=False, auto_adjust=True)
        if df.empty:
            return None
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df[['Open', 'High', 'Low', 'Close', 'Volume']].dropna()
        return df
    except Exception as e:
        print(f"Error fetching OHLCV for {ticker}: {e}")
        return None

def calculate_indicators(df):
    close = df['Close']
    high = df['High']
    low = df['Low']

    macd = close.ewm(span=12).mean() - close.ewm(span=26).mean()
    signal = macd.ewm(span=9).mean()
    rsi = ta.momentum.RSIIndicator(close, window=14).rsi()
    stoch = ta.momentum.StochasticOscillator(high, low, close)
    bbands = ta.volatility.BollingerBands(close)
    adx = ta.trend.ADXIndicator(high, low, close, window=14).adx()
    psar = ta.trend.PSARIndicator(high, low, close).psar()

    return {
        'macd': macd,
        'signal': signal,
        'rsi': rsi,
        'stoch_k': stoch.stoch(),
        'bb_upper': bbands.bollinger_hband(),
        'bb_lower': bbands.bollinger_lband(),
        'adx': adx,
        'psar': psar
    }

def generate_recommendation(df, ticker, timestamp):
    ind = calculate_indicators(df)

    current_price = get_current_price(ticker)
    if current_price is None:
        return None

    signals = []
    macd_last = ind['macd'].iloc[-1]
    signal_last = ind['signal'].iloc[-1]

    # MACD signal
    if macd_last > signal_last:
        signals.append("MACD Bullish")
    else:
        signals.append("MACD Bearish")

    rsi = ind['rsi'].iloc[-1]
    if rsi < 30:
        signals.append("RSI Oversold")
    elif rsi > 70:
        signals.append("RSI Overbought")

    stoch_k = ind['stoch_k'].iloc[-1]
    if stoch_k < 20:
        signals.append("Stoch %K Low")
    elif stoch_k > 80:
        signals.append("Stoch %K High")

    bb_upper = ind['bb_upper'].iloc[-1]
    bb_lower = ind['bb_lower'].iloc[-1]
    if current_price > bb_upper:
        signals.append("Price Outside Upper BB")
    elif current_price < bb_lower:
        signals.append("Price Below Lower BB")

    adx = ind['adx'].iloc[-1]
    if adx > 25:
        signals.append("Strong Trend")

    psar_val = ind['psar'].iloc[-1]
    if current_price > psar_val:
        signals.append("Price Above SAR")
    else:
        signals.append("Price Below SAR")

    # Recommendation
    buy_signals = [s for s in signals if any(key in s for key in ['Bullish', 'Low', 'Oversold', 'Below'])]
    sell_signals = [s for s in signals if any(key in s for key in ['Bearish', 'High', 'Overbought', 'Above'])]

    if len(buy_signals) > len(sell_signals):
        reco = 'Buy'
    elif len(sell_signals) > len(buy_signals):
        reco = 'Sell'
    else:
        reco = 'Hold'

    return {
        'Timestamp': timestamp,
        'Stock': ticker,
        'Current Price': current_price,
        'Recommendation': reco,
        'Signals': ", ".join(signals),
        'Confidence Score': abs(len(buy_signals) - len(sell_signals)),
        'Stop Loss (SAR)': round(psar_val, 2)
    }

# -------- MAIN LOGGER --------

def run_realtime_recommendation():
    now = datetime.now()
    timestamp = now.replace(second=0, microsecond=0)

    if not is_trading_time(now):
        print(f"[{now.strftime('%H:%M')}] Not within trading hours. Exiting.\n")
        return

    print(f"\n--- Running Recommendations @ {timestamp.strftime('%Y-%m-%d %H:%M')} ---")

    records = []
    for ticker in TICKERS:
        df = fetch_ohlcv(ticker)
        if df is not None:
            result = generate_recommendation(df, ticker, timestamp)
            if result:
                print(f"{ticker:<10}: {result['Recommendation']} @ ₹{result['Current Price']} | Score: {result['Confidence Score']} | {result['Signals']}")
                records.append(result)
        else:
            print(f"{ticker:<10}: ❌ No data or error.")

    # Save results
    if records:
        dfout = pd.DataFrame(records)
        if os.path.exists(RECO_FILE):
            dfout.to_csv(RECO_FILE, index=False, mode='a', header=False)
        else:
            dfout.to_csv(RECO_FILE, index=False)
        print(f"[✔] Logged {len(records)} records to {RECO_FILE}\n")
    else:
        print("[!] Nothing to save.\n")


# -------- RUN MANUALLY --------
if __name__ == "__main__":
    run_realtime_recommendation()
