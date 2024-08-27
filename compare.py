import pandas as pd
import warnings
warnings.filterwarnings("ignore", category=UserWarning, module='openpyxl')

# Rest of your code


# Load the Excel files
df1 = pd.read_excel('C:\\Users\\kariva\\Downloads\\CMDB - Product Prioritized.xlsx', sheet_name='CMDB')
df2 = pd.read_excel('C:\\Users\\kariva\\Downloads\\Server Recovery Status.xlsx', sheet_name='CMDB')
#df2 = pd.read_excel('C:\\Users\\kariva\\Downloads\\CMDB - Product Prioritized.xlsx', sheet_name='CMDB')

# Specify the columns to compare
column_name = 'Short Server Name'

# Find the differences
differences = df1[~df1[column_name].isin(df2[column_name])]
#differences2 = df2[~df2[column_name].isin(df1[column_name])]

# Save the differences to a new Excel file
differences.to_excel('differences.xlsx', index=True)
#differences2.to_excel('differences1.xlsx', index=True)