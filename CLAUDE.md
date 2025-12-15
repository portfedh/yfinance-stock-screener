# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Progressive multi-stage fundamental analysis stock screener based on Warren Buffett-style value investing principles. Screens thousands of stocks through increasingly rigorous filters to identify exceptional investment opportunities (typical survival rate: 0.22%).

**Current Status:** Stage 1 (Current Snapshot) is fully implemented. Stages 2 & 3 are planned.

## Development Commands

### Installation

```bash
# Install as editable package with dependencies
pip install -e .

# Install with development dependencies
pip install -e ".[dev]"
```

### Running Screening

```bash
# Run Stage 1 screening (with checkpoint/resume)
python scripts/run_stage1.py

# Or use console script (after pip install -e .)
screen-stocks

# Monitor progress (in separate terminal)
./scripts/monitor.sh
```

### Testing

```bash
# Run all tests
pytest tests/

# Run specific test file
pytest tests/test_checkpoints.py -v

# Run tests with coverage
pytest tests/ --cov=screener
```

### Code Quality

```bash
# Format code
black screener/ scripts/ examples/

# Lint code
flake8 screener/ scripts/ examples/
```

## Architecture

### Progressive Filtering System (BFS-style)

The system uses a two-stage progressive filter to minimize API calls:

```
18,376 stocks
    ↓
Stage 1A: Fast Filter (11 criteria, 1 API call/ticker)
    ↓ 0.58% pass
106 survivors
    ↓
Stage 1B: Detailed Filter (4 criteria, 3 API calls/ticker)
    ↓ 0.22% pass
41 final survivors
```

**Benefits:**

- Early rejection saves API calls (52% fewer calls vs naive approach)
- Checkpoint system prevents data loss on interruption
- Processes 18K+ stocks in ~7 hours with automatic resume

### Key Components

#### 1. Screener Modules (`screener/stage1/`)

- **`screener_1a.py`**: Fast filter using `ticker.info` only (1 API call)

  - Class: `Stage1AScreener`
  - Checks: 11 criteria (profitability, liquidity, leverage, cash flow)
  - Early rejection: Stops checking as soon as one criterion fails

- **`screener_1b.py`**: Detailed filter using financial statements (3 API calls)
  - Class: `Stage1BScreener`
  - Checks: 4 criteria (interest coverage, asset quality, earnings quality, capex efficiency)
  - Only runs on Stage 1A survivors

#### 2. Orchestrators (`screener/stage1/`)

- **`orchestrator.py`**: Basic orchestrator without checkpoints

  - Class: `Stage1Orchestrator`
  - Simple workflow: 1A → 1B
  - Use for small datasets (<1000 tickers)

- **`orchestrator_checkpoints.py`**: Production orchestrator with checkpoint/resume
  - Class: `Stage1OrchestratorWithCheckpoints`
  - Saves progress every N tickers (default: 100)
  - Automatic resume on restart
  - Configurable rate limiting
  - **Use this for production screening**

#### 3. Utilities (`screener/utils/`)

- **`reporter.py`**: Generates comprehensive reports with all metrics for survivors

### Checkpoint System

**Location:** `data/outputs/stage1/checkpoints/`

**Files:**

- `stage1a_checkpoint_batch0001.json`
- `stage1a_checkpoint_batch0002.json`
- `stage1b_checkpoint_batch0001.json`
- etc.

**Resume Logic:**

1. On startup, loads all existing checkpoints
2. Builds set of already-processed tickers
3. Filters input list to remaining tickers
4. Continues from where it left off

**To restart from scratch:** Delete `data/outputs/stage1/checkpoints/` directory

### Rate Limiting

Configurable delays to avoid API rate limits (see `orchestrator_checkpoints.py`):

- `delay_between_tickers`: Default 0.5s (between individual tickers)
- `delay_between_batches`: Default 10s (after each 100-ticker checkpoint)
- `delay_after_error`: Default 2s (after API errors)

## Input Data Requirements

**File:** `data/inputs/us_common_stocks.csv`

**Required Column:** `Ticker` (can be changed via `ticker_column` parameter)

**Data Source:** Can use any CSV with ticker symbols. The screener fetches all financial data from yfinance API.

**Note:** While the screener only needs ticker symbols, the README mentions a comprehensive input format with all financial metrics. This suggests the system may support both:

1. Minimal mode: Just tickers (fetches data from yfinance)
2. Batch mode: Pre-loaded financial data (not currently implemented in Stage 1)

## Screening Criteria

### Stage 1A (11 criteria, from `ticker.info`):

1. Net Profit Margin ≥ 10%
2. Gross Margin ≥ 40%
3. Operating Margin ≥ 15%
4. ROA ≥ 10%
5. ROE ≥ 20%
6. Current Ratio ≥ 1.2
7. Quick Ratio ≥ 1.0
8. Debt/Equity < 1.0
9. Debt/EBITDA < 3.0
10. Free Cash Flow > 0
11. Operating Cash Flow > 0

### Stage 1B (4 criteria, from financial statements):

1. EBIT / Interest Expense ≥ 5.0
2. Long-term Assets ≥ Long-term Liabilities
3. Operating Cash Flow / Net Income > 1.0
4. Capex / Operating Cash Flow < 40%

## Output Files

All outputs saved to `data/outputs/stage1/` with timestamp:

**Stage 1A:**

- `stage1a_results_{timestamp}.csv` - All 18K+ results
- `stage1a_survivors_{timestamp}.csv` - Only survivors (~106 companies)

**Stage 1B (Final):**

- `stage1_full_results_{timestamp}.csv` - All Stage 1B results
- `stage1_survivors_{timestamp}.csv` - Final survivors (~41 companies)

## Customizing Screening Criteria

To modify thresholds, edit the `THRESHOLDS` dict in `screener_1a.py` or `screener_1b.py`:

```python
from screener.stage1.screener_1a import Stage1AScreener

# Modify class-level thresholds before instantiation
Stage1AScreener.THRESHOLDS['min_roe'] = 0.25  # Increase ROE requirement to 25%
```

Or extend the classes for more complex customization.

## Common Development Patterns

### Adding a new screening criterion:

1. Determine which stage (1A for `ticker.info` data, 1B for financial statements)
2. Add threshold to `THRESHOLDS` dict
3. Create a `_check_<criterion>()` method following existing pattern
4. Add check call to `screen()` method
5. Update documentation

### Debugging screening results:

- Set logging level to DEBUG in orchestrator files
- Examine individual ticker results in checkpoint JSON files
- Use `screener_1a.py` or `screener_1b.py` directly with test tickers

### Performance optimization:

- Adjust `checkpoint_interval` (larger = fewer saves, more risk on crash)
- Adjust rate limiting delays (faster = more API errors)
- Consider parallel processing for Stage 1A (not currently implemented)

## Python Version

Requires Python ≥ 3.9 (specified in setup.py)

## Key Dependencies

- `pandas` ≥ 2.0.0 - Data manipulation
- `yfinance` ≥ 0.2.28 - Stock data fetching
- `numpy` ≥ 1.24.0 - Numerical operations
