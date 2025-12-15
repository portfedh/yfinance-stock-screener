# Progressive Stock Screening System - Implementation Plan

**Date Created**: November 30, 2025
**Purpose**: Tier 1 quantitative screening to identify high-quality businesses for manual review

---

## Overview

Three-stage progressive filtering system (BFS-style) that screens ~18,000 US common stocks using yfinance data to identify exceptional businesses based on fundamental analysis criteria.

### Funnel Architecture

```
Stage 1: CURRENT SNAPSHOT (1 year)
Input: ~18,000 tickers
├─ Sub-Stage 1A: Fast Filter (ticker.info only - 1 API call)
│  └─ 11 criteria: profitability, liquidity, leverage, cash flow
├─ Sub-Stage 1B: Detailed Filter (financial statements - 3 API calls)
│  └─ 4 criteria: interest coverage, LT balance, OCF quality, capex
Output: ~2,000-3,000 tickers (estimated 10-15%)

Stage 2: SHORT-TERM CONSISTENCY (3 years)
Input: Stage 1 survivors
└─ Growth trends, cash flow consistency, working capital metrics
Output: ~500-800 tickers (estimated 20-30% of Stage 1)

Stage 3: LONG-TERM EXCELLENCE (10 years)
Input: Stage 2 survivors
└─ Book value growth, sustained profitability, long-term cash generation
Output: ~100-200 finalists for Manual Review (estimated 15-30% of Stage 2)
```

### Performance Metrics

| Metric              | Naive Approach | Progressive BFS | Improvement   |
| ------------------- | -------------- | --------------- | ------------- |
| **API Calls**       | 72,000         | 34,500          | 52% reduction |
| **Processing Time** | 30-50 hours    | 5-6 hours       | ~80% faster   |
| **Stage 1 Rate**    | N/A            | ~58 tickers/min | Fast filter   |

---

## Stage 1: Current Snapshot (✅ IMPLEMENTED)

### Sub-Stage 1A: Fast Filter

**Implementation**: `stage1a_screener.py`
**API Calls**: 1 per ticker (ticker.info)
**Data Source**: Most recent snapshot data
**Processing**: ~58 tickers/minute

#### Criteria Checked (11 total)

**Profitability (5 checks)**

- ✅ Net profit margin >= 10%
- ✅ Gross margin >= 40%
- ✅ Operating margin >= 15%
- ✅ Return on Assets >= 10%
- ✅ Return on Equity >= 20%

**Liquidity (2 checks)**

- ✅ Current ratio >= 1.2
- ✅ Quick ratio >= 1.0

**Leverage (2 checks)**

- ✅ Debt/Equity < 1.0
- ✅ Debt/EBITDA < 3.0

**Cash Flow (2 checks)**

- ✅ Free cash flow > 0
- ✅ Operating cash flow > 0

**Key Features**:

- Early rejection logic (stops at first failure)
- Handles missing data gracefully
- Captures company metadata (name, sector, industry, market cap)

---

### Sub-Stage 1B: Detailed Filter

**Implementation**: `stage1b_screener.py`
**API Calls**: 3 per ticker (income_stmt, balance_sheet, cashflow)
**Only runs on**: Stage 1A survivors
**Processing**: Slower due to 3 API calls per ticker

#### Criteria Checked (4 total)

**Leverage Quality**

- ✅ EBIT / Interest Expense >= 5 (Interest coverage)
- ✅ Long-term Assets >= Long-term Liabilities

**Cash Flow Quality**

- ✅ Operating Cash Flow / Net Income > 1.0
- ✅ Capex < 40% of Operating Cash Flow

**Key Features**:

- Flexible row name matching (handles yfinance variations)
- Robust error handling
- Detailed value tracking for analysis

---

### Stage 1 Orchestrator

**Implementation**: `stage1_orchestrator.py`
**Purpose**: Manages 1A→1B workflow

**Features**:

- Progress tracking (every 100 tickers for 1A, every 50 for 1B)
- Error handling and retry logic
- Rate limiting (0.5s between tickers, 2.0s after errors)
- Auto-saves results to CSV with timestamps

