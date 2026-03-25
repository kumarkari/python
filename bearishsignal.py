import yfinance as yf
import pandas as pd
import numpy as np
import ta
from datetime import datetime

# List of Nifty 50 stocks
nifty50_tickers = ['INFY.NS', 'ITC.NS', 'ASIANPAINT.NS', 'BRITANNIA.NS', 'ICICIBANK.NS', 'HCLTECH.NS',
    'TCS.NS', 'LTIM.NS', 'TITAN.NS', 'DRREDDY.NS', 'HINDUNILVR.NS', 'SBIN.NS', 'TATACONSUM.NS', 'HDFCBANK.NS',
    'KOTAKBANK.NS', 'MARUTI.NS', 'BAJAJFINSV.NS', 'SBILIFE.NS', 'LT.NS', 'NESTLEIND.NS', 'AXISBANK.NS', 'CIPLA.NS',
    'BHARTIARTL.NS', 'HEROMOTOCO.NS', 'GRASIM.NS', 'DIVISLAB.NS', 'ADANIPORTS.NS', 'TECHM.NS', 'SUNPHARMA.NS','EICHERMOT.NS',
    'INDUSINDBK.NS', 'RELIANCE.NS', 'HDFCLIFE.NS', 'APOLLOHOSP.NS', 'M&M.NS', 'SHRIRAMFIN.NS', 'BAJFINANCE.NS',
    'POWERGRID.NS','ADANIENT.NS', 'BAJAJ-AUTO.NS', 'WIPRO.NS', 'ULTRACEMCO.NS', 'TATAMOTORS.NS', 'NTPC.NS', 'COALINDIA.NS', 'ONGC.NS',
    'HINDALCO.NS','BPCL.NS', 'JSWSTEEL.NS', 'TATASTEEL.NS']

# Fetch intraday data
interval = "15m"  # 15-minute candles for intraday analysis
start_date = datetime.today().strftime('%Y-%m-%d')

results = []

for ticker in nifty50_tickers:
    try:
        df = yf.download(ticker, period="5d", interval=interval)
        df.dropna(inplace=True)

        if df.empty:
            print(f"No data for {ticker}")
            continue

        # Calculate Technical Indicators
        df['SMA50'] = ta.trend.sma_indicator(df['Close'], window=50)
        df['SMA200'] = ta.trend.sma_indicator(df['Close'], window=200)
        df['MACD'] = ta.trend.macd(df['Close'])
        df['MACD_Signal'] = ta.trend.macd_signal(df['Close'])
        df['RSI'] = ta.momentum.rsi(df['Close'], window=14)
        df['ATR'] = ta.volatility.average_true_range(df['High'], df['Low'], df['Close'], window=14)
        df['ADX'] = ta.trend.adx(df['High'], df['Low'], df['Close'], window=14)

        # **Bearish Patterns**
        df['Bear_Flag'] = (df['Close'] < df['SMA50']) & (df['SMA50'] < df['SMA200'])
        df['MACD_Bearish'] = (df['MACD'] < df['MACD_Signal'])
        df['RSI_Overbought'] = (df['RSI'] > 70) & (df['RSI'].shift(1) > df['RSI'])  # RSI dropping after overbought
        df['Island_Top'] = (df['Open'].shift(1) > df['Close'].shift(2)) & (df['Close'] < df['Open'].shift(1))
        df['Triple_Top'] = (df['High'].rolling(3).max() == df['High']) & (df['Close'] < df['Low'].shift(1))

        latest = df.iloc[-1]
        timestamp = latest.name.strftime('%Y-%m-%d %H:%M')

        # If any bearish pattern is found, add to results
        if latest['Bear_Flag'] or latest['MACD_Bearish'] or latest['RSI_Overbought'] or latest['Island_Top'] or latest['Triple_Top']:
            results.append([
                ticker, "Bearish", timestamp,
                "Bear Flag" if latest['Bear_Flag'] else "MACD Crossover" if latest['MACD_Bearish'] else \
                "RSI Overbought" if latest['RSI_Overbought'] else "Island Top" if latest['Island_Top'] else "Triple Top",
                latest['Close'], latest['Close'] + (latest['ATR'] * 1.5),  # Stop Loss
                latest['Close'] - (latest['ATR'] * 3),  # Target Price (1:3 RRR)
                latest['MACD'], latest['RSI'], latest['ATR'], latest['ADX']
            ])
    except Exception as e:
        print(f"Error processing {ticker}: {e}")

# Save results to Excel
if results:
    columns = ["Ticker", "Trend", "Time", "Pattern", "Entry Price", "Stop Loss Price", "Target Price", "MACD", "RSI", "ATR", "ADX"]
    df_results = pd.DataFrame(results, columns=columns)
    df_results.to_excel("nifty50_bearish_signals.xlsx", index=False, engine='openpyxl')
    print("Excel file saved: nifty50_bearish_signals.xlsx")
else:
    print("No bearish signals detected today.")
