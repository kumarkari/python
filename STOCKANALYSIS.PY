import yfinance as yf
import matplotlib.pyplot as plt

# Define the ticker symbol for NIFTY 50
ticker = '^SBIN'
start_date = '2023-01-01'
end_date = '2024-08-05'

# Fetch historical data for NIFTY 50
nifty_data = yf.download(ticker, start=start_date, end=end_date)

# Calculate Moving Averages
nifty_data['20_MA'] = nifty_data['Close'].rolling(window=20).mean()
nifty_data['50_MA'] = nifty_data['Close'].rolling(window=50).mean()

# Plot the index's closing price and moving averages
plt.figure(figsize=(14, 7))
plt.plot(nifty_data['Close'], label='Closing Price')
plt.plot(nifty_data['20_MA'], label='20-Day MA', color='orange')
plt.plot(nifty_data['50_MA'], label='50-Day MA', color='red')
plt.title('NIFTY 50 Index Price and Moving Averages')
plt.xlabel('Date')
plt.ylabel('Price (INR)')
plt.legend()
plt.grid(True)
plt.show()
