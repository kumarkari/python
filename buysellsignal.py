import pandas as pd
import numpy as np
import yfinance as yf
import datetime as dt
import matplotlib.pyplot as plt
from matplotlib.dates import DateFormatter
from datetime import datetime
import os
import pytz

def fetch_data(ticker, start, end):
    try:
        df = yf.download(ticker, start=start, end=end, auto_adjust=True)
        if df.empty or len(df) < 50:
            print(f"No or insufficient data for {ticker}: {len(df)} rows")
            return None

        print(f"Raw columns for {ticker}: {df.columns}")

        if isinstance(df.columns, pd.MultiIndex):
            try:
                df = df.xs(ticker, level='Ticker', axis=1, drop_level=True)
            except KeyError:
                df.columns = ['Open', 'High', 'Low', 'Close', 'Volume', 'Adj Close'][:len(df.columns)]

        if all(col == ticker for col in df.columns):
            df.columns = ['Open', 'High', 'Low', 'Close', 'Volume', 'Adj Close'][:len(df.columns)]

        required_columns = ['Close', 'High', 'Low', 'Volume']
        if not all(col in df.columns for col in required_columns):
            print(f"Missing required columns for {ticker}: {df.columns}")
            return None

        if not all(isinstance(df[col], pd.Series) for col in required_columns):
            print(f"Invalid column types for {ticker}: {df.dtypes}")
            return None

        if df[required_columns].isna().any().any():
            print(f"NaN values found in critical columns for {ticker}")
            return None

        print(f"Data for {ticker} fetched successfully. Columns: {df.columns}")
        return df
    except Exception as e:
        print(f"Error fetching data for {ticker}: {str(e)}")
        return None


def SMA(data, window):
    return data['Close'].rolling(window=window).mean()


def EMA(data, window):
    return data['Close'].ewm(span=window, adjust=False).mean()


def MACD(data):
    short_ema = EMA(data, 12)
    long_ema = EMA(data, 26)
    macd = short_ema - long_ema
    signal = macd.ewm(span=9, adjust=False).mean()
    return macd, signal


