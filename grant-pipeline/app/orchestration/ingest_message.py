""" Controls getting an email into the system.
Flow:
Gmail
  ↓
Download email
  ↓
Store .eml
  ↓
Store attachments
  ↓
Parse basic metadata
  ↓
Create database record
It calls functionality from ingestion/.
 """