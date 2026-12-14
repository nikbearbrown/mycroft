# Step 3 validate audit: portfolio-dashboard, set `odd-no-summary`

Holdings in the document: 5. Promoted: 0. Rejects: 1.
Required fields present: false.

This step checks what the node reads, and nothing else. It does not say the numbers are right.

## Rejects

- `summary`: a field the node reads is not there

## Notes

None.

Fields read from the node: stocks[].ticker, stocks[].shares, stocks[].buyPrice, stocks[].currentPrice, stocks[].currentValue, stocks[].gainLoss, stocks[].gainLossPct, summary.totalCurrentValue, summary.totalCostBasis, summary.totalGainLoss, summary.totalReturn, summary.lastUpdatedFormatted.
