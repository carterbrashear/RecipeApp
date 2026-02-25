import csv
import json
import psycopg2
from psycopg2 import extras

# --- CONFIGURATION ---
DB_HOST = "localhost"
DB_NAME = "postgres"
DB_USER = "postgres"
DB_PASS = ""
CSV_FILE_PATH = "data.csv"


def process_batch(cur, rows):
    unique_rows = {}
    for row in rows:
        desc = row['description']
        if desc not in unique_rows:
            unique_rows[desc] = row

    processing_list = list(unique_rows.values())
    if not processing_list:
        return 0

    recipe_values = []
    for row in processing_list:
        recipe_values.append((
            row['recipe_title'],
            row['category'],
            row['subcategory'],
            row['description'],
            int(row['num_ingredients']),
            int(row['num_steps'])
        ))
    insert_query = """
                   INSERT INTO Recipe (title, category, subcategory, description, num_ingredients, num_steps)
                   VALUES \
                   %s
                ON CONFLICT (description) \
                   DO NOTHING
                   RETURNING recipe_id, description \
                   """

    inserted_recipes = extras.execute_values(cur, insert_query, recipe_values, fetch=True)
    
    desc_to_id = {r[1]: r[0] for r in inserted_recipes}

    ingredients_data = []
    directions_data = []

    for row in processing_list:
        desc = row['description']
        if desc in desc_to_id:
            recipe_id = desc_to_id[desc]
            title = row['recipe_title']

            try:
                ing_list = json.loads(row['ingredients'])
                for name in ing_list:
                    ingredients_data.append((recipe_id, name))
            except json.JSONDecodeError:
                print(f"Error parsing ingredients for {title}")

            try:
                dir_list = json.loads(row['directions'])
                for idx, content in enumerate(dir_list, 1):
                    directions_data.append((recipe_id, content, idx))
            except json.JSONDecodeError:
                print(f"Error parsing directions for {title}")

    if ingredients_data:
        extras.execute_values(
            cur, 
            "INSERT INTO Ingredient (recipe_id, name) VALUES %s", 
            ingredients_data
        )

    if directions_data:
        extras.execute_values(
            cur, 
            "INSERT INTO Direction (recipe_id, contents, number) VALUES %s", 
            directions_data
        )

    return len(inserted_recipes)


def import_data():
    conn = None
    cur = None
    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASS
        )
        cur = conn.cursor()
        print("Connected to database successfully.")

        with open(CSV_FILE_PATH, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)

            batch = []
            BATCH_SIZE = 1000
            total_imported = 0

            for row in reader:
                batch.append(row)
                if len(batch) >= BATCH_SIZE:
                    count = process_batch(cur, batch)
                    total_imported += count
                    print(f"Processed batch. Total imported so far: {total_imported}")
                    batch = []

            # Process remaining rows
            if batch:
                count = process_batch(cur, batch)
                total_imported += count

            conn.commit()
            print(f"Successfully imported {total_imported} recipes.")

    except Exception as e:
        print(f"An error occurred: {e}")
        if conn:
            conn.rollback()
    finally:
        if conn:
            cur.close()
            conn.close()


if __name__ == "__main__":
    import_data()
