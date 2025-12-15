#!/usr/bin/env python3
"""
Generate Comprehensive Report for Stage 1 Survivors

Extracts all 15 Stage 1 criteria + additional financial metrics
for the 41 companies that passed full Stage 1 screening
"""

import pandas as pd
import yfinance as yf
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s')
logger = logging.getLogger(__name__)


def extract_comprehensive_metrics(ticker: str) -> dict:
    """Extract all metrics for a survivor company"""
    try:
        stock = yf.Ticker(ticker)
        info = stock.info

        # Get financial statements
        income_stmt = stock.income_stmt
        balance_sheet = stock.balance_sheet
        cashflow = stock.cashflow

        # Company Info
        metrics = {
            'Ticker': ticker,
            'Company Name': info.get('longName', info.get('shortName', 'N/A')),
            'Sector': info.get('sector', 'N/A'),
            'Industry': info.get('industry', 'N/A'),
            'Country': info.get('country', 'N/A'),
            'Website': info.get('website', 'N/A'),
            'Market Cap (MM)': info.get('marketCap', 0) / 1_000_000 if info.get('marketCap') else None,
            'Current Price': info.get('currentPrice', info.get('regularMarketPrice')),

            # Stage 1A Criteria (from ticker.info)
            'Net Margin': info.get('profitMargins'),
            'Gross Margin': info.get('grossMargins'),
            'Operating Margin': info.get('operatingMargins'),
            'ROA': info.get('returnOnAssets'),
            'ROE': info.get('returnOnEquity'),
            'Current Ratio': info.get('currentRatio'),
            'Quick Ratio': info.get('quickRatio'),
            'Debt/Equity': info.get('debtToEquity', 0) / 100 if info.get('debtToEquity') else None,
            'Debt/EBITDA': info.get('totalDebt', 0) / info.get('ebitda', 1) if info.get('ebitda') and info.get('ebitda') > 0 else None,
            'Free Cash Flow (MM)': info.get('freeCashflow', 0) / 1_000_000 if info.get('freeCashflow') else None,
            'Operating Cash Flow (MM)': info.get('operatingCashflow', 0) / 1_000_000 if info.get('operatingCashflow') else None,
        }

        # Stage 1B Criteria (from financial statements)
        if not income_stmt.empty:
            latest_income = income_stmt.iloc[:, 0]
            ebit = latest_income.get('EBIT', latest_income.get('Operating Income'))
            interest = latest_income.get('Interest Expense')
            net_income = latest_income.get('Net Income')

            if ebit and interest and interest != 0:
                metrics['Interest Coverage'] = ebit / abs(interest)
            else:
                metrics['Interest Coverage'] = None

            metrics['Net Income (MM)'] = net_income / 1_000_000 if net_income else None
            metrics['Revenue (MM)'] = latest_income.get('Total Revenue', 0) / 1_000_000 if latest_income.get('Total Revenue') else None

        if not balance_sheet.empty:
            latest_bs = balance_sheet.iloc[:, 0]
            total_assets = latest_bs.get('Total Assets')
            current_assets = latest_bs.get('Current Assets')
            total_liab = latest_bs.get('Total Liabilities Net Minority Interest')
            current_liab = latest_bs.get('Current Liabilities')

            if all(v is not None for v in [total_assets, current_assets, total_liab, current_liab]):
                lt_assets = total_assets - current_assets
                lt_liab = total_liab - current_liab
                metrics['LT Assets >= LT Liabilities'] = lt_assets >= lt_liab
                metrics['LT Assets (MM)'] = lt_assets / 1_000_000
                metrics['LT Liabilities (MM)'] = lt_liab / 1_000_000
            else:
                metrics['LT Assets >= LT Liabilities'] = None

        if not cashflow.empty:
            latest_cf = cashflow.iloc[:, 0]
            ocf = latest_cf.get('Operating Cash Flow')
            capex = latest_cf.get('Capital Expenditure')

            if ocf and metrics.get('Net Income (MM)'):
                net_income_val = metrics['Net Income (MM)'] * 1_000_000
                metrics['OCF / Net Income'] = ocf / net_income_val if net_income_val != 0 else None

            if ocf and capex and ocf > 0:
                metrics['Capex % of OCF'] = abs(capex) / ocf
            else:
                metrics['Capex % of OCF'] = None

            metrics['Capex (MM)'] = capex / 1_000_000 if capex else None

        # Additional Valuation Metrics
        metrics['P/E Ratio'] = info.get('trailingPE')
        metrics['Forward P/E'] = info.get('forwardPE')
        metrics['PEG Ratio'] = info.get('pegRatio')
        metrics['Price/Book'] = info.get('priceToBook')
        metrics['Price/Sales'] = info.get('priceToSalesTrailing12Months')
        metrics['EV/EBITDA'] = info.get('enterpriseToEbitda')
        metrics['Dividend Yield'] = info.get('dividendYield')
        metrics['Beta'] = info.get('beta')

        # Growth Metrics
        metrics['Revenue Growth'] = info.get('revenueGrowth')
        metrics['Earnings Growth'] = info.get('earningsGrowth')
        metrics['52 Week High'] = info.get('fiftyTwoWeekHigh')
        metrics['52 Week Low'] = info.get('fiftyTwoWeekLow')
        metrics['% From 52W High'] = ((info.get('currentPrice', 0) - info.get('fiftyTwoWeekHigh', 1)) / info.get('fiftyTwoWeekHigh', 1)) if info.get('fiftyTwoWeekHigh') else None

        # Analyst Data
        metrics['Target Price'] = info.get('targetMeanPrice')
        metrics['Number of Analysts'] = info.get('numberOfAnalystOpinions')
        metrics['Recommendation'] = info.get('recommendationKey')

        logger.info(f"✅ {ticker} - {metrics['Company Name']}")
        return metrics

    except Exception as e:
        logger.error(f"❌ Error processing {ticker}: {str(e)}")
        return {'Ticker': ticker, 'Error': str(e)}


