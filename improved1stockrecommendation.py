import pandas as pd
import numpy as np
import yfinance as yf
import datetime as dt
from scipy.stats import linregress


# Fetch Data with Error Handling
def fetch_data(ticker, start, end):
    try:
        data = yf.download(ticker, start=start, end=end, progress=False)
        if data.empty or 'Close' not in data:
            print(f"No valid data found for {ticker}")
            return None
        return data.dropna()  # Remove NaN values
    except Exception as e:
        print(f"Error fetching data for {ticker}: {str(e)}")
        return None


# Technical Indicators
def MACD(data):
    short_ema = data['Close'].ewm(span=12, adjust=False).mean()
    long_ema = data['Close'].ewm(span=26, adjust=False).mean()
    macd = short_ema - long_ema
    signal = macd.ewm(span=9, adjust=False).mean()
    return macd, signal


def RSI(data, period=14):
    delta = data['Close'].diff()
    gain = np.where(delta > 0, delta, 0)
    loss = np.where(delta < 0, -delta, 0)

    avg_gain = pd.Series(gain).rolling(window=period, min_periods=1).mean()
    avg_loss = pd.Series(loss).rolling(window=period, min_periods=1).mean()

    rs = avg_gain / (avg_loss + 1e-6)
    rsi = 100 - (100 / (1 + rs))
    return pd.Series(rsi, index=data.index)


def BollingerBands(data, window=20, num_std=2):
    rolling_mean = data['Close'].rolling(window=window).mean()
    rolling_std = data['Close'].rolling(window=window).std()
    upper_band = rolling_mean + (num_std * rolling_std)
    lower_band = rolling_mean - (num_std * rolling_std)
    return upper_band, lower_band


def ADX(data, period=14):
    high = data['High'].diff()
    low = data['Low'].diff()
    up_move = np.where(high > low, high, 0)
    down_move = np.where(low > high, low, 0)

    plus_di = 100 * (pd.Series(up_move).rolling(window=period).sum() / data['Close'])
    minus_di = 100 * (pd.Series(down_move).rolling(window=period).sum() / data['Close'])

    dx = 100 * np.abs(plus_di - minus_di) / (plus_di + minus_di + 1e-6)
    adx = dx.rolling(window=period).mean()
    return pd.Series(adx, index=data.index)


def OBV(data):
    obv = (np.sign(data['Close'].diff()) * data['Volume']).fillna(0).cumsum()
    return pd.Series(obv, index=data.index)


# Trend Calculation
def calculate_trend(data, window=30):
    """Calculate price trend using linear regression"""
    if len(data) < window:
        return 'Unknown'
    x = np.arange(len(data[-window:]))
    slope, _, _, _, _ = linregress(x, data['Close'][-window:])
    return 'Upward' if slope > 0 else 'Downward'


# Volatility Analysis
def calculate_volatility(data, window=20):
    if len(data) < window:
        return np.nan
    return data['Close'].rolling(window=window).std().iloc[-1]


# Generate Recommendation
def generate_recommendation(data):
    if data is None or len(data) < 30:
        return None

    analysis = {
        'score': 0,
        'signals': [],
        'entry_points': [],
        'exit_points': [],
        'stop_loss': None,
        'take_profit': None,
        'trend': calculate_trend(data),
        'volatility': calculate_volatility(data)
    }

    # MACD Analysis
    macd, signal = MACD(data)
    if macd.iloc[-1] > signal.iloc[-1]:
        analysis['score'] += 1.5
        analysis['signals'].append('MACD Bullish Crossover')
        analysis['entry_points'].append(data['Close'].iloc[-1] * 0.98)  # 2% below current

    # RSI Analysis
    rsi = RSI(data)
    if rsi.iloc[-1] < 35:
        analysis['score'] += 1.2
        analysis['signals'].append('RSI Oversold')
    elif rsi.iloc[-1] > 65:
        analysis['score'] -= 1.2
        analysis['signals'].append('RSI Overbought')

    # Bollinger Bands Analysis
    upper_band, lower_band = BollingerBands(data)
    if data['Close'].iloc[-1] < lower_band.iloc[-1]:
        analysis['score'] += 1.0
        analysis['signals'].append('Below Lower Bollinger Band')
        analysis['entry_points'].append(lower_band.iloc[-1])
    elif data['Close'].iloc[-1] > upper_band.iloc[-1]:
        analysis['score'] -= 1.0
        analysis['signals'].append('Above Upper Bollinger Band')

    # ADX Analysis
    adx = ADX(data)
    if adx.iloc[-1] > 25:
        analysis['score'] += 0.5 if analysis['trend'] == 'Upward' else -0.5

    # Volume Analysis
    obv = OBV(data)
    obv_trend = calculate_trend(pd.DataFrame({'Close': obv}))
    if obv_trend == 'Upward' and analysis['trend'] == 'Upward':
        analysis['score'] += 0.8

    # Risk Management
    if analysis['entry_points']:
        recent_low = data['Low'].tail(14).min()
        analysis['stop_loss'] = recent_low * 0.97
        analysis['take_profit'] = data['Close'].iloc[-1] * 1.15

    return analysis


