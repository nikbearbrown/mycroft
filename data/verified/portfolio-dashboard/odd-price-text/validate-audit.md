# Step 3 validate audit: portfolio-dashboard, set `odd-price-text`

Holdings in the document: 5. Promoted: 0. Rejects: 3.
Required fields present: true.

This step checks what the node reads, and nothing else. It does not say the numbers are right.

## Rejects

- `stocks[4].currentValue`: stocks[4].currentValue = "N/A" does not read as a number
- `stocks[4].gainLoss`: stocks[4].gainLoss = "N/A" does not read as a number
- `stocks[4].gainLossPct`: stocks[4].gainLossPct = "N/A" does not read as a number

## Notes

None.

Fields read from the node: stocks[].ticker, stocks[].shares, stocks[].buyPrice, stocks[].currentPrice, stocks[].currentValue, stocks[].gainLoss, stocks[].gainLossPct, summary.totalCurrentValue, summary.totalCostBasis, summary.totalGainLoss, summary.totalReturn, summary.lastUpdatedFormatted.
