import pandas as pd
import numpy as np
import ta
from datetime import datetime
from fyers_api import fyersModel
import webbrowser

# Initialize Fyers API credentials
client_id = 'WBYO3219Z9-100'
secret_key = '3XXEY56FDI'
redirect_uri = 'https://127.0.0.1'
grant_type = 'authorization_code'
response_type = 'code'
state = 'sample'
eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJpc3MiOiJhcGkubG9naW4uZnllcnMuaW4iLCJpYXQiOjE3MjI5MjQzMDQsImV4cCI6MTcyMjk1NDMwNCwibmJmIjoxNzIyOTIzNzA0LCJhdWQiOiJbXCJ4OjBcIiwgXCJ4OjFcIiwgXCJ4OjJcIiwgXCJkOjFcIiwgXCJkOjJcIiwgXCJ4OjFcIiwgXCJ4OjBcIl0iLCJzdWIiOiJhdXRoX2NvZGUiLCJkaXNwbGF5X25hbWUiOiJZVjEwMDY4Iiwib21zIjoiSzEiLCJoc21fa2V5IjoiMzFkZmI1MWM3NTZlZWY5MGQzYzlhMWFlY2U0MTg4OGIwNWI4ZjExMGMyMTZjMWZhMjI3NDgyZDciLCJub25jZSI6IiIsImFwcF9pZCI6IldCWU8zMjE5WjkiLCJ1dWlkIjoiZWRiMjRlMTA4M2M3NDU3NGJkZTkxYzg0YTlmODEyNjciLCJpcEFkZHIiOiIwLjAuMC4wIiwic2NvcGUiOiIifQ.51M4gh1J-FPN3eVhXWOKR11ZFLsUo6MyfsQLpbpqw1w
# Create session model
session = fyersModel.SessionModel(client_id=client_id, redirect_uri=redirect_uri, response_type=response_type, state=state, secret_key=secret_key, grant_type=grant_type)

# Generate auth code URL
auth_code_url = session.generate_authcode()
print(auth_code_url)
webbrowser.open(auth_code_url)

# After generating auth code, paste it here
auth_code = 'PASTE_AUTH_CODE_HERE'
session.set_token(auth_code)
response = session.generate_token()

# Extract access token
try:
    access_token = response["access_token"]
except Exception as e:
    print(e, response)

# Initialize Fyers model
fyers = fyersModel.FyersModel(client_id=client_id, token=access_token)

# List of Nifty 50 stocks
nifty50_tickers = [
    'INFY', 'ITC', 'ASIANPAINT', 'BRITANNIA', 'ICICIBANK', 'HCLTECH',
    'TCS', 'LTIM', 'TITAN', 'DRREDDY', 'HINDUNILVR', 'SBIN', 'TATACONSUM', 'HDFCBANK',
    'KOTAKBANK', 'MARUTI', 'BAJAJFINSV', 'SBILIFE', 'LT', 'NESTLEIND', 'AXISBANK', 'CIPLA',
    'BHARTIARTL', 'HEROMOTOCO', 'GRASIM', 'DIVISLAB', 'ADANIPORTS', 'TECHM', 'SUNPHARMA',
    'EICHERMOT', 'INDUSINDBK', 'RELIANCE', 'HDFCLIFE', 'APOLLOHOSP', 'M&M', 'SHRIRAMFIN',
    'BAJFINANCE', 'POWERGRID', 'ADANIENT', 'BAJAJ-AUTO', 'WIPRO', 'ULTRACEMCO', 'TATAMOTORS',
    'NTPC', 'COALINDIA', 'ONGC', 'HINDALCO', 'BPCL', 'JSWSTEEL', 'TATASTEEL']

# Fetch historical data
start_date = "2020-01-01"
today = datetime.today().date()

results = []

for ticker in nifty50_tickers:
    try:
        print(f"Processing {ticker}")
        data = fyers.history({"symbol": f"NSE:{ticker}-EQ", "resolution": "D", "date_format": "1", "range_from": start_date, "range_to": today.strftime('%Y-%m-%d'), "cont_flag": "1"})
        df = pd.DataFrame(data['candles'], columns=['date', 'open', 'high', 'low', 'close', 'volume'])
        print(f"Downloaded data for {ticker}, shape: {df.shape}")
        df.dropna(inplace=True)
        print(f"Data after dropping NA for {ticker}, shape: {df.shape}")
        if df.empty:
            print(f"No data for {ticker} after dropping NA")
            continue

        # Calculate indicators and ensure they are 1-dimensional
        indicators = {
            'SMA50': ta.trend.sma_indicator(df['close'], window=50).values.flatten(),
            'SMA200': ta.trend.sma_indicator(df['close'], window=200).values.flatten(),
            'EMA21': ta.trend.ema_indicator(df['close'], window=21).values.flatten(),
            'MACD': ta.trend.macd(df['close']).values.flatten(),
            'RSI': ta.momentum.rsi(df['close'], window=14).values.flatten(),
            'ATR': ta.volatility.average_true_range(df['high'], df['low'], df['close'], window=14).values.flatten(),
            'ADX': ta.trend.adx(df['high'], df['low'], df['close'], window=14).values.flatten(),
            'Upper_BB': ta.volatility.bollinger_hband(df['close'], window=20, window_dev=2).values.flatten(),
            'Lower_BB': ta.volatility.bollinger_lband(df['close'], window=20, window_dev=2).values.flatten()
        }

        # Print shapes of indicators
        for key, value in indicators.items():
            print(f"{ticker} - {key} shape: {value.shape}")

        # Assign indicators to DataFrame
        for key, value in indicators.items():
            df[key] = value  # Ensure 1D assignment

        # Print DataFrame shape after adding indicators
        print(f"DataFrame shape after adding indicators for {ticker}: {df.shape}")

        # Price Patterns
        df['Bullish_Engulfing'] = (df['open'].shift(1) > df['close'].shift(1)) & (df['close'] > df['open']) & (
                df['close'] > df['open'].shift(1)) & (df['open'] < df['close'].shift(1))
        df['Golden_Cross'] = (df['SMA50'] > df['SMA200']) & (df['SMA50'].shift(1) < df['SMA200'].shift(1))
        df['Inverse_Head_Shoulders'] = (df['low'].shift(2) > df['low'].shift(1)) & (df['low'].shift(1) < df['low'])
        df['Double_Bottom'] = (df['low'].shift(2) <= df['low'].shift(1)) & (df['low'].shift(1) > df['low']) & (
                df['close'] > df['SMA50'])
        df['Falling_Wedge'] = (df['high'].diff().rolling(5).mean() < 0) & (df['close'] > df['SMA50'])

        latest = df.iloc[-1]
        print(f"Latest data for {ticker}: {latest}")

        if latest.name.date() == today and (
                latest['Bullish_Engulfing'] or latest['Golden_Cross'] or latest['Inverse_Head_Shoulders'] or
                latest['Double_Bottom'] or latest['Falling_Wedge']):
            # Recommended Buy Levels
            risk_per_share = latest['ATR'] * 1.5
            entry_price = latest['close']
            stop_loss = latest['low'] - (latest['ATR'] * 0.5)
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