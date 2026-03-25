import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from fyers_apiv3 import fyersModel

client_id = "WBYO3219Z9-100"
access_token = "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJpc3MiOiJhcGkuZnllcnMuaW4iLCJpYXQiOjE3MjI5MjQzNDcsImV4cCI6MTcyMjk5MDY0NywibmJmIjoxNzIyOTI0MzQ3LCJhdWQiOlsieDowIiwieDoxIiwieDoyIiwiZDoxIiwiZDoyIiwieDoxIiwieDowIl0sInN1YiI6ImFjY2Vzc190b2tlbiIsImF0X2hhc2giOiJnQUFBQUFCbXNiMDc1Q3dKU3FfdDZlVS1FakVwU1hhSVJWWUtScG90alI1NFE4YjIzX0Nwd3hNSFpzdnVnR0lUVTllSmF1QnVycFJWeFpsNWdZUVluTjJYSmtBUFA4X2wxa081cFJOZGpURHlqYUNsMWd4b09RQT0iLCJkaXNwbGF5X25hbWUiOiJWQVJVTiBLVU1BUiBLQVJJIiwib21zIjoiSzEiLCJoc21fa2V5IjoiMzFkZmI1MWM3NTZlZWY5MGQzYzlhMWFlY2U0MTg4OGIwNWI4ZjExMGMyMTZjMWZhMjI3NDgyZDciLCJmeV9pZCI6IllWMTAwNjgiLCJhcHBUeXBlIjoxMDAsInBvYV9mbGFnIjoiTiJ9.Pv2pR2gm-SlCut-dU4Bv_9-H5cTsKL7JETREjl0lpJ8"

# Initialize the FyersModel instance
fyers = fyersModel.FyersModel(client_id=client_id, is_async=False, token=access_token, log_path="")

# Fetch historical data
data = {
    "symbol": "NSE:TATAMOTORS-EQ",
    "resolution": "5",
    "date_format": "1",
    "range_from": "2024-06-01",
    "range_to": "2025-01-31",
    "cont_flag": "1"
}

response = fyers.history(data=data)
print("API Response:", response)  # Debug: Print the entire response

# Check if 'candles' key exists in the response
if 'candles' in response:
    df = pd.DataFrame(response['candles'], columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
    print(df)

    # Calculate indicators
    df['200_day_sma'] = df['close'].rolling(window=200).mean()
    df['200_day_avg_vol'] = df['volume'].rolling(window=200).mean()

    # Fibonacci retracement levels based on the recent high and low
    recent_high = df['high'].max()
    recent_low = df['low'].min()
    diff = recent_high - recent_low

    levels = {
        "0.236": recent_high - diff * 0.236,
        "0.382": recent_high - diff * 0.382,
        "0.500": recent_high - diff * 0.500,
        "0.618": recent_high - diff * 0.618,
        "0.786": recent_high - diff * 0.786,
        "1.000": recent_low
    }

    # Trading logic
    buy_flag = False
    initial_capital = 100000  # Initial capital
    position_size = 0.02 * initial_capital  # Risk 2% of capital per trade
    stop_loss_pct = 0.02  # 2% stop loss
    take_profit_pct = 0.05  # 5% take profit
    positive_Profit = 0
    Negative_profit = 0

    for index, row in df.iterrows():
        if row['close'] > row['200_day_sma'] and row['volume'] > row['200_day_avg_vol']:
            if not buy_flag and row['close'] > levels["0.618"]:  # Example condition using Fibonacci level
                entry_price = row['close']
                stop_loss = entry_price * (1 - stop_loss_pct)
                take_profit = entry_price * (1 + take_profit_pct)
                buy_flag = True
                print(f"Buy at {entry_price} on {row['timestamp']}")

        elif row['close'] < row['200_day_sma'] and row['volume'] > row['200_day_avg_vol']:
            if buy_flag:
                exit_price = row['close']
                profit = exit_price - entry_price
                print(f"Sell at {exit_price} on {row['timestamp']}, Profit: {profit}")
                buy_flag = False

        if buy_flag:
            current_price = row['close']
            if current_price <= stop_loss:
                print(f"Stop-loss triggered at {stop_loss} on {row['timestamp']}")
                buy_flag = False
            elif current_price >= take_profit:
                print(f"Take-profit reached at {take_profit} on {row['timestamp']}")
                buy_flag = False

    if profit < 0:
        Negative_profit = Negative_profit + 1
    else:
        positive_Profit = positive_Profit + 1

print(f"Profit: {positive_Profit}")
print(f"Negative_profit: {Negative_profit}")