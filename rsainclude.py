import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from fyers_apiv3 import fyersModel
import talib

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
    "range_to": "2024-08-06",
    "cont_flag": "1"
}

response = fyers.history(data=data)
print("API Response:", response)  # Debug: Print the entire response

# Check if 'candles' key exists in the response
if 'candles' in response:
    df = pd.DataFrame(response['candles'], columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
    print(df)

    # Calculate technical indicators
    df['200_day_sma'] = df['close'].rolling(window=200).mean()
    df['200_day_avg_vol'] = df['volume'].rolling(window=200).mean()

    # Calculate MACD
    df['macd'], df['macd_signal'], _ = MACD(df['close'], fastperiod=12, slowperiod=26, signalperiod=9)

    # Calculate SAR
    df['sar'] = SAR(df['high'], df['low'], acceleration=0.02, maximum=0.2)

    # Calculate Fibonacci levels
    max_price = df['close'].max()
    min_price = df['close'].min()
    df['fib_0.236'] = max_price - (max_price - min_price) * 0.236
    df['fib_0.382'] = max_price - (max_price - min_price) * 0.382
    df['fib_0.5'] = max_price - (max_price - min_price) * 0.5
    df['fib_0.618'] = max_price - (max_price - min_price) * 0.618

    # Trading logic
    buy_flag = False
    initial_capital = 100000  # Initial capital
    position_size = 0.02 * initial_capital  # Risk 2% of capital per trade
    stop_loss_pct = 0.02  # 2% stop loss
    take_profit_pct = 0.05  # 5% take profit
    positive_Profit = 0
    Negative_profit = 0

    for index, row in df.iterrows():
        # Buy condition
        if (row['close'] > row['200_day_sma']) and (row['volume'] > row['200_day_avg_vol']) and \
                (row['macd'] > row['macd_signal']) and (row['sar'] < row['close']):
            if not buy_flag:
                entry_price = row['close']
                stop_loss = entry_price * (1 - stop_loss_pct)
                take_profit = entry_price * (1 + take_profit_pct)
                buy_flag = True
                print(f"Buy at {entry_price} on {row['timestamp']}")

        # Sell condition
        elif (row['close'] < row['200_day_sma']) or (row['macd'] < row['macd_signal']) or \
                (row['sar'] > row['close']):
            if buy_flag:
                exit_price = row['close']
                profit = exit_price - entry_price
                if profit < 0:
                    Negative_profit += 1
                else:
                    positive_Profit += 1
                print(f"Sell at {exit_price} on {row['timestamp']}, Profit: {profit}")
                buy_flag = False

        # Check for stop-loss or take-profit
        if buy_flag:
            current_price = row['close']
            if current_price <= stop_loss:
                print(f"Stop-loss triggered at {stop_loss} on {row['timestamp']}")
                buy_flag = False
            elif current_price >= take_profit:
                print(f"Take-profit reached at {take_profit} on {row['timestamp']}")
                buy_flag = False

    print(f"Positive Profit: {positive_Profit}")
    print(f"Negative Profit: {Negative_profit}")