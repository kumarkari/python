import yfinance as yf
import pandas as pd
import matplotlib.pyplot as plt

ticker = 'TATAMOTORS.NS'
data = yf.download(ticker, start='2022-01-01', end='2025-01-28')
# Simple Moving Average (SMA)
def SMA(data, window):
    return data['Close'].rolling(window=window).mean()

# Exponential Moving Average (EMA)
def EMA(data, window):
    return data['Close'].ewm(span=window, adjust=False).mean()

# Moving Average Convergence Divergence (MACD)
def MACD(data):
    short_ema = EMA(data, 12)
    long_ema = EMA(data, 26)
    macd = short_ema - long_ema
    signal = macd.ewm(span=9, adjust=False).mean()
    return macd, signal

# Relative Strength Index (RSI)
def RSI(data, window=14):
    delta = data['Close'].diff(1)
    gain = delta.where(delta > 0, 0)
    loss = -delta.where(delta < 0, 0)
    avg_gain = gain.rolling(window=window).mean()
    avg_loss = loss.rolling(window=window).mean()
    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    return rsi

# Bollinger Bands
def BollingerBands(data, window=20):
    sma = SMA(data, window)
    std = data['Close'].rolling(window=window).std()
    upper_band = sma + (std * 2)
    lower_band = sma - (std * 2)
    return upper_band, lower_band

# Stochastic Oscillator
def StochasticOscillator(data, k_window=14, d_window=3):
    low_min = data['Low'].rolling(window=k_window).min()
    high_max = data['High'].rolling(window=k_window).max()
    k = 100 * (data['Close'] - low_min) / (high_max - low_min)
    d = k.rolling(window=d_window).mean()
    return k, d

# Calculate indicators
sma_50 = SMA(data, 50)
sma_200 = SMA(data, 200)
ema_50 = EMA(data, 50)
ema_200 = EMA(data, 200)
macd, signal = MACD(data)
rsi = RSI(data)
upper_band, lower_band = BollingerBands(data)
stoch_k, stoch_d = StochasticOscillator(data)

# Plot stock price
plt.figure(figsize=(16, 8))
plt.plot(data['Close'], label='Close Price')
plt.plot(sma_50, label='SMA 50')
plt.plot(sma_200, label='SMA 200')
plt.plot(ema_50, label='EMA 50')
plt.plot(ema_200, label='EMA 200')
plt.legend(loc='upper left')
plt.title('Tata Motors Stock Price with Moving Averages')
plt.show()

# Plot MACD and Signal
plt.figure(figsize=(16, 8))
plt.plot(macd, label='MACD')
plt.plot(signal, label='Signal')
plt.axhline(0, color='black', linestyle='--')
plt.legend(loc='upper left')
plt.title('Tata Motors MACD and Signal')
plt.show()

# Plot RSI
plt.figure(figsize=(16, 8))
plt.plot(rsi, label='RSI')
plt.axhline(30, color='red', linestyle='--')
plt.axhline(70, color='green', linestyle='--')
plt.legend(loc='upper left')
plt.title('Tata Motors RSI')
plt.show()



# Plot Stochastic Oscillator
plt.figure(figsize=(16, 8))
plt.plot(stoch_k, label='%K')
plt.plot(stoch_d, label='%D')
plt.axhline(20, color='red', linestyle='--')
plt.axhline(80, color='green', linestyle='--')
plt.legend(loc='upper left')
plt.title('Tata Motors Stochastic Oscillator')
plt.show()

# Plot Bollinger Bands
plt.figure(figsize=(16, 8))
plt.plot(data['Close'], label='Close Price')
plt.plot(sma, label='SMA 20')
plt.plot(upper_band, label='Upper Band')
plt.plot(lower_band, label='Lower Band')
plt.legend(loc='upper left')
plt.title('Tata Motors Bollinger Bands')
plt.show()