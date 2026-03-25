import pandas as pd
import numpy as np
import yfinance as yf
import datetime as dt
import os


# --- Indicator Calculations ---
def SMA(data, window):
    return data['Close'].rolling(window=window, min_periods=1).mean().iloc[-1]

def EMA(data, window):
    return data['Close'].ewm(span=window, adjust=False, min_periods=1).mean().iloc[-1]

def MACD(data):
    close = data['Close']
    short_ema = close.ewm(span=12, adjust=False).mean()
    long_ema = close.ewm(span=26, adjust=False).mean()
    macd_line = short_ema - long_ema
    signal_line = macd_line.ewm(span=9, adjust=False).mean()
    return macd_line.iloc[-1], signal_line.iloc[-1]

def RSI(data, window=14):
    delta = data['Close'].diff()
    gain = delta.where(delta > 0, 0)
    loss = -delta.where(delta < 0, 0)
    avg_gain = gain.rolling(window=window, min_periods=1).mean()
    avg_loss = loss.rolling(window=window, min_periods=1).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return rsi.iloc[-1]

def BollingerBands(data, window=20):
    sma = SMA(data, window)
    std = data['Close'].rolling(window=window, min_periods=1).std().iloc[-1]
    upper = sma + (std * 2)
    lower = sma - (std * 2)
    return upper, lower

def StochasticOscillator(data, k_window=14, d_window=3):
    low_min = data['Low'].rolling(k_window, min_periods=1).min()
    high_max = data['High'].rolling(k_window, min_periods=1).max()
    k = 100 * (data['Close'] - low_min) / (high_max - low_min).replace(0, np.nan)
    d = k.rolling(d_window, min_periods=1).mean()
    return k.iloc[-1], d.iloc[-1]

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
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.rolling(window=window, min_periods=1).mean()

    plus_di = 100 * (plus_dm.rolling(window=window, min_periods=1).mean() / atr.replace(0, np.nan))
    minus_di = 100 * (minus_dm.rolling(window=window, min_periods=1).mean() / atr.replace(0, np.nan))
    dx = (abs(plus_di - minus_di) / (plus_di + minus_di).replace(0, np.nan)) * 100
    adx = dx.rolling(window=window, min_periods=1).mean()

    return adx.iloc[-1]

def ParabolicSAR(data, af=0.02, max_af=0.2):
    high = data['High'].to_numpy()
    low = data['Low'].to_numpy()

    sar = np.zeros_like(high)
    ep = np.zeros_like(high)

    sar[0] = low[0]
    ep[0] = high[0]
    trend = True
    af_val = af

    for i in range(1, len(high)):
        sar[i] = sar[i - 1] + af_val * (ep[i - 1] - sar[i - 1])

        if trend:
            if low[i] < sar[i]:
                trend = False
                sar[i] = ep[i - 1]
                ep[i] = low[i]
                af_val = af
            else:
                ep[i] = max(high[i], ep[i - 1])
                if high[i] > ep[i - 1]:
                    af_val = min(af_val + af, max_af)
        else:
            if high[i] > sar[i]:
                trend = True
                sar[i] = ep[i - 1]
                ep[i] = high[i]
                af_val = af
            else:
                ep[i] = min(low[i], ep[i - 1])
                if low[i] < ep[i - 1]:
                    af_val = min(af_val + af, max_af)

    return sar[-1]


# --- Utility ---
def to_scalar(x):
    try:
        if isinstance(x, pd.Series):
            return x.iloc[-1].item()
        elif isinstance(x, np.ndarray):
            return x.flatten()[-1].item()
        return float(x)
    except:
        return float('nan')


# --- Fetch Data ---
def fetch_data(ticker, period='30d', interval='30m'):
    try:
        df = yf.download(ticker, period=period, interval=interval, auto_adjust=True, progress=False)
        if df.empty or len(df) < 20:
            return None
        return df[['Open', 'High', 'Low', 'Close', 'Volume']].dropna()
    except Exception as e:
        print(f"Error fetching {ticker}: {e}")
        return None


