import pandas as pd
import numpy as np
import yfinance as yf
import datetime as dt
from scipy.optimize import minimize
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import MinMaxScaler
from sklearn.exceptions import NotFittedError
from sklearn.calibration import CalibratedClassifierCV
from sklearn.model_selection import train_test_split
from ta.momentum import RSIIndicator
from ta.volatility import BollingerBands

class StockAnalyzer:
    def __init__(self):
        self.scaler = MinMaxScaler()
        self.model = RandomForestClassifier(n_estimators=200, random_state=42)
        self.calibrated_model = None
        self.is_model_fitted = False
        self.training_data = pd.DataFrame()
        self.pattern_params = {
            'cup_depth': 0.1,
            'handle_depth': 0.03,
            'cup_duration': 60,
            'handle_duration': 15
        }

    # ADD MISSING FETCH_DATA METHOD
    def fetch_data(self, ticker, start, end):
        """Fetch historical data from Yahoo Finance"""
        try:
            data = yf.download(ticker, start=start, end=end, progress=False)
            if data.empty:
                return None
            return data
        except Exception as e:
            print(f"Error fetching data for {ticker}: {str(e)}")
            return None

    # REST OF THE CLASS METHODS REMAIN THE SAME
    # ... [Keep all other methods unchanged from previous implementation]

    def detect_cup_handle(self, data):
        # Existing implementation
        pass

    def auto_train_model(self, tickers):
        # Existing implementation
        pass

    def calculate_indicators(self, data):
        # Existing implementation
        pass

    # ... [Include all other methods from previous implementation]

