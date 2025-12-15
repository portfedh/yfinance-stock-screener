"""
Sub-Stage 1B: Detailed Filter using Financial Statements
3 additional API calls for Stage 1A survivors only

Checks remaining 4 criteria requiring income statement, balance sheet, and cash flow data
"""

import yfinance as yf
from typing import Dict, Optional
import logging
import pandas as pd

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class Stage1BScreener:
    """
    Detailed screener using financial statements (3 API calls)
    Only run on tickers that passed Stage 1A
    """

    THRESHOLDS = {
        'interest_coverage': 5.0,      # EBIT / Interest Expense >= 5
        'ocf_to_net_income': 1.0,      # OCF / Net Income > 1.0
        'capex_pct_ocf': 0.40,         # Capex < 40% of OCF
    }

    def __init__(self, ticker_symbol: str):
        self.ticker_symbol = ticker_symbol.upper()
        self.ticker = None
        self.results = {
            'ticker': self.ticker_symbol,
            'pass_stage1b': False,
            'rejection_reason': None,
            'criteria': {},
        }

    def _fetch_financial_statements(self) -> bool:
        """Fetch all required financial statements. Returns True if successful."""
        try:
            self.ticker = yf.Ticker(self.ticker_symbol)

            # Fetch all statements (3 API calls)
            self.income_stmt = self.ticker.income_stmt
            self.balance_sheet = self.ticker.balance_sheet
            self.cashflow = self.ticker.cashflow

            # Validate we got data
            if self.income_stmt is None or self.income_stmt.empty:
                self.results['rejection_reason'] = 'NO_INCOME_STATEMENT'
                return False

            if self.balance_sheet is None or self.balance_sheet.empty:
                self.results['rejection_reason'] = 'NO_BALANCE_SHEET'
                return False

            if self.cashflow is None or self.cashflow.empty:
                self.results['rejection_reason'] = 'NO_CASHFLOW_STATEMENT'
                return False

            return True

        except Exception as e:
            logger.error(f"{self.ticker_symbol}: Error fetching statements - {str(e)}")
            self.results['rejection_reason'] = f'API_ERROR: {str(e)}'
            return False

    def _get_statement_value(self, df: pd.DataFrame, row_name: str, col_index: int = 0) -> Optional[float]:
        """
        Safely extract value from financial statement DataFrame

        Args:
            df: Financial statement DataFrame
            row_name: Row label to look for
            col_index: Column index (0 = most recent)

        Returns:
            Float value or None if not found/invalid
        """
        try:
            # Try exact match first
            if row_name in df.index:
                value = df.loc[row_name].iloc[col_index]
            # Try case-insensitive match
            else:
                matching_rows = [idx for idx in df.index if idx.lower() == row_name.lower()]
                if matching_rows:
                    value = df.loc[matching_rows[0]].iloc[col_index]
                else:
                    return None

            # Check if value is valid (not NaN)
            if pd.isna(value):
                return None

            return float(value)

        except Exception as e:
            logger.debug(f"Could not extract {row_name}: {str(e)}")
            return None

    def _check_interest_coverage(self) -> bool:
        """
        Check: EBIT / Interest Expense >= 5
        """
        # Get EBIT (may be listed as 'EBIT' or 'Operating Income')
        ebit = self._get_statement_value(self.income_stmt, 'EBIT')
        if ebit is None:
            ebit = self._get_statement_value(self.income_stmt, 'Operating Income')

        # Get Interest Expense
        interest_expense = self._get_statement_value(self.income_stmt, 'Interest Expense')

        # Calculate coverage ratio
        if ebit is not None and interest_expense is not None and interest_expense != 0:
            # Interest expense is typically negative, so use absolute value
            interest_coverage = ebit / abs(interest_expense)
        else:
            interest_coverage = None

        self.results['criteria']['interest_coverage'] = {
            'value': interest_coverage,
            'threshold': self.THRESHOLDS['interest_coverage'],
            'pass': interest_coverage is not None and interest_coverage >= self.THRESHOLDS['interest_coverage']
        }

        if not self.results['criteria']['interest_coverage']['pass']:
            self.results['rejection_reason'] = 'FAILED_INTEREST_COVERAGE'
            return False

        return True

    def _check_long_term_assets_vs_liabilities(self) -> bool:
        """
        Check: Long-term Assets >= Long-term Liabilities
        LT Assets = Total Assets - Current Assets
        LT Liabilities = Total Liabilities - Current Liabilities
        """
        # Get values from balance sheet
        total_assets = self._get_statement_value(self.balance_sheet, 'Total Assets')
        current_assets = self._get_statement_value(self.balance_sheet, 'Current Assets')

        # Try different labels for total liabilities
        total_liabilities = self._get_statement_value(self.balance_sheet, 'Total Liabilities Net Minority Interest')
        if total_liabilities is None:
            total_liabilities = self._get_statement_value(self.balance_sheet, 'Total Liabilities')

        current_liabilities = self._get_statement_value(self.balance_sheet, 'Current Liabilities')

        # Calculate long-term values
        if all(v is not None for v in [total_assets, current_assets, total_liabilities, current_liabilities]):
            lt_assets = total_assets - current_assets
            lt_liabilities = total_liabilities - current_liabilities
            lt_assets_gte_liabilities = lt_assets >= lt_liabilities
        else:
            lt_assets = None
            lt_liabilities = None
            lt_assets_gte_liabilities = False

        self.results['criteria']['lt_assets_gte_lt_liabilities'] = {
            'lt_assets': lt_assets,
            'lt_liabilities': lt_liabilities,
            'pass': lt_assets_gte_liabilities
        }

        if not self.results['criteria']['lt_assets_gte_lt_liabilities']['pass']:
            self.results['rejection_reason'] = 'FAILED_LT_ASSETS_VS_LIABILITIES'
            return False

        return True

    def _check_ocf_to_net_income(self) -> bool:
        """
        Check: Operating Cash Flow / Net Income > 1.0
        """
        # Get OCF from cash flow statement
        ocf = self._get_statement_value(self.cashflow, 'Operating Cash Flow')
        if ocf is None:
            ocf = self._get_statement_value(self.cashflow, 'Cash Flow From Operating Activities')

        # Get Net Income from income statement
        net_income = self._get_statement_value(self.income_stmt, 'Net Income')

        # Calculate ratio
        if ocf is not None and net_income is not None and net_income > 0:
            ocf_to_ni = ocf / net_income
        else:
            ocf_to_ni = None

        self.results['criteria']['ocf_to_net_income'] = {
            'value': ocf_to_ni,
            'threshold': self.THRESHOLDS['ocf_to_net_income'],
            'pass': ocf_to_ni is not None and ocf_to_ni > self.THRESHOLDS['ocf_to_net_income']
        }

        if not self.results['criteria']['ocf_to_net_income']['pass']:
            self.results['rejection_reason'] = 'FAILED_OCF_TO_NET_INCOME'
            return False

        return True

    def _check_capex_percentage(self) -> bool:
        """
        Check: Capex < 40% of Operating Cash Flow
        """
        # Get OCF
        ocf = self._get_statement_value(self.cashflow, 'Operating Cash Flow')
        if ocf is None:
            ocf = self._get_statement_value(self.cashflow, 'Cash Flow From Operating Activities')

        # Get Capex (typically negative)
        capex = self._get_statement_value(self.cashflow, 'Capital Expenditure')
        if capex is None:
            capex = self._get_statement_value(self.cashflow, 'Capital Expenditures')

        # Calculate percentage
        if ocf is not None and capex is not None and ocf > 0:
            capex_pct = abs(capex) / ocf  # Use absolute value of capex
        else:
            capex_pct = None

        self.results['criteria']['capex_pct_ocf'] = {
            'value': capex_pct,
            'threshold': self.THRESHOLDS['capex_pct_ocf'],
            'pass': capex_pct is not None and capex_pct < self.THRESHOLDS['capex_pct_ocf']
        }

        if not self.results['criteria']['capex_pct_ocf']['pass']:
            self.results['rejection_reason'] = 'FAILED_CAPEX_PERCENTAGE'
            return False

        return True

    def screen(self) -> Dict:
        """
        Run the complete Stage 1B screening process
        Only call this for tickers that passed Stage 1A!

        Returns dict with results
        """
        # Step 1: Fetch financial statements (3 API calls)
        if not self._fetch_financial_statements():
            return self.results

        # Step 2: Check interest coverage
        if not self._check_interest_coverage():
            return self.results

        # Step 3: Check long-term assets vs liabilities
        if not self._check_long_term_assets_vs_liabilities():
            return self.results

        # Step 4: Check OCF to Net Income ratio
        if not self._check_ocf_to_net_income():
            return self.results

        # Step 5: Check Capex percentage
        if not self._check_capex_percentage():
            return self.results

        # All checks passed!
        self.results['pass_stage1b'] = True
        self.results['rejection_reason'] = None

        return self.results


