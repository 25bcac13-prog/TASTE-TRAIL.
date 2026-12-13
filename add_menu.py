import sqlite3

conn = sqlite3.connect("taste_trail.db")

restaurants = {
    "Pizza Corner": [
        ("Margherita Pizza", 199, "Pizza"),
        ("Cheese Burst Pizza", 299, "Pizza"),
        ("Garlic Bread", 129, "Sides")
    ],
    "Spice Street": [
        ("Masala Dosa", 90, "South Indian"),
        ("Paneer Butter Masala", 220, "Main Course"),
        ("Veg Biryani", 180, "Rice")
    ],
    "Sweet Treats": [
        ("Chocolate Cake", 120, "Cake"),
        ("Vanilla Ice Cream", 80, "Ice Cream"),
        ("Brownie Sundae", 150, "Dessert")
    ]
}

for restaurant_name, dishes in restaurants.items():
    row = conn.execute(
        "SELECT id FROM restaurants WHERE name = ? ORDER BY id LIMIT 1",
        (restaurant_name,)
    ).fetchone()

    if row:
        conn.executemany(
            "INSERT INTO menu (restaurant_id, dish_name, price, category) VALUES (?, ?, ?, ?)",
            [
                (row[0], name, price, category)
                for name, price, category in dishes
            ]
        )

conn.commit()
conn.close()

print("Menu items added successfully!")