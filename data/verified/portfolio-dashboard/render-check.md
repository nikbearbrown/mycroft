# Render check: what the Generate HTML Dashboard page contains

Every frozen summary rendered by the port (identical to the original in the parity check), read with an HTML parser, and the chart script run in Node with a stub for Chart. Each set is compared with a control: the same document with plain-letter tickers. This is a measurement of structure, not of how a browser draws the page, and Chart.js is never loaded. Node v26.5.0.

| Set | Page | Table rows vs holdings | Elements the ticker added | Chart script parses | Chart labels vs holdings | NaN cells / chart values | Card value vs holdings |
|---|---|---|---|---|---|---|---|
| clean | 6986 characters | equal | none | yes | equal | 0 / 0 | same 65,098.13 |
| odd-empty | 198 characters (No Data page) | equal | none | n/a | n/a | 0 / n/a | n/a |
| odd-no-summary | none: the original throws (Cannot read properties of undefined (reading 'totalCurrentValue')) | - | - | - | - | - | - |
| odd-price-text | 6975 characters | equal | none | yes | equal | 3 / 1 | shows 65,098.13, holdings sum to NaN |
| odd-ticker-quote | 6988 characters | equal | none | NO: SyntaxError: Unexpected identifier 'D' | n/a | 0 / n/a | same 65,098.13 |
| odd-ticker-script-close | 7004 characters | equal | none | NO: SyntaxError: Invalid or unexpected token | n/a | 0 / n/a | same 65,098.13 |
| odd-ticker-tag | 7000 characters | equal | {"b": 1} | yes | equal | 0 / 0 | same 65,098.13 |
| odd-total-mismatch | 6986 characters | equal | none | yes | equal | 0 / 0 | shows 70,000.00, holdings sum to 65,098.125 |
| quality-duplicate | 6986 characters | equal | none | yes | equal | 0 / 0 | same 65,098.13 |
| quality-far | 6993 characters | equal | none | yes | equal | 0 / 0 | same 77,848.13 |
| quality-missing | 6743 characters | equal | none | yes | equal | 0 / 0 | same 58,978.13 |
| quality-move | 6992 characters | equal | none | yes | equal | 0 / 0 | same 62,698.13 |

## Detail where a set differs from its control

- `odd-no-summary`: no page is returned; the node stops with: Cannot read properties of undefined (reading 'totalCurrentValue').
- `odd-price-text`: chart script 1269 characters (control 1269); ticker cells that differ from the input []; chart labels ['NVDA', 'MSFT', 'GOOGL', 'META', 'AMD']; NaN cells 3.
- `odd-ticker-quote`: chart script 1271 characters (control 1270); ticker cells that differ from the input []; chart labels None; NaN cells 0.
- `odd-ticker-script-close`: chart script 145 characters (control 1270); ticker cells that differ from the input ['NVDA']; chart labels None; NaN cells 0.
- `odd-ticker-tag`: chart script 1277 characters (control 1270); ticker cells that differ from the input ['MSFT']; chart labels ['NVDA', '<b>MSFT</b>', 'GOOGL', 'META', 'AMD']; NaN cells 0.
