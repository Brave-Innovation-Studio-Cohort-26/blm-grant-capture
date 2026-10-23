import os

os.environ["API_DATABASE_URL"] = (
    "postgresql://grants_api.test:placeholder@aws-0-us-east-1.pooler.supabase.com:"
    "6543/postgres?sslmode=require"
)
os.environ["WORKER_DATABASE_URL"] = (
    "postgresql://grants_app.test:placeholder@aws-0-us-east-1.pooler.supabase.com:"
    "6543/postgres?sslmode=require"
)
os.environ["SUPABASE_URL"] = "http://127.0.0.1:54321"
os.environ["SUPABASE_ANON_KEY"] = "test-anon-key"
os.environ["AUTH_COOKIE_SECURE"] = "false"