**Output Files**:

1. `stage1a_results_{timestamp}.csv` - All tickers with detailed scores
2. `stage1a_survivors_{timestamp}.csv` - Tickers that passed 1A
3. `stage1_full_results_{timestamp}.csv` - Final Stage 1 results with all criteria
4. `stage1_survivors_{timestamp}.csv` - Final survivors (passed both 1A and 1B)

**Usage**:

```python
from stage1_orchestrator import Stage1Orchestrator

orchestrator = Stage1Orchestrator()
tickers = orchestrator.load_ticker_list('us_common_stock_tickers.csv', ticker_column='Symbol')
results = orchestrator.run_full_stage1(tickers)
```

---

## Stage 2: Short-Term Consistency (🔄 PLANNED)

### Implementation Plan

**API Calls**: 3 years of financial statements
**Input**: Stage 1 survivors (~2,500 tickers)
**Estimated Time**: 30-45 minutes

### Criteria to Implement

**Growth Trends (3-year CAGR)**

- Revenue CAGR >= 5%
- Expenses growing slower than revenue
- Net margin stable or improving (std deviation check)

**Cash Flow Consistency**

- Free cash flow positive in 2+ of last 3 years
- Operating cash flow positive all 3 years
- Debt/FCF < 5 (average over 3 years)

**Leverage Trends**

- Debt/Equity trending down or stable

**Working Capital (from quarterly data)**

- Days Sales Outstanding < 60
- Days Payables Outstanding >= Days Sales Outstanding
- Inventory days stable or decreasing

**Implementation Notes**:

- Use `.iloc[0:3]` to get last 3 years from financial statements
- Calculate CAGR: `(ending_value / beginning_value) ^ (1/years) - 1`
- For quarterly data, use `ticker.quarterly_balance_sheet` and `ticker.quarterly_financials`

---

## Stage 3: Long-Term Excellence (🔄 PLANNED)

### Implementation Plan

**API Calls**: 10 years of financial statements
**Input**: Stage 2 survivors (~650 tickers)
**Estimated Time**: 10-15 minutes

### Criteria to Implement

**Long-Term Growth**

- Book value CAGR >= 10% (10 years)
- Revenue CAGR >= 5% (10 years)
- Net margin >= 10% (both 5-year and 10-year averages)

**Long-Term Cash Generation**

- Free cash flow positive in 9+ of last 10 years
- Owner earnings positive and growing
  - Owner Earnings = Operating Income + D&A - Capex
  - Check trend is positive over 10 years

**Return on Invested Capital**

- ROIC > 15% (10-year average)
- Note: WACC not available via yfinance, using absolute threshold instead

**Implementation Notes**:

- Use `.iloc[0:10]` for 10-year history
- Some companies may not have 10 years of data (IPO < 10 years ago)
- Flag companies with insufficient history separately
- Calculate owner earnings trend using linear regression slope

---

## Criteria Mapping to Original Checklist

### ✅ Fully Implemented in Stage 1

| Checklist Item              | Implementation                   | Stage |
| --------------------------- | -------------------------------- | ----- |
| Net profit margin >= 10%    | ticker.info['profitMargins']     | 1A    |
| Gross margin >= 40%         | ticker.info['grossMargins']      | 1A    |
| Operating margin >= 15%     | ticker.info['operatingMargins']  | 1A    |
| ROA >= 10%                  | ticker.info['returnOnAssets']    | 1A    |
| ROE >= 20%                  | ticker.info['returnOnEquity']    | 1A    |
| Current ratio >= 1.2        | ticker.info['currentRatio']      | 1A    |
| Quick ratio >= 1.0          | ticker.info['quickRatio']        | 1A    |
| Debt/Equity < 1.0           | ticker.info['debtToEquity']      | 1A    |
| Debt/EBITDA < 3             | totalDebt / ebitda               | 1A    |
| FCF > 0                     | ticker.info['freeCashflow']      | 1A    |
| OCF > 0                     | ticker.info['operatingCashflow'] | 1A    |
| Interest coverage >= 5      | EBIT / Interest Expense          | 1B    |
| LT assets >= LT liabilities | Calculated from balance sheet    | 1B    |
| OCF/Net Income > 1.0        | From statements                  | 1B    |
| Capex < 40% of OCF          | From cash flow statement         | 1B    |

