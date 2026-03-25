import pandas as pd
import numpy as np
import yfinance as yf
import datetime as dt

# Fetch historical data
def fetch_data(ticker, start, end):
    return yf.download(ticker, start=start, end=end)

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

# On-Balance Volume (OBV)
def OBV(data):
    obv = np.where(data['Close'] > data['Close'].shift(1), data['Volume'],
                   np.where(data['Close'] < data['Close'].shift(1), -data['Volume'], 0))
    return obv.cumsum()

# Average Directional Index (ADX)
def ADX(data, window=14):
    high = data['High']
    low = data['Low']
    close = data['Close']

    plus_dm = high.diff()
    minus_dm = low.diff()
    plus_dm[plus_dm < 0] = 0
    minus_dm[minus_dm > 0] = 0

    tr1 = pd.DataFrame(high - low)
    tr2 = pd.DataFrame(abs(high - close.shift(1)))
    tr3 = pd.DataFrame(abs(low - close.shift(1)))
    true_range = pd.concat([tr1, tr2, tr3], axis=1, join='inner').max(axis=1)

    atr = true_range.rolling(window=window).mean()
    plus_di = 100 * (plus_dm.rolling(window=window).mean() / atr)
    minus_di = abs(100 * (minus_dm.rolling(window=window).mean() / atr))
    dx = (abs(plus_di - minus_di) / abs(plus_di + minus_di)) * 100
    adx = dx.rolling(window=window).mean()
    return adx

# Parabolic SAR
def ParabolicSAR(data, af=0.02, max_af=0.2):
    sar = data['Close'].copy()
    ep = sar[0]
    bull = True
    af = af
    for i in range(1, len(sar)):
        sar[i] = sar[i - 1] + af * (ep - sar[i - 1])
        if bull:
            if data['Low'][i] < sar[i]:
                bull = False
                sar[i] = ep
                af = 0.02
                ep = data['High'][i]
        else:
            if data['High'][i] > sar[i]:
                bull = True
                sar[i] = ep
                af = 0.02
                ep = data['Low'][i]
        if bull and data['High'][i] > ep:
            ep = data['High'][i]
            af = min(af + 0.02, max_af)
        elif not bull and data['Low'][i] < ep:
            ep = data['Low'][i]
            af = min(af + 0.02, max_af)
    return sar

# Recommendation based on calculated indicators
def recommendation(data):
    recommendation_list = []

    for ticker in data:
        stock_data = data[ticker]
        macd, signal = MACD(stock_data)
        rsi = RSI(stock_data)
        upper_band, lower_band = BollingerBands(stock_data)
        stoch_k, stoch_d = StochasticOscillator(stock_data)
        obv = OBV(stock_data)
        adx = ADX(stock_data)
        sar = ParabolicSAR(stock_data)

        buy_signals = []
        sell_signals = []
        buy_prices = []
        sell_prices = []

        # MACD Crossover
        macd_cross = (macd > signal).astype(bool)  # Convert to boolean
        buy_macd = macd_cross & (
            ~macd_cross.shift(1).fillna(False).astype(bool))  # Handle NaN values and apply the negation
        sell_macd = (~macd_cross).astype(bool) & macd_cross.shift(1).fillna(False).astype(bool)
        buy_prices.extend(stock_data['Close'][buy_macd].tolist())
        sell_prices.extend(stock_data['Close'][sell_macd].tolist())
        if macd.iloc[-1] > signal.iloc[-1]:
            buy_signals.append('MACD Bullish')
        else:
            sell_signals.append('MACD Bearish')

        # RSI
        if rsi.iloc[-1] < 30:
            buy_signals.append('RSI Oversold')
            buy_prices.append(stock_data['Close'].iloc[-1])
        elif rsi.iloc[-1] > 70:
            sell_signals.append('RSI Overbought')
            sell_prices.append(stock_data['Close'].iloc[-1])

        # Bollinger Bands
        bb_buy = stock_data['Close'] < lower_band
        bb_sell = stock_data['Close'] > upper_band
        buy_prices.extend(stock_data['Close'][bb_buy].tolist())
        sell_prices.extend(stock_data['Close'][bb_sell].tolist())
        if stock_data['Close'].iloc[-1] < lower_band.iloc[-1]:
            buy_signals.append('Bollinger Bands Buy')
        elif stock_data['Close'].iloc[-1] > upper_band.iloc[-1]:
            sell_signals.append('Bollinger Bands Sell')

        # Stochastic Oscillator
        if stoch_k.iloc[-1] < 20:
            buy_signals.append('Stochastic Oscillator Buy')
            buy_prices.append(stock_data['Close'].iloc[-1])
        elif stoch_k.iloc[-1] > 80:
            sell_signals.append('Stochastic Oscillator Sell')
            sell_prices.append(stock_data['Close'].iloc[-1])

        # ADX
        if adx.iloc[-1] > 25:
            buy_signals.append('ADX Strong Trend')

        # Parabolic SAR
        if stock_data['Close'].iloc[-1] > sar.iloc[-1]:
            buy_signals.append('Parabolic SAR Bullish')
            buy_prices.append(stock_data['Close'].iloc[-1])
        else:
            sell_signals.append('Parabolic SAR Bearish')
            sell_prices.append(stock_data['Close'].iloc[-1])

        # Find the best buy and sell prices
        best_buy_price = min(buy_prices) if buy_prices else None
        best_sell_price = max(sell_prices) if sell_prices else None

        recommendation = 'Buy' if len(buy_signals) > len(sell_signals) else 'Sell'
        recommendation_list.append((ticker, recommendation, buy_signals, sell_signals, best_buy_price, best_sell_price))

    return recommendation_list