def generate_report():
    """Generate comprehensive report for all survivors"""
    logger.info("=" * 80)
    logger.info("GENERATING COMPREHENSIVE SURVIVOR REPORT")
    logger.info("=" * 80)

    # Load survivors
    survivors_file = 'screening_analysis/stage1_results/stage1_survivors_20251130_233228.csv'
    survivors_df = pd.read_csv(survivors_file)
    tickers = survivors_df['ticker'].tolist()

    logger.info(f"Loaded {len(tickers)} survivors")
    logger.info("Extracting comprehensive metrics... (this will take a few minutes)\n")

    # Extract metrics for each
    all_metrics = []
    for i, ticker in enumerate(tickers, 1):
        logger.info(f"[{i}/{len(tickers)}] Processing {ticker}...")
        metrics = extract_comprehensive_metrics(ticker)
        all_metrics.append(metrics)

    # Convert to DataFrame
    report_df = pd.DataFrame(all_metrics)

    # Save comprehensive report
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    output_file = f'screening_analysis/stage1_results/comprehensive_survivor_report_{timestamp}.csv'
    report_df.to_csv(output_file, index=False)

    logger.info("\n" + "=" * 80)
    logger.info("REPORT COMPLETE")
    logger.info("=" * 80)
    logger.info(f"Comprehensive report saved to: {output_file}")
    logger.info(f"Total companies: {len(all_metrics)}")
    logger.info(f"Total metrics per company: {len(report_df.columns)}")

    # Summary statistics
    logger.info("\n" + "=" * 80)
    logger.info("SUMMARY STATISTICS")
    logger.info("=" * 80)

    # Market Cap ranges
    market_caps = report_df['Market Cap (MM)'].dropna()
    if not market_caps.empty:
        logger.info(f"\nMarket Cap Range:")
        logger.info(f"  Smallest: ${market_caps.min():,.0f}M ({report_df.loc[market_caps.idxmin(), 'Ticker']})")
        logger.info(f"  Largest: ${market_caps.max():,.0f}M ({report_df.loc[market_caps.idxmax(), 'Ticker']})")
        logger.info(f"  Median: ${market_caps.median():,.0f}M")

    # Average metrics
    logger.info(f"\nAverage Profitability Metrics:")
    logger.info(f"  ROE: {report_df['ROE'].mean():.1%}")
    logger.info(f"  ROA: {report_df['ROA'].mean():.1%}")
    logger.info(f"  Net Margin: {report_df['Net Margin'].mean():.1%}")
    logger.info(f"  Operating Margin: {report_df['Operating Margin'].mean():.1%}")

    # Sector distribution
    logger.info(f"\nSector Distribution:")
    sector_counts = report_df['Sector'].value_counts()
    for sector, count in sector_counts.items():
        logger.info(f"  {sector}: {count}")

    return report_df


if __name__ == '__main__':
    report_df = generate_report()
