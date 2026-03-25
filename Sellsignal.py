import pandas as pd
import pandas_ta as ta
import yfinance as yf
import matplotlib.pyplot as plt
import numpy as np


# Fetch stock data
def fetch_stock_data(symbol, period):
    data = yf.download(symbol, period=period)
    return data


# Generate buy and sell signals
def generate_signals(data):
    # Calculate SMAs
    data['SMA_50'] = ta.sma(data['Close'], length=50)
    data['SMA_200'] = ta.sma(data['Close'], length=200)

    # Calculate Bollinger Bands
    data['BB_Middle'] = ta.sma(data['Close'], length=20)
    data['BB_Upper'] = data['BB_Middle'] + 2 * data['Close'].rolling(window=20).std()
    data['BB_Lower'] = data['BB_Middle'] - 2 * data['Close'].rolling(window=20).std()

    # Calculate MACD
    data['MACD_12_26_9'] = ta.macd(data['Close'], fast=12, slow=26, signal=9)

    # Generate sell signals
    data['Sell_Signal'] = np.where(
        (data['SMA_50'] < data['SMA_200']) &
        (data['Close'] < data['BB_Lower']) &
        (data['MACD_12_26_9'] < 0),
        -1, 0)

    return data


# Plot the data
def plot_data(data):
    plt.figure(figsize=(14, 8))
    plt.plot(data['Close'], label='Close Price', alpha=0.5)
    plt.plot(data['SMA_50'], label='50-Day SMA', alpha=0.75, color='blue')
    plt.plot(data['SMA_200'], label='200-Day SMA', alpha=0.75, color='orange')
    plt.plot(data['BB_Middle'], label='Bollinger Band Middle', alpha=0.75, color='red')
    plt.plot(data['BB_Upper'], label='Bollinger Band Upper', alpha=0.75, color='red', linestyle='--')
    plt.plot(data['BB_Lower'], label='Bollinger Band Lower', alpha=0.75, color='red', linestyle='--')
    plt.plot(data[data['Sell_Signal'] == -1].index, data['Close'][data['Sell_Signal'] == -1], 'v', markersize=10,
             color='r', lw=0, label='Sell Signal')
    plt.title('Stock Price with Sell Signals')
    plt.legend()
    plt.show()


# Main function
def main():
    symbol = 'SBI.NS'  # Replace with your desired stock symbol
    period = '1d'  # Replace with your desired period (e.g., '1d', '5d', '1mo', etc.)

    data = fetch_stock_data(symbol, period)
    data = generate_signals(data)
    plot_data(data)

    # Print sell signals
    sell_signals = data[data['Sell_Signal'] == -1]
    if not sell_signals.empty:
        print("Sell Signals:")
        print(sell_signals[['Close', 'Sell_Signal']])
    else:
        print("No sell signals found.")


if __name__ == "__main__":
    main()