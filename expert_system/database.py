import sqlite3
import os

DB_NAME = "expert_system.db"

def get_connection():
    return sqlite3.connect(DB_NAME)

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    
    # Enable foreign keys
    cursor.execute("PRAGMA foreign_keys = ON;")
    
    # Rules table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS rules (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        raw_text TEXT NOT NULL,
        priority INTEGER DEFAULT 0,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    # Premises table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS premises (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        rule_id INTEGER,
        premise TEXT NOT NULL,
        connector TEXT DEFAULT 'AND',
        FOREIGN KEY (rule_id) REFERENCES rules (id) ON DELETE CASCADE
    )
    """)
    
    # Conclusions table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS conclusions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        rule_id INTEGER UNIQUE,
        conclusion TEXT NOT NULL,
        confidence REAL DEFAULT 1.0,
        FOREIGN KEY (rule_id) REFERENCES rules (id) ON DELETE CASCADE
    )
    """)
    
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("Database initialized successfully.")
