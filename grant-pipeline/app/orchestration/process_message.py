""" Controls turning an ingested email into structured opportunity data.
Flow:
Load ingested email
        ↓
Extract email text
        ↓
Extract PDF text
        ↓
Combine relevant text
        ↓
LLM extraction
        ↓
Pydantic validation
        ↓
Store opportunity
 """