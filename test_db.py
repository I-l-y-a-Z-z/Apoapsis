import sqlite3

conn = sqlite3.connect('data/apoapsis.db')
cursor = conn.cursor()
cursor.execute("PRAGMA table_info(articles)")
for row in cursor.fetchall():
    print(row)
