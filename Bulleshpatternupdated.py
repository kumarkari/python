import yfinance as yf
import pandas as pd
import numpy as np
import ta
from datetime import datetime

# List of Nifty 50 stocks
nifty50_tickers = [
    'INFY.NS', 'ITC.NS', 'ASIANPAINT.NS', 'BRITANNIA.NS', 'ICICIBANK.NS', 'HCLTECH.NS',
    'TCS.NS', 'LTIM.NS', 'TITAN.NS', 'DRREDDY.NS', 'HINDUNILVR.NS', 'SBIN.NS', 'TATACONSUM.NS', 'HDFCBANK.NS',
    'KOTAKBANK.NS', 'MARUTI.NS', 'BAJAJFINSV.NS', 'SBILIFE.NS', 'LT.NS', 'NESTLEIND.NS', 'AXISBANK.NS', 'CIPLA.NS',
    'BHARTIARTL.NS', 'HEROMOTOCO.NS', 'GRASIM.NS', 'DIVISLAB.NS', 'ADANIPORTS.NS', 'TECHM.NS', 'SUNPHARMA.NS',
    'EICHERMOT.NS', 'INDUSINDBK.NS', 'RELIANCE.NS', 'HDFCLIFE.NS', 'APOLLOHOSP.NS', 'M&M.NS', 'SHRIRAMFIN.NS',
    'BAJFINANCE.NS', 'POWERGRID.NS', 'ADANIENT.NS', 'BAJAJ-AUTO.NS', 'WIPRO.NS', 'ULTRACEMCO.NS', 'TATAMOTORS.NS',
    'NTPC.NS', 'COALINDIA.NS', 'ONGC.NS', 'HINDALCO.NS', 'BPCL.NS', 'JSWSTEEL.NS', 'TATASTEEL.NS']

# Fetch historical data
start_date = "2020-01-01"
today = datetime.today().date()

results = []

for ticker in nifty50_tickers:
    try:
        df = yf.download(ticker, start=start_date, end=today.strftime('%Y-%m-%d'), auto_adjust=False)
        df.dropna(inplace=True)
        if df.empty:
            continue

        # Calculate Technical Indicators
        df['SMA50'] = ta.trend.sma_indicator(df['Close'], window=50).squeeze()
        df['SMA200'] = ta.trend.sma_indicator(df['Close'], window=200).squeeze()
        df['EMA21'] = ta.trend.ema_indicator(df['Close'], window=21).squeeze()
        df['MACD'] = ta.trend.macd(df['Close']).squeeze()
        df['RSI'] = ta.momentum.rsi(df['Close'], window=14).squeeze()
        df['ATR'] = ta.volatility.average_true_range(df['High'], df['Low'], df['Close'], window=14).squeeze()
        df['ADX'] = ta.trend.adx(df['High'], df['Low'], df['Close'], window=14).squeeze()
        df['Upper_BB'] = ta.volatility.bollinger_hband(df['Close'], window=20, window_dev=2).squeeze()
        df['Lower_BB'] = ta.volatility.bollinger_lband(df['Close'], window=20, window_dev=2).squeeze()

        # Price Patterns
        df['Bullish_Engulfing'] = (df['Open'].shift(1) > df['Close'].shift(1)) & (df['Close'] > df['Open']) & (
                df['Close'] > df['Open'].shift(1)) & (df['Open'] < df['Close'].shift(1))
        df['Golden_Cross'] = (df['SMA50'] > df['SMA200']) & (df['SMA50'].shift(1) < df['SMA200'].shift(1))
        df['Inverse_Head_Shoulders'] = (df['Low'].shift(2) > df['Low'].shift(1)) & (df['Low'].shift(1) < df['Low'])
        df['Double_Bottom'] = (df['Low'].shift(2) <= df['Low'].shift(1)) & (df['Low'].shift(1) > df['Low']) & (
                df['Close'] > df['SMA50'])
        df['Falling_Wedge'] = (df['High'].diff().rolling(5).mean() < 0) & (df['Close'] > df['SMA50'])

        latest = df.iloc[-1]
        if latest.name.date() == today and (
                latest['Bullish_Engulfing'] or latest['Golden_Cross'] or latest['Inverse_Head_Shoulders'] or
                latest['Double_Bottom'] or latest['Falling_Wedge']):
            # Recommended Buy Levels
            risk_per_share = latest['ATR'] * 1.5
            entry_price = latest['Close']
            stop_loss = latest['Low'] - (latest['ATR'] * 0.5)
            target_price = entry_price + (risk_per_share * 3)
            rrr = (target_price - entry_price) / (entry_price - stop_loss)

            results.append([
                ticker, "Bullish Signal", latest.name.date(),
                round(entry_price, 2), round(stop_loss, 2), round(target_price, 2), 10,
                round(risk_per_share, 2), round(latest['MACD'], 2), round(latest['RSI'], 2), round(latest['ATR'], 2),
                round(latest['ADX'], 2), round(latest['Upper_BB'], 2), round(latest['Lower_BB'], 2), round(rrr, 2)
            ])
    except Exception as e:
        print(f"Error processing {ticker}: {e}")

# Save results
if results:
    columns = ["Ticker", "Pattern", "Detected On", "Entry Price", "Stop Loss Price", "Target Price", "Days to Target",
               "Risk per Share", "MACD", "RSI", "ATR", "ADX", "Upper BB", "Lower BB", "RRR"]
    df_results = pd.DataFrame(results, columns=columns)
    df_results.to_excel(f"nifty50_signals_{today}.xlsx", index=False, engine='openpyxl')
    print(f"Signals saved: nifty50_signals_{today}.xlsx")
else:
    print("No bullish patterns detected today.")
