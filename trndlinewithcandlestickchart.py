import yfinance as yf
import mplfinance as mpf
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.dates import date2num

# Define the stock symbol and the date range for the historical data
stock_symbol = 'TCS.NS'  # Example: Tata Consultancy Services on NSE
start_date = '2020-01-01'
end_date = '2024-07-16'

# Fetch historical data from Yahoo Finance
stock_data = yf.download(stock_symbol, start=start_date, end=end_date)

# Convert the date index to matplotlib's date format
stock_data['Date'] = stock_data.index.map(date2num)

# Calculate the trendline
coeffs = np.polyfit(stock_data['Date'], stock_data['Close'], 1)
trendline = np.polyval(coeffs, stock_data['Date'])

# Plot the candlestick chart with the trendline
fig, ax = plt.subplots(figsize=(12, 6))

# Plot candlestick chart
mpf.plot(stock_data, type='candle', style='charles', ax=ax, show_nontrading=True, warn_too_much_data=len(stock_data) + 1)

# Plot trendline
ax.plot(stock_data.index, trendline, label='Trendline', color='orange')

plt.title(f'Historical Candlestick Chart for {stock_symbol}')
plt.xlabel('Date')
plt.ylabel('Price (INR)')
plt.legend()
plt.grid(True)
plt.show()
