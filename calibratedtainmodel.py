import pandas as pd
import numpy as np
import yfinance as yf
import datetime as dt
from scipy.optimize import minimize
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split, GridSearchCV
from sklearn.preprocessing import MinMaxScaler
from sklearn.exceptions import NotFittedError
from sklearn.calibration import CalibratedClassifierCV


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
            data['MACD'] = data['Close'].ewm(span=12).mean() - data['Close'].ewm(span=26).mean()
            data['MACD_Signal'] = data['MACD'].ewm(span=9).mean()
            data['RSI'] = self.RSI(data)
            data['ATR'] = self.average_true_range(data)
            data['OBV'] = self.OBV(data)
            data['SMA_50'] = data['Close'].rolling(window=50).mean()
            data['SMA_200'] = data['Close'].rolling(window=200).mean()
            return data.dropna()
        except Exception as e:
            print(f"Error calculating indicators: {str(e)}")
            return data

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

    def OBV(self, data):
        return (np.sign(data['Close'].diff()) * data['Volume']).fillna(0).cumsum()

    def prepare_features(self, data):
        features = data[['MACD', 'RSI', 'ATR', 'OBV', 'SMA_50', 'SMA_200']]
        return self.scaler.fit_transform(features.dropna())

    def train_model(self, X, y):
        # Hyperparameter tuning with GridSearchCV
        param_grid = {
            'n_estimators': [50, 100, 200],
            'max_depth': [None, 10, 20, 30],
            'min_samples_split': [2, 5, 10],
            'min_samples_leaf': [1, 2, 4]
        }
        grid_search = GridSearchCV(RandomForestClassifier(random_state=42), param_grid, cv=5, n_jobs=-1)
        grid_search.fit(X, y)
        self.model = grid_search.best_estimator_
        self.is_model_fitted = True

        # Calibrate model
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

    def calculate_position_size(self, portfolio_value, risk_per_trade, stop_loss_pct):
        risk_amount = portfolio_value * risk_per_trade
        return risk_amount / stop_loss_pct

    def optimize_portfolio(self, stocks, expected_returns, cov_matrix, risk_free_rate=0.02):
        n = len(stocks)
        args = (expected_returns, cov_matrix, risk_free_rate)
        constraints = ({'type': 'eq', 'fun': lambda x: np.sum(x) - 1})
        bounds = tuple((0, 1) for _ in range(n))
        result = minimize(self.sharpe_ratio, n * [1. / n], args=args, method='SLSQP', bounds=bounds,
                          constraints=constraints)
        return result.x

    def sharpe_ratio(self, weights, expected_returns, cov_matrix, risk_free_rate):
        portfolio_return = np.dot(weights, expected_returns)
        portfolio_std = np.sqrt(np.dot(weights.T, np.dot(cov_matrix, weights)))
        return -(portfolio_return - risk_free_rate) / portfolio_std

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

        return {
            'ticker': ticker,
            'price': daily['Close'].iloc[-1],
            'prediction': prediction,
            'position_size': position_size,
            'stop_loss': stop_loss,
            'take_profit': daily['Close'].iloc[-1] * 1.15,
            'volatility': daily['ATR'].iloc[-1]
        }


analyzer = StockAnalyzer()
tickers = ['3MINDIA.NS','INFY.NS','ITC.NS','ASIANPAINT.NS','BRITANNIA.NS','ICICIBANK.NS','HCLTECH.NS',
    'TCS.NS','LTIM.NS','TITAN.NS','DRREDDY.NS','HINDUNILVR.NS','SBIN.NS','TATACONSUM.NS','HDFCBANK.NS',
    'KOTAKBANK.NS','MARUTI.NS','BAJAJFINSV.NS','SBILIFE.NS','LT.NS','NESTLEIND.NS','AXISBANK.NS','CIPLA.NS',
    'BHARTIARTL.NS','HEROMOTOCO.NS','GRASIM.NS','DIVISLAB.NS','ADANIPORTS.NS','TECHM.NS','SUNPHARMA.NS','EICHERMOT.NS',
    'INDUSINDBK.NS','RELIANCE.NS','HDFCLIFE.NS','APOLLOHOSP.NS','M&M.NS','SHRIRAMFIN.NS','BAJFINANCE.NS','POWERGRID.NS',
    'ADANIENT.NS','BAJAJ-AUTO.NS','WIPRO.NS','ULTRACEMCO.NS','TATAMOTORS.NS','NTPC.NS','COALINDIA.NS','ONGC.NS','HINDALCO.NS',
    'BPCL.NS','JSWSTEEL.NS','TATASTEEL.NS']  # Replace with your preferred tickers
portfolio = []

for ticker in tickers:
    analysis = analyzer.analyze_stock(ticker)
    if analysis:
        portfolio.append(analysis)

returns = np.array([a['prediction'] for a in portfolio])
cov_matrix = np.cov([a['volatility'] for a in portfolio])
weights = analyzer.optimize_portfolio(tickers, returns, cov_matrix)

for i, analysis in enumerate(portfolio):
    print(f"{analysis['ticker']}:")
    print(f"Recommended Allocation: {weights[i] * 100:.1f}%")
    print(f"Position Size: ₹{analysis['position_size']:.2f}")
    print(f"Stop Loss: ₹{analysis['stop_loss']:.2f}")
    print(f"Take Profit: ₹{analysis['take_profit']:.2f}")
    print("-" * 50)
