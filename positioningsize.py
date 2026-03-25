import pandas as pd
import numpy as np
import yfinance as yf
import datetime as dt
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import MinMaxScaler
from sklearn.calibration import CalibratedClassifierCV
from sklearn.model_selection import train_test_split

class StockAnalyzer:
    def __init__(self, portfolio_value=100000, risk_per_trade=0.02):
        self.portfolio_value = portfolio_value  # Total portfolio value
        self.risk_per_trade = risk_per_trade  # Risk per trade (percentage of portfolio)
        self.scaler = MinMaxScaler()
        self.model = RandomForestClassifier(n_estimators=100, random_state=42)
        self.calibrated_model = None
        self.is_model_fitted = False

    def fetch_data(self, ticker, start, end):
        print(f"Fetching data for {ticker} from {start} to {end}")  # Debug print
        try:
            data = yf.download(ticker, start=start, end=end, progress=False)
            if data.empty:
                print(f"No data returned for {ticker}")  # Debug print
                return None
            return data.dropna()
        except Exception as e:
            print(f"Error fetching {ticker}: {str(e)}")
            return None

    def calculate_indicators(self, data):
        data['MACD'] = data['Close'].ewm(span=12).mean() - data['Close'].ewm(span=26).mean()
        data['RSI'] = self.RSI(data)
        data['ATR'] = self.average_true_range(data)
        data['SMA_50'] = data['Close'].rolling(window=50).mean()
        data['SMA_200'] = data['Close'].rolling(window=200).mean()
        data['CupHandle'] = self.detect_cup_and_handle(data)
        return data.dropna()

    def RSI(self, data, period=14):
        delta = data['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))

    def average_true_range(self, data, window=14):
        high_low = data['High'] - data['Low']
        high_close = np.abs(data['High'] - data['Close'].shift())
        low_close = np.abs(data['Low'] - data['Close'].shift())
        true_range = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
        return true_range.rolling(window).mean()

    def detect_cup_and_handle(self, data):
        recent_data = data[-100:]
        min_price = recent_data['Close'].min()
        max_price = recent_data['Close'].max()
        if (max_price - min_price) / min_price > 0.15:
            return 1  # Cup and handle pattern detected
        return 0

    def prepare_features(self, data):
        features = data[['MACD', 'RSI', 'ATR', 'SMA_50', 'SMA_200', 'CupHandle']]
        return self.scaler.fit_transform(features.dropna())

    def train_model(self, X, y):
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        self.model.fit(X_train, y_train)
        self.calibrated_model = CalibratedClassifierCV(self.model, method='sigmoid')
        self.calibrated_model.fit(X_train, y_train)
        self.is_model_fitted = True

    def predict(self, X):
        if not self.is_model_fitted:
            return np.array([0.5] * len(X))
        return self.calibrated_model.predict_proba(X)[:, 1]

    def analyze_stock(self, ticker):
        data = self.fetch_data(ticker, dt.date.today() - dt.timedelta(days=365 * 3), dt.date.today())
        if data is None:
            print(f"Skipping {ticker}: No data")
            return None

        data = self.calculate_indicators(data)
        features = self.prepare_features(data)
        prediction = self.predict(features[-1].reshape(1, -1))[0] if len(features) > 0 else 0.5

        entry_price, exit_price = None, None
        if data['RSI'].iloc[-1] < 40 and data['MACD'].iloc[-1] > 0 and data['Close'].iloc[-1] > data['SMA_50'].iloc[-1]:
            entry_price = data['Close'].iloc[-1]
        if data['RSI'].iloc[-1] > 70 and data['MACD'].iloc[-1] < 0:
            exit_price = data['Close'].iloc[-1]

        print(f"Entry Criteria for {ticker} - RSI: {data['RSI'].iloc[-1]}, MACD: {data['MACD'].iloc[-1]}, Close: {data['Close'].iloc[-1]}, SMA-50: {data['SMA_50'].iloc[-1]}")
        print(f"Entry Price: {entry_price}, Exit Price: {exit_price}")

        position_size = self.calculate_position_size(entry_price)

        return {
            'ticker': ticker,
            'price': data['Close'].iloc[-1],
            'prediction': prediction,
            'entry_price': entry_price,
            'exit_price': exit_price,
            'position_size': position_size,
            'MACD': data['MACD'].iloc[-1],
            'RSI': data['RSI'].iloc[-1],
            'ATR': data['ATR'].iloc[-1],
            'SMA_50': data['SMA_50'].iloc[-1],
            'SMA_200': data['SMA_200'].iloc[-1],
            'CupHandle': data['CupHandle'].iloc[-1]
        }

    def calculate_position_size(self, entry_price):
        if entry_price is None:
            return 0
        capital_per_trade = self.portfolio_value * self.risk_per_trade
        position_size = capital_per_trade / entry_price
        print(f"Calculated position size: {position_size} for entry price: {entry_price}")  # Debug print
        return position_size

    def rank_stocks(self, tickers):
        analyzed_stocks = [self.analyze_stock(ticker) for ticker in tickers]
        valid_stocks = [stock for stock in analyzed_stocks if stock and stock['entry_price']]
        print(f"Valid stocks: {len(valid_stocks)}")  # Debug print
        ranked_stocks = sorted(valid_stocks, key=lambda x: x['prediction'], reverse=True)
        return ranked_stocks

# Example usage
tickers = ['INFY.NS', 'ITC.NS', 'ASIANPAINT.NS', 'BRITANNIA.NS', 'ICICIBANK.NS', 'HCLTECH.NS',
           'TCS.NS', 'LTIM.NS', 'TITAN.NS', 'DRREDDY.NS', 'HINDUNILVR.NS', 'SBIN.NS', 'TATACONSUM.NS', 'HDFCBANK.NS',
           'KOTAKBANK.NS', 'MARUTI.NS', 'BAJAJFINSV.NS', 'SBILIFE.NS', 'LT.NS', 'NESTLEIND.NS', 'AXISBANK.NS', 'CIPLA.NS',
           'BHARTIARTL.NS', 'HEROMOTOCO.NS', 'GRASIM.NS', 'DIVISLAB.NS', 'ADANIPORTS.NS', 'TECHM.NS', 'SUNPHARMA.NS', 'EICHERMOT.NS',
           'INDUSINDBK.NS', 'RELIANCE.NS', 'HDFCLIFE.NS', 'APOLLOHOSP.NS', 'M&M.NS', 'SHRIRAMFIN.NS', 'BAJFINANCE.NS', 'POWERGRID.NS',
           'ADANIENT.NS', 'BAJAJ-AUTO.NS', 'WIPRO.NS', 'ULTRACEMCO.NS', 'TATAMOTORS.NS', 'NTPC.NS', 'COALINDIA.NS', 'ONGC.NS', 'HINDALCO.NS',
           'BPCL.NS', 'JSWSTEEL.NS', 'TATASTEEL.NS']  # Replace with your preferred tickers

analyzer = StockAnalyzer(portfolio_value=500000, risk_per_trade=0.01)
best_stocks = analyzer.rank_stocks(tickers)

# Display results
for stock in best_stocks:
    print(f"{stock['ticker']} - Prediction: {stock['prediction']:.2f}")
    print(f"Price: ₹{stock['price']:.2f}")
    print(f"Entry Price: ₹{stock['entry_price'] if stock['entry_price'] else 'N/A'}")
    print(f"Exit Price: ₹{stock['exit_price'] if stock['exit_price'] else 'N/A'}")
    print(f"Position Size: {stock['position_size']:.2f} shares")
    print(f"MACD: {stock['MACD']:.2f}, RSI: {stock['RSI']:.2f}, ATR: {stock['ATR']:.2f}")
    print(f"SMA-50: {stock['SMA_50']:.2f}, SMA-200: {stock['SMA_200']:.2f}")
    print(f"Cup & Handle Pattern: {'Yes' if stock['CupHandle'] else 'No'}")
    print("-" * 50)
