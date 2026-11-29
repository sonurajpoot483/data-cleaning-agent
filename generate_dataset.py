
import pandas as pd
import numpy as np
from pathlib import Path

data = {
    "customer_id": [101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 101],
    "customer_name": [
        "Rahul", "Amit", "Priya", "Neha", None,
        "Vikas", "Anjali", "Rohit", "Karan", "Simran", "Rahul"
    ],
    "age": [25, 30, np.nan, 28, 35, 200, 22, 29, 31, 26, 25],
    "city": [
        "Delhi", "Mumbai", "Delhi", "Pune", "Mumbai",
        "Delhi", None, "Pune", "Delhi", "Mumbai", "Delhi"
    ],
    "sales": [5000, 7000, 4500, np.nan, 8000, 9000, 6000, 5500, 100000, 7500, 5000],
    "quantity": [2, 3, 1, 2, 4, 5, 2, 3, 2, 1, 2]
}

df = pd.DataFrame(data)

output_path = Path("data/raw/sales_dirty.csv")
output_path.parent.mkdir(parents=True, exist_ok=True)

df.to_csv(output_path, index=False)

print("Dataset created successfully!")
print(f"Location: {output_path}")
print(f"Total rows: {len(df)}")
print(f"Total columns: {len(df.columns)}")
