# Import the required module from the fyers_apiv3 package
from fyers_apiv3 import fyersModel

# Define your Fyers API credentials
client_id = "WBYO3219Z9-100"
secret_key = "3XXEY56FDI"
redirect_uri = "https://127.0.0.1"
response_type = "code"
grant_type = "authorization_code"

# The authorization code received from Fyers after the user grants access
auth_code = "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJpc3MiOiJhcGkubG9naW4uZnllcnMuaW4iLCJpYXQiOjE3MjI5MjQzMDQsImV4cCI6MTcyMjk1NDMwNCwibmJmIjoxNzIyOTIzNzA0LCJhdWQiOiJbXCJ4OjBcIiwgXCJ4OjFcIiwgXCJ4OjJcIiwgXCJkOjFcIiwgXCJkOjJcIiwgXCJ4OjFcIiwgXCJ4OjBcIl0iLCJzdWIiOiJhdXRoX2NvZGUiLCJkaXNwbGF5X25hbWUiOiJZVjEwMDY4Iiwib21zIjoiSzEiLCJoc21fa2V5IjoiMzFkZmI1MWM3NTZlZWY5MGQzYzlhMWFlY2U0MTg4OGIwNWI4ZjExMGMyMTZjMWZhMjI3NDgyZDciLCJub25jZSI6IiIsImFwcF9pZCI6IldCWU8zMjE5WjkiLCJ1dWlkIjoiZWRiMjRlMTA4M2M3NDU3NGJkZTkxYzg0YTlmODEyNjciLCJpcEFkZHIiOiIwLjAuMC4wIiwic2NvcGUiOiIifQ.51M4gh1J-FPN3eVhXWOKR11ZFLsUo6MyfsQLpbpqw1w"
# Create a session object to handle the Fyers API authentication and token generation
session = fyersModel.SessionModel(
    client_id=client_id,
    secret_key=secret_key,
    redirect_uri=redirect_uri,
    response_type=response_type,
    grant_type=grant_type
)

# Set the authorization code in the session object
session.set_token(auth_code)

# Generate the access token using the authorization code
response = session.generate_token()

# Print the response, which should contain the access token and other details
print(response)
print(response['access_token'])