# Main Execution
def main(tickers):
    end = dt.date.today()
    start = end - dt.timedelta(days=365 * 2)

    recommendations = []
    for ticker in tickers:
        data = fetch_data(ticker, start, end)
        if data is None:
            continue

        analysis = generate_recommendation(data)
        if analysis is None:
            continue

        # ✅ Fetch Live Stock Price Instead of Yesterday’s Close
        try:
            current_price = round(yf.Ticker(ticker).history(period="1d")['Close'].iloc[-1], 2)
        except:
            current_price = round(data['Close'].iloc[-1], 2)  # Fallback to last close if error

        recommendations.append({
            'Ticker': ticker,
            'Current Price': current_price,  # ✅ Live Price
            'Recommendation': 'Strong Buy' if analysis['score'] >= 3 else
            'Buy' if analysis['score'] >= 1.5 else
            'Neutral' if analysis['score'] >= -1 else 'Sell',
            'Score': round(analysis['score'], 2),
            'Trend': analysis['trend'],
            'Volatility': round(analysis['volatility'], 2),
            'Signals': ', '.join(analysis['signals'])
        })

    # for ticker in tickers:
    #     data = fetch_data(ticker, start, end)
    #     if data is None:
    #         continue
    #
    #     analysis = generate_recommendation(data)
    #     if analysis is None:
    #         continue
    #
    #     recommendations.append({
    #         'Ticker': ticker,
    #         'Current Price': round(data['Close'].iloc[-1], 2),
    #         'Recommendation': 'Strong Buy' if analysis['score'] >= 3 else
    #                           'Buy' if analysis['score'] >= 1.5 else
    #                           'Neutral' if analysis['score'] >= -1 else 'Sell',
    #         'Score': round(analysis['score'], 2),
    #         'Trend': analysis['trend'],
    #         'Volatility': round(analysis['volatility'], 2),
    #         'Signals': ', '.join(analysis['signals'])
    #     })

    df = pd.DataFrame(recommendations).sort_values(by='Score', ascending=False)
    print(df.to_string(index=False))


# Example Usage
# tickers = ['3MINDIA.NS','INFY.NS','ITC.NS','ASIANPAINT.NS','BRITANNIA.NS','ICICIBANK.NS','HCLTECH.NS',
#     'TCS.NS','LTIM.NS','TITAN.NS','DRREDDY.NS','HINDUNILVR.NS','SBIN.NS','TATACONSUM.NS','HDFCBANK.NS',
#     'KOTAKBANK.NS','MARUTI.NS','BAJAJFINSV.NS','SBILIFE.NS','LT.NS','NESTLEIND.NS','AXISBANK.NS','CIPLA.NS',
#     'BHARTIARTL.NS','HEROMOTOCO.NS','GRASIM.NS','DIVISLAB.NS','ADANIPORTS.NS','TECHM.NS','SUNPHARMA.NS','EICHERMOT.NS',
#     'INDUSINDBK.NS','RELIANCE.NS','HDFCLIFE.NS','APOLLOHOSP.NS','M&M.NS','SHRIRAMFIN.NS','BAJFINANCE.NS','POWERGRID.NS',
#     'ADANIENT.NS','BAJAJ-AUTO.NS','WIPRO.NS','ULTRACEMCO.NS','TATAMOTORS.NS','NTPC.NS','COALINDIA.NS','ONGC.NS','HINDALCO.NS',
#     'BPCL.NS','JSWSTEEL.NS','TATASTEEL.NS']  # Replace with your preferred tickers
tickers =['ZENTEC.NS']
main(tickers)
