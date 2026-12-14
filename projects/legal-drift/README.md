# Legal Drift

Compare two versions of a contract or policy, find what changed clause by clause, and
flag which changes are legally significant: **high**, **medium** or **low** risk.

```bash
legal-drift examples/msa_v1.txt examples/msa_v2.txt -o report.json
```

```text
Analysing 10 change(s) with claude-opus-5-5...
msa_v1.txt -> msa_v2.txt: 19 -> 19 clauses, 10 change(s)
  by type: 1 added, 1 removed, 7 modified, 1 moved
  by risk: 5 high, 2 medium, 3 low
  [HIGH] c-001 modified: 1 Definitions
  ...
```

Change detection is deterministic and runs locally. Only the clauses that changed are
sent to Claude, which returns a structured, schema-validated assessment for each one.

> Legal Drift helps a reviewer find what to look at first. It is not legal advice, and
> its risk levels are a model's judgement, not a lawyer's.

## How it works

```
old.txt ─┐                                         ┌─> JSON report
         ├─ load ─> segment ─> diff ─> analyze ────┤
new.txt ─┘   (local, deterministic)     (Claude)   └─> summary on stderr
```

1. **Load** (`loader.py`). Reads `.txt` / `.md` and evens out line endings, curly
   quotes and extra blank lines, so formatting-only differences don't count as changes.
2. **Segment** (`segmenter.py`). Splits each document into clauses at numbered
   lines (`8.1 Cap`, `8. LIABILITY`), keyword headings (`Section 4: Fees`) and Markdown
   headings. Text before the first heading becomes a `preamble`. A document with no
   headings is split by paragraph instead.
3. **Diff** (`differ.py`). Matches clauses across versions:
   identical text first, then word-level similarity with a bonus for keeping the same
   section number or heading. Because matching is content-based, inserting a section
   that renumbers everything after it is handled correctly. Pure renumbering is not
   reported, and a clause is `moved` only if its order relative to the others changed.
4. **Analyze** (`analyzer.py`, `prompts.py`). Sends the changes to Claude in
   batches using `client.beta.messages.parse()` with a Pydantic schema, so every response
   is validated before use. If an id is missing from a reply, it is re-requested once.
   A batch that runs out of output tokens is split in half and retried.
5. **Report** (`report.py`). Merges the diff and the assessments into one JSON report.

## Setup

Requires Python 3.10+.

```bash
cd ~/Desktop/legal-drift
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Credentials: sign in with `ant auth login` (Claude Console account), or put an API key
in `.env`:

```bash
cp .env.example .env
# then edit .env:  ANTHROPIC_API_KEY=sk-ant-...
```

`.env` is gitignored. `--diff-only` needs no credentials at all.

## Usage

```bash
# Full analysis, report to a file
legal-drift old.txt new.txt -o report.json

# Report to stdout (summary goes to stderr, so piping works)
legal-drift old.txt new.txt | jq '.changes[] | select(.risk_level == "high")'

# Just the clause diff: free, offline, no API key
legal-drift old.txt new.txt --diff-only