# Main function to fetch data and generate recommendations
def main(tickers):
    end = dt.date.today()
    start = end - dt.timedelta(days=365 * 2)

    data = {}
    for ticker in tickers:
        data[ticker] = fetch_data(ticker, start, end)

    recommendations = recommendation(data)

    for rec in recommendations:
        stock_data = data[rec[0]]
        current_price = stock_data['Close'].iloc[-1]  # Fetch the most recent closing price
        print(f"Stock: {rec[0]}")
        print(f"Recommendation: {rec[1]}")
        print(f"Current Price: {current_price:.2f}")
        print(f"Buy Signals: {rec[2]}")
        print(f"Sell Signals: {rec[3]}")
        print(f"Best Buy Price: {rec[4]}")
        print(f"Best Sell Price: {rec[5]}")
        print("-" * 50)
        print(end)
        print(start)

# Example usage
# tickers = ['3MINDIA.NS','INFY.NS','ITC.NS','ASIANPAINT.NS','BRITANNIA.NS','ICICIBANK.NS','HCLTECH.NS',
#     'TCS.NS','LTIM.NS','TITAN.NS','DRREDDY.NS','HINDUNILVR.NS','SBIN.NS','TATACONSUM.NS','HDFCBANK.NS',
#     'KOTAKBANK.NS','MARUTI.NS','BAJAJFINSV.NS','SBILIFE.NS','LT.NS','NESTLEIND.NS','AXISBANK.NS','CIPLA.NS',
#     'BHARTIARTL.NS','HEROMOTOCO.NS','GRASIM.NS','DIVISLAB.NS','ADANIPORTS.NS','TECHM.NS','SUNPHARMA.NS','EICHERMOT.NS',
#     'INDUSINDBK.NS','RELIANCE.NS','HDFCLIFE.NS','APOLLOHOSP.NS','M&M.NS','SHRIRAMFIN.NS','BAJFINANCE.NS','POWERGRID.NS',
#     'ADANIENT.NS','BAJAJ-AUTO.NS','WIPRO.NS','ULTRACEMCO.NS','TATAMOTORS.NS','NTPC.NS','COALINDIA.NS','ONGC.NS','HINDALCO.NS',
#     'BPCL.NS','JSWSTEEL.NS','TATASTEEL.NS']  # Replace with your preferred tickers
tickers =['SHALPAINTS.NS']

main(tickers)
