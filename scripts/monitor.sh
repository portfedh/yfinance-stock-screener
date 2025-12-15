#!/bin/bash
# Monitor the screening progress

echo "Stage 1 Screening Monitor"
echo "========================="
echo ""

# Check if process is running (check PID file first)
if [ -f "outputs/screening.pid" ]; then
    PID=$(cat outputs/screening.pid)
    if ! ps -p $PID > /dev/null 2>&1; then
        echo "❌ Screening process is NOT running (PID $PID stopped)"
        echo ""
        echo "Last 30 lines of log:"
        tail -30 outputs/full_screening.log
        exit 1
    fi
else
    # Fallback: search for process
    PID=$(ps aux | grep "run_stage1_with_checkpoints.py" | grep -v grep | awk '{print $2}')
    if [ -z "$PID" ]; then
        echo "❌ Screening process is NOT running"
        echo ""
        echo "Last 30 lines of log:"
        tail -30 outputs/full_screening.log 2>/dev/null || echo "No log file found"
        exit 1
    fi
fi

echo "✅ Process running (PID: $PID)"
echo ""

# Show latest progress
echo "Latest Progress:"
echo "----------------"
tail -100 outputs/full_screening.log | grep -E "(Progress:|COMPLETE|survivors|Checkpoint)" | tail -8
echo ""

# Show passed count if any
PASSED=$(tail -100 outputs/full_screening.log | grep "Progress:" | tail -1 | grep -oE "Passed: [0-9]+" | grep -oE "[0-9]+")
TOTAL=$(tail -100 outputs/full_screening.log | grep "Progress:" | tail -1 | grep -oE "[0-9]+/" | grep -oE "[0-9]+")
if [ ! -z "$PASSED" ] && [ ! -z "$TOTAL" ]; then
    PERCENT=$(echo "scale=2; $PASSED * 100 / $TOTAL" | bc 2>/dev/null || echo "?")
    echo "📊 Companies passed so far: $PASSED out of $TOTAL ($PERCENT%)"
fi

# Check checkpoints
CHECKPOINTS=$(ls -1 outputs/checkpoints/stage1a_checkpoint_*.json 2>/dev/null | wc -l | tr -d ' ')
if [ "$CHECKPOINTS" -gt 0 ]; then
    echo "💾 Checkpoints saved: $CHECKPOINTS"
    LATEST=$(ls -1t outputs/checkpoints/stage1a_checkpoint_*.json 2>/dev/null | head -1)
    if [ ! -z "$LATEST" ]; then
        echo "   Latest: $(basename $LATEST)"
    fi
fi

# Check for errors
ERRORS=$(tail -100 outputs/full_screening.log | grep -c "ERROR")
if [ "$ERRORS" -gt 0 ]; then
    echo "⚠️  Recent errors: $ERRORS"
fi

echo ""
echo "Commands:"
echo "  View live log:     tail -f outputs/full_screening.log"
echo "  Latest progress:   tail -100 outputs/full_screening.log | grep Progress | tail -1"
echo "  List checkpoints:  ls -lh outputs/checkpoints/"