# --- Recommendation Logic ---
def generate_recommendations(stock_data, ticker):
    try:
        current_price = to_scalar(stock_data['Close'].iloc[-1])
        macd, signal = MACD(stock_data)
        rsi = RSI(stock_data)
        upper, lower = BollingerBands(stock_data)
        stoch_k, _ = StochasticOscillator(stock_data)
        adx = ADX(stock_data)
        sar = ParabolicSAR(stock_data)

        macd = to_scalar(macd)
        signal = to_scalar(signal)
        rsi = to_scalar(rsi)
        upper = to_scalar(upper)
        lower = to_scalar(lower)
        stoch_k = to_scalar(stoch_k)
        adx = to_scalar(adx)
        sar = to_scalar(sar)

        buy_signals = []
        sell_signals = []

        if macd > signal:
            buy_signals.append("MACD Bullish")
        else:
            sell_signals.append("MACD Bearish")

        if rsi < 30:
            buy_signals.append("RSI Oversold")
        elif rsi > 70:
            sell_signals.append("RSI Overbought")

        if current_price < lower:
            buy_signals.append("Bollinger Buy")
        elif current_price > upper:
            sell_signals.append("Bollinger Sell")

        if stoch_k < 20:
            buy_signals.append("Stochastic Buy")
        elif stoch_k > 80:
            sell_signals.append("Stochastic Sell")

        if adx > 25:
            buy_signals.append("ADX Strong")

        if current_price > sar:
            buy_signals.append("SAR Bullish")
        else:
            sell_signals.append("SAR Bearish")

        reco = "Buy" if len(buy_signals) > len(sell_signals) else "Sell"
        score = max(len(buy_signals), len(sell_signals))
        buy_at = round(current_price, 2) if reco == "Buy" else round(lower, 2)
        sell_at = round(upper, 2) if reco == "Buy" else round(current_price, 2)

        return {
            "Stock": ticker,
            "Recommendation": reco,
            "Current Price": round(current_price, 2),
            "Buy At": buy_at,
            "Sell At": sell_at,
            "Indicators": ", ".join(buy_signals if reco == "Buy" else sell_signals),
            "Confidence Score": score
        }
    except Exception as e:
        print(f"Error generating recommendation for {ticker}: {e}")
        return None


# --- Main ---
def main():
    tickers = ['RECLTD.NS','INFY.NS', 'ITC.NS', 'ASIANPAINT.NS', 'BRITANNIA.NS', 'ICICIBANK.NS', 'HCLTECH.NS',
               'TCS.NS', 'LTIM.NS', 'TITAN.NS', 'DRREDDY.NS', 'HINDUNILVR.NS', 'SBIN.NS', 'TATACONSUM.NS',
               'HDFCBANK.NS',
               'KOTAKBANK.NS', 'MARUTI.NS', 'BAJAJFINSV.NS', 'SBILIFE.NS', 'LT.NS', 'NESTLEIND.NS', 'AXISBANK.NS',
               'CIPLA.NS',
               'BHARTIARTL.NS', 'HEROMOTOCO.NS', 'GRASIM.NS', 'DIVISLAB.NS', 'ADANIPORTS.NS', 'TECHM.NS',
               'SUNPHARMA.NS', 'EICHERMOT.NS',
               'INDUSINDBK.NS', 'RELIANCE.NS', 'HDFCLIFE.NS', 'APOLLOHOSP.NS', 'M&M.NS', 'SHRIRAMFIN.NS',
               'BAJFINANCE.NS', 'POWERGRID.NS',
               'ADANIENT.NS', 'BAJAJ-AUTO.NS', 'WIPRO.NS', 'ULTRACEMCO.NS', 'TATAMOTORS.NS', 'NTPC.NS', 'COALINDIA.NS',
               'ONGC.NS', 'HINDALCO.NS',
               'BPCL.NS', 'JSWSTEEL.NS', 'TATASTEEL.NS']
    recommendations = []

    for ticker in tickers:
        df = fetch_data(ticker)
        if df is not None:
            result = generate_recommendations(df, ticker)
            if result:
                recommendations.append(result)
                print(f"{ticker}: {result['Recommendation']} ({result['Confidence Score']})")
                print(f"Current Price: {result['Current Price']}")
                print(f"{'Buy At' if result['Recommendation'] == 'Buy' else 'Sell At'}: "
                      f"{result['Buy At'] if result['Recommendation'] == 'Buy' else result['Sell At']}")
                print(f"Indicators: {result['Indicators']}")
                print("-" * 40)
        else:
            print(f"No data available for {ticker}")

    if recommendations:
        df_final = pd.DataFrame(recommendations)
        df_final = df_final.sort_values(by='Confidence Score', ascending=False)
        df_final.to_excel("realtime_stock_recommendations.xlsx", index=False)
        output_file = "realtime_stock_recommendations.xlsx"
        df_final.to_excel(output_file, index=False)
        print(f"\n✅ Saved recommendations to: {os.path.abspath(output_file)}")

    else:
        print("\n⚠️ No valid recommendations were generated.")


if __name__ == "__main__":
    main()