import os
import psycopg
from dotenv import load_dotenv

load_dotenv()

with open("schema.sql", encoding="utf-8") as f:
    schema = f.read()

with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
    conn.execute(schema)
    tables = conn.execute("""
        SELECT table_name FROM information_schema.tables
        WHERE table_schema = 'public' ORDER BY table_name;
    """).fetchall()

print("Tables créées :", ", ".join(t[0] for t in tables))