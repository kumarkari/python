import yfinance as yf
import pandas as pd
import numpy as np


def get_stock_data(ticker, start_date, end_date):
    stock_data = yf.download(ticker, start=start_date, end=end_date)
    return stock_data


def calculate_growth(stock_data):
    stock_data['Pct_Change'] = stock_data['Adj Close'].pct_change()
    stock_data['Cumulative_Return'] = (1 + stock_data['Pct_Change']).cumprod() - 1
    return stock_data


def identify_growing_stocks(tickers, start_date, end_date, threshold=0.2):
    growing_stocks = []
    for ticker in tickers:
        stock_data = get_stock_data(ticker, start_date, end_date)
        stock_data = calculate_growth(stock_data)

        if stock_data['Cumulative_Return'].iloc[-1] > threshold:
            growing_stocks.append(ticker)

    return growing_stocks


# Example usage
tickers = ['INFY.NS','ITC.NS','ASIANPAINT.NS','BRITANNIA.NS','ICICIBANK.NS','HCLTECH.NS',
    'TCS.NS','LTIM.NS','TITAN.NS','DRREDDY.NS','HINDUNILVR.NS','SBIN.NS','TATACONSUM.NS','HDFCBANK.NS',
    'KOTAKBANK.NS','MARUTI.NS','BAJAJFINSV.NS','SBILIFE.NS','LT.NS','NESTLEIND.NS','AXISBANK.NS','CIPLA.NS',
    'BHARTIARTL.NS','HEROMOTOCO.NS','GRASIM.NS','DIVISLAB.NS','ADANIPORTS.NS','TECHM.NS','SUNPHARMA.NS','EICHERMOT.NS',
    'INDUSINDBK.NS','RELIANCE.NS','HDFCLIFE.NS','APOLLOHOSP.NS','M&M.NS','SHRIRAMFIN.NS','BAJFINANCE.NS','POWERGRID.NS',
    'ADANIENT.NS','BAJAJ-AUTO.NS','WIPRO.NS','ULTRACEMCO.NS','TATAMOTORS.NS','NTPC.NS','COALINDIA.NS','ONGC.NS','HINDALCO.NS',
    'BPCL.NS','JSWSTEEL.NS','TATASTEEL.NS']
start_date = '2023-01-01'
end_date = '2025-01-29'
threshold = 0.5  # 20% growth

growing_stocks = identify_growing_stocks(tickers, start_date, end_date, threshold)
print("Growing stocks:", growing_stocks)
