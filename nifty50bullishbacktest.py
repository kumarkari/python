import yfinance as yf
import pandas as pd
import numpy as np
import ta
import matplotlib.pyplot as plt
import seaborn as sns


def backtest_strategy(ticker, start_date, end_date):
    df = yf.download(ticker, start=start_date, end=end_date)
    df['SMA50'] = ta.trend.sma_indicator(df['Close'], window=50)
    df['SMA200'] = ta.trend.sma_indicator(df['Close'], window=200)
    df['MACD'] = ta.trend.macd(df['Close'], window_slow=26, window_fast=12)
    df['MACD_Signal'] = ta.trend.macd_signal(df['Close'], window_slow=26, window_fast=12)
    df['RSI'] = ta.momentum.rsi(df['Close'], window=14)
    df['ADX'] = ta.trend.adx(df['High'], df['Low'], df['Close'], window=14)
    df['ATR'] = ta.volatility.average_true_range(df['High'], df['Low'], df['Close'], window=14)
    df['Upper_BB'], df['Lower_BB'] = ta.volatility.bollinger_hband(df['Close'],
                                                                   window=20), ta.volatility.bollinger_lband(
        df['Close'], window=20)
    df['Stoch_RSI'] = ta.momentum.stochrsi(df['Close'], window=14)

    df['Golden_Cross'] = (df['SMA50'] > df['SMA200']) & (df['SMA50'].shift(1) <= df['SMA200'].shift(1))
    df['MACD_Cross'] = (df['MACD'] > df['MACD_Signal']) & (df['MACD'].shift(1) <= df['MACD_Signal'].shift(1))
    df['Valid_Entry'] = (df['Golden_Cross'] | df['MACD_Cross']) & (df['RSI'] > 55) & (df['ADX'] > 20) & (
                df['Stoch_RSI'] < 20)

    trades = []
    position_open = False
    max_holding_days = 20

    for i in range(len(df)):
        if not position_open and df['Valid_Entry'].iloc[i]:
            entry_price = df['Close'].iloc[i]
            stop_loss = entry_price - (df['ATR'].iloc[i] * 1.5)
            target_price = entry_price + (df['ATR'].iloc[i] * 3)
            position_open = True
            entry_date = df.index[i]
        elif position_open:
            days_in_trade = (df.index[i] - entry_date).days
            if df['Low'].iloc[i] <= stop_loss:
                trades.append({'Entry Date': entry_date, 'Exit Date': df.index[i],
                               'Return (%)': ((stop_loss - entry_price) / entry_price) * 100,
                               'Exit Reason': 'Stop Loss'})
                position_open = False
            elif df['High'].iloc[i] >= target_price:
                trades.append({'Entry Date': entry_date, 'Exit Date': df.index[i],
                               'Return (%)': ((target_price - entry_price) / entry_price) * 100,
                               'Exit Reason': 'Target'})
                position_open = False
            elif days_in_trade >= max_holding_days:
                trades.append({'Entry Date': entry_date, 'Exit Date': df.index[i],
                               'Return (%)': ((df['Close'].iloc[i] - entry_price) / entry_price) * 100,
                               'Exit Reason': 'Time Exit'})
                position_open = False

    results = pd.DataFrame(trades)
    if not results.empty:
        results['Cumulative Returns'] = results['Return (%)'].cumsum()
        results.to_excel('backtest_results.xlsx', index=False)

        plt.figure(figsize=(12, 6))
        plt.subplot(2, 1, 1)
        plt.plot(results['Entry Date'], results['Cumulative Returns'], label='Equity Curve', color='purple')
        plt.xlabel("Date")
        plt.ylabel("Cumulative Returns (%)")
        plt.title("Equity Curve Over Time")
        plt.legend()

        plt.subplot(2, 1, 2)
        sns.histplot(results['Return (%)'], bins=20, kde=True, color='blue')
        plt.xlabel("Trade Returns (%)")
        plt.ylabel("Frequency")
        plt.title("Distribution of Trade Returns")

        plt.tight_layout()
        plt.show()

        print(f"Total Trades: {len(results)}")
        print(f"Win Rate: {len(results[results['Return (%)'] > 0]) / len(results) * 100:.2f}%")
        print(f"Average Return: {results['Return (%)'].mean():.2f}%")
        print(f"Max Drawdown: {results['Return (%)'].min():.2f}%")


# Run the updated backtest
backtest_strategy("NTPC.NS", "2024-10-01", "2025-02-14")
