import pandas as pd
import yfinance as yf
import matplotlib.pyplot as plt
from numpy import ta
#from stockstats import StockDataFrame as Sdf

# Define the stock symbols
stock_symbols = ['DLF.NS', 'ITC.NS', 'ASIANPAINT.NS', ...]

# Define the parameters
sma_window = 50
ema_window = 20
macd_window = (12, 26, 9)
rsi_window = 14
bollinger_window = 20
stochastic_window = 14
obv_window = 20
adx_window = 14
fibonacci_window = 20
sar_window = 0.02


# Create a function to calculate the indicators
def calculate_indicators(df):
    # Calculate SMA
    df['SMA'] = df['Close'].rolling(window=sma_window).mean()

    # Calculate EMA
    df['EMA'] = df['Close'].ewm(span=ema_window).mean()

    # Calculate MACD
    df['MACD'], df['MACD_signal'], df['MACD_hist'] = ta.macd(df['Close'], fastperiod=macd_window,
                                                             slowperiod=macd_window, signalperiod=macd_window)

    # Calculate RSI
    df['RSI'] = ta.rsi(df['Close'], timeperiod=rsi_window)

    # Calculate Bollinger Bands
    df['Bollinger_Upper'], df['Bollinger_Lower'] = ta.bollinger_bands(df['Close'], timeperiod=bollinger_window,
                                                                      nbdevup=2, nbdevdn=2, matype=0)

    # Calculate Stochastic Oscillator
    df['Stochastic'] = ta.stochastic(df['High'], df['Low'], df['Close'], timeperiod=stochastic_window)

    # Calculate On-Balance Volume (OBV)
    df['OBV'] = ta.on_balance_volume(df['Close'], df['Volume'])

    # Calculate Average Directional Index (ADX)
    df['ADX'] = ta.adx(df['High'], df['Low'], df['Close'], timeperiod=adx_window)

    # Calculate Fibonacci Retracement
    df['Fibonacci'] = ta.fibonacci_retracement(df['High'], df['Low'])

    # Calculate Parabolic SAR (Stop and Reverse)
    df['SAR'] = ta.parabolic_sar(df['High'], df['Low'], acceleration=0.02, maximum=0.2)


# Create a function to identify stocks ready to rise
def identify_rising_stocks(stock_symbols):
    rising_stocks = []
    for stock in stock_symbols:
        df = yf.download(stock, period='1y')
        calculate_indicators(df)
        if (df['MACD'][-1] > df['MACD_signal'][-1] and df['RSI'][-1] < 70 and df['Bollinger_Upper'][-1] > df['Close'][
            -1]):
            rising_stocks.append(stock)
    return rising_stocks


# Identify stocks ready to rise
rising_stocks = identify_rising_stocks(stock_symbols)
print(rising_stocks)