import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from fyers_apiv3 import fyersModel

client_id = "WBYO3219Z9-100"
access_token = "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJpc3MiOiJhcGkuZnllcnMuaW4iLCJpYXQiOjE3MjI5MjQzNDcsImV4cCI6MTcyMjk5MDY0NywibmJmIjoxNzIyOTI0MzQ3LCJhdWQiOlsieDowIiwieDoxIiwieDoyIiwiZDoxIiwiZDoyIiwieDoxIiwieDowIl0sInN1YiI6ImFjY2Vzc190b2tlbiIsImF0X2hhc2giOiJnQUFBQUFCbXNiMDc1Q3dKU3FfdDZlVS1FakVwU1hhSVJWWUtScG90alI1NFE4YjIzX0Nwd3hNSFpzdnVnR0lUVTllSmF1QnVycFJWeFpsNWdZUVluTjJYSmtBUFA4X2wxa081cFJOZGpURHlqYUNsMWd4b09RQT0iLCJkaXNwbGF5X25hbWUiOiJWQVJVTiBLVU1BUiBLQVJJIiwib21zIjoiSzEiLCJoc21fa2V5IjoiMzFkZmI1MWM3NTZlZWY5MGQzYzlhMWFlY2U0MTg4OGIwNWI4ZjExMGMyMTZjMWZhMjI3NDgyZDciLCJmeV9pZCI6IllWMTAwNjgiLCJhcHBUeXBlIjoxMDAsInBvYV9mbGFnIjoiTiJ9.Pv2pR2gm-SlCut-dU4Bv_9-H5cTsKL7JETREjl0lpJ8"

# Initialize the FyersModel instance
fyers = fyersModel.FyersModel(client_id=client_id, is_async=False, token=access_token, log_path="")

data = {
    "symbol": "NSE:KALYANKJIL-EQ",
    "resolution": "5",
    "date_format": "1",
    "range_from": "2015-01-05",
    "range_to": "2024-08-06",
    "cont_flag": "1"
}

# Fetch historical data
response = fyers.history(data=data)
df = pd.DataFrame(response['candles'], columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
df['timestamp'] = pd.to_datetime(df['timestamp'], unit='s')
df.set_index('timestamp', inplace=True)

# Calculate the 200-period SMA
df['200_period_sma'] = df['close'].rolling(window=200).mean()

# Initialize columns for tracking
df['position'] = 0  # 1 for long, -1 for short, 0 for neutral
df['strategy_returns'] = 0
initial_capital = 100000  # Starting capital
capital = initial_capital
positions = 0
buy_flag = 0
stop_loss = 0.98  # 2% stop loss
take_profit = 1.05  # 5% take profit

# Backtesting strategy
for i in range(1, len(df)):
    # Buy Signal
    if df['close'].iloc[i] > df['200_period_sma'].iloc[i] and df['close'].iloc[i - 1] <= df['200_period_sma'].iloc[i - 1]:
        df.at[df.index[i], 'position'] = 1
        buy_price = df['close'].iloc[i]
        buy_flag = 1

    # Sell Signal
    elif df['close'].iloc[i] < df['200_period_sma'].iloc[i] and df['close'].iloc[i - 1] >= df['200_period_sma'].iloc[i - 1]:
        df.at[df.index[i], 'position'] = -1
        buy_flag = 0

    # Stop Loss or Take Profit
    if buy_flag == 1:
        if df['close'].iloc[i] <= buy_price * stop_loss or df['close'].iloc[i] >= buy_price * take_profit:
            df.at[df.index[i], 'position'] = -1  # Exit position
            buy_flag = 0

# Calculate returns
df['returns'] = df['close'].pct_change()
df['strategy_returns'] = df['returns'] * df['position'].shift(1)

# Calculate cumulative returns
df['cumulative_returns'] = (1 + df['returns']).cumprod() - 1
df['cumulative_strategy_returns'] = (1 + df['strategy_returns']).cumprod() - 1

# Calculate performance metrics
total_return = df['cumulative_strategy_returns'].iloc[-1]
buy_and_hold_return = df['cumulative_returns'].iloc[-1]
drawdown = df['cumulative_strategy_returns'] - df['cumulative_strategy_returns'].cummax()
max_drawdown = drawdown.min()

# Plot results
plt.figure(figsize=(12, 6))
plt.plot(df['cumulative_returns'], label='Buy and Hold')
plt.plot(df['cumulative_strategy_returns'], label='SMA Strategy')
plt.legend()
plt.title('Strategy vs. Buy and Hold')
plt.xlabel('Date')
plt.ylabel('Cumulative Returns')
plt.show()

# Summary statistics
print(f"Total return of strategy: {total_return:.2f}")
print(f"Total return of buy and hold: {buy_and_hold_return:.2f}")
print(f"Maximum drawdown: {max_drawdown:.2f}")
