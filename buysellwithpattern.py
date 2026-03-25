import pandas as pd
import numpy as np
import yfinance as yf
import ta
from ta.momentum import RSIIndicator, StochasticOscillator
from ta.trend import ADXIndicator, PSARIndicator
from ta.volatility import BollingerBands
import warnings
warnings.filterwarnings("ignore")

# -------- Data Fetch --------
def fetch_data(ticker, period='60d', interval='15m'):
    try:
        df = yf.download(ticker, period=period, interval=interval, auto_adjust=True, progress=False)
        if df.empty:
            print(f"No data for {ticker}")
            return None
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df[['Open', 'High', 'Low', 'Close', 'Volume']].dropna()
        for col in ['Open', 'High', 'Low', 'Close', 'Volume']:
            df[col] = df[col].astype(float).squeeze()
        if len(df) < 30:  # increase window for patterns detection
            print(f"Not enough data for {ticker}")
            return None
        return df
    except Exception as e:
        print(f"Error fetching {ticker}: {e}")
        return None

# -------- Current Price --------
def get_current_price(ticker):
    try:
        data = yf.Ticker(ticker)
        current_price = data.history(period='1d')['Close'].iloc[-1]
        return round(current_price, 2)
    except Exception as e:
        print(f"Error getting current price for {ticker}: {e}")
        return None

# -------- Calculate Indicators --------
def calculate_indicators(data):
    close = data['Close'].astype(float).squeeze()
    high = data['High'].astype(float).squeeze()
    low = data['Low'].astype(float).squeeze()

    macd_line = close.ewm(span=12, adjust=False).mean() - close.ewm(span=26, adjust=False).mean()
    signal_line = macd_line.ewm(span=9, adjust=False).mean()

    rsi_indicator = RSIIndicator(close, window=14)
    rsi = rsi_indicator.rsi()

    bb_indicator = BollingerBands(close, window=20, window_dev=2)
    bb_upper = bb_indicator.bollinger_hband()
    bb_lower = bb_indicator.bollinger_lband()

    stoch = StochasticOscillator(high, low, close, window=14, smooth_window=3)

    adx_indicator = ADXIndicator(high, low, close, window=14)
    adx = adx_indicator.adx()

    psar_indicator = PSARIndicator(high, low, close, step=0.02, max_step=0.2)
    psar = psar_indicator.psar()

    return {
        'macd_line': macd_line,
        'signal_line': signal_line,
        'rsi': rsi,
        'bb_upper': bb_upper,
        'bb_lower': bb_lower,
        'stoch_k': stoch.stoch(),
        'stoch_d': stoch.stoch_signal(),
        'adx': adx,
        'psar': psar
    }

# -------- Pattern Detection Functions --------

def detect_double_bottom(df, tolerance=0.03):
    lows = df['Low']
    windows = 30
    if len(df) < windows:
        return False
    segment = lows[-windows:]
    minima = segment.loc[(segment.shift(1) > segment) & (segment.shift(-1) > segment)]
    if len(minima) < 2:
        return False
    low_vals = minima.values
    low_idxs = minima.index
    for i in range(len(low_vals)-1):
        for j in range(i+1, len(low_vals)):
            if abs(low_vals[i] - low_vals[j]) / low_vals[i] <= tolerance:
                between = df.loc[low_idxs[i]:low_idxs[j], 'High']
                if between.max() > max(low_vals[i], low_vals[j]):
                    return True
    return False

def detect_double_top(df, tolerance=0.03):
    highs = df['High']
    windows = 30
    if len(df) < windows:
        return False
    segment = highs[-windows:]
    maxima = segment.loc[(segment.shift(1) < segment) & (segment.shift(-1) < segment)]
    if len(maxima) < 2:
        return False
    high_vals = maxima.values
    high_idxs = maxima.index
    for i in range(len(high_vals)-1):
        for j in range(i+1, len(high_vals)):
            if abs(high_vals[i] - high_vals[j]) / high_vals[i] <= tolerance:
                between = df.loc[high_idxs[i]:high_idxs[j], 'Low']
                if between.min() < min(high_vals[i], high_vals[j]):
                    return True
    return False