### 🔄 Planned for Stage 2

| Checklist Item              | Data Source               | Notes                  |
| --------------------------- | ------------------------- | ---------------------- |
| Revenue growth >= 5% (3yr)  | Income statement history  | CAGR calculation       |
| Expenses < Revenue growth   | Income statement history  | Compare growth rates   |
| Stable/growing net margin   | Income statement history  | Std deviation check    |
| FCF positive 2+ years       | Cash flow history         | 3-year check           |
| Debt/FCF < 5                | Balance sheet + cash flow | Average over 3 years   |
| Days Sales Outstanding < 60 | Quarterly data            | Working capital metric |
| DPO >= DSO                  | Quarterly data            | Working capital metric |
| Inventory days stable       | Quarterly data            | Trend analysis         |

### 🔄 Planned for Stage 3

| Checklist Item                | Data Source              | Notes              |
| ----------------------------- | ------------------------ | ------------------ |
| Book value growth >= 10%      | Balance sheet history    | 10-year CAGR       |
| Revenue CAGR >= 5%            | Income statement history | 10-year CAGR       |
| Net margin >= 10% (5yr, 10yr) | Income statement history | Average check      |
| FCF positive 9+ of 10 years   | Cash flow history        | Consistency check  |
| Owner earnings growing        | All statements           | Custom calculation |
| ROIC > 15%                    | Calculated               | 10-year average    |

### ❌ Not Available via yfinance

| Checklist Item                 | Reason            | Alternative           |
| ------------------------------ | ----------------- | --------------------- |
| Business simplicity            | Qualitative       | Manual review         |
| Competitive advantage duration | Qualitative       | Manual review         |
| Customer concentration         | Not in financials | Manual review (10-K)  |
| Recurring revenue %            | Not broken out    | Manual review         |
| Management ownership           | Limited data      | Manual review (proxy) |
| Management turnover            | Not available     | Manual review         |
| Board independence             | Not available     | Manual review (proxy) |

---

## Running the System

### Step 1: Fetch Ticker Universe

```bash
python3 fetch_us_stocks.py
# Output: us_common_stock_tickers.csv (~18,377 tickers)
```

### Step 2: Run Stage 1 Screening

```python
from stage1_orchestrator import Stage1Orchestrator

orchestrator = Stage1Orchestrator()
tickers = orchestrator.load_ticker_list('us_common_stock_tickers.csv')
results = orchestrator.run_full_stage1(tickers)

# Results saved to outputs/ directory:
# - stage1a_results_{timestamp}.csv
# - stage1a_survivors_{timestamp}.csv
# - stage1_full_results_{timestamp}.csv
# - stage1_survivors_{timestamp}.csv (if any pass)
```

### Step 3: Run Stage 2 (Coming Next)

```python
# Load Stage 1 survivors
survivors = pd.read_csv('outputs/stage1_survivors_{timestamp}.csv')
tickers = survivors['ticker'].tolist()

# Run Stage 2
stage2_results = run_stage2_screening(tickers)
```

### Step 4: Run Stage 3 (Coming Next)

```python
# Load Stage 2 survivors
survivors = pd.read_csv('outputs/stage2_survivors_{timestamp}.csv')
tickers = survivors['ticker'].tolist()

# Run Stage 3
stage3_results = run_stage3_screening(tickers)
```

### Step 5: Manual Review

Final survivors from Stage 3 proceed to manual review for:

- Business model simplicity
- Competitive advantage assessment
- Management quality evaluation
- Customer concentration analysis

---

## File Structure