# Fail a CI job if anything high-risk changed (exit code 2)
legal-drift old.txt new.txt -q -o report.json --fail-on high
```

| Option | Meaning |
|---|---|
| `-o, --output FILE` | Write the JSON report to a file (default: stdout) |
| `--diff-only` | Skip the Claude analysis |
| `--model ID` | Claude model (default `claude-opus-5-5`) |
| `--effort LEVEL` | `low` · `medium` · `high` · `xhigh` · `max` (default `high`) |
| `--fail-on LEVEL` | Exit 2 if any change is at or above this risk level |
| `-q, --quiet` | No summary on stderr |

Exit codes: `0` success · `1` error · `2` `--fail-on` threshold reached.

Environment variables (also read from `.env`): `ANTHROPIC_API_KEY`, `LEGAL_DRIFT_MODEL`,
`LEGAL_DRIFT_EFFORT`, `LEGAL_DRIFT_BATCH_SIZE` (changes per request, default 20).
Command-line flags win over environment variables.

## Output

```jsonc
{
  "tool_version": "0.1.0",
  "generated_at": "2026-12-10T18:30:00+00:00",
  "old_document": "msa_v1.txt",
  "new_document": "msa_v2.txt",
  "clauses": { "old": 19, "new": 19 },
  "analysis": {                       // null with --diff-only
    "model": "claude-opus-5-5",
    "effort": "high",
    "served_by": ["claude-opus-5-5"], // differs from model only if a fallback answered
    "requests": 1,
    "input_tokens": 4084,
    "output_tokens": 2032
  },
  "summary": {
    "total_changes": 10,
    "by_type": { "added": 1, "removed": 1, "modified": 7, "moved": 1 },
    "by_risk": { "high": 5, "medium": 2, "low": 3 }   // null with --diff-only
  },
  "changes": [
    {
      "change_id": "c-007",
      "change_type": "modified",              // added | removed | modified | moved
      "old_section": "8.1 Cap",
      "new_section": "10.1 Cap",
      "old_text": "Except for breaches of Section 5 (Confidentiality) and ...",
      "new_text": "Except for a party's indemnification obligations, ...",
      "similarity": 0.848,                    // word-level, 0..1
      "inline_diff": "Cap. Except for [-breaches of Section 5 ...-] ...",
      "risk_level": "high",                   // high | medium | low
      "category": "liability",
      "explanation": "...",
      "affected_party": "Customer",
      "recommendation": "..."
    }
  ]
}
```

`inline_diff` marks removed words as `[-like this-]` and added words as `{+like this+}`.
`category` is one of: `liability`, `indemnification`, `termination`, `payment`,
`intellectual_property`, `confidentiality`, `data_privacy`, `warranties`,
`governing_law`, `dispute_resolution`, `scope_of_services`, `term_and_renewal`,
`assignment`, `compliance`, `definitions`, `administrative`, `other`.

## Risk levels

The rubric lives in [`src/legal_drift/prompts.py`](src/legal_drift/prompts.py). That's the
place to tune it.

| Level | Meaning | Examples |
|---|---|---|
| **high** | Shifts legal rights, obligations or exposure; needs a lawyer's review | liability caps, indemnities, termination rights, IP ownership, confidentiality, data use, governing law, removed protections |
| **medium** | Changes commercial or operational terms with bounded impact | payment timing, late fees, notice periods, service levels, renewal length |
| **low** | No meaningful change in legal effect | wording, formatting, renumbering, typo fixes, contact details |

The prompt tells Claude to judge the *change* rather than the clause. It also says
to assess a removed clause by the protection that disappears, to watch for changed
definitions, and to pick the higher plausible level when facts are missing.

## Example

`examples/` holds a fictional services agreement in two versions, with changes planted
at each risk level:

| Change | Expected |
|---|---|
| "Confidential Information" narrowed to marked, written disclosures | high |
| Liability cap cut from 12 to 3 months; confidentiality carve-out removed | high |
| Governing law and venue moved from New York to Delaware | high |
| New clause lets Provider keep and reuse de-identified customer data | high |
| Payment terms 30 → 15 days, interest added, dispute right removed | medium/high |
| Termination for convenience notice 30 → 90 days | medium |
| Non-solicitation clause removed | medium |
| Force Majeure moved earlier (text unchanged) | low |
| Provider notice address changed | low |
| Comma added in Services | low |

```bash
legal-drift examples/msa_v1.txt examples/msa_v2.txt --diff-only   # free
legal-drift examples/msa_v1.txt examples/msa_v2.txt -o report.json  # uses the API
```

[`examples/sample_output.json`](examples/sample_output.json) is a real run on these files
(`claude-opus-5-5`, effort `high`, 1 request, about 4k input / 2k output tokens). It
rated the changes 5 high, 2 medium and 3 low, matching the table above. Model output
varies a little between runs, so wording and borderline levels may differ.

## Development

```bash
pytest
```

The tests never call the API: `tests/conftest.py` replaces the client with a fake
and clears `ANTHROPIC_API_KEY` for every test.

```
src/legal_drift/
  cli.py        argument parsing, error handling, exit codes
  config.py     settings from .env / environment
  models.py     Pydantic types; RiskAssessment/AnalysisResult are the LLM output schema
  loader.py     read + normalize text
  segmenter.py  document -> clauses
  differ.py     clause alignment and change classification
  prompts.py    system prompt and risk rubric
  analyzer.py   Claude calls, batching, retries
  report.py     JSON report and terminal summary
```

## Design notes

- **Structured output, not text scraping.** `messages.parse(output_format=AnalysisResult)`
  makes the API return JSON that matches the schema, and the SDK validates it again.
- **Server-side refusal fallback** is enabled (`fallbacks="default"`). If the model
  declines a request for policy reasons, the API retries it on a fallback model in the
  same call. `analysis.served_by` records which model actually answered.
- **Adaptive thinking at `high` effort.** Risk classification is judgement work, so
  effort defaults above the model's own default (`medium`). Use `--effort medium` or
  `low` to trade some accuracy for cost and speed.
- **Document text is treated as data.** The system prompt tells Claude to ignore
  instructions that appear inside a contract.

## Limitations

- Input is plain text or Markdown. Convert PDF/DOCX first (e.g. `pdftotext`, `pandoc`).
- Lettered sub-items (`(a)`, `(b)`) stay inside their parent clause.
- A clause that was both heavily rewritten *and* renumbered (under 50% word overlap)
  appears as one removal plus one addition instead of a modification.
- Changed clauses are sent to the Anthropic API. Check that this is allowed for the
  documents you use.

## License

MIT
