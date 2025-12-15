#!/usr/bin/env python3
"""
Run Stage 1 screening with checkpoint/resume functionality
Automatically resumes from last checkpoint if interrupted
"""

from screener.stage1.orchestrator_checkpoints import Stage1OrchestratorWithCheckpoints
import logging
import sys
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

# Get project root directory (parent of scripts/)
PROJECT_ROOT = Path(__file__).parent.parent


def main():
    logger.info("=" * 80)
    logger.info("STAGE 1 SCREENING WITH CHECKPOINTS & RESUME")
    logger.info("=" * 80)

    # Initialize orchestrator with optimized settings
    orchestrator = Stage1OrchestratorWithCheckpoints(
        output_dir=str(PROJECT_ROOT / 'data/outputs/stage1'),
        checkpoint_interval=100,        # Save every 100 tickers
        delay_between_tickers=0.5,      # 0.5s between tickers
        delay_between_batches=10.0,     # 10s pause between 100-ticker batches
        delay_after_error=2.0           # 2s after errors
    )

    # Load full ticker universe
    ticker_file = str(PROJECT_ROOT / 'data/inputs/us_common_stocks.csv')
    logger.info(f"Loading tickers from: {ticker_file}")

    try:
        tickers = orchestrator.load_ticker_list(ticker_file, ticker_column='Ticker')
        logger.info(f"Loaded {len(tickers)} tickers")

        # Estimate time
        # With 0.5s per ticker + 10s every 100 = roughly 60s per 100 tickers
        estimated_minutes = (len(tickers) * 0.5 + (len(tickers)/100) * 10) / 60
        logger.info(f"Estimated time: {estimated_minutes:.1f} minutes ({estimated_minutes/60:.1f} hours)")
        logger.info("=" * 80)
        logger.info("Note: Process will save checkpoints every 100 tickers")
        logger.info("      If interrupted, simply re-run this script to resume")
        logger.info("=" * 80)

        # Run with resume enabled (will automatically continue from last checkpoint)
        results = orchestrator.run_full_stage1(tickers, resume=True)

        # Final summary
        logger.info("=" * 80)
        logger.info("FULL STAGE 1 SCREENING COMPLETE!")
        logger.info("=" * 80)

        if results:
            passed = sum(1 for r in results if r.get('pass_stage1a') and r.get('pass_stage1b'))
            logger.info(f"Final survivors: {passed} companies")
            logger.info(f"Survival rate: {passed/len(tickers)*100:.2f}%")
            logger.info("\nCheck outputs/ directory for results:")
            logger.info(f"  - stage1a_results_{orchestrator.session_id}.csv")
            logger.info(f"  - stage1a_survivors_{orchestrator.session_id}.csv")
            logger.info(f"  - stage1_full_results_{orchestrator.session_id}.csv")
            if passed > 0:
                logger.info(f"  - stage1_survivors_{orchestrator.session_id}.csv")

    except KeyboardInterrupt:
        logger.warning("\n\nScreening interrupted by user (Ctrl+C)")
        logger.warning("Progress has been saved in checkpoints.")
        logger.warning("Re-run this script to resume from where you left off.")
        sys.exit(1)

    except Exception as e:
        logger.error(f"\n\nFatal error: {str(e)}", exc_info=True)
        logger.error("Check outputs/checkpoints/ directory for saved progress")
        sys.exit(1)


if __name__ == '__main__':
    main()
