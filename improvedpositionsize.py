import pandas as pd
import numpy as np
import yfinance as yf
import datetime as dt
from sklearn.preprocessing import MinMaxScaler
from sklearn.ensemble import RandomForestClassifier
from sklearn.calibration import CalibratedClassifierCV
from sklearn.exceptions import NotFittedError


class StockAnalyzer:
    def __init__(self):
        self.scaler = MinMaxScaler()
        self.model = RandomForestClassifier(random_state=42)
        self.calibrated_model = None
        self.is_model_fitted = False

    def fetch_data(self, ticker, start, end):
        try:
            data = yf.download(ticker, start=start, end=end, progress=False)
            if data.empty:
                return None

            weekly = data.resample('W').last()
            return {
                'daily': data.dropna(),
                'weekly': weekly.dropna()
            }
        except Exception as e:
            print(f"Error fetching {ticker}: {str(e)}")
            return None

    def calculate_indicators(self, data):
        try:
            # MACD, Signal Line
            data['MACD'] = data['Close'].ewm(span=12).mean() - data['Close'].ewm(span=26).mean()
            data['MACD_Signal'] = data['MACD'].ewm(span=9).mean()

            # RSI
            data['RSI'] = self.RSI(data)

            # ADX
            data['ADX'] = self.ADX(data)

            # On-Balance Volume (OBV)
            data['OBV'] = self.OBV(data)

            # Stochastic Oscillator
            data['Stochastic_oscillator'] = self.StochasticOscillator(data)

            # 50-period and 200-period Simple Moving Averages
            data['SMA_50'] = data['Close'].rolling(window=50).mean()
            data['SMA_200'] = data['Close'].rolling(window=200).mean()

            # Exponential Moving Average (EMA)
            data['EMA'] = data['Close'].ewm(span=20).mean()

            # Bollinger Bands (BB)
            data['Upper_BB'], data['Lower_BB'] = self.BollingerBands(data)

            # Cup and Handle and Inverse Cup and Handle
            data['Cup_Handle'] = self.CupAndHandle(data)
            data['Inverse_Cup_Handle'] = self.InverseCupAndHandle(data)

            # Average True Range (ATR)
            data['ATR'] = self.ATR(data)

            # Handle missing values
            data = data.dropna()  # Drop NaN values
            return data
        except Exception as e:
            print(f"Error calculating indicators: {str(e)}")
            return data

    def RSI(self, data, period=14):
        delta = data['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))

    def ADX(self, data, period=14):
        plus_dm = data['High'].diff()
        minus_dm = -data['Low'].diff()
        tr = np.maximum(data['High'] - data['Low'], np.abs(data['High'] - data['Close'].shift()),
                        np.abs(data['Low'] - data['Close'].shift()))
        atr = tr.rolling(window=period).mean()
        plus_di = 100 * (plus_dm.rolling(window=period).sum() / atr)
        minus_di = 100 * (minus_dm.rolling(window=period).sum() / atr)
        adx = np.abs(plus_di - minus_di) / (plus_di + minus_di)
        return adx

    def OBV(self, data):
        return (np.sign(data['Close'].diff()) * data['Volume']).fillna(0).cumsum()

    def StochasticOscillator(self, data, window=14):
        highest_high = data['High'].rolling(window=window).max()
        lowest_low = data['Low'].rolling(window=window).min()
        return 100 * (data['Close'] - lowest_low) / (highest_high - lowest_low)

    def BollingerBands(self, data, window=20):
        rolling_mean = data['Close'].rolling(window=window).mean()
        rolling_std = data['Close'].rolling(window=window).std()
        upper_band = rolling_mean + (rolling_std * 2)
        lower_band = rolling_mean - (rolling_std * 2)
        return upper_band, lower_band

    def CupAndHandle(self, data):
        return data['Close'].iloc[-1] > data['Close'].iloc[0]  # Simplified logic

    def InverseCupAndHandle(self, data):
        return data['Close'].iloc[-1] < data['Close'].iloc[0]  # Simplified logic

    def ATR(self, data, period=14):
        high_low = data['High'] - data['Low']
        high_close = (data['High'] - data['Close'].shift()).abs()
        low_close = (data['Low'] - data['Close'].shift()).abs()
        true_range = pd.concat([high_low, high_close, low_close], axis=1)
        true_range = true_range.max(axis=1)
        atr = true_range.rolling(window=period).mean()
        return atr

    def prepare_features(self, data):
        features = data[
            ['MACD', 'RSI', 'ADX', 'OBV', 'Stochastic_oscillator', 'SMA_50', 'SMA_200', 'EMA', 'Upper_BB', 'Lower_BB',
             'ATR']]

        # Handle infinite values and NaN values before scaling
        features = features.replace([np.inf, -np.inf], np.nan)  # Replace infinity with NaN
        features = features.dropna()  # Drop rows with NaN values
        return self.scaler.fit_transform(features)

    def train_model(self, X, y):
        self.model.fit(X, y)
        self.is_model_fitted = True
        self.calibrated_model = CalibratedClassifierCV(self.model, method='sigmoid')
        self.calibrated_model.fit(X, y)

    def predict(self, X):
        try:
            if not self.is_model_fitted:
                raise NotFittedError("Model is not fitted yet. Train the model before prediction.")
            return self.calibrated_model.predict_proba(X)[:, 1]
        except NotFittedError as e:
            print(str(e))
            return np.array([0.5] * len(X))

    def get_entry_exit_price(self, data):
        entry_price = None
        exit_price = None

        # Buy condition: RSI < 30, MACD bullish, price above 50-SMA, price below lower Bollinger Band
        if data['RSI'].iloc[-1] < 30 and data['MACD'].iloc[-1] > data['MACD_Signal'].iloc[-1] and data['Close'].iloc[
            -1] > data['SMA_50'].iloc[-1]:
            entry_price = data['Close'].iloc[-1]

        # Sell condition: RSI > 70, MACD bearish, price below 50-SMA, price above upper Bollinger Band
        if data['RSI'].iloc[-1] > 70 and data['MACD'].iloc[-1] < data['MACD_Signal'].iloc[-1] and data['Close'].iloc[
            -1] < data['SMA_50'].iloc[-1]:
            exit_price = data['Close'].iloc[-1]

        return entry_price, exit_price

    def analyze_stock(self, ticker, portfolio_value=100000, risk_per_trade=0.01):
        data = self.fetch_data(ticker, dt.date.today() - dt.timedelta(days=365 * 3), dt.date.today())
        if not data:
            return None

        daily = self.calculate_indicators(data['daily'])
        weekly = self.calculate_indicators(data['weekly'])

        stop_loss = daily['Close'].iloc[-1] * 0.95
        position_size = self.calculate_position_size(portfolio_value, risk_per_trade, 0.05)

        features = self.prepare_features(daily)
        prediction = self.predict(features[-1].reshape(1, -1))[0] if len(features) > 0 else 0.5

        entry_price, exit_price = self.get_entry_exit_price(daily)

        # Reasons for not allocating or buying the stock
        not_allocated_reason = None
        if entry_price is None:
            not_allocated_reason = "Does not meet entry criteria: RSI > 30, MACD bearish, or Price below 50-SMA"
        if exit_price is not None:
            not_allocated_reason = "Sell Signal: RSI > 70, MACD bearish, and Price below 50-SMA"

        return {
            'ticker': ticker,
            'price': daily['Close'].iloc[-1],
            'prediction': prediction,
            'position_size': position_size,
            'entry_price': entry_price,
            'exit_price': exit_price,
            'stop_loss': stop_loss,
            'not_allocated_reason': not_allocated_reason
        }

    def calculate_position_size(self, portfolio_value, risk_per_trade, stop_loss_percentage):
        return (portfolio_value * risk_per_trade) / stop_loss_percentage

    def rank_stocks_by_predicted_performance(self, tickers, portfolio_value=100000):
        stock_analysis = []
        for ticker in tickers:
            analysis = self.analyze_stock(ticker, portfolio_value)
            if analysis:
                stock_analysis.append(analysis)

        # Sort stocks by predicted performance (based on prediction score)
        ranked_stocks = sorted(stock_analysis, key=lambda x: x['prediction'], reverse=True)

        # Filter stocks with a buy signal
        buy_stocks = [stock for stock in ranked_stocks if stock['entry_price'] is not None]
        sell_stocks = [stock for stock in ranked_stocks if stock['exit_price'] is not None]

        return buy_stocks, sell_stocks


# Example usage:
analyzer = StockAnalyzer()
tickers = ['3MINDIA.NS','INFY.NS','ITC.NS','ASIANPAINT.NS','BRITANNIA.NS','ICICIBANK.NS','HCLTECH.NS',
    'TCS.NS','LTIM.NS','TITAN.NS','DRREDDY.NS','HINDUNILVR.NS','SBIN.NS','TATACONSUM.NS','HDFCBANK.NS',
    'KOTAKBANK.NS','MARUTI.NS','BAJAJFINSV.NS','SBILIFE.NS','LT.NS','NESTLEIND.NS','AXISBANK.NS','CIPLA.NS',
    'BHARTIARTL.NS','HEROMOTOCO.NS','GRASIM.NS','DIVISLAB.NS','ADANIPORTS.NS','TECHM.NS','SUNPHARMA.NS','EICHERMOT.NS',
    'INDUSINDBK.NS','RELIANCE.NS','HDFCLIFE.NS','APOLLOHOSP.NS','M&M.NS','SHRIRAMFIN.NS','BAJFINANCE.NS','POWERGRID.NS',
    'ADANIENT.NS','BAJAJ-AUTO.NS','WIPRO.NS','ULTRACEMCO.NS','TATAMOTORS.NS','NTPC.NS','COALINDIA.NS','ONGC.NS','HINDALCO.NS',
    'BPCL.NS','JSWSTEEL.NS','TATASTEEL.NS']  # Replace with your preferred tickers # Replace with your list of tickers
portfolio_value = 100000

buy_stocks, sell_stocks = analyzer.rank_stocks_by_predicted_performance(tickers, portfolio_value)
print("Buy Signals:")
for stock in buy_stocks:
    print(
        f"Ticker: {stock['ticker']}, Entry Price: {stock['entry_price']}, Position Size: {stock['position_size']}, Reason: {stock['not_allocated_reason']}")

print("\nSell Signals:")
for stock in sell_stocks:
    print(f"Ticker: {stock['ticker']}, Exit Price: {stock['exit_price']}, Reason: {stock['not_allocated_reason']}")
