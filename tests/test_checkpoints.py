#!/usr/bin/env python3
"""Test checkpoint functionality with a small sample"""

from stage1_orchestrator_checkpoints import Stage1OrchestratorWithCheckpoints
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s')
logger = logging.getLogger(__name__)

# Test with first 150 tickers (will create 2 checkpoints: at 50 and 100, plus final)
orchestrator = Stage1OrchestratorWithCheckpoints(
    checkpoint_interval=50,  # Small interval for testing
    delay_between_tickers=0.3,
    delay_between_batches=5.0
)

# Load tickers
all_tickers = orchestrator.load_ticker_list('sources/all/us_common_stock_tickers.csv')
test_tickers = all_tickers[:150]  # First 150 for testing

logger.info(f"Testing with {len(test_tickers)} tickers")
logger.info("This will create checkpoints at 50, 100, and 150 tickers")

# Run Stage 1A only for now
results = orchestrator.run_stage1a(test_tickers, resume=True)

logger.info("\nTest complete!")
logger.info(f"Results: {len(results)} tickers processed")
passed = sum(1 for r in results if r.get('pass_stage1a'))
logger.info(f"Passed Stage 1A: {passed} ({passed/len(results)*100:.1f}%)")
logger.info(f"\nCheckpoints saved in: outputs/checkpoints/")
