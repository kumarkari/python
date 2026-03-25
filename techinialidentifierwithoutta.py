import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta

# List of stock tickers to analyze
tickers = ['INFY.NS','ITC.NS','ASIANPAINT.NS','BRITANNIA.NS','ICICIBANK.NS','HCLTECH.NS',
    'TCS.NS','LTIM.NS','TITAN.NS','DRREDDY.NS','HINDUNILVR.NS','SBIN.NS','TATACONSUM.NS','HDFCBANK.NS',
    'KOTAKBANK.NS','MARUTI.NS','BAJAJFINSV.NS','SBILIFE.NS','LT.NS','NESTLEIND.NS','AXISBANK.NS','CIPLA.NS',
    'BHARTIARTL.NS','HEROMOTOCO.NS','GRASIM.NS','DIVISLAB.NS','ADANIPORTS.NS','TECHM.NS','SUNPHARMA.NS','EICHERMOT.NS',
    'INDUSINDBK.NS','RELIANCE.NS','HDFCLIFE.NS','APOLLOHOSP.NS','M&M.NS','SHRIRAMFIN.NS','BAJFINANCE.NS','POWERGRID.NS',
    'ADANIENT.NS','BAJAJ-AUTO.NS','WIPRO.NS','ULTRACEMCO.NS','TATAMOTORS.NS','NTPC.NS','COALINDIA.NS','ONGC.NS','HINDALCO.NS',
    'BPCL.NS','JSWSTEEL.NS','TATASTEEL.NS']

# Function to calculate technical indicators
def calculate_indicators(df):
    indicators = {}

    # Simple Moving Average (SMA)
    df['SMA_50'] = df['Close'].rolling(window=50).mean()
    df['SMA_200'] = df['Close'].rolling(window=200).mean()
    indicators['SMA_50'] = df['SMA_50'].iloc[-1]
    indicators['SMA_200'] = df['SMA_200'].iloc[-1]

    # Exponential Moving Average (EMA)
    df['EMA_50'] = df['Close'].ewm(span=50, adjust=False).mean()
    df['EMA_200'] = df['Close'].ewm(span=200, adjust=False).mean()
    indicators['EMA_50'] = df['EMA_50'].iloc[-1]
    indicators['EMA_200'] = df['EMA_200'].iloc[-1]

    # Moving Average Convergence Divergence (MACD)
    df['EMA_12'] = df['Close'].ewm(span=12, adjust=False).mean()
    df['EMA_26'] = df['Close'].ewm(span=26, adjust=False).mean()
    df['MACD'] = df['EMA_12'] - df['EMA_26']
    df['Signal_Line'] = df['MACD'].ewm(span=9, adjust=False).mean()
    indicators['MACD'] = df['MACD'].iloc[-1]
    indicators['Signal_Line'] = df['Signal_Line'].iloc[-1]

    # Relative Strength Index (RSI)
    delta = df['Close'].diff(1)
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df['RSI'] = 100 - (100 / (1 + rs))
    indicators['RSI'] = df['RSI'].iloc[-1]

    # Bollinger Bands
    df['Middle_Band'] = df['Close'].rolling(window=20).mean()
    df['Std_Dev'] = df['Close'].rolling(window=20).std()
    df['Upper_Band'] = df['Middle_Band'] + (df['Std_Dev'] * 2)
    df['Lower_Band'] = df['Middle_Band'] - (df['Std_Dev'] * 2)
    indicators['Upper_Band'] = df['Upper_Band'].iloc[-1]
    indicators['Lower_Band'] = df['Lower_Band'].iloc[-1]

    # Stochastic Oscillator
    df['14_high'] = df['High'].rolling(14).max()
    df['14_low'] = df['Low'].rolling(14).min()
    df['%K'] = (df['Close'] - df['14_low']) / (df['14_high'] - df['14_low']) * 100
    df['%D'] = df['%K'].rolling(3).mean()
    indicators['%K'] = df['%K'].iloc[-1]
    indicators['%D'] = df['%D'].iloc[-1]

    # Volume
    indicators['Volume'] = df['Volume'].iloc[-1]

    # On-Balance Volume (OBV)
    df['OBV'] = (np.sign(df['Close'].diff()) * df['Volume']).fillna(0).cumsum()
    indicators['OBV'] = df['OBV'].iloc[-1]

    # Average Directional Index (ADX)
    df['TR'] = np.maximum((df['High'] - df['Low']), np.maximum(abs(df['High'] - df['Close'].shift(1)), abs(df['Low'] - df['Close'].shift(1))))
    df['+DM'] = np.where((df['High'] - df['High'].shift(1)) > (df['Low'].shift(1) - df['Low']), df['High'] - df['High'].shift(1), 0)
    df['-DM'] = np.where((df['Low'].shift(1) - df['Low']) > (df['High'] - df['High'].shift(1)), df['Low'].shift(1) - df['Low'], 0)
    df['+DI'] = 100 * (df['+DM'].ewm(alpha=1/14).mean() / df['TR'].ewm(alpha=1/14).mean())
    df['-DI'] = 100 * (df['-DM'].ewm(alpha=1/14).mean() / df['TR'].ewm(alpha=1/14).mean())
    df['DX'] = 100 * abs((df['+DI'] - df['-DI']) / (df['+DI'] + df['-DI']))
    df['ADX'] = df['DX'].ewm(alpha=1/14).mean()
    indicators['ADX'] = df['ADX'].iloc[-1]

    # Fibonacci Retracement (using the highest and lowest points)
    highest = df['Close'].max()
    lowest = df['Close'].min()
    diff = highest - lowest
    indicators['Fib_23.6'] = highest - 0.236 * diff
    indicators['Fib_38.2'] = highest - 0.382 * diff
    indicators['Fib_50.0'] = highest - 0.500 * diff
    indicators['Fib_61.8'] = highest - 0.618 * diff
    indicators['Fib_100'] = lowest

    # Parabolic SAR (Stop and Reverse)
    df['PSAR'] = df['Close'].ewm(alpha=0.02, adjust=False).mean()
    indicators['PSAR'] = df['PSAR'].iloc[-1]

    return indicators

# Analyze each stock
for ticker in tickers:
    df = yf.download(ticker, start=datetime.now() - timedelta(days=365*2), end=datetime.now())
    indicators = calculate_indicators(df)
    print(f"Indicators for {ticker}:")
    for key, value in indicators.items():
        print(f"{key}: {value}")
    print("\n")
