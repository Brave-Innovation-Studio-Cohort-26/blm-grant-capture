""" Endpoints for triggering email ingestion and processing.
Possible Phase One endpoints:
POST /ingestion/fetch
POST /ingestion/{message_id}/process
GET  /ingestion/{message_id}
This is mostly useful for manually testing the pipeline while developing it.
 """