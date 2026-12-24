# Validate audit: n8n-risk-management-agent, set odd-empty-quote

- verdict: REJECTED, the set is not promoted
- rows: 5; required fields present: False
- rejects: 2
  - quotes[2]: Global Quote has no '01. symbol' (an empty object is what the API returns for an unknown symbol)
  - quotes[2]: Global Quote has no '05. price' (an empty object is what the API returns for an unknown symbol)

This step checks shape only. A set that passes may still contain values the code handles badly; step 4 reports those.
