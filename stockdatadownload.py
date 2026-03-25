import yfinance as yf
import pandas as pd

# Define the ticker symbol, start date, and end date
ticker_symbol = 'NSEI'  # Example: Apple Inc.
start_date = '2023-01-01'
end_date = '2024-07-15'

# Download the historical stock data
stock_data = yf.download(ticker_symbol, start=start_date, end=end_date)

# Save the historical data to a CSV file
output_file = f'{ticker_symbol}_historical_data.csv'
stock_data.to_csv(output_file)

print(f"Historical data for {ticker_symbol} saved to '{output_file}'")
