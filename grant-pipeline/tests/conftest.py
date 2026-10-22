import os

os.environ["DATABASE_URL"] = "postgresql+psycopg://test:test@127.0.0.1/test"
os.environ["API_ACCESS_TOKEN"] = "test-api-access-token-with-at-least-32-characters"