def detect_head_and_shoulders(df, tolerance=0.04):
    high = df['High'][-50:]
    if len(high) < 50:
        return False
    peaks = high[(high.shift(1) < high) & (high.shift(-1) < high)]
    if len(peaks) < 3:
        return False
    max_idx = peaks.idxmax()
    max_val = peaks[max_idx]
    shoulders = peaks.drop(max_idx)
    if len(shoulders) < 2:
        return False
    left_shoulder = shoulders.index[0]
    right_shoulder = shoulders.index[1]
    if abs(peaks[left_shoulder] - peaks[right_shoulder]) / peaks[left_shoulder] > tolerance:
        return False
    if peaks[left_shoulder] > max_val or peaks[right_shoulder] > max_val:
        return False
    valleys = df['Low'].loc[left_shoulder:right_shoulder]
    if valleys.min() > min(peaks[left_shoulder], peaks[right_shoulder]):
        return True
    return False

def detect_inverse_head_and_shoulders(df, tolerance=0.04):
    low = df['Low'][-50:]
    if len(low) < 50:
        return False
    troughs = low[(low.shift(1) > low) & (low.shift(-1) > low)]
    if len(troughs) < 3:
        return False
    min_idx = troughs.idxmin()
    min_val = troughs[min_idx]
    shoulders = troughs.drop(min_idx)
    if len(shoulders) < 2:
        return False
    left_shoulder = shoulders.index[0]
    right_shoulder = shoulders.index[1]
    if abs(troughs[left_shoulder] - troughs[right_shoulder]) / troughs[left_shoulder] > tolerance:
        return False
    if troughs[left_shoulder] < min_val or troughs[right_shoulder] < min_val:
        return False
    valleys = df['High'].loc[left_shoulder:right_shoulder]
    if valleys.max() < max(troughs[left_shoulder], troughs[right_shoulder]):
        return True
    return False

def detect_flag_breakout(df, window=20, breakout_threshold=0.01):
    highs = df['High'][-window:]
    lows = df['Low'][-window:]
    closes = df['Close'][-window:]
    volumes = df['Volume'][-window:]

    high_range = highs.max() - lows.min()
    if high_range == 0:
        return False, None

    if high_range > closes.mean() * 0.03:
        return False, None

    last_close = closes.iloc[-1]
    prev_high = highs.iloc[:-1].max()
    prev_low = lows.iloc[:-1].min()
    vol_avg = volumes.iloc[:-1].mean()
    vol_last = volumes.iloc[-1]

    if last_close > prev_high * (1 + breakout_threshold) and vol_last > vol_avg * 1.5:
        return True, "Flag Breakout Uptrend"

    if last_close < prev_low * (1 - breakout_threshold) and vol_last > vol_avg * 1.5:
        return True, "Flag Breakout Downtrend"

    return False, None

def detect_abcd_pattern(df, tolerance=0.03):
    close = df['Close'][-40:]
    if len(close) < 40:
        return False

    values = close.values

    for i in range(len(values) - 3):
        AB = values[i+1] - values[i]
        BC = values[i+2] - values[i+1]
        CD = values[i+3] - values[i+2]

        if AB > 0 and BC < 0 and CD > 0:
            ab_len = abs(AB)
            cd_len = abs(CD)
            if abs(ab_len - cd_len) / ab_len <= tolerance:
                bc_retrace = abs(BC) / ab_len
                if 0.6 <= bc_retrace <= 0.79:
                    return True
    return False

def detect_doji(df, body_threshold=0.001):
    open_ = df['Open']
    close = df['Close']
    high = df['High']
    low = df['Low']
    rang = high - low
    body = abs(close - open_)
    doji = (body <= rang * body_threshold)
    doji_indices = doji[doji].index.tolist()
    return doji_indices

def detect_volume_spike(df, lookback=20, multiplier=1.5):
    recent_vol = df['Volume'].iloc[-lookback:]
    avg_vol = recent_vol.mean()
    if avg_vol == 0:
        return False
    last_vol = df['Volume'].iloc[-1]
    return last_vol > avg_vol * multiplier

# -------- Pattern aggregator --------

