"""
Stage 1 Orchestrator: Manages progressive filtering (1A → 1B)

Workflow:
1. Load ticker list from CSV
2. Run Stage 1A on all tickers (fast filter)
3. Save Stage 1A results
4. Run Stage 1B only on Stage 1A survivors (detailed filter)
5. Save Stage 1 final results
"""

import pandas as pd
import time
from pathlib import Path
from typing import List, Dict
import logging
from datetime import datetime
from screener.stage1.screener_1a import screen_ticker_stage1a
from screener.stage1.screener_1b import screen_ticker_stage1b

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class Stage1Orchestrator:
    """
    Orchestrates Stage 1 screening workflow with progress tracking and error handling
    """

    def __init__(self, output_dir: str = 'outputs'):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

        self.results_1a = []
        self.results_1b = []
        self.errors = []

        # Rate limiting (to avoid overwhelming yfinance API)
        self.delay_between_tickers = 0.5  # seconds
        self.delay_after_error = 2.0  # seconds

    def load_ticker_list(self, csv_path: str, ticker_column: str = 'Symbol') -> List[str]:
        """
        Load ticker list from CSV file

        Args:
            csv_path: Path to CSV file containing tickers
            ticker_column: Name of column containing ticker symbols

        Returns:
            List of ticker symbols
        """
        try:
            df = pd.read_csv(csv_path)
            if ticker_column not in df.columns:
                raise ValueError(f"Column '{ticker_column}' not found in CSV. Available columns: {df.columns.tolist()}")

            tickers = df[ticker_column].dropna().unique().tolist()
            logger.info(f"Loaded {len(tickers)} unique tickers from {csv_path}")
            return tickers

        except Exception as e:
            logger.error(f"Error loading ticker list: {str(e)}")
            raise

    def run_stage1a(self, tickers: List[str], save_results: bool = True) -> List[Dict]:
        """
        Run Stage 1A screening on all tickers

        Args:
            tickers: List of ticker symbols
            save_results: Whether to save results to CSV

        Returns:
            List of screening results
        """
        logger.info("=" * 80)
        logger.info(f"STARTING STAGE 1A: Screening {len(tickers)} tickers")
        logger.info("=" * 80)

        start_time = time.time()
        self.results_1a = []
        passed_count = 0
        failed_count = 0
        error_count = 0

        for i, ticker in enumerate(tickers, 1):
            try:
                # Progress update every 100 tickers
                if i % 100 == 0:
                    elapsed = time.time() - start_time
                    rate = i / elapsed
                    remaining = (len(tickers) - i) / rate if rate > 0 else 0
                    logger.info(f"Progress: {i}/{len(tickers)} ({i/len(tickers)*100:.1f}%) | "
                              f"Passed: {passed_count} | Failed: {failed_count} | "
                              f"ETA: {remaining/60:.1f} min")

                # Screen ticker
                result = screen_ticker_stage1a(ticker)
                self.results_1a.append(result)

                if result['pass_stage1a']:
                    passed_count += 1
                else:
                    failed_count += 1

                # Rate limiting
                time.sleep(self.delay_between_tickers)

            except Exception as e:
                error_count += 1
                error_msg = f"{ticker}: {str(e)}"
                logger.error(f"Error screening {ticker}: {str(e)}")
                self.errors.append(error_msg)
                self.results_1a.append({
                    'ticker': ticker,
                    'pass_stage1a': False,
                    'rejection_reason': f'EXCEPTION: {str(e)}',
                    'criteria': {},
                    'company_name': None,
                    'sector': None,
                    'industry': None,
                    'market_cap': None
                })
                time.sleep(self.delay_after_error)

        # Summary
        elapsed_time = time.time() - start_time
        logger.info("=" * 80)
        logger.info("STAGE 1A COMPLETE")
        logger.info("=" * 80)
        logger.info(f"Total screened: {len(tickers)}")
        logger.info(f"Passed: {passed_count} ({passed_count/len(tickers)*100:.1f}%)")
        logger.info(f"Failed: {failed_count} ({failed_count/len(tickers)*100:.1f}%)")
        logger.info(f"Errors: {error_count}")
        logger.info(f"Time elapsed: {elapsed_time/60:.1f} minutes")
        logger.info(f"Average rate: {len(tickers)/elapsed_time*60:.1f} tickers/minute")

        # Save results
        if save_results:
            self._save_stage1a_results()

        return self.results_1a

    def run_stage1b(self, save_results: bool = True) -> List[Dict]:
        """
        Run Stage 1B screening on Stage 1A survivors only

        Args:
            save_results: Whether to save results to CSV

        Returns:
            List of screening results
        """
        # Get survivors from Stage 1A
        survivors_1a = [r for r in self.results_1a if r['pass_stage1a']]

        if not survivors_1a:
            logger.warning("No tickers passed Stage 1A. Skipping Stage 1B.")
            return []

        logger.info("=" * 80)
        logger.info(f"STARTING STAGE 1B: Screening {len(survivors_1a)} Stage 1A survivors")
        logger.info("=" * 80)

        start_time = time.time()
        self.results_1b = []
        passed_count = 0
        failed_count = 0
        error_count = 0

        for i, result_1a in enumerate(survivors_1a, 1):
            ticker = result_1a['ticker']

            try:
                # Progress update every 50 tickers
                if i % 50 == 0:
                    elapsed = time.time() - start_time
                    rate = i / elapsed
                    remaining = (len(survivors_1a) - i) / rate if rate > 0 else 0
                    logger.info(f"Progress: {i}/{len(survivors_1a)} ({i/len(survivors_1a)*100:.1f}%) | "
                              f"Passed: {passed_count} | Failed: {failed_count} | "
                              f"ETA: {remaining/60:.1f} min")

                # Screen ticker (Stage 1B makes 3 API calls)
                result_1b = screen_ticker_stage1b(ticker)

                # Merge with Stage 1A results
                combined_result = {**result_1a, **result_1b}
                self.results_1b.append(combined_result)

                if result_1b['pass_stage1b']:
                    passed_count += 1
                    logger.info(f"  ✅ {ticker} - PASSED FULL STAGE 1")
                else:
                    failed_count += 1

                # Rate limiting (3 API calls per ticker, so longer delay)
                time.sleep(self.delay_between_tickers * 2)

            except Exception as e:
                error_count += 1
                error_msg = f"{ticker}: {str(e)}"
                logger.error(f"Error screening {ticker}: {str(e)}")
                self.errors.append(error_msg)
                self.results_1b.append({
                    **result_1a,
                    'pass_stage1b': False,
                    'rejection_reason': f'EXCEPTION: {str(e)}',
                })
                time.sleep(self.delay_after_error)

        # Summary
        elapsed_time = time.time() - start_time
        logger.info("=" * 80)
        logger.info("STAGE 1B COMPLETE")
        logger.info("=" * 80)
        logger.info(f"Total screened: {len(survivors_1a)}")
        logger.info(f"Passed: {passed_count} ({passed_count/len(survivors_1a)*100:.1f}%)")
        logger.info(f"Failed: {failed_count} ({failed_count/len(survivors_1a)*100:.1f}%)")
        logger.info(f"Errors: {error_count}")
        logger.info(f"Time elapsed: {elapsed_time/60:.1f} minutes")

        # Save results
        if save_results:
            self._save_stage1b_results()

        return self.results_1b

    def run_full_stage1(self, tickers: List[str]) -> List[Dict]:
        """
        Run complete Stage 1 workflow (1A → 1B)

        Args:
            tickers: List of ticker symbols

        Returns:
            List of final screening results
        """
        # Run Stage 1A
        self.run_stage1a(tickers, save_results=True)

        # Run Stage 1B on survivors
        self.run_stage1b(save_results=True)

        return self.results_1b

    def _save_stage1a_results(self):
        """Save Stage 1A results to CSV"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_file = self.output_dir / f'stage1a_results_{timestamp}.csv'

        # Flatten results for CSV
        flattened = []
        for r in self.results_1a:
            row = {
                'ticker': r['ticker'],
                'company_name': r.get('company_name'),
                'sector': r.get('sector'),
                'industry': r.get('industry'),
                'market_cap': r.get('market_cap'),
                'pass_stage1a': r['pass_stage1a'],
                'rejection_reason': r.get('rejection_reason'),
            }
            # Add criteria values
            for criterion, data in r.get('criteria', {}).items():
                row[f'{criterion}_value'] = data.get('value')
                row[f'{criterion}_pass'] = data.get('pass')
            flattened.append(row)

        df = pd.DataFrame(flattened)
        df.to_csv(output_file, index=False)
        logger.info(f"Stage 1A results saved to: {output_file}")

        # Also save survivors list
        survivors = df[df['pass_stage1a'] == True]
        survivors_file = self.output_dir / f'stage1a_survivors_{timestamp}.csv'
        survivors[['ticker', 'company_name', 'sector']].to_csv(survivors_file, index=False)
        logger.info(f"Stage 1A survivors saved to: {survivors_file}")

    def _save_stage1b_results(self):
        """Save Stage 1B and final Stage 1 results to CSV"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

        # Save all Stage 1B results
        output_file = self.output_dir / f'stage1_full_results_{timestamp}.csv'

        flattened = []
        for r in self.results_1b:
            row = {
                'ticker': r['ticker'],
                'company_name': r.get('company_name'),
                'sector': r.get('sector'),
                'industry': r.get('industry'),
                'market_cap': r.get('market_cap'),
                'pass_stage1a': r.get('pass_stage1a'),
                'pass_stage1b': r.get('pass_stage1b'),
                'pass_stage1': r.get('pass_stage1a') and r.get('pass_stage1b'),
                'rejection_reason': r.get('rejection_reason'),
            }

            # Add all criteria
            for criterion, data in r.get('criteria', {}).items():
                if isinstance(data, dict):
                    row[f'{criterion}_value'] = data.get('value')
                    row[f'{criterion}_pass'] = data.get('pass')

            flattened.append(row)

        df = pd.DataFrame(flattened)
        df.to_csv(output_file, index=False)
        logger.info(f"Full Stage 1 results saved to: {output_file}")

        # Save final survivors (passed both 1A and 1B)
        survivors = df[df['pass_stage1'] == True]
        if not survivors.empty:
            survivors_file = self.output_dir / f'stage1_survivors_{timestamp}.csv'
            survivors[['ticker', 'company_name', 'sector', 'industry', 'market_cap']].to_csv(survivors_file, index=False)
            logger.info(f"Stage 1 FINAL survivors saved to: {survivors_file}")
            logger.info(f"Total Stage 1 survivors: {len(survivors)}")
        else:
            logger.warning("No tickers passed full Stage 1 screening")


# Example usage
if __name__ == '__main__':
    orchestrator = Stage1Orchestrator()

    # Test with a small sample
    sample_tickers = ['AAPL', 'MSFT', 'GOOGL', 'JNJ', 'PG', 'KO', 'V', 'MA', 'NVDA', 'AMD']

    logger.info("Running Stage 1 screening on sample tickers...")
    results = orchestrator.run_full_stage1(sample_tickers)

    logger.info("\nFinal Results:")
    for r in results:
        status = "✅ PASSED" if (r.get('pass_stage1a') and r.get('pass_stage1b')) else "❌ FAILED"
        logger.info(f"{r['ticker']}: {status} - {r.get('company_name')}")
