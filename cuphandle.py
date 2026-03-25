import yfinance as yf
import pandas as pd
import matplotlib.pyplot as plt

# Function to identify the Cup and Handle pattern
def identify_cup_and_handle(df):
    # Calculate the moving average (to smooth the data)
    df['SMA'] = df['Close'].rolling(window=50).mean()

    # Identify the lowest point in the cup (before the handle)
    cup_start = df['SMA'].idxmin()
    cup_end = df['SMA'][cup_start:].idxmax()

    # Convert to integer index (in case it's a Pandas timestamp index)
    cup_start = df.index.get_loc(cup_start)
    cup_end = df.index.get_loc(cup_end)

    # Ensure that there is a handle forming
    handle_start = cup_end
    handle_end = handle_start + int(0.1 * (cup_end - cup_start))

    # Ensure handle_end does not go out of bounds
    handle_end = min(handle_end, len(df) - 1)

    handle_min = df['Close'].iloc[handle_start:handle_end].min()

    # Check conditions for a valid Cup and Handle pattern
    if (handle_min > df['Close'].iloc[cup_start]) and (handle_min < df['Close'].iloc[cup_end]):
        entry_point = handle_min
        exit_point = df['Close'].iloc[cup_end] + (df['Close'].iloc[cup_end] - handle_min)
        return True, entry_point, exit_point
    return False, None, None

# Function to scan multiple stocks for the pattern
def scan_stocks(stock_list, period='2y'):
    signals = []
    for stock in stock_list:
        df = yf.download(stock, period=period)
        is_cup_and_handle, entry_point, exit_point = identify_cup_and_handle(df)
        if is_cup_and_handle:
            signals.append({'Stock': stock, 'Entry Point': entry_point, 'Exit Point': exit_point})
    return pd.DataFrame(signals)

# List of stocks to scan
stocks_to_scan = ['INFY.NS','ITC.NS','ASIANPAINT.NS','BRITANNIA.NS','ICICIBANK.NS','HCLTECH.NS',
    'TCS.NS','LTIM.NS','TITAN.NS','DRREDDY.NS','HINDUNILVR.NS','SBIN.NS','TATACONSUM.NS','HDFCBANK.NS',
    'KOTAKBANK.NS','MARUTI.NS','BAJAJFINSV.NS','SBILIFE.NS','LT.NS','NESTLEIND.NS','AXISBANK.NS','CIPLA.NS',
    'BHARTIARTL.NS','HEROMOTOCO.NS','GRASIM.NS','DIVISLAB.NS','ADANIPORTS.NS','TECHM.NS','SUNPHARMA.NS','EICHERMOT.NS',
    'INDUSINDBK.NS','RELIANCE.NS','HDFCLIFE.NS','APOLLOHOSP.NS','M&M.NS','SHRIRAMFIN.NS','BAJFINANCE.NS','POWERGRID.NS',
    'ADANIENT.NS','BAJAJ-AUTO.NS','WIPRO.NS','ULTRACEMCO.NS','TATAMOTORS.NS','NTPC.NS','COALINDIA.NS','ONGC.NS','HINDALCO.NS',
    'BPCL.NS','JSWSTEEL.NS','TATASTEEL.NS']

# Scan stocks and display results
signals_df = scan_stocks(stocks_to_scan)
print(signals_df)

# If you want to visualize a stock with a potential Cup and Handle pattern
for stock in signals_df['Stock']:
    df = yf.download(stock, period='2y')
    df['Close'].plot(title=f'{stock} Cup and Handle Pattern')
    plt.show()