def detect_patterns(df):
    patterns = []
    try:
        if detect_double_bottom(df):
            patterns.append("Double Bottom (Buy)")
        if detect_double_top(df):
            patterns.append("Double Top (Sell)")
        if detect_head_and_shoulders(df):
            patterns.append("Head and Shoulders (Sell)")
        if detect_inverse_head_and_shoulders(df):
            patterns.append("Inverse Head and Shoulders (Buy)")
        flag_detected, flag_dir = detect_flag_breakout(df)
        if flag_detected:
            patterns.append(flag_dir)

        if detect_abcd_pattern(df):
            patterns.append("ABCD Pattern (Buy)")

        doji_candles = detect_doji(df)
        if doji_candles:
            if doji_candles[-1] == df.index[-1]:
                if detect_volume_spike(df):
                    patterns.append("Doji Candle with Volume Spike (Reversal)")

    except Exception as e:
        print(f"Pattern detection error: {e}")

    return patterns

# -------- Recommendation Logic (updated) --------
def generate_recommendations(stock_data, ticker,
                             rsi_oversold=30, rsi_overbought=70,
                             adx_threshold=25,
                             stoch_k_buy=20, stoch_k_sell=80):
    try:
        current_price = get_current_price(ticker)
        if current_price is None:
            print(f"Skipping {ticker} due to missing current price.")
            return None

        ind = calculate_indicators(stock_data)

        buy_signals = []
        sell_signals = []

        macd_line = ind['macd_line']
        signal_line = ind['signal_line']

        if len(macd_line) < 2 or len(signal_line) < 2:
            return None

        # MACD crossover
        if macd_line.iloc[-2] < signal_line.iloc[-2] and macd_line.iloc[-1] > signal_line.iloc[-1]:
            buy_signals.append("MACD Bullish Crossover")
        elif macd_line.iloc[-2] > signal_line.iloc[-2] and macd_line.iloc[-1] < signal_line.iloc[-1]:
            sell_signals.append("MACD Bearish Crossover")

        # RSI
        rsi_value = ind['rsi'].iloc[-1]
        if rsi_value < rsi_oversold:
            buy_signals.append(f"RSI Oversold ({rsi_value:.2f})")
        elif rsi_value > rsi_overbought:
            sell_signals.append(f"RSI Overbought ({rsi_value:.2f})")

        # Bollinger Bands
        bb_upper = ind['bb_upper'].iloc[-1]
        bb_lower = ind['bb_lower'].iloc[-1]
        if current_price < bb_lower:
            buy_signals.append(f"Bollinger Band Buy (Price below {bb_lower:.2f})")
        elif current_price > bb_upper:
            sell_signals.append(f"Bollinger Band Sell (Price above {bb_upper:.2f})")

        # Stochastic %K
        stoch_k = ind['stoch_k'].iloc[-1]
        if stoch_k < stoch_k_buy:
            buy_signals.append(f"Stoch %K Low ({stoch_k:.2f})")
        elif stoch_k > stoch_k_sell:
            sell_signals.append(f"Stoch %K High ({stoch_k:.2f})")

        # ADX
        adx_val = ind['adx'].iloc[-1]
        if adx_val > adx_threshold:
            if macd_line.iloc[-1] > signal_line.iloc[-1]:
                buy_signals.append(f"Strong Trend ADX {adx_val:.1f}")
            else:
                sell_signals.append(f"Strong Trend ADX {adx_val:.1f}")

        # Parabolic SAR
        psar_val = ind['psar'].iloc[-1]
        if current_price > psar_val:
            buy_signals.append(f"SAR Bullish ({psar_val:.2f})")
            # For stop loss (trend reversal) price on Long position use SAR value
            stop_loss = psar_val
        else:
            sell_signals.append(f"SAR Bearish ({psar_val:.2f})")
            # For stop loss on Short position use SAR value
            stop_loss = psar_val

        # Pattern detection integration
        patterns = detect_patterns(stock_data)
        # Assign patterns to buy or sell signals
        for pat in patterns:
            if "(Buy)" in pat or "Breakout Uptrend" in pat or "Reversal" in pat:
                buy_signals.append(pat)
            elif "(Sell)" in pat or "Breakout Downtrend" in pat:
                sell_signals.append(pat)
            else:
                buy_signals.append(pat)
                sell_signals.append(pat)

        # Confidence score
        if len(buy_signals) > len(sell_signals):
            reco = "Buy"
            score = len(buy_signals) - len(sell_signals)
            buy_at = max(current_price, bb_lower)
            sell_at = bb_upper
            stop_loss_price = stop_loss  # SAR-based trend reversal price (protective stop loss)
            reasons = buy_signals
        elif len(sell_signals) > len(buy_signals):
            reco = "Sell"
            score = len(sell_signals) - len(buy_signals)
            buy_at = bb_lower
            sell_at = min(current_price, bb_upper)
            stop_loss_price = stop_loss  # SAR-based stop loss
            reasons = sell_signals
        else:
            reco = "Hold"
            score = 0
            buy_at = None
            sell_at = None
            stop_loss_price = None
            reasons = ["No clear signals"]

        # You can calculate a simple success rate heuristic: ratio of buy signals / total signals
        total_signals = len(buy_signals) + len(sell_signals)
        success_rate = (len(buy_signals) / total_signals) * 100 if total_signals > 0 else 0

        return {
            "Stock": ticker,
            "Recommendation": reco,
            "Current Price": current_price,
            "Buy At": buy_at,
            "Sell At": sell_at,
            "Stop Loss / Trend Reversal": stop_loss_price,
            "Indicators & Patterns": ", ".join(reasons),
            "Confidence Score": score,
            "Approx. Success Rate (%)": round(success_rate, 2)
        }

    except Exception as e:
        print(f"Error generating recommendation for {ticker}: {e}")
        return None

