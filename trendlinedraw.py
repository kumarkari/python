import yfinance as yf
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Define the stock symbol and the date range for the historical data
stock_symbol = 'TCS.NS'  # Example: Tata Consultancy Services on NSE
start_date = '2020-01-01'
end_date = '2024-07-30'

# Fetch historical data from Yahoo Finance
stock_data = yf.download(stock_symbol, start=start_date, end=end_date)

# Extract the closing prices and corresponding dates
closing_prices = stock_data['Close']
dates = stock_data.index

# Convert dates to numerical format for trendline calculation
numeric_dates = np.arange(len(dates))

# Calculate the trendline using numpy's polyfit function
trendline = np.polyfit(numeric_dates, closing_prices, 1)
trendline_fn = np.poly1d(trendline)

# Plot the historical closing prices
plt.figure(figsize=(12, 6))
plt.plot(dates, closing_prices, label='Close Price')
plt.plot(dates, trendline_fn(numeric_dates), label='Trendline', linestyle='--', color='red')
plt.title(f'Historical Closing Prices for {stock_symbol}')
plt.xlabel('Date')
plt.ylabel('Closing Price (INR)')
plt.legend()
plt.grid(True)
plt.show()
