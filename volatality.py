import yfinance as yf
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Define the stock symbols and time period
stock_symbols = ['INFY.NS','ITC.NS','ASIANPAINT.NS','BRITANNIA.NS','ICICIBANK.NS']
start_date = '2023-01-01'
end_date = '2024-09-05'

# Fetch historical stock data
stock_data = {}
for symbol in stock_symbols:
    stock_data[symbol] = yf.download(symbol, start=start_date, end=end_date)

# Calculate daily returns and historical volatility for each stock
for symbol in stock_symbols:
    stock_data[symbol]['Daily Return'] = stock_data[symbol]['Adj Close'].pct_change()
    window = 30  # 30-day historical volatility
    stock_data[symbol]['Hist Volatility'] = stock_data[symbol]['Daily Return'].rolling(window=window).std() * np.sqrt(252)  # Annualizing

# Print the historical volatility and stock price variation based on volume
for symbol in stock_symbols:
    print(f'Historical Volatility for {symbol}:')
    print(stock_data[symbol][['Hist Volatility', 'Volume']].tail())
    print()

# Plot the historical volatility for each stock
plt.figure(figsize=(10, 6))
for symbol in stock_symbols:
    plt.plot(stock_data[symbol].index, stock_data[symbol]['Hist Volatility'], label=symbol)
plt.title('Historical Volatility')
plt.xlabel('Date')
plt.ylabel('Volatility')
plt.legend()
plt.grid(True)
plt.show()

# Plot the stock price and volume for each stock
for symbol in stock_symbols:
    plt.figure(figsize=(10, 6))
    plt.subplot(2, 1, 1)
    plt.plot(stock_data[symbol].index, stock_data[symbol]['Close'])
    plt.title(f'{symbol} Stock Price')
    plt.xlabel('Date')
    plt.ylabel('Price')
    plt.grid(True)

    plt.subplot(2, 1, 2)
    plt.bar(stock_data[symbol].index, stock_data[symbol]['Volume'])
    plt.title(f'{symbol} Stock Volume')
    plt.xlabel('Date')
    plt.ylabel('Volume')
    plt.grid(True)

    plt.tight_layout()
    plt.show()

# Calculate the number of sell and buy orders on a weekly basis
for symbol in stock_symbols:
    stock_data[symbol]['Week'] = stock_data[symbol].index.to_period('W')
    stock_data[symbol]['Buy'] = np.where(stock_data[symbol]['Daily Return'] > 0, 1, 0)
    stock_data[symbol]['Sell'] = np.where(stock_data[symbol]['Daily Return'] < 0, 1, 0)
    weekly_orders = stock_data[symbol].groupby('Week').agg({'Buy': 'sum', 'Sell': 'sum'})
    print(f'Weekly Orders for {symbol}:')
    print(weekly_orders)
    print()