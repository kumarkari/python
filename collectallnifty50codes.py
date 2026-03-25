import requests
from bs4 import BeautifulSoup
import yfinance as yf
import pandas as pd
import time


def get_nifty50_tickers():
    #url = 'https://www1.nseindia.com/live_market/dynaContent/live_watch/equities_stock_watch.htm'
    url = 'https://www.nseindia.com/market-data/live-equity-market?symbol=NIFTY%2050'
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3"}

    for _ in range(5):  # Retry up to 5 times
        try:
            response = requests.get(url, headers=headers)
            response.raise_for_status()  # Raise an exception for HTTP errors
            soup = BeautifulSoup(response.content, 'html.parser')

            # Extract the table containing Nifty 50 data
            table = soup.find('table', {'class': 'common_table customHeight-table tableScroll w-100'})
            tickers = []

            for row in table.find_all('tr')[1:]:
                ticker = row.find_all('td')[0].text.strip()
                tickers.append(ticker + '.NS')  # Add '.NS' for NSE stocks in Yahoo Finance

            return tickers

        except (requests.exceptions.RequestException, AttributeError) as e:
            print(f"Error fetching data: {e}. Retrying...")
            time.sleep(5)  # Wait before retrying

    raise Exception("Failed to fetch Nifty 50 tickers after multiple attempts")


def fetch_stock_data(tickers, start_date, end_date):
    stock_data = {}
    for ticker in tickers:
        try:
            stock_data[ticker] = yf.download(ticker, start=start_date, end=end_date)
        except Exception as e:
            print(f"Error fetching data for {ticker}: {e}")
    return stock_data


# Example usage
try:
    tickers = get_nifty50_tickers()
    start_date = '2023-01-01'
    end_date = '2024-01-01'

    nifty50_data = fetch_stock_data(tickers, start_date, end_date)

    # Save data to CSV (optional)
    for ticker, data in nifty50_data.items():
        data.to_csv(f"{ticker}.csv")
except Exception as e:
    print(e)