def RSI(data, window=14):
    delta = data['Close'].diff()
    gain = delta.where(delta > 0, 0)
    loss = -delta.where(delta < 0, 0)
    avg_gain = gain.rolling(window=window).mean()
    avg_loss = loss.rolling(window=window).mean()
    rs = avg_gain / avg_loss.where(avg_loss != 0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return rsi


def BollingerBands(data, window=20):
    sma = SMA(data, window)
    std = data['Close'].rolling(window=window).std()
    upper_band = sma + (std * 2)
    lower_band = sma - (std * 2)
    return upper_band, lower_band


def StochasticOscillator(data, k_window=14, d_window=3):
    low_min = data['Low'].rolling(window=k_window).min()
    high_max = data['High'].rolling(window=k_window).max()
    k = 100 * (data['Close'] - low_min) / (high_max - low_min)
    d = k.rolling(window=d_window).mean()
    return k, d


def OBV(data):
    obv = [0]
    for i in range(1, len(data)):
        if data['Close'].iloc[i] > data['Close'].iloc[i - 1]:
            obv.append(obv[-1] + data['Volume'].iloc[i])
        elif data['Close'].iloc[i] < data['Close'].iloc[i - 1]:
            obv.append(obv[-1] - data['Volume'].iloc[i])
        else:
            obv.append(obv[-1])
    return pd.Series(obv, index=data.index)


def ADX(data, window=14):
    high = data['High']
    low = data['Low']
    close = data['Close']

    plus_dm = high.diff()
    minus_dm = low.diff()
    plus_dm = plus_dm.where(plus_dm > 0, 0)
    minus_dm = minus_dm.where(minus_dm < 0, 0).abs()

    tr1 = high - low
    tr2 = abs(high - close.shift(1))
    tr3 = abs(low - close.shift(1))
    true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

    atr = true_range.rolling(window=window).mean()
    plus_di = 100 * (plus_dm.rolling(window=window).mean() / atr.where(atr != 0, np.nan))
    minus_di = 100 * (minus_dm.rolling(window=window).mean() / atr.where(atr != 0, np.nan))
    dx = abs(plus_di - minus_di) / (plus_di + minus_di).where((plus_di + minus_di) != 0, np.nan) * 100
    adx = dx.rolling(window=window).mean()
    return adx


def ParabolicSAR(data, af=0.02, max_af=0.2):
    high = data['High'].to_numpy()
    low = data['Low'].to_numpy()
    close = data['Close'].to_numpy()

    sar = np.zeros(len(close))
    trend = True
    ep = high[0]
    af_val = af

    sar[0] = low[0]

    for i in range(1, len(close)):
        sar[i] = sar[i - 1] + af_val * (ep - sar[i - 1])

        if trend:
            if low[i] < sar[i]:
                trend = False
                sar[i] = ep
                ep = low[i]
                af_val = af
            else:
                if high[i] > ep:
                    ep = high[i]
                    af_val = min(af_val + af, max_af)
        else:
            if high[i] > sar[i]:
                trend = True
                sar[i] = ep
                ep = high[i]
                af_val = af
            else:
                if low[i] < ep:
                    ep = low[i]
                    af_val = min(af_val + af, max_af)

    return pd.Series(sar, index=data.index)


def detect_pattern(data):
    data = data[['Open', 'Close', 'High', 'Low']].copy()
    patterns = {}

    window = data.iloc[-20:].copy()
    if len(window) < 20:
        return None

    current_close = data['Close'].iloc[-1]
    prev_close = data['Close'].iloc[-2]

    # Bullish Engulfing
    last_two = data.iloc[-2:]
    patterns['bullish_engulfing'] = (last_two['Close'].iloc[-2] < last_two['Open'].iloc[-2] and
                                     last_two['Close'].iloc[-1] > last_two['Open'].iloc[-1] and
                                     last_two['Close'].iloc[-1] > last_two['Open'].iloc[-2] and
                                     last_two['Open'].iloc[-1] < last_two['Close'].iloc[-2])

    # Bearish Engulfing
    patterns['bearish_engulfing'] = (last_two['Close'].iloc[-2] > last_two['Open'].iloc[-2] and
                                     last_two['Close'].iloc[-1] < last_two['Open'].iloc[-1] and
                                     last_two['Close'].iloc[-1] < last_two['Open'].iloc[-2] and
                                     last_two['Open'].iloc[-1] > last_two['Close'].iloc[-2])

    # Double Bottom
    lows = window['Low'].rolling(window=5).min()
    patterns['double_bottom'] = (len(lows[lows == lows.iloc[-1]]) >= 2 and
                                 lows.iloc[-2] == lows.iloc[-1] and
                                 window['Close'].iloc[-3] > lows.iloc[-1])

    # Double Top
    highs = window['High'].rolling(window=5).max()
    patterns['double_top'] = (len(highs[highs == highs.iloc[-1]]) >= 2 and
                              highs.iloc[-2] == highs.iloc[-1] and
                              window['Close'].iloc[-3] < highs.iloc[-1])

    # Cup and Handle
    cup_min = window['Low'].min()
    cup_max = window['High'].max()
    handle = window['Close'].iloc[-5:].std() < window['Close'].iloc[-10:-5].std() / 2
    patterns['cup_and_handle'] = (cup_min < cup_max * 0.9 and handle and current_close > cup_max)

    # Head and Shoulders
    peaks = window['High'].rolling(window=5).max()
    patterns['head_and_shoulders'] = (len(peaks[peaks == peaks.iloc[-1]]) >= 1 and
                                      peaks.iloc[-3] < peaks.iloc[-2] and
                                      peaks.iloc[-1] < peaks.iloc[-2] and
                                      current_close < peaks.iloc[-2])

    # Inverse Head and Shoulders
    troughs = window['Low'].rolling(window=5).min()
    patterns['inverse_head_and_shoulders'] = (len(troughs[troughs == troughs.iloc[-1]]) >= 1 and
                                              troughs.iloc[-3] > troughs.iloc[-2] and
                                              troughs.iloc[-1] > troughs.iloc[-2] and
                                              current_close > troughs.iloc[-2])

    # Bullish Flag/Pennant
    uptrend = window['Close'].iloc[0] < current_close
    flag = window['High'].iloc[-5:].max() - window['Low'].iloc[-5:].min() < (
                window['High'].iloc[-10:-5].max() - window['Low'].iloc[-10:-5].min()) * 0.3
    patterns['bullish_flag'] = uptrend and flag

    # Bearish Flag/Pennant
    downtrend = window['Close'].iloc[0] > current_close
    bear_flag = window['High'].iloc[-5:].max() - window['Low'].iloc[-5:].min() < (
                window['High'].iloc[-10:-5].max() - window['Low'].iloc[-10:-5].min()) * 0.3
    patterns['bearish_flag'] = downtrend and bear_flag

    # Ascending Triangle
    highs_recent = window['High'].iloc[-10:].max()
    lows_recent = window['Low'].iloc[-10:].rolling(window=5).min()
    ascending = lows_recent.iloc[-1] > lows_recent.iloc[-5]
    patterns['ascending_triangle'] = (highs_recent == window['High'].iloc[-10:-5].max() and ascending)

    # Descending Triangle
    lows_recent = window['Low'].iloc[-10:].min()
    highs_recent = window['High'].iloc[-10:].rolling(window=5).max()
    descending = highs_recent.iloc[-1] < highs_recent.iloc[-5]
    patterns['descending_triangle'] = (lows_recent == window['Low'].iloc[-10:-5].min() and descending)

    return patterns


def plot_candlestick(data, ticker, pattern=None, start_date=None, end_date=None):
    fig, ax = plt.subplots(figsize=(10, 6))
    dates = data.index
    for i in range(len(data)):
        if i + 1 < len(dates):
            width = (dates[i + 1] - dates[i]).total_seconds() / (3600 * 24)  # Convert to days
        else:
            width = 1
        if data['Close'].iloc[i] > data['Open'].iloc[i]:
            ax.add_patch(
                plt.Rectangle((dates[i], data['Open'].iloc[i]), width, data['Close'].iloc[i] - data['Open'].iloc[i],
                              facecolor='g', edgecolor='black'))
        else:
            ax.add_patch(
                plt.Rectangle((dates[i], data['Close'].iloc[i]), width, data['Open'].iloc[i] - data['Close'].iloc[i],
                              facecolor='r', edgecolor='black'))
        ax.plot([dates[i], dates[i]], [data['Low'].iloc[i], data['High'].iloc[i]], color='black')

    ax.xaxis.set_major_formatter(DateFormatter('%Y-%m-%d'))
    plt.setp(ax.get_xticklabels(), rotation=45, ha='right')
    ax.set_title(f'{ticker} Candlestick Chart ({start_date} to {end_date})')
    ax.set_xlabel('Date')
    ax.set_ylabel('Price')
    if pattern:
        ax.text(0.02, 0.98, f'Pattern: {pattern}', transform=ax.transAxes, verticalalignment='top')
    plt.tight_layout()
    plt.savefig(f'{ticker}_chart_{start_date}_to_{end_date}.png')
    plt.close()
def recommendation(data):
    recommendation_list = []

    for ticker, stock_data in data.items():
        try:
            if len(stock_data) < 50:
                continue

            macd, signal = MACD(stock_data)
            rsi = RSI(stock_data)
            upper_band, lower_band = BollingerBands(stock_data)
            stoch_k, stoch_d = StochasticOscillator(stock_data)
            adx = ADX(stock_data)
            sar = ParabolicSAR(stock_data)

            current_macd = macd.iloc[-1]
            current_signal = signal.iloc[-1]
            current_rsi = rsi.iloc[-1]
            current_upper = upper_band.iloc[-1]
            current_lower = lower_band.iloc[-1]
            current_stoch_k = stoch_k.iloc[-1]
            current_adx = adx.iloc[-1]
            current_sar = sar.iloc[-1]
            current_close = stock_data['Close'].iloc[-1]

            buy_signals = []
            sell_signals = []

            if current_macd > current_signal:
                buy_signals.append("MACD Bullish")
            else:
                sell_signals.append("MACD Bearish")

            if current_rsi < 30:
                buy_signals.append("RSI Oversold")
            elif current_rsi > 70:
                sell_signals.append("RSI Overbought")

            if current_close < current_lower:
                buy_signals.append("Bollinger Band Buy")
            elif current_close > current_upper:
                sell_signals.append("Bollinger Band Sell")

            if current_stoch_k < 20:
                buy_signals.append("Stochastic Buy")
            elif current_stoch_k > 80:
                sell_signals.append("Stochastic Sell")

            if current_adx > 25:
                buy_signals.append("ADX Strong Trend")

            if current_close > current_sar:
                buy_signals.append("Parabolic SAR Bullish")
            else:
                sell_signals.append("Parabolic SAR Bearish")

            recommendation_text = 'Buy' if len(buy_signals) > len(sell_signals) else 'Sell'
            confidence_score = len(buy_signals if recommendation_text == 'Buy' else sell_signals)
            reasons = buy_signals if recommendation_text == 'Buy' else sell_signals

            patterns = detect_pattern(stock_data)
            pattern = None

            if patterns:
                if recommendation_text == 'Buy':
                    for p in ['double_bottom', 'cup_and_handle', 'inverse_head_and_shoulders', 'bullish_flag', 'ascending_triangle']:
                        if patterns.get(p):
                            pattern = p.replace('_', ' ').title()
                            reasons.append(f"{pattern} Pattern Confirmed")
                            confidence_score += 1
                            break
                elif recommendation_text == 'Sell':
                    for p in ['double_top', 'head_and_shoulders', 'bearish_flag', 'descending_triangle']:
                        if patterns.get(p):
                            pattern = p.replace('_', ' ').title()
                            reasons.append(f"{pattern} Pattern Confirmed")
                            confidence_score += 1
                            break

            if recommendation_text == 'Buy':
                buy_at = current_close
                sell_at = round(current_upper, 2)
            else:
                buy_at = round(current_lower, 2)
                sell_at = current_close

            recommendation_list.append({
                'Stock': ticker,
                'Recommendation': recommendation_text,
                'Current Price': round(current_close, 2),
                'Buy At': round(buy_at, 2),
                'Sell At': round(sell_at, 2),
                'Indicators': ", ".join(reasons),
                'Pattern': pattern or 'None',
                'Confidence Score': confidence_score
            })

        except Exception as e:
            print(f"Error processing {ticker}: {e}")
            continue

    # Sort by highest confidence first
    return sorted(recommendation_list, key=lambda x: x['Confidence Score'], reverse=True)

def main(tickers, start_date=None):
    ist = pytz.timezone('Asia/Kolkata')
    end = dt.date.today()
    current_datetime = datetime.now(ist)

    if start_date is None:
        start = end - dt.timedelta(days=18 * 30)
    else:
        start = start_date

    data = {}
    for ticker in tickers:
        df = fetch_data(ticker, start, end)
        if df is not None:
            data[ticker] = df

    recos = recommendation(data)

    if recos:
        df = pd.DataFrame(recos)
        df.insert(0, 'Date', current_datetime.date())
        df.insert(1, 'Time', current_datetime.strftime('%H:%M:%S'))

        file = 'stock_recommendations.xlsx'
        mode = 'a' if os.path.exists(file) else 'w'
        with pd.ExcelWriter(file, mode=mode, engine='openpyxl', if_sheet_exists='overlay' if mode == 'a' else None) as writer:
            startrow = writer.sheets['Recommendations'].max_row if mode == 'a' and 'Recommendations' in writer.sheets else 0
            df.to_excel(writer, sheet_name='Recommendations', index=False, startrow=startrow)

    for r in recos:
        print(f"\n{r['Stock']} => {r['Recommendation']} (Confidence Score: {r['Confidence Score']})")
        print(f"  Current Price: {r['Current Price']}")
        print(f"  Buy At: {r['Buy At']}, Sell At: {r['Sell At']}")
        print(f"  Indicators: {r['Indicators']}")
        print(f"  Pattern: {r['Pattern']}")


if __name__ == "__main__":
    tickers = ['INFY.NS', 'ITC.NS', 'ASIANPAINT.NS', 'BRITANNIA.NS', 'ICICIBANK.NS', 'HCLTECH.NS',
           'TCS.NS', 'LTIM.NS', 'TITAN.NS', 'DRREDDY.NS', 'HINDUNILVR.NS', 'SBIN.NS', 'TATACONSUM.NS', 'HDFCBANK.NS',
           'KOTAKBANK.NS', 'MARUTI.NS', 'BAJAJFINSV.NS', 'SBILIFE.NS', 'LT.NS', 'NESTLEIND.NS', 'AXISBANK.NS', 'CIPLA.NS',
           'BHARTIARTL.NS', 'HEROMOTOCO.NS', 'GRASIM.NS', 'DIVISLAB.NS', 'ADANIPORTS.NS', 'TECHM.NS', 'SUNPHARMA.NS', 'EICHERMOT.NS',
           'INDUSINDBK.NS', 'RELIANCE.NS', 'HDFCLIFE.NS', 'APOLLOHOSP.NS', 'M&M.NS', 'SHRIRAMFIN.NS', 'BAJFINANCE.NS', 'POWERGRID.NS',
           'ADANIENT.NS', 'BAJAJ-AUTO.NS', 'WIPRO.NS', 'ULTRACEMCO.NS', 'TATAMOTORS.NS', 'NTPC.NS', 'COALINDIA.NS', 'ONGC.NS', 'HINDALCO.NS',
           'BPCL.NS', 'JSWSTEEL.NS', 'TATASTEEL.NS']  # Example
    main(tickers)