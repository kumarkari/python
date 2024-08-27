import yfinance as yf
import pandas as pd

# List of NIFTY 50 stock tickers
nifty_50_tickers = [
    'INFY.NS','ITC.NS','ASIANPAINT.NS','BRITANNIA.NS','ICICIBANK.NS','HCLTECH.NS',
    'TCS.NS','LTIM.NS','TITAN.NS','DRREDDY.NS','HINDUNILVR.NS','SBIN.NS','TATACONSUM.NS','HDFCBANK.NS',
    'KOTAKBANK.NS','MARUTI.NS','BAJAJFINSV.NS','SBILIFE.NS','LT.NS','NESTLEIND.NS','AXISBANK.NS','CIPLA.NS',
    'BHARTIARTL.NS','HEROMOTOCO.NS','GRASIM.NS','DIVISLAB.NS','ADANIPORTS.NS','TECHM.NS','SUNPHARMA.NS','EICHERMOT.NS',
    'INDUSINDBK.NS','RELIANCE.NS','HDFCLIFE.NS','APOLLOHOSP.NS','M&M.NS','SHRIRAMFIN.NS','BAJFINANCE.NS','POWERGRID.NS',
    'ADANIENT.NS','BAJAJ-AUTO.NS','WIPRO.NS','ULTRACEMCO.NS','TATAMOTORS.NS','NTPC.NS','COALINDIA.NS','ONGC.NS','HINDALCO.NS',
    'BPCL.NS','JSWSTEEL.NS','TATASTEEL.NS'

]

# Function to calculate percentage change over a specific period
def calculate_growth(ticker, period='2y'):
    stock = yf.Ticker(ticker)
    hist = stock.history(period=period)
    if len(hist) == 0:
        return None
    return (hist['Close'].iloc[-1] - hist['Close'].iloc[0]) / hist['Close'].iloc[0] * 100

# Calculate growth for each stock
growth_data = []

for ticker in nifty_50_tickers:
    growth = calculate_growth(ticker)
    if growth is not None:
        growth_data.append({'Ticker': ticker, 'Growth (%)': growth})

# Create a DataFrame and sort by growth
growth_df = pd.DataFrame(growth_data)
growth_df = growth_df.sort_values(by='Growth (%)', ascending=False)

# Display the top growing stocks
print(growth_df.head(50))  # Top 10 growing stocks