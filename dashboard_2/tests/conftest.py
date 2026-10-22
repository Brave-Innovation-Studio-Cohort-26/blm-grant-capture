import os

os.environ["API_DATABASE_URL"] = (
    "postgresql://grants_api.test:placeholder@aws-0-us-east-1.pooler.supabase.com:"
    "6543/postgres?sslmode=require"
)
os.environ["WORKER_DATABASE_URL"] = (
    "postgresql://grants_app.test:placeholder@aws-0-us-east-1.pooler.supabase.com:"
    "6543/postgres?sslmode=require"
)
os.environ["API_ACCESS_TOKEN"] = "test-api-token-that-is-long-enough-123456"
os.environ["CRON_SECRET"] = "test-cron-secret-that-is-long-enough-123456"
