import pandas as pd
import numpy as np
import yfinance as yf
import matplotlib.pyplot as plt


def calculate_moving_averages(df, short_window=50, long_window=200):
    df['Short_MA'] = df['Close'].rolling(window=short_window).mean()
    df['Long_MA'] = df['Close'].rolling(window=long_window).mean()
    return df


def calculate_rsi(df, window=14):
    delta = df['Close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()
    rs = gain / loss
    df['RSI'] = 100 - (100 / (1 + rs))
    return df


def calculate_macd(df, short_window=12, long_window=26, signal_window=9):
    df['EMA_12'] = df['Close'].ewm(span=short_window, adjust=False).mean()
    df['EMA_26'] = df['Close'].ewm(span=long_window, adjust=False).mean()
    df['MACD'] = df['EMA_12'] - df['EMA_26']
    df['Signal_Line'] = df['MACD'].ewm(span=signal_window, adjust=False).mean()
    return df


def load_stock_data(ticker, start, end):
    df = yf.download(ticker, start=start, end=end)
    return df


def identify_growing_stocks(df):
    # Apply technical indicators
    df = calculate_moving_averages(df)
    df = calculate_rsi(df)
    df = calculate_macd(df)

    # Identify growing conditions
    growing_stocks = df[(df['Short_MA'] > df['Long_MA']) & (df['RSI'] > 50) & (df['MACD'] > df['Signal_Line'])]

    return growing_stocks


# Example usage
if __name__ == "__main__":
    ticker = 'ZOMATO.NS'
    start_date = '2022-01-01'
    end_date = '2024-07-21'

    df = load_stock_data(ticker, start_date, end_date)
    growing_stocks = identify_growing_stocks(df)

    print(growing_stocks.tail())  # Print the most recent entries of growing stocks

    # Plot for visualization
    plt.figure(figsize=(14, 7))
    plt.plot(df['Close'], label='Close Price')
    plt.plot(df['Short_MA'], label='50-Day MA')
    plt.plot(df['Long_MA'], label='200-Day MA')
    plt.title(f'{ticker} Price with Moving Averages')
    plt.legend()
    plt.show()
