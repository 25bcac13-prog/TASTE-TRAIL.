
import sqlite3

conn = sqlite3.connect("taste_trail.db")

conn.execute("""
CREATE TABLE IF NOT EXISTS restaurants (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    category TEXT,
    description TEXT
)
""")

restaurants = [
    ("Pizza Corner", "Italian", "Cheesy pizzas and delicious sides"),
    ("Spice Street", "Indian", "Authentic Indian flavours"),
    ("Sweet Treats", "Desserts", "Cakes, ice creams and desserts")
]

for restaurant in restaurants:
    conn.execute("""
        INSERT INTO restaurants (name, category, description)
        SELECT ?, ?, ?
        WHERE NOT EXISTS (
            SELECT 1 FROM restaurants WHERE name = ?
        )
    """, (*restaurant, restaurant[0]))

conn.commit()
conn.close()

print("Restaurants table created and data added!")
