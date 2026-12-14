# Step 3 validate audit: portfolio-dashboard, set `odd-empty`

Holdings in the document: 0. Promoted: 0. Rejects: 0.
Required fields present: true.

This step checks what the node reads, and nothing else. It does not say the numbers are right.

## Rejects

None.

## Notes

- the stocks list is empty: the node answers with its own No Data page; step 4 reports it

Fields read from the node: stocks[].ticker, stocks[].shares, stocks[].buyPrice, stocks[].currentPrice, stocks[].currentValue, stocks[].gainLoss, stocks[].gainLossPct, summary.totalCurrentValue, summary.totalCostBasis, summary.totalGainLoss, summary.totalReturn, summary.lastUpdatedFormatted.
