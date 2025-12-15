"""
Stage 1 Orchestrator with Checkpoint/Resume Functionality

Features:
- Saves progress every N tickers (default: 100)
- Resume from last checkpoint automatically
- Configurable rate limiting with batch delays
- Robust error handling
"""

import pandas as pd
import time
import json
from pathlib import Path
from typing import List, Dict, Optional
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


class Stage1OrchestratorWithCheckpoints:
    """
    Enhanced orchestrator with checkpoint/resume and rate limiting
    """

    def __init__(self,
                 output_dir: str = 'outputs',
                 checkpoint_interval: int = 100,
                 delay_between_tickers: float = 0.5,
                 delay_between_batches: float = 5.0,
                 delay_after_error: float = 2.0):
        """
        Args:
            output_dir: Directory for outputs and checkpoints
            checkpoint_interval: Save progress every N tickers
            delay_between_tickers: Delay in seconds between individual tickers
            delay_between_batches: Delay in seconds between checkpoint batches
            delay_after_error: Delay in seconds after an error
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

        self.checkpoint_dir = self.output_dir / 'checkpoints'
        self.checkpoint_dir.mkdir(exist_ok=True)

        self.checkpoint_interval = checkpoint_interval
        self.delay_between_tickers = delay_between_tickers
        self.delay_between_batches = delay_between_batches
        self.delay_after_error = delay_after_error

        self.results_1a = []
        self.results_1b = []
        self.errors = []

        # Session ID for this run
        self.session_id = datetime.now().strftime('%Y%m%d_%H%M%S')

    def _get_checkpoint_path(self, stage: str, batch_num: int) -> Path:
        """Get path for checkpoint file"""
        return self.checkpoint_dir / f'{stage}_checkpoint_batch{batch_num:04d}.json'

    def _save_checkpoint(self, stage: str, batch_num: int, results: List[Dict], metadata: Dict):
        """Save checkpoint to disk"""
        checkpoint_path = self._get_checkpoint_path(stage, batch_num)

        checkpoint_data = {
            'session_id': self.session_id,
            'stage': stage,
            'batch_num': batch_num,
            'timestamp': datetime.now().isoformat(),
            'metadata': metadata,
            'results': results
        }

        with open(checkpoint_path, 'w') as f:
            json.dump(checkpoint_data, f, indent=2)

        logger.info(f"Checkpoint saved: {checkpoint_path}")

    def _load_checkpoint(self, stage: str) -> Optional[Dict]:
        """Load the most recent checkpoint for a stage"""
        checkpoint_files = sorted(self.checkpoint_dir.glob(f'{stage}_checkpoint_batch*.json'))

        if not checkpoint_files:
            return None

        latest_checkpoint = checkpoint_files[-1]
        logger.info(f"Found checkpoint: {latest_checkpoint}")

        with open(latest_checkpoint, 'r') as f:
            return json.load(f)

    def _get_processed_tickers(self, stage: str) -> set:
        """Get set of tickers already processed from checkpoints"""
        checkpoint_files = sorted(self.checkpoint_dir.glob(f'{stage}_checkpoint_batch*.json'))
        processed = set()

        for checkpoint_file in checkpoint_files:
            with open(checkpoint_file, 'r') as f:
                data = json.load(f)
                for result in data.get('results', []):
                    processed.add(result.get('ticker'))

        return processed

    def load_ticker_list(self, csv_path: str, ticker_column: str = 'Ticker') -> List[str]:
        """Load ticker list from CSV file"""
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

    def run_stage1a(self,
                    tickers: List[str],
                    resume: bool = True,
                    save_final: bool = True) -> List[Dict]:
        """
        Run Stage 1A screening with checkpoints

        Args:
            tickers: List of ticker symbols
            resume: Whether to resume from last checkpoint
            save_final: Whether to save final consolidated results

        Returns:
            List of screening results
        """
        stage = 'stage1a'

        # Check for existing checkpoints
        processed_tickers = set()
        if resume:
            processed_tickers = self._get_processed_tickers(stage)
            if processed_tickers:
                logger.info(f"Resuming from checkpoint: {len(processed_tickers)} tickers already processed")
                # Load all previous results
                for checkpoint_file in sorted(self.checkpoint_dir.glob(f'{stage}_checkpoint_batch*.json')):
                    with open(checkpoint_file, 'r') as f:
                        data = json.load(f)
                        self.results_1a.extend(data.get('results', []))

        # Filter out already processed tickers
        remaining_tickers = [t for t in tickers if t not in processed_tickers]

        if not remaining_tickers:
            logger.info("All tickers already processed!")
            return self.results_1a

        logger.info("=" * 80)
        logger.info(f"STARTING STAGE 1A: Screening {len(remaining_tickers)} tickers")
        if processed_tickers:
            logger.info(f"(Resuming: {len(processed_tickers)} already done, {len(remaining_tickers)} remaining)")
        logger.info("=" * 80)

        start_time = time.time()
        passed_count = sum(1 for r in self.results_1a if r.get('pass_stage1a', False))
        failed_count = len(self.results_1a) - passed_count
        error_count = 0

        batch_results = []
        batch_num = len(processed_tickers) // self.checkpoint_interval

        for i, ticker in enumerate(remaining_tickers, 1):
            total_processed = len(processed_tickers) + i

            try:
                # Progress update every 50 tickers
                if i % 50 == 0 or i == 1:
                    elapsed = time.time() - start_time
                    rate = i / elapsed if elapsed > 0 else 0
                    remaining_time = (len(remaining_tickers) - i) / rate if rate > 0 else 0
                    logger.info(f"Progress: {total_processed}/{len(tickers)} ({total_processed/len(tickers)*100:.1f}%) | "
                              f"Passed: {passed_count} ({passed_count/total_processed*100:.1f}%) | "
                              f"Failed: {failed_count} | "
                              f"ETA: {remaining_time/60:.1f} min")

                # Screen ticker
                result = screen_ticker_stage1a(ticker)
                self.results_1a.append(result)
                batch_results.append(result)

                if result['pass_stage1a']:
                    passed_count += 1
                else:
                    failed_count += 1

                # Rate limiting
                time.sleep(self.delay_between_tickers)

                # Checkpoint at intervals
                if len(batch_results) >= self.checkpoint_interval:
                    batch_num += 1
                    self._save_checkpoint(
                        stage=stage,
                        batch_num=batch_num,
                        results=batch_results,
                        metadata={
                            'total_processed': total_processed,
                            'passed': passed_count,
                            'failed': failed_count,
                            'errors': error_count
                        }
                    )
                    batch_results = []

                    # Longer delay between batches to avoid rate limiting
                    if i < len(remaining_tickers):
                        logger.info(f"Batch complete. Pausing for {self.delay_between_batches}s to avoid rate limiting...")
                        time.sleep(self.delay_between_batches)

            except Exception as e:
                error_count += 1
                error_msg = f"{ticker}: {str(e)}"
                logger.error(f"Error screening {ticker}: {str(e)}")
                self.errors.append(error_msg)

                error_result = {
                    'ticker': ticker,
                    'pass_stage1a': False,
                    'rejection_reason': f'EXCEPTION: {str(e)}',
                    'criteria': {},
                    'company_name': None,
                    'sector': None,
                    'industry': None,
                    'market_cap': None
                }
                self.results_1a.append(error_result)
                batch_results.append(error_result)

                time.sleep(self.delay_after_error)

        # Save final batch if any remaining
        if batch_results:
            batch_num += 1
            self._save_checkpoint(
                stage=stage,
                batch_num=batch_num,
                results=batch_results,
                metadata={
                    'total_processed': len(tickers),
                    'passed': passed_count,
                    'failed': failed_count,
                    'errors': error_count
                }
            )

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
        logger.info(f"Average rate: {len(remaining_tickers)/elapsed_time*60:.1f} tickers/minute")

        # Save consolidated results
        if save_final:
            self._save_stage1a_consolidated()

        return self.results_1a

    def run_stage1b(self, resume: bool = True, save_final: bool = True) -> List[Dict]:
        """
        Run Stage 1B screening with checkpoints

        Args:
            resume: Whether to resume from last checkpoint
            save_final: Whether to save final consolidated results

        Returns:
            List of screening results
        """
        stage = 'stage1b'

        # Get survivors from Stage 1A
        survivors_1a = [r for r in self.results_1a if r['pass_stage1a']]

        if not survivors_1a:
            logger.warning("No tickers passed Stage 1A. Skipping Stage 1B.")
            return []

        # Check for existing checkpoints
        processed_tickers = set()
        if resume:
            processed_tickers = self._get_processed_tickers(stage)
            if processed_tickers:
                logger.info(f"Resuming Stage 1B: {len(processed_tickers)} tickers already processed")
                # Load all previous results
                for checkpoint_file in sorted(self.checkpoint_dir.glob(f'{stage}_checkpoint_batch*.json')):
                    with open(checkpoint_file, 'r') as f:
                        data = json.load(f)
                        self.results_1b.extend(data.get('results', []))

        # Filter out already processed
        survivors_1a_dict = {r['ticker']: r for r in survivors_1a}
        remaining_survivors = [r for r in survivors_1a if r['ticker'] not in processed_tickers]

        if not remaining_survivors:
            logger.info("All Stage 1A survivors already processed in Stage 1B!")
            return self.results_1b

        logger.info("=" * 80)
        logger.info(f"STARTING STAGE 1B: Screening {len(remaining_survivors)} Stage 1A survivors")
        if processed_tickers:
            logger.info(f"(Resuming: {len(processed_tickers)} already done, {len(remaining_survivors)} remaining)")
        logger.info("=" * 80)

        start_time = time.time()
        passed_count = sum(1 for r in self.results_1b if r.get('pass_stage1b', False))
        failed_count = len(self.results_1b) - passed_count
        error_count = 0

        batch_results = []
        batch_num = len(processed_tickers) // self.checkpoint_interval

        for i, result_1a in enumerate(remaining_survivors, 1):
            ticker = result_1a['ticker']
            total_processed = len(processed_tickers) + i

            try:
                # Progress update every 25 tickers
                if i % 25 == 0 or i == 1:
                    elapsed = time.time() - start_time
                    rate = i / elapsed if elapsed > 0 else 0
                    remaining_time = (len(remaining_survivors) - i) / rate if rate > 0 else 0
                    logger.info(f"Progress: {total_processed}/{len(survivors_1a)} ({total_processed/len(survivors_1a)*100:.1f}%) | "
                              f"Passed: {passed_count} | Failed: {failed_count} | "
                              f"ETA: {remaining_time/60:.1f} min")

                # Screen ticker (Stage 1B makes 3 API calls)
                result_1b = screen_ticker_stage1b(ticker)

                # Merge with Stage 1A results
                combined_result = {**result_1a, **result_1b}
                self.results_1b.append(combined_result)
                batch_results.append(combined_result)

                if result_1b['pass_stage1b']:
                    passed_count += 1
                    logger.info(f"  ✅ {ticker} - PASSED FULL STAGE 1")
                else:
                    failed_count += 1

                # Rate limiting (3 API calls, so longer delay)
                time.sleep(self.delay_between_tickers * 2)

                # Checkpoint at intervals
                if len(batch_results) >= self.checkpoint_interval:
                    batch_num += 1
                    self._save_checkpoint(
                        stage=stage,
                        batch_num=batch_num,
                        results=batch_results,
                        metadata={
                            'total_processed': total_processed,
                            'passed': passed_count,
                            'failed': failed_count,
                            'errors': error_count
                        }
                    )
                    batch_results = []

                    # Longer delay between batches
                    if i < len(remaining_survivors):
                        logger.info(f"Batch complete. Pausing for {self.delay_between_batches}s to avoid rate limiting...")
                        time.sleep(self.delay_between_batches)

            except Exception as e:
                error_count += 1
                error_msg = f"{ticker}: {str(e)}"
                logger.error(f"Error screening {ticker}: {str(e)}")
                self.errors.append(error_msg)

                error_result = {
                    **result_1a,
                    'pass_stage1b': False,
                    'rejection_reason': f'EXCEPTION: {str(e)}',
                }
                self.results_1b.append(error_result)
                batch_results.append(error_result)

                time.sleep(self.delay_after_error)

        # Save final batch if any remaining
        if batch_results:
            batch_num += 1
            self._save_checkpoint(
                stage=stage,
                batch_num=batch_num,
                results=batch_results,
                metadata={
                    'total_processed': len(survivors_1a),
                    'passed': passed_count,
                    'failed': failed_count,
                    'errors': error_count
                }
            )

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

        # Save consolidated results
        if save_final:
            self._save_stage1b_consolidated()

        return self.results_1b

    def run_full_stage1(self, tickers: List[str], resume: bool = True) -> List[Dict]:
        """
        Run complete Stage 1 workflow (1A → 1B) with checkpoints

        Args:
            tickers: List of ticker symbols
            resume: Whether to resume from last checkpoint

        Returns:
            List of final screening results
        """
        # Run Stage 1A
        self.run_stage1a(tickers, resume=resume, save_final=True)

        # Run Stage 1B on survivors
        self.run_stage1b(resume=resume, save_final=True)

        return self.results_1b

    def _save_stage1a_consolidated(self):
        """Save consolidated Stage 1A results to CSV"""
        timestamp = self.session_id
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
        logger.info(f"Stage 1A consolidated results saved to: {output_file}")

        # Also save survivors list
        survivors = df[df['pass_stage1a'] == True]
        if not survivors.empty:
            survivors_file = self.output_dir / f'stage1a_survivors_{timestamp}.csv'
            survivors[['ticker', 'company_name', 'sector']].to_csv(survivors_file, index=False)
            logger.info(f"Stage 1A survivors saved to: {survivors_file}")
            logger.info(f"Total Stage 1A survivors: {len(survivors)}")

    def _save_stage1b_consolidated(self):
        """Save consolidated Stage 1B and final Stage 1 results to CSV"""
        timestamp = self.session_id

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
        logger.info(f"Full Stage 1 consolidated results saved to: {output_file}")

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
    # Test with checkpoint functionality
    orchestrator = Stage1OrchestratorWithCheckpoints(
        checkpoint_interval=50,  # Checkpoint every 50 tickers
        delay_between_tickers=0.5,
        delay_between_batches=10.0  # 10 second pause between batches
    )

    # Load tickers
    tickers = orchestrator.load_ticker_list('sources/all/us_common_stock_tickers.csv')

    # Run with resume enabled (will pick up where it left off if interrupted)
    results = orchestrator.run_full_stage1(tickers, resume=True)
