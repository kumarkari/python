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
        # Flatten MultiIndex columns if present (common in yfinance)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df[['Open', 'High', 'Low', 'Close', 'Volume']].dropna()

        # Ensure all relevant columns are 1D and of float dtype
        for col in ['Open', 'High', 'Low', 'Close', 'Volume']:
            df[col] = df[col].astype(float).squeeze()

        if len(df) < 20:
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
    # Extract series and ensure correct data types
    close = data['Close'].astype(float).squeeze()
    high = data['High'].astype(float).squeeze()
    low = data['Low'].astype(float).squeeze()

    # MACD calculation
    macd_line = close.ewm(span=12, adjust=False).mean() - close.ewm(span=26, adjust=False).mean()
    signal_line = macd_line.ewm(span=9, adjust=False).mean()

    # RSI
    rsi_indicator = RSIIndicator(close, window=14)
    rsi = rsi_indicator.rsi()

    # Bollinger Bands
    bb_indicator = BollingerBands(close, window=20, window_dev=2)
    bb_upper = bb_indicator.bollinger_hband()
    bb_lower = bb_indicator.bollinger_lband()

    # Stochastic Oscillator
    stoch = StochasticOscillator(high, low, close, window=14, smooth_window=3)

    # ADX
    adx_indicator = ADXIndicator(high, low, close, window=14)
    adx = adx_indicator.adx()

    # Parabolic SAR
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

# -------- Recommendation Logic --------
def generate_recommendations(stock_data, ticker,
                             rsi_oversold=30, rsi_overbought=70,
                             adx_threshold=25,
                             stoch_k_buy=20, stoch_k_sell=80):
    try:
        current_price = get_current_price(ticker)
        if current_price is None:
            print(f"Skipping {ticker} due to missing current price.")
            return None

        indicators = calculate_indicators(stock_data)

        buy_signals = []
        sell_signals = []

        macd_line = indicators['macd_line']
        signal_line = indicators['signal_line']

        # Require at least two data points to detect crossover
        if len(macd_line) < 2 or len(signal_line) < 2:
            print(f"Not enough MACD data for {ticker}")
            return None

        # MACD crossover detection
        if macd_line.iloc[-2] < signal_line.iloc[-2] and macd_line.iloc[-1] > signal_line.iloc[-1]:
            buy_signals.append("MACD Bullish Crossover")
        elif macd_line.iloc[-2] > signal_line.iloc[-2] and macd_line.iloc[-1] < signal_line.iloc[-1]:
            sell_signals.append("MACD Bearish Crossover")

        # RSI signals
        rsi_value = indicators['rsi'].iloc[-1]
        if rsi_value < rsi_oversold:
            buy_signals.append(f"RSI Oversold ({rsi_value:.2f})")
        elif rsi_value > rsi_overbought:
            sell_signals.append(f"RSI Overbought ({rsi_value:.2f})")

        # Bollinger Bands signals
        bb_upper = indicators['bb_upper'].iloc[-1]
        bb_lower = indicators['bb_lower'].iloc[-1]
        if current_price < bb_lower:
            buy_signals.append(f"Bollinger Band Buy (Price below {bb_lower:.2f})")
        elif current_price > bb_upper:
            sell_signals.append(f"Bollinger Band Sell (Price above {bb_upper:.2f})")

        # Stochastic %K signals
        stoch_k = indicators['stoch_k'].iloc[-1]
        if stoch_k < stoch_k_buy:
            buy_signals.append(f"Stoch %K Low ({stoch_k:.2f})")
        elif stoch_k > stoch_k_sell:
            sell_signals.append(f"Stoch %K High ({stoch_k:.2f})")

        # ADX and trend confirmation
        adx_val = indicators['adx'].iloc[-1]
        if adx_val > adx_threshold:
            # Confirm trend direction with MACD line vs signal line
            if macd_line.iloc[-1] > signal_line.iloc[-1]:
                buy_signals.append(f"Strong Trend ADX {adx_val:.1f}")
            else:
                sell_signals.append(f"Strong Trend ADX {adx_val:.1f}")

        # Parabolic SAR signals
        psar_val = indicators['psar'].iloc[-1]
        if current_price > psar_val:
            buy_signals.append(f"SAR Bullish ({psar_val:.2f})")
        else:
            sell_signals.append(f"SAR Bearish ({psar_val:.2f})")

        # Final Recommendation Logic
        if len(buy_signals) > len(sell_signals):
            reco = "Buy"
            score = len(buy_signals) - len(sell_signals)
            buy_at = max(current_price, bb_lower)  # Conservative buy price
            sell_at = bb_upper
            reasons = buy_signals
        elif len(sell_signals) > len(buy_signals):
            reco = "Sell"
            score = len(sell_signals) - len(buy_signals)
            buy_at = bb_lower
            sell_at = min(current_price, bb_upper)
            reasons = sell_signals
        else:
            reco = "Hold"
            score = 0
            buy_at = None
            sell_at = None
            reasons = ["No clear signals"]

        return {
            "Stock": ticker,
            "Recommendation": reco,
            "Current Price": current_price,
            "Buy At": buy_at,
            "Sell At": sell_at,
            "Indicators": ", ".join(reasons),
            "Confidence Score": score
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
            if result is not None:
                recommendations.append(result)
                print(f"{ticker}: {result['Recommendation']} ({result['Confidence Score']})")
                print(f"Current Price: {result['Current Price']}")
                print(f"Buy At: {result['Buy At']}, Sell At: {result['Sell At']}")
                print(f"Indicators: {result['Indicators']}\n")

    if recommendations:
        df_final = pd.DataFrame(recommendations)
        df_final = df_final.sort_values(by='Confidence Score', ascending=False)
        df_final.to_excel('realtime_stock_recommendations.xlsx', index=False)
        print("Recommendations saved to realtime_stock_recommendations.xlsx")
    else:
        print("No valid recommendations generated.")

if __name__ == "__main__":
    main()
