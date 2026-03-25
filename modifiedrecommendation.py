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
        macd_cross = macd > signal
        buy_macd = macd_cross & ~macd_cross.shift(1)
        sell_macd = ~macd_cross & macd_cross.shift(1)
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