# -------- Main Execution --------
def main():
    tickers = ['INFY.NS', 'ITC.NS', 'ASIANPAINT.NS', 'BRITANNIA.NS', 'ICICIBANK.NS', 'HCLTECH.NS',
               'TCS.NS', 'LTIM.NS', 'TITAN.NS', 'DRREDDY.NS', 'HINDUNILVR.NS', 'SBIN.NS', 'TATACONSUM.NS', 'HDFCBANK.NS',
               'KOTAKBANK.NS', 'MARUTI.NS', 'BAJAJFINSV.NS', 'SBILIFE.NS', 'LT.NS', 'NESTLEIND.NS', 'AXISBANK.NS', 'CIPLA.NS',
               'BHARTIARTL.NS', 'HEROMOTOCO.NS', 'GRASIM.NS', 'DIVISLAB.NS', 'ADANIPORTS.NS', 'TECHM.NS', 'SUNPHARMA.NS', 'EICHERMOT.NS',
               'INDUSINDBK.NS', 'RELIANCE.NS', 'HDFCLIFE.NS', 'APOLLOHOSP.NS', 'M&M.NS', 'SHRIRAMFIN.NS', 'BAJFINANCE.NS', 'POWERGRID.NS',
               'ADANIENT.NS', 'BAJAJ-AUTO.NS', 'WIPRO.NS', 'ULTRACEMCO.NS', 'TATAMOTORS.NS', 'NTPC.NS', 'COALINDIA.NS', 'ONGC.NS', 'HINDALCO.NS',
               'BPCL.NS', 'JSWSTEEL.NS', 'TATASTEEL.NS']

    recommendations = []
    for ticker in tickers:
        df = fetch_data(ticker, period='60d', interval='15m')
        if df is not None:
            result = generate_recommendations(df, ticker)
            if result:
                recommendations.append(result)
                print(f"{ticker}: {result['Recommendation']} ({result['Confidence Score']})")
                print(f"Current Price: {result['Current Price']}")
                print(f"Buy At: {result['Buy At']}, Sell At: {result['Sell At']}")
                print(f"Stop Loss / Trend Reversal Price: {result['Stop Loss / Trend Reversal']}")
                print(f"Indicators & Patterns: {result['Indicators & Patterns']}")
                print(f"Approx. Success Rate (%): {result['Approx. Success Rate (%)']}\n")

    if recommendations:
        df_final = pd.DataFrame(recommendations)
        df_final = df_final.sort_values(by='Confidence Score', ascending=False)
        df_final.to_excel('realtime_stock_recommendations_with_patterns.xlsx', index=False)
        print("Recommendations saved to realtime_stock_recommendations_with_patterns.xlsx")
    else:
        print("No valid recommendations generated.")

if __name__ == "__main__":
    main()
