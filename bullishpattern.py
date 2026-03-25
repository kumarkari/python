import yfinance as yf
import pandas as pd
import numpy as np
import ta
from datetime import datetime

# List of Nifty 50 stocks (Replace with updated tickers if needed)
nifty50_tickers = ['INFY.NS', 'ITC.NS', 'ASIANPAINT.NS', 'BRITANNIA.NS', 'ICICIBANK.NS', 'HCLTECH.NS',
           'TCS.NS', 'LTIM.NS', 'TITAN.NS', 'DRREDDY.NS', 'HINDUNILVR.NS', 'SBIN.NS', 'TATACONSUM.NS', 'HDFCBANK.NS',
           'KOTAKBANK.NS', 'MARUTI.NS', 'BAJAJFINSV.NS', 'SBILIFE.NS', 'LT.NS', 'NESTLEIND.NS', 'AXISBANK.NS', 'CIPLA.NS',
           'BHARTIARTL.NS', 'HEROMOTOCO.NS', 'GRASIM.NS', 'DIVISLAB.NS', 'ADANIPORTS.NS', 'TECHM.NS', 'SUNPHARMA.NS', 'EICHERMOT.NS',
           'INDUSINDBK.NS', 'RELIANCE.NS', 'HDFCLIFE.NS', 'APOLLOHOSP.NS', 'M&M.NS', 'SHRIRAMFIN.NS', 'BAJFINANCE.NS', 'POWERGRID.NS',
           'ADANIENT.NS', 'BAJAJ-AUTO.NS', 'WIPRO.NS', 'ULTRACEMCO.NS', 'TATAMOTORS.NS', 'NTPC.NS', 'COALINDIA.NS', 'ONGC.NS', 'HINDALCO.NS',
           'BPCL.NS', 'JSWSTEEL.NS', 'TATASTEEL.NS']

# Fetch historical data
start_date = "2020-01-01"
end_date = datetime.today().strftime('%Y-%m-%d')

results = []

for ticker in nifty50_tickers:
    try:
        df = yf.download(ticker, start=start_date, end=end_date)
        df.dropna(inplace=True)

        if df.empty:
            print(f"No data for {ticker}")
            continue

        # Calculate Technical Indicators
        df['SMA50'] = ta.trend.sma_indicator(df['Close'], window=50)
        df['SMA200'] = ta.trend.sma_indicator(df['Close'], window=200)
        df['MACD'] = ta.trend.macd(df['Close'])
        df['MACD_Signal'] = ta.trend.macd_signal(df['Close'])
        df['MACD_Hist'] = ta.trend.macd_diff(df['Close'])
        df['RSI'] = ta.momentum.rsi(df['Close'], window=14)
        df['ATR'] = ta.volatility.average_true_range(df['High'], df['Low'], df['Close'], window=14)
        df['VBR'] = ta.volume.volume_weighted_average_price(df['High'], df['Low'], df['Close'], df['Volume'], window=20)
        df['ADX'] = ta.trend.adx(df['High'], df['Low'], df['Close'], window=14)
        df['Upper_BB'] = ta.volatility.bollinger_hband(df['Close'], window=20, window_dev=2)
        df['Stoch_RSI'] = ta.momentum.stochrsi(df['Close'], window=14)

        # Bullish Engulfing Pattern
        df['Bullish_Engulfing'] = (df['Open'].shift(1) > df['Close'].shift(1)) & (df['Close'] > df['Open']) & (
                    df['Close'] > df['Open'].shift(1)) & (df['Open'] < df['Close'].shift(1))

        # Price Crossover (50 SMA crossing above 200 SMA - Golden Cross)
        df['Golden_Cross'] = (df['SMA50'] > df['SMA200']) & (df['SMA50'].shift(1) < df['SMA200'].shift(1))

        latest = df.iloc[-1]
        if latest['Bullish_Engulfing'] or latest['Golden_Cross'] or (latest['Close'] > latest['Upper_BB']) or (
                latest['ADX'] > 25 and latest['Stoch_RSI'] < 20):
            risk_per_share = latest['ATR'] * 1.5
            breakout_price = latest['High']
            stop_loss = latest['Low']
            entry_price = latest['Close']
            target_price = entry_price + (risk_per_share * 3)  # RRR of 1:3
            rrr = (target_price - entry_price) / (entry_price - stop_loss)

            results.append([
                ticker, "Bullish Engulfing" if latest['Bullish_Engulfing'] else "Golden Cross", latest.name.date(),
                entry_price, stop_loss, breakout_price,
                10, risk_per_share, latest['MACD'], latest['VBR'], latest['RSI'], latest['MACD_Hist'], latest['ATR'],
                latest['ADX'], latest['Upper_BB'], latest['Stoch_RSI'], round(rrr, 2)
            ])
    except Exception as e:
        print(f"Error processing {ticker}: {e}")

# Ensure data is written to Excel
if results:
    columns = ["Ticker", "Pattern", "Detected On", "Entry Price", "Stop Loss Price", "Breakout Price", "Days to Target",
               "Risk per Share", "MACD", "VBR", "RSI", "MACD Hist", "ATR", "ADX", "Upper BB", "Stoch RSI", "RRR"]
    df_results = pd.DataFrame(results, columns=columns)
    df_results.to_excel("nifty50_bullish_signals.xlsx", index=False, engine='openpyxl')
    print("Excel file saved: nifty50_bullish_signals.xlsx")
else:
    print("No bullish patterns detected in any stock.")
