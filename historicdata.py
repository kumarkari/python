import time
import pandas as pd
from fyers_apiv3 import fyersModel


client_id = "WBYO3219Z9-100"
access_token = "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJpc3MiOiJhcGkuZnllcnMuaW4iLCJpYXQiOjE3MjI5MjQzNDcsImV4cCI6MTcyMjk5MDY0NywibmJmIjoxNzIyOTI0MzQ3LCJhdWQiOlsieDowIiwieDoxIiwieDoyIiwiZDoxIiwiZDoyIiwieDoxIiwieDowIl0sInN1YiI6ImFjY2Vzc190b2tlbiIsImF0X2hhc2giOiJnQUFBQUFCbXNiMDc1Q3dKU3FfdDZlVS1FakVwU1hhSVJWWUtScG90alI1NFE4YjIzX0Nwd3hNSFpzdnVnR0lUVTllSmF1QnVycFJWeFpsNWdZUVluTjJYSmtBUFA4X2wxa081cFJOZGpURHlqYUNsMWd4b09RQT0iLCJkaXNwbGF5X25hbWUiOiJWQVJVTiBLVU1BUiBLQVJJIiwib21zIjoiSzEiLCJoc21fa2V5IjoiMzFkZmI1MWM3NTZlZWY5MGQzYzlhMWFlY2U0MTg4OGIwNWI4ZjExMGMyMTZjMWZhMjI3NDgyZDciLCJmeV9pZCI6IllWMTAwNjgiLCJhcHBUeXBlIjoxMDAsInBvYV9mbGFnIjoiTiJ9.Pv2pR2gm-SlCut-dU4Bv_9-H5cTsKL7JETREjl0lpJ8"

# Initialize the FyersModel instance with your client_id, access_token, and enable async mode
fyers = fyersModel.FyersModel(client_id=client_id, is_async=False, token=access_token, log_path="")

data = {
    "symbol":"NSE:TATACONSUM-EQ",
    "resolution":"10S",
    "date_format":"1",
    "range_from":"2020-01-05",
    "range_to":"2024-08-06",
    "cont_flag":"1"
}

response = fyers.history(data=data)
print(response)
df = pd.DataFrame(response['candles'], columns=['timestamp','open', 'high', 'low', 'close', 'volume'])
print(df)
df['20_day_sma'] = df['close'].rolling(window=200).mean()
while True:
    time.sleep(15)
    response = fyers.history(data=data)
    df = pd.DataFrame(response['candles'], columns=['timestamp','open', 'high', 'low', 'close', 'volume'])
    df['200_day_sma'] = df['close'].rolling(window=200).mean()
    print('200 day:',df['200_day_sma'].iloc[-1],'\nclose:',df['close'].iloc[-1])
    if df['close'].iloc[-1] > df['200_day_sma'].iloc[-1] and buy_flag==0:
        print("Buy")
        buy_flag=1
    if df['close'].iloc[-1] < df['200_day_sma'].iloc[-1]:
        print("sell")
        buy_flag=0


