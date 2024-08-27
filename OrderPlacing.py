from fyers_apiv3 import fyersModel

client_id = "WBYO3219Z9-100"
access_token = "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJpc3MiOiJhcGkuZnllcnMuaW4iLCJpYXQiOjE3MjI4NzQ5ODIsImV4cCI6MTcyMjkwNDIwMiwibmJmIjoxNzIyODc0OTgyLCJhdWQiOlsieDowIiwieDoxIiwieDoyIiwiZDoxIiwiZDoyIiwieDoxIiwieDowIl0sInN1YiI6ImFjY2Vzc190b2tlbiIsImF0X2hhc2giOiJnQUFBQUFCbXNQeG1maGNDMTBEVVJMODhtTy1aOGVBaDI3a2d1UEdLRlZpUkhmU0o2eXYyU1BsVmdwY1hqY3FJYTdKY29XbEFLVXVpTm44a3RmSHNiNGg1RDNFQXE0UG5GdzFzVU02MG9OMVoxQ2NoSXo2S2xfRT0iLCJkaXNwbGF5X25hbWUiOiJWQVJVTiBLVU1BUiBLQVJJIiwib21zIjoiSzEiLCJoc21fa2V5IjoiMzFkZmI1MWM3NTZlZWY5MGQzYzlhMWFlY2U0MTg4OGIwNWI4ZjExMGMyMTZjMWZhMjI3NDgyZDciLCJmeV9pZCI6IllWMTAwNjgiLCJhcHBUeXBlIjoxMDAsInBvYV9mbGFnIjoiTiJ9.9bU45FXflw6JxHYvL_-volBuch7v821W0gfDFYhLMZs"
# Initialize the FyersModel instance with your client_id, access_token, and enable async mode
fyers = fyersModel.FyersModel(client_id=client_id, token=access_token,is_async=False, log_path="")

data = {
    "symbol":"NSE:IDEA-EQ",
    "qty":1,
    "type":2,
    "side":-1,
    "productType":"INTRADAY",
    "limitPrice":0,
    "stopPrice":0,
    "validity":"DAY",
    "disclosedQty":0,
    "offlineOrder":False,
    "orderTag":"tag1"
}
response = fyers.place_order(data=data)
print(response)



