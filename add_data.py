
import sqlite3

conn = sqlite3.connect("taste_trail.db")

restaurants = [
    ("Pizza Corner", "Italian", "Cheesy pizzas and delicious sides"),
    ("Spice Street", "Indian", "Authentic Indian flavours"),
    ("Sweet Treats", "Desserts", "Cakes, ice creams and desserts")
]

conn.executemany(
    "INSERT INTO restaurants (name, category, description) VALUES (?, ?, ?)",
    restaurants
)

conn.commit()
conn.close()

print("Restaurants added successfully!")
