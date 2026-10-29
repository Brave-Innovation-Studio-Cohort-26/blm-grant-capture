""" Compares manually verified grant information against what AI extracted.
Example:
Human:

deadline = 2026-12-01
amount = $50,000
funder = ABC Foundation


LLM:

deadline = 2026-12-01      ✓
amount = $50,000           ✓
funder = ABC Foundation    ✓
Or:
Human deadline = 2026-12-01
LLM deadline   = 2026-11-01

✗ incorrect
 """