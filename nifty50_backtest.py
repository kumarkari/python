import yfinance as yf
import pandas as pd
import numpy as np
import ta
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import datetime

# List of Nifty 50 stocks (Example subset)
nifty50_tickers = [
    "RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS", "ICICIBANK.NS", "HINDUNILVR.NS", "KOTAKBANK.NS", "LT.NS",
    "AXISBANK.NS", "SBIN.NS", "ITC.NS", "BAJFINANCE.NS", "MARUTI.NS", "ASIANPAINT.NS", "HCLTECH.NS", "SUNPHARMA.NS"
]


def calculate_indicators(df):
    """Calculate key technical indicators for the backtest."""
    df['SMA50'] = ta.trend.sma_indicator(df['Close'], window=50)
    df['SMA200'] = ta.trend.sma_indicator(df['Close'], window=200)
    df['MACD'] = ta.trend.macd(df['Close'], window_slow=26, window_fast=12)
    df['MACD_Signal'] = ta.trend.macd_signal(df['Close'])
    df['MACD_Hist'] = df['MACD'] - df['MACD_Signal']
    df['RSI'] = ta.momentum.rsi(df['Close'], window=14)
    df['ATR'] = ta.volatility.average_true_range(df['High'], df['Low'], df['Close'], window=14)
    df['VWAP'] = ta.volume.volume_weighted_average_price(df['High'], df['Low'], df['Close'], df['Volume'], window=20)
    df['ADX'] = ta.trend.adx(df['High'], df['Low'], df['Close'], window=14)
    df['Upper_BB'] = ta.volatility.bollinger_hband(df['Close'], window=20, window_dev=2)
    df['Stoch_RSI'] = ta.momentum.stochrsi(df['Close'], window=14)

    # Bullish Engulfing Pattern
    df['Bullish_Engulfing'] = (
            (df['Open'].shift(1) > df['Close'].shift(1)) &
            (df['Close'] > df['Open']) &
            (df['Close'] > df['Open'].shift(1)) &
            (df['Open'] < df['Close'].shift(1))
    )

    # Golden Cross
    df['Golden_Cross'] = (df['SMA50'] > df['SMA200']) & (df['SMA50'].shift(1) <= df['SMA200'].shift(1))

    return df


def backtest_strategy(df):
    """Execute the backtest on the stock data."""
    trades = []
    position_open = False
    entry_price = 0
    stop_loss = 0
    target_price = 0
    entry_date = None
    max_holding_days = 10

    for i in range(len(df)):
        if position_open:
            days_in_trade = (df.index[i] - entry_date).days
            current_low = df['Low'].iloc[i]
            current_high = df['High'].iloc[i]

            # Exit conditions
            if current_low <= stop_loss:
                exit_price = stop_loss
                exit_type = 'Stop Loss'
                position_open = False
            elif current_high >= target_price:
                exit_price = target_price
                exit_type = 'Target'
                position_open = False
            elif days_in_trade >= max_holding_days:
                exit_price = df['Close'].iloc[i]
                exit_type = 'Time Exit'
                position_open = False
            else:
                continue

            # Calculate trade results
            returns = (exit_price - entry_price) / entry_price * 100
            trades.append({
                'Entry Date': entry_date,
                'Exit Date': df.index[i],
                'Entry Price': entry_price,
                'Exit Price': exit_price,
                'Exit Type': exit_type,
                'Returns (%)': returns,
                'Holding Days': days_in_trade
            })

        else:
            # Entry conditions
            row = df.iloc[i]
            if row['Bullish_Engulfing'] or row['Golden_Cross'] or (row['Close'] > row['Upper_BB']) or (
                    row['ADX'] > 25 and row['Stoch_RSI'] < 20):
                entry_price = row['Close']
                risk_per_share = row['ATR'] * 1.5
                stop_loss = entry_price - risk_per_share
                target_price = entry_price + (risk_per_share * 3)
                entry_date = df.index[i]
                position_open = True

    return pd.DataFrame(trades)


# Fetch data and run backtest
start_date = "2020-01-01"
end_date = datetime.today().strftime('%Y-%m-%d')

all_trades = []
for ticker in nifty50_tickers:
    try:
        df = yf.download(ticker, start=start_date, end=end_date)
        df = calculate_indicators(df).dropna()
        if len(df) < 200:  # Ensure enough data for indicators
            continue
        trades = backtest_strategy(df)
        trades['Ticker'] = ticker
        all_trades.append(trades)
    except Exception as e:
        print(f"Error processing {ticker}: {e}")

if all_trades:
    results = pd.concat(all_trades).reset_index(drop=True)
    results.to_excel("backtest_results.xlsx", index=False)

    # Performance Report
    total_trades = len(results)
    winning_trades = results[results['Returns (%)'] > 0]
    win_rate = len(winning_trades) / total_trades * 100
    avg_return = results['Returns (%)'].mean()
    max_drawdown = results['Returns (%)'].min()

    print(f"Backtest Results:")
    print(f"Total Trades: {total_trades}")
    print(f"Win Rate: {win_rate:.2f}%")
    print(f"Average Return: {avg_return:.2f}%")
    print(f"Max Drawdown: {max_drawdown:.2f}%")

    # Visualization
    plt.figure(figsize=(12, 5))

    # Win vs Loss Pie Chart
    plt.subplot(1, 3, 1)
    labels = ['Winning Trades', 'Losing Trades']
    sizes = [len(winning_trades), total_trades - len(winning_trades)]
    plt.pie(sizes, labels=labels, autopct='%1.1f%%', colors=['green', 'red'])
    plt.title("Winning vs Losing Trades")

    # Histogram of Returns
    plt.subplot(1, 3, 2)
    sns.histplot(results['Returns (%)'], bins=20, kde=True, color='blue')
    plt.xlabel("Trade Returns (%)")
    plt.ylabel("Frequency")
    plt.title("Trade Returns Distribution")

    # Cumulative Returns Over Time
    plt.subplot(1, 3, 3)
    results['Cumulative Returns'] = results['Returns (%)'].cumsum()
    plt.plot(results['Entry Date'], results['Cumulative Returns'], color='purple')
    plt.xlabel("Date")
    plt.ylabel("Cumulative Returns (%)")
    plt.title("Cumulative Returns Over Time")

    plt.tight_layout()
    plt.show()
else:
    print("No trades executed during backtest period.")
