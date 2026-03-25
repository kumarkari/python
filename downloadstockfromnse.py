import yfinance as yf
import pandas as pd

# Define the stock symbol and the date range for the historical data
stock_symbol = 'TCS.NS'  # Example: Tata Consultancy Services on NSE
start_date = '2023-01-01'
end_date = '2024-07-16'

# Fetch historical data from Yahoo Finance
stock_data = yf.download(stock_symbol, start=start_date, end=end_date)

# Save the data to an Excel file
stock_data.to_excel(f'{stock_symbol}_historical_data.xlsx')

print(f"Historical data for {stock_symbol} saved to '{stock_symbol}_historical_data.xlsx'.")
