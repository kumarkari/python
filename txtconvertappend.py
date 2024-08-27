# Open the input file for reading
with open('tickers.txt', 'r') as file:
    tickers = file.readlines()

# Process each ticker and format it
formatted_tickers = [f"'{ticker.strip()}.NS'" for ticker in tickers]

# Join the formatted tickers with commas
output = ','.join(formatted_tickers)

# Optionally, write the output to a new file
with open('formatted_tickers.txt', 'w') as file:
    file.write(output)

# Print the result to the console
print(output)
