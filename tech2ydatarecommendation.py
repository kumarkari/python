import pandas as pd
import numpy as np
import yfinance as yf
from concurrent.futures import ThreadPoolExecutor

from technicalstockpickwithbuyandsell import BollingerBands, MACD, RSI, StochasticOscillator, OBV, ADX, ParabolicSAR


# Efficient data fetch with reduced period
def fetch_data(ticker, period='2y'):
    return yf.download(ticker, period=period)


# SMA, EMA, MACD, RSI, Bollinger Bands, Stochastic, OBV, ADX, Parabolic SAR as before
# ...

# Improved recommendation function with weighted scoring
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

        score = 0

        # Assign scores based on signal strength
        if macd.iloc[-1] > signal.iloc[-1]:
            score += 2
        if rsi.iloc[-1] < 30:
            score += 2
        if stock_data['Close'].iloc[-1] < lower_band.iloc[-1]:
            score += 1
        if stoch_k.iloc[-1] < 20:
            score += 1
        if adx.iloc[-1] > 25:
            score += 1
        if stock_data['Close'].iloc[-1] > sar.iloc[-1]:
            score += 1

        # Make recommendations based on score threshold
        if score >= 5:
            recommendation = 'Strong Buy'
        elif 3 <= score < 5:
            recommendation = 'Buy'
        else:
            recommendation = 'Sell'

        recommendation_list.append((ticker, recommendation, score))

    return recommendation_list


# Main function with parallel processing for fetching data
def main(tickers):
    with ThreadPoolExecutor() as executor:
        data = dict(zip(tickers, executor.map(fetch_data, tickers)))

    recommendations = recommendation(data)

    for rec in recommendations:
        print(f"Stock: {rec[0]}")
        print(f"Recommendation: {rec[1]}")
        print(f"Score: {rec[2]}")
        print("-" * 50)


# Example usage
tickers = ['INFY.NS','ITC.NS','ASIANPAINT.NS','BRITANNIA.NS','ICICIBANK.NS','HCLTECH.NS',
    'TCS.NS','LTIM.NS','TITAN.NS','DRREDDY.NS','HINDUNILVR.NS','SBIN.NS','TATACONSUM.NS','HDFCBANK.NS',
    'KOTAKBANK.NS','MARUTI.NS','BAJAJFINSV.NS','SBILIFE.NS','LT.NS','NESTLEIND.NS','AXISBANK.NS','CIPLA.NS',
    'BHARTIARTL.NS','HEROMOTOCO.NS','GRASIM.NS','DIVISLAB.NS','ADANIPORTS.NS','TECHM.NS','SUNPHARMA.NS','EICHERMOT.NS',
    'INDUSINDBK.NS','RELIANCE.NS','HDFCLIFE.NS','APOLLOHOSP.NS','M&M.NS','SHRIRAMFIN.NS','BAJFINANCE.NS','POWERGRID.NS',
    'ADANIENT.NS','BAJAJ-AUTO.NS','WIPRO.NS','ULTRACEMCO.NS','TATAMOTORS.NS','NTPC.NS','COALINDIA.NS','ONGC.NS','HINDALCO.NS',
    'BPCL.NS','JSWSTEEL.NS','TATASTEEL.NS'] # Replace with your preferred tickers
main(tickers)
