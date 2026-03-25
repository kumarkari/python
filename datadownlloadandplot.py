import yfinance as yf
import pandas as pd
import matplotlib.pyplot as plt

# Define the stock symbol and the date range for the historical data
stock_symbol = 'TCS.NS'  # Example: Tata Consultancy Services on NSE
start_date = '2020-01-01'
end_date = '2024-07-16'

# Fetch historical data from Yahoo Finance
stock_data = yf.download(stock_symbol, start=start_date, end=end_date)

# Plot the historical closing prices
plt.figure(figsize=(12,6))
plt.plot(stock_data.index, stock_data['Close'], label='Close Price')
plt.title(f'Historical Closing Prices for {stock_symbol}')
plt.xlabel('Date')
plt.ylabel('Closing Price (INR)')
plt.legend()
plt.grid(True)
plt.show()