def screen_ticker_stage1b(ticker_symbol: str) -> Dict:
    """
    Convenience function to screen a single ticker in Stage 1B

    IMPORTANT: Only call this for tickers that passed Stage 1A!

    Args:
        ticker_symbol: Stock ticker (e.g., 'AAPL')

    Returns:
        Dict with screening results
    """
    screener = Stage1BScreener(ticker_symbol)
    return screener.screen()


# Example usage
if __name__ == '__main__':
    # Test with tickers that we know passed Stage 1A
    test_tickers = ['MSFT', 'GOOGL']

    print("=" * 80)
    print("STAGE 1B SCREENING TEST")
    print("=" * 80)
    print("Testing tickers that passed Stage 1A...\n")

    for ticker in test_tickers:
        print(f"Screening {ticker}...")
        results = screen_ticker_stage1b(ticker)

        if results['pass_stage1b']:
            print(f"  ✅ PASSED ALL STAGE 1B CRITERIA")
            print(f"     Interest Coverage: {results['criteria']['interest_coverage']['value']:.2f}x")
            print(f"     OCF/Net Income: {results['criteria']['ocf_to_net_income']['value']:.2f}")
            print(f"     Capex % of OCF: {results['criteria']['capex_pct_ocf']['value']:.1%}")
        else:
            print(f"  ❌ REJECTED - {results['rejection_reason']}")
            # Show which criteria failed
            for criterion, data in results['criteria'].items():
                if not data.get('pass', False):
                    print(f"     Failed: {criterion}")
        print()
