"""
Sub-Stage 1A: Fast Filter using ticker.info only
Single API call per ticker for rapid screening

Checks 11 criteria from your checklist using only ticker.info data
"""

import yfinance as yf
from typing import Dict, Tuple, Optional
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class Stage1AScreener:
    """
    Fast screener using only ticker.info (1 API call)
    Implements early rejection logic for efficiency
    """

    # Thresholds from checklist
    THRESHOLDS = {
        'net_margin': 0.10,           # >= 10%
        'gross_margin': 0.40,         # >= 40%
        'operating_margin': 0.15,     # >= 15%
        'roa': 0.10,                  # >= 10%
        'roe': 0.20,                  # >= 20%
        'current_ratio': 1.2,         # >= 1.2
        'quick_ratio': 1.0,           # >= 1.0
        'debt_to_equity': 100,        # < 1.0 (stored as percentage, so < 100)
        'debt_to_ebitda': 3.0,        # < 3.0
    }

    def __init__(self, ticker_symbol: str):
        self.ticker_symbol = ticker_symbol.upper()
        self.ticker = None
        self.info = None
        self.results = {
            'ticker': self.ticker_symbol,
            'pass_stage1a': False,
            'rejection_reason': None,
            'criteria': {},
            'company_name': None,
            'sector': None,
            'industry': None,
            'market_cap': None,
        }

    def _fetch_info(self) -> bool:
        """Fetch ticker.info data. Returns True if successful."""
        try:
            self.ticker = yf.Ticker(self.ticker_symbol)
            self.info = self.ticker.info

            # Check if we got valid data
            if not self.info or len(self.info) < 5:
                self.results['rejection_reason'] = 'NO_DATA'
                return False

            # Store company metadata
            self.results['company_name'] = self.info.get('longName') or self.info.get('shortName')
            self.results['sector'] = self.info.get('sector')
            self.results['industry'] = self.info.get('industry')
            self.results['market_cap'] = self.info.get('marketCap')

            return True

        except Exception as e:
            logger.error(f"{self.ticker_symbol}: Error fetching data - {str(e)}")
            self.results['rejection_reason'] = f'API_ERROR: {str(e)}'
            return False

    def _get_value(self, key: str, default: Optional[float] = None) -> Optional[float]:
        """Safely get value from info dict"""
        value = self.info.get(key, default)
        if value is None or (isinstance(value, float) and value != value):  # Check for NaN
            return None
        return value

    def _check_profitability(self) -> bool:
        """
        Check profitability criteria (5 checks)
        Early rejection: If unprofitable, no need to check other criteria
        """
        # Net Margin >= 10%
        net_margin = self._get_value('profitMargins')
        self.results['criteria']['net_margin'] = {
            'value': net_margin,
            'threshold': self.THRESHOLDS['net_margin'],
            'pass': net_margin is not None and net_margin >= self.THRESHOLDS['net_margin']
        }
        if not self.results['criteria']['net_margin']['pass']:
            self.results['rejection_reason'] = 'FAILED_NET_MARGIN'
            return False

        # Gross Margin >= 40%
        gross_margin = self._get_value('grossMargins')
        self.results['criteria']['gross_margin'] = {
            'value': gross_margin,
            'threshold': self.THRESHOLDS['gross_margin'],
            'pass': gross_margin is not None and gross_margin >= self.THRESHOLDS['gross_margin']
        }
        if not self.results['criteria']['gross_margin']['pass']:
            self.results['rejection_reason'] = 'FAILED_GROSS_MARGIN'
            return False

        # Operating Margin >= 15%
        operating_margin = self._get_value('operatingMargins')
        self.results['criteria']['operating_margin'] = {
            'value': operating_margin,
            'threshold': self.THRESHOLDS['operating_margin'],
            'pass': operating_margin is not None and operating_margin >= self.THRESHOLDS['operating_margin']
        }
        if not self.results['criteria']['operating_margin']['pass']:
            self.results['rejection_reason'] = 'FAILED_OPERATING_MARGIN'
            return False

        # ROA >= 10%
        roa = self._get_value('returnOnAssets')
        self.results['criteria']['roa'] = {
            'value': roa,
            'threshold': self.THRESHOLDS['roa'],
            'pass': roa is not None and roa >= self.THRESHOLDS['roa']
        }
        if not self.results['criteria']['roa']['pass']:
            self.results['rejection_reason'] = 'FAILED_ROA'
            return False

        # ROE >= 20%
        roe = self._get_value('returnOnEquity')
        self.results['criteria']['roe'] = {
            'value': roe,
            'threshold': self.THRESHOLDS['roe'],
            'pass': roe is not None and roe >= self.THRESHOLDS['roe']
        }
        if not self.results['criteria']['roe']['pass']:
            self.results['rejection_reason'] = 'FAILED_ROE'
            return False

        return True

    def _check_liquidity(self) -> bool:
        """Check liquidity criteria (2 checks)"""
        # Current Ratio >= 1.2
        current_ratio = self._get_value('currentRatio')
        self.results['criteria']['current_ratio'] = {
            'value': current_ratio,
            'threshold': self.THRESHOLDS['current_ratio'],
            'pass': current_ratio is not None and current_ratio >= self.THRESHOLDS['current_ratio']
        }
        if not self.results['criteria']['current_ratio']['pass']:
            self.results['rejection_reason'] = 'FAILED_CURRENT_RATIO'
            return False

        # Quick Ratio >= 1.0
        quick_ratio = self._get_value('quickRatio')
        self.results['criteria']['quick_ratio'] = {
            'value': quick_ratio,
            'threshold': self.THRESHOLDS['quick_ratio'],
            'pass': quick_ratio is not None and quick_ratio >= self.THRESHOLDS['quick_ratio']
        }
        if not self.results['criteria']['quick_ratio']['pass']:
            self.results['rejection_reason'] = 'FAILED_QUICK_RATIO'
            return False

        return True

    def _check_leverage(self) -> bool:
        """Check leverage criteria (2 checks)"""
        # Debt/Equity < 1.0 (yfinance returns as percentage, so < 100)
        debt_to_equity = self._get_value('debtToEquity')
        self.results['criteria']['debt_to_equity'] = {
            'value': debt_to_equity / 100 if debt_to_equity is not None else None,  # Convert to ratio
            'threshold': 1.0,
            'pass': debt_to_equity is not None and debt_to_equity < self.THRESHOLDS['debt_to_equity']
        }
        if not self.results['criteria']['debt_to_equity']['pass']:
            self.results['rejection_reason'] = 'FAILED_DEBT_TO_EQUITY'
            return False

        # Debt/EBITDA < 3.0
        total_debt = self._get_value('totalDebt')
        ebitda = self._get_value('ebitda')

        if total_debt is not None and ebitda is not None and ebitda > 0:
            debt_to_ebitda = total_debt / ebitda
        else:
            debt_to_ebitda = None

        self.results['criteria']['debt_to_ebitda'] = {
            'value': debt_to_ebitda,
            'threshold': self.THRESHOLDS['debt_to_ebitda'],
            'pass': debt_to_ebitda is not None and debt_to_ebitda < self.THRESHOLDS['debt_to_ebitda']
        }
        if not self.results['criteria']['debt_to_ebitda']['pass']:
            self.results['rejection_reason'] = 'FAILED_DEBT_TO_EBITDA'
            return False

        return True

    def _check_cash_flow(self) -> bool:
        """Check cash flow criteria (2 checks)"""
        # Free Cash Flow > 0
        fcf = self._get_value('freeCashflow')
        self.results['criteria']['fcf_positive'] = {
            'value': fcf,
            'threshold': 0,
            'pass': fcf is not None and fcf > 0
        }
        if not self.results['criteria']['fcf_positive']['pass']:
            self.results['rejection_reason'] = 'FAILED_FCF_POSITIVE'
            return False

        # Operating Cash Flow > 0
        ocf = self._get_value('operatingCashflow')
        self.results['criteria']['ocf_positive'] = {
            'value': ocf,
            'threshold': 0,
            'pass': ocf is not None and ocf > 0
        }
        if not self.results['criteria']['ocf_positive']['pass']:
            self.results['rejection_reason'] = 'FAILED_OCF_POSITIVE'
            return False

        return True

    def screen(self) -> Dict:
        """
        Run the complete Stage 1A screening process
        Returns dict with results
        """
        # Step 1: Fetch data
        if not self._fetch_info():
            return self.results

        # Step 2: Check profitability (early rejection)
        if not self._check_profitability():
            return self.results

        # Step 3: Check liquidity
        if not self._check_liquidity():
            return self.results

        # Step 4: Check leverage
        if not self._check_leverage():
            return self.results

        # Step 5: Check cash flow
        if not self._check_cash_flow():
            return self.results

        # All checks passed!
        self.results['pass_stage1a'] = True
        self.results['rejection_reason'] = None

        return self.results


def screen_ticker_stage1a(ticker_symbol: str) -> Dict:
    """
    Convenience function to screen a single ticker

    Args:
        ticker_symbol: Stock ticker (e.g., 'AAPL')

    Returns:
        Dict with screening results
    """
    screener = Stage1AScreener(ticker_symbol)
    return screener.screen()


# Example usage
if __name__ == '__main__':
    # Test with a few known tickers
    test_tickers = ['AAPL', 'MSFT', 'GOOGL', 'TSLA', 'F']

    print("=" * 80)
    print("STAGE 1A SCREENING TEST")
    print("=" * 80)

    for ticker in test_tickers:
        print(f"\nScreening {ticker}...")
        results = screen_ticker_stage1a(ticker)

        if results['pass_stage1a']:
            print(f"  ✅ PASSED - {results['company_name']}")
            print(f"     Sector: {results['sector']}")
            print(f"     Net Margin: {results['criteria']['net_margin']['value']:.2%}")
            print(f"     ROE: {results['criteria']['roe']['value']:.2%}")
        else:
            print(f"  ❌ REJECTED - {results['rejection_reason']}")
            if results['company_name']:
                print(f"     Company: {results['company_name']}")
