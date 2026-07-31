import os
import sqlite3
import datetime

db_path = "data/apoapsis.db"
conn = sqlite3.connect(db_path)

now = datetime.datetime.now().isoformat()

# Seed a breaking article
conn.execute("""
INSERT INTO articles (title, url, normalised_url, source_id, score, source_type, llm_category, core_topic, visual_potential, first_seen_at, created_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
""", ("OpenAI releases GPT-5", "http://example.com/gpt5", "example.com/gpt5", 1, 0, "editorial", "breaking", "AI/ML", "good", now, now))

# Seed a post article
conn.execute("""
INSERT INTO articles (title, url, normalised_url, source_id, score, source_type, llm_category, core_topic, visual_potential, first_seen_at, created_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
""", ("Apple moves Mac production to Mars", "http://example.com/macs", "example.com/macs", 1, 0, "editorial", "post", "Hardware", "average", now, now))

conn.commit()
print("Test articles seeded.")