# Usage example remains the same
tickers = ['RELIANCE.NS', 'TCS.NS', 'HDFCBANK.NS', 'INFY.NS', 'BAJFINANCE.NS']
analyzer = StockAnalyzer()
portfolio = analyzer.get_portfolio_allocation(tickers, 100000)


    def detect_cup_handle(self, data):
        """Detect cup and handle pattern using price action"""
        close_prices = data['Close'].values
        window_size = self.pattern_params['cup_duration'] + self.pattern_params['handle_duration']

        if len(close_prices) < window_size:
            return False

        # Cup detection
        cup = close_prices[-window_size:-self.pattern_params['handle_duration']]
        cup_start = cup[0]
        cup_min = np.min(cup)
        cup_depth = (cup_start - cup_min) / cup_start

        if cup_depth < self.pattern_params['cup_depth']:
            return False

        # Handle detection
        handle = close_prices[-self.pattern_params['handle_duration']:]
        handle_max = np.max(handle)
        handle_retracement = (handle_max - handle[-1]) / handle_max

        return handle_retracement <= self.pattern_params['handle_depth']

    def auto_train_model(self, tickers):
        """Automatically train model on historical data"""
        features = []
        labels = []

        for ticker in tickers:
            data = self.fetch_data(ticker, dt.date.today() - dt.timedelta(days=365 * 5), dt.date.today())
            if data and not data['daily'].empty:
                daily = self.calculate_indicators(data['daily'])
                if len(daily) > 100:
                    # Create labels (1 if price increases 5% in next 30 days)
                    daily['future_return'] = daily['Close'].pct_change(30).shift(-30)
                    daily['label'] = (daily['future_return'] > 0.05).astype(int)

                    # Add pattern detection
                    daily['cup_handle'] = daily['Close'].rolling(90).apply(
                        lambda x: self.detect_cup_handle(pd.DataFrame(x, columns=['Close'])), raw=False)

                    # Prepare features
                    X = self.prepare_features(daily)
                    y = daily['label'].dropna()

                    if not X.empty and not y.empty:
                        features.append(X)
                        labels.append(y)

        if features:
            X_full = pd.concat(features)
            y_full = pd.concat(labels)
            X_train, X_test, y_train, y_test = train_test_split(X_full, y_full, test_size=0.2, random_state=42)

            self.model.fit(X_train, y_train)
            self.calibrated_model = CalibratedClassifierCV(self.model, method='sigmoid')
            self.calibrated_model.fit(X_train, y_train)
            self.is_model_fitted = True

            # Print training accuracy
            train_score = self.model.score(X_train, y_train)
            test_score = self.model.score(X_test, y_test)
            print(f"Model trained successfully. Accuracy - Train: {train_score:.2f}, Test: {test_score:.2f}")

    def calculate_indicators(self, data):
        try:
            data = data.copy()
            # Momentum Indicators
            data['MACD'] = data['Close'].ewm(span=12).mean() - data['Close'].ewm(span=26).mean()
            data['MACD_Signal'] = data['MACD'].ewm(span=9).mean()
            data['RSI'] = RSIIndicator(data['Close']).rsi()

            # Volatility Indicators
            bb = BollingerBands(data['Close'])
            data['BB_Upper'] = bb.bollinger_hband()
            data['BB_Lower'] = bb.bollinger_lband()

            # Volume Indicators
            data['OBV'] = self.OBV(data)

            # Trend Indicators
            data['SMA_50'] = data['Close'].rolling(50).mean()
            data['SMA_200'] = data['Close'].rolling(200).mean()

            # Pattern Detection
            data['Cup_Handle'] = data['Close'].rolling(90).apply(
                lambda x: self.detect_cup_handle(pd.DataFrame(x, columns=['Close'])), raw=False)

            return data.dropna()
        except Exception as e:
            print(f"Error calculating indicators: {str(e)}")
            return data

    def prepare_features(self, data):
        """Prepare features with pattern detection"""
        features = data[[
            'MACD', 'RSI', 'OBV',
            'SMA_50', 'SMA_200',
            'BB_Upper', 'BB_Lower',
            'Cup_Handle'
        ]]
        return self.scaler.fit_transform(features.dropna())

    def analyze_stock(self, ticker, portfolio_value=100000, risk_per_trade=0.01):
        data = self.fetch_data(ticker, dt.date.today() - dt.timedelta(days=365 * 3), dt.date.today())
        if not data:
            return None

        daily = self.calculate_indicators(data['daily'])
        if daily.empty:
            return None

        # Generate signals
        current_data = daily.iloc[-1]
        entry_price, exit_price = self.get_entry_exit_price(daily)
        cup_handle_detected = self.detect_cup_handle(daily)

        # Prepare features for prediction
        features = self.prepare_features(daily)
        prediction = self.predict(features[-1].reshape(1, -1))[0] if len(features) > 0 else 0.5

        # Calculate position size with pattern boost
        position_size = self.calculate_position_size(portfolio_value, risk_per_trade, 0.05)
        if cup_handle_detected:
            position_size *= 1.5  # Increase position size for cup & handle pattern

        return {
            'ticker': ticker,
            'price': current_data['Close'],
            'prediction': prediction,
            'position_size': position_size,
            'stop_loss': current_data['Close'] * 0.95,
            'take_profit': current_data['Close'] * 1.15,
            'cup_handle': cup_handle_detected,
            'entry_price': entry_price,
            'exit_price': exit_price,
            'volatility': current_data['ATR']
        }

    def get_portfolio_allocation(self, tickers, portfolio_value=100000):
        """Generate optimized portfolio allocation with pattern prioritization"""
        portfolio = []

        # Auto-train model first
        if not self.is_model_fitted:
            print("Auto-training model...")
            self.auto_train_model(tickers)

        # Analyze all stocks
        for ticker in tickers:
            analysis = self.analyze_stock(ticker, portfolio_value)
            if analysis:
                # Calculate composite score
                analysis['score'] = (
                        analysis['prediction'] * 0.6 +
                        analysis['cup_handle'] * 0.3 +
                        (1 - analysis['volatility'] / analysis['price']) * 0.1
                )
                portfolio.append(analysis)

        # Sort by composite score
        portfolio.sort(key=lambda x: x['score'], reverse=True)

        # Allocate capital
        allocated = []
        remaining_capital = portfolio_value

        for stock in portfolio:
            if remaining_capital <= 0:
                break

            allocation = min(stock['position_size'], remaining_capital)
            if allocation > 0 and stock['entry_price'] is not None:
                allocated.append({
                    'ticker': stock['ticker'],
                    'allocation': allocation,
                    'entry_price': stock['entry_price'],
                    'stop_loss': stock['stop_loss'],
                    'take_profit': stock['take_profit'],
                    'score': stock['score'],
                    'cup_handle': stock['cup_handle']
                })
                remaining_capital -= allocation

        return allocated


# Usage example
tickers = ['RELIANCE.NS', 'TCS.NS', 'HDFCBANK.NS', 'INFY.NS', 'BAJFINANCE.NS']

analyzer = StockAnalyzer()
portfolio = analyzer.get_portfolio_allocation(tickers, 100000)

print("Top Recommended Stocks:")
for stock in portfolio[:5]:
    print(f"""
    Ticker: {stock['ticker']}
    Allocation: ₹{stock['allocation']:.2f}
    Entry Price: ₹{stock['entry_price']:.2f}
    Stop Loss: ₹{stock['stop_loss']:.2f}
    Take Profit: ₹{stock['take_profit']:.2f}
    Cup & Handle Pattern: {'Detected' if stock['cup_handle'] else 'Not Detected'}
    Confidence Score: {stock['score']:.2f}
    """)