```
fundamental2/
├── SCREENING_SYSTEM_PLAN.md          # This file
├── CLAUDE.md                         # Project documentation
├── Company Financial Analysis Checklist.md  # Original criteria
│
├── stage1a_screener.py               # ✅ Fast filter (ticker.info)
├── stage1b_screener.py               # ✅ Detailed filter (statements)
├── stage1_orchestrator.py            # ✅ Stage 1 workflow manager
│
├── stage2_screener.py                # 🔄 TODO: 3-year consistency
├── stage3_screener.py                # 🔄 TODO: 10-year excellence
├── progressive_screening.py          # 🔄 TODO: Full pipeline orchestrator
│
├── outputs/                          # Auto-generated results
│   ├── stage1a_results_*.csv
│   ├── stage1a_survivors_*.csv
│   ├── stage1_full_results_*.csv
│   └── stage1_survivors_*.csv
│
└── us_common_stock_tickers.csv       # Input ticker universe
```

---

## Current Status

### ✅ Completed

- [x] Sub-Stage 1A screener (11 criteria, ticker.info)
- [x] Sub-Stage 1B screener (4 criteria, financial statements)
- [x] Stage 1 orchestrator with progress tracking
- [x] CSV output generation with timestamps
- [x] Error handling and rate limiting
- [x] Tested on sample tickers

### 🔄 In Progress

- [ ] Running Stage 1 on full ~18,000 ticker universe
- [ ] Analyzing results and validating thresholds

### 📋 Next Steps

1. Complete full Stage 1 screening run
2. Analyze survival rates and adjust thresholds if needed
3. Implement Stage 2 (3-year consistency checks)
4. Implement Stage 3 (10-year excellence filter)
5. Build main orchestrator for full pipeline
6. Generate final candidate list for manual review

---

## Design Decisions & Notes

### Why Progressive Filtering?

- **Efficiency**: Avoid expensive 10-year data pulls for obviously poor businesses
- **Speed**: 52% fewer API calls, ~80% faster processing
- **Scalability**: Can handle full US stock universe in reasonable time
- **Clarity**: Can inspect results at each stage and adjust thresholds

### Why Strict Thresholds?

- Goal is to find **exceptional** businesses, not mediocre ones
- Better to be conservative in Tier 1, then relax in manual review if needed
- High-quality companies should easily pass these fundamentals

### Handling Missing Data

- Missing values treated as failures (conservative approach)
- Companies without sufficient history flagged separately
- No imputation or estimation (use actual reported data only)

### Rate Limiting Strategy

- 0.5s delay between tickers (avoid overwhelming yfinance)
- 2.0s delay after errors (give API time to recover)
- Can be adjusted based on actual API performance

### Future Enhancements

- Industry-relative thresholds (e.g., retail has lower margins)
- Custom weighting for criteria importance
- Parallel processing for faster execution
- Real-time progress dashboard
- Automated threshold optimization based on desired survival rate

---

## Example Output

### Stage 1A Results

```csv
ticker,company_name,sector,pass_stage1a,rejection_reason,net_margin_value,roe_value,...
AAPL,Apple Inc.,Technology,False,FAILED_CURRENT_RATIO,0.269,1.714,...
MSFT,Microsoft,Technology,True,,0.357,0.322,...
```

### Stage 1 Final Results

```csv
ticker,company_name,sector,pass_stage1a,pass_stage1b,pass_stage1,rejection_reason,...
MSFT,Microsoft,Technology,True,False,False,FAILED_CAPEX_PERCENTAGE,...
```

---

## Lessons Learned from Initial Tests

1. **Current ratio**: Many excellent companies (AAPL, V, MA) have current ratios < 1.2

   - These are asset-light businesses with strong cash generation
   - May need to make this criterion optional or adjust threshold

2. **Capex percentage**: High-growth tech companies (MSFT, GOOGL) invest heavily

   - Capex > 40% not necessarily bad for infrastructure-heavy businesses
   - Consider industry-specific thresholds in future iterations

3. **ROE > 20%**: Filters out solid but not exceptional businesses

   - Working as intended for identifying high-return companies

4. **Processing speed**: Actual rate of ~58 tickers/min matches estimates
   - Full run should complete in projected 5-6 hours

---

**Last Updated**: November 30, 2025
**Status**: Stage 1 complete, ready for full universe screening
