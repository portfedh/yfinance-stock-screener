# Input Data Sources

This directory contains CSV files with financial data used as input to the screening system.

## Files

### us_common_stocks.csv
- **Source:** Finnhub API + yfinance
- **Records:** 18,376 US common stocks
- **Date:** November 2025
- **Columns:** 76+ financial metrics

### sample_stocks.csv
- **Source:** First 100 rows of us_common_stocks.csv
- **Purpose:** Testing and examples
- **Records:** 100 stocks

### value_investors/
- **Source:** Web-scraped value investor portfolios
- **Purpose:** Analyze holdings of successful value investors
- **Files:**
  - `value_investor_holdings.csv` - All holdings with investor attribution
  - `value-investor_common_stocks.csv` - Deduplicated stock list
  - `matched_managers.json` - List of investors tracked
  - `by_geography/` - Holdings segmented by country/exchange (14 files)

## Required CSV Format

Your input CSV must contain these columns:

### Stage 1A Requirements
- Ticker
- Market Cap (MM)
- Net Profit Margin (%)
- Gross Margin (%)
- Operating Margin (%)
- Return on Assets (%)
- Return on Equity (%)
- Current Ratio
- Quick Ratio
- Debt to Equity
- Debt to EBITDA
- Free Cash Flow (MM)
- Operating Cash Flow (MM)

### Stage 1B Requirements
- EBIT (MM)
- Interest Expense (MM)
- Total Assets (MM)
- Long-term Assets (MM)
- Total Liabilities (MM)
- Long-term Liabilities (MM)
- Net Income (MM)
- Capital Expenditure (MM)

## Where to Get Financial Data

You can generate the required CSV from various sources:

### 1. Financial APIs (Free)
```python
import yfinance as yf
import pandas as pd

ticker = yf.Ticker("AAPL")
info = ticker.info

# Extract required metrics
data = {
    'Ticker': 'AAPL',
    'Market Cap (MM)': info.get('marketCap', 0) / 1e6,
    'ROE (%)': info.get('returnOnEquity', 0) * 100,
    # ... extract other metrics
}
```

### 2. Bloomberg Terminal
Export financial data to CSV with required columns.

### 3. Financial Websites
Manual data entry from:
- Yahoo Finance
- Morningstar
- Seeking Alpha
- Company financial statements

### 4. Third-Party Screening Tools
Export results from:
- Stock Rover
- Finviz
- TradingView

### 5. Spreadsheet Research
Manual fundamental analysis using:
- Company 10-K/10-Q filings
- Earnings reports
- Financial statement analysis

## Data Quality

- **Missing values:** Use empty string or "NaN"
- **Units:** Ensure MM = millions, % = percentage
- **Precision:** 2 decimal places recommended
- **Encoding:** UTF-8
- **Headers:** First row must contain column names
