import psycopg2
import psycopg2.extras
import os
from werkzeug.security import generate_password_hash
from models import User, Recipe
from import_data import import_data

class DatabaseManager:
    def get_connection(self):
        try:
            conn = psycopg2.connect(
                dbname="postgres",
                user="postgres",
                password="",
                host="localhost",
                port="5432"
            )
            conn.autocommit = True
            # Create tables and import data if db is fresh
            try:
                self._ensure_initialized(conn)
            except Exception as init_err:
                # If there i
                print(f"Database initialization check failed: {init_err}")
            return conn
        except psycopg2.Error as e:
            print(f"Database connection failed: {e}")
            return None

    def _ensure_initialized(self, conn):
        # Check if there are any base tables in the schema
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*)
                FROM information_schema.tables
                WHERE table_schema = 'public' AND table_type = 'BASE TABLE';
                """
            )
            table_count = cur.fetchone()[0]

        if table_count and table_count > 0:
            print("Using existing db")
            return  # Already initialized

        # Create tables from SQL file
        sql_path = os.path.join(os.path.dirname(__file__), 'create_tables.sql')
        if not os.path.exists(sql_path):
            raise FileNotFoundError(f"create_tables.sql not found at {sql_path}")

        with open(sql_path, 'r', encoding='utf-8') as f:
            sql_text = f.read()

        # Execute statements one by one (simple split on ';')
        statements = [s.strip() for s in sql_text.split(';') if s.strip()]
        with conn:
            with conn.cursor() as cur:
                for stmt in statements:
                    cur.execute(stmt)

        # After schema is created, import data using existing script
        try:
            import_data()
        except Exception as e:
            # Log but do not raise to avoid breaking the app if import fails
            print(f"Data import encountered an error: {e}")

class UserController:
    def __init__(self, db_manager):
        self.db = db_manager

    def get_by_username(self, username):
        conn = self.db.get_connection()
        if not conn: return None
        with conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute("SELECT user_id, user_name, password FROM cook WHERE user_name = %s;", (username,))
                row = cur.fetchone()
                if row:
                    return User(row['user_id'], row['user_name'], row['password'])
        return None

    def create(self, username, password):
        conn = self.db.get_connection()
        if not conn: return None
        hashed_pw = generate_password_hash(password)
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute("INSERT INTO cook(user_name, password) VALUES (%s, %s) RETURNING user_id;",
                                (username, hashed_pw))
                    return cur.fetchone()[0] # Returns ID
        except psycopg2.errors.UniqueViolation:
            return None
        except psycopg2.Error:
            return None

class RecipeController:
    def __init__(self, db_manager):
        self.db = db_manager

    def _map_row_to_recipe(self, row):
        return Recipe(
            row['recipe_id'], 
            row['title'], 
            row['category'], 
            row['subcategory'], 
            row['description']
        )

    def get_feed(self, limit=50, category=None, subcategory=None):
        conn = self.db.get_connection()
        if not conn: return []
        recipes = []
        with conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                where_clauses = []
                params = []
                if category:
                    where_clauses.append("category = %s")
                    params.append(category)
                if subcategory:
                    where_clauses.append("subcategory = %s")
                    params.append(subcategory)

                where_sql = (" WHERE " + " AND ".join(where_clauses)) if where_clauses else ""
                sql = f"""
                            SELECT recipe_id, title, category, subcategory, description
                            FROM recipe
                            {where_sql}
                            ORDER BY random()
                            LIMIT %s
                            """
                params.append(limit)
                cur.execute(sql, tuple(params))
                rows = cur.fetchall()
                for row in rows:
                    recipes.append(self._map_row_to_recipe(row))
        return recipes

    def search(self, query, category=None, subcategory=None):
        conn = self.db.get_connection()
        if not conn: return []
        recipes = []
        with conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                where_clauses = ["search_vector @@ websearch_to_tsquery('english', %s)"]
                params = [query]
                if category:
                    where_clauses.append("category = %s")
                    params.append(category)
                if subcategory:
                    where_clauses.append("subcategory = %s")
                    params.append(subcategory)

                where_sql = " AND ".join(where_clauses)
                sql = f"""
                            SELECT recipe_id, title, category, subcategory, description
                            FROM recipe
                            WHERE {where_sql}
                            ORDER BY ts_rank(search_vector, websearch_to_tsquery('english', %s)) DESC
                            LIMIT 150;
                            """
                params.append(query)
                cur.execute(sql, tuple(params))
                rows = cur.fetchall()
                for row in rows:
                    recipes.append(self._map_row_to_recipe(row))
        return recipes

    def get_categories(self):
        conn = self.db.get_connection()
        if not conn: return []
        with conn:
            with conn.cursor() as cur:
                cur.execute("SELECT DISTINCT category FROM recipe WHERE category IS NOT NULL AND category <> '' ORDER BY category;")
                rows = cur.fetchall()
                return [r[0] for r in rows]

    def get_subcategories(self, category=None):
        conn = self.db.get_connection()
        if not conn: return []
        with conn:
            with conn.cursor() as cur:
                if category:
                    cur.execute(
                        "SELECT DISTINCT subcategory FROM recipe WHERE category = %s AND subcategory IS NOT NULL AND subcategory <> '' ORDER BY subcategory;",
                        (category,)
                    )
                else:
                    cur.execute(
                        "SELECT DISTINCT subcategory FROM recipe WHERE subcategory IS NOT NULL AND subcategory <> '' ORDER BY subcategory;"
                    )
                rows = cur.fetchall()
                return [r[0] for r in rows]

    def get_full_recipe(self, recipe_id):
        conn = self.db.get_connection()
        if not conn: return None
        with conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                # 1. Fetch Recipe Info
                cur.execute("SELECT * FROM recipe WHERE recipe_id = %s", (recipe_id,))
                row = cur.fetchone()
                if not row: return None
                
                recipe = self._map_row_to_recipe(row)

                # 2. Fetch Ingredients
                cur.execute("SELECT name FROM ingredient WHERE recipe_id = %s", (recipe_id,))
                ing_rows = [r['name'] for r in cur.fetchall()]
                recipe.set_ingredients_from_strings(ing_rows)

                # 3. Fetch Directions
                cur.execute("SELECT contents, number FROM direction WHERE recipe_id = %s ORDER BY number", (recipe_id,))
                dir_rows = cur.fetchall()
                recipe.set_directions_from_db(dir_rows)

                return recipe

    def toggle_like(self, user_id, recipe_id):
        conn = self.db.get_connection()
        if not conn: return
        with conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 FROM likes WHERE user_id = %s AND recipe_id = %s", (user_id, recipe_id))
                if cur.fetchone():
                    cur.execute("DELETE FROM likes WHERE user_id = %s AND recipe_id = %s", (user_id, recipe_id))
                else:
                    cur.execute("INSERT INTO likes (user_id, recipe_id) VALUES (%s, %s)", (user_id, recipe_id))

    def get_like_status(self, user_id, recipe_id):
        conn = self.db.get_connection()
        if not conn: return False, 0
        with conn:
            with conn.cursor() as cur:
                is_liked = False
                if user_id:
                    cur.execute("SELECT 1 FROM likes WHERE user_id = %s AND recipe_id = %s", (user_id, recipe_id))
                    is_liked = cur.fetchone() is not None

                cur.execute("SELECT COUNT(*) FROM likes WHERE recipe_id = %s", (recipe_id,))
                count = cur.fetchone()[0]
                return is_liked, count

    def add_to_log(self, user_id, recipe_id):
        conn = self.db.get_connection()
        if not conn: return False
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "INSERT INTO log (user_id, recipe_id) VALUES (%s, %s)",
                        (user_id, recipe_id)
                    )
                    return True
        except psycopg2.Error:
            return False

    def get_user_log(self, user_id, limit=200):
        conn = self.db.get_connection()
        if not conn: return []
        with conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT 
                        l.date_time,
                        to_char(l.date_time, 'YYYY-MM-DD"T"HH24:MI:SS.US') AS date_time_str,
                        r.recipe_id, r.title, r.category, r.subcategory
                    FROM log l
                    JOIN recipe r ON r.recipe_id = l.recipe_id
                    WHERE l.user_id = %s
                    ORDER BY l.date_time DESC
                    LIMIT %s
                    """,
                    (user_id, limit)
                )
                return cur.fetchall()

    def get_log_count(self, user_id, recipe_id):
        conn = self.db.get_connection()
        if not conn: return 0
        with conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT COUNT(*) FROM log WHERE user_id = %s AND recipe_id = %s",
                    (user_id, recipe_id)
                )
                return cur.fetchone()[0]

    def delete_log_entry(self, user_id, recipe_id, date_time_str):
        conn = self.db.get_connection()
        if not conn: return False
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        DELETE FROM log
                        WHERE user_id = %s AND recipe_id = %s AND date_time = %s::timestamp
                        """,
                        (user_id, recipe_id, date_time_str)
                    )
                    return cur.rowcount > 0
        except psycopg2.Error:
            return False

    def add_comment(self, user_id, recipe_id, text):
        conn = self.db.get_connection()
        if not conn: return False
        try:
            with conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "INSERT INTO comment (user_id, recipe_id, comment) VALUES (%s, %s, %s)",
                        (user_id, recipe_id, text)
                    )
                    return True
        except psycopg2.Error:
            return False

    def get_comments(self, recipe_id):
        conn = self.db.get_connection()
        if not conn: return []
        with conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    """
                    SELECT c.comment, c.created_at, u.user_name AS username
                    FROM comment c
                    JOIN cook u ON u.user_id = c.user_id
                    WHERE c.recipe_id = %s
                    ORDER BY c.created_at DESC
                    """,
                    (recipe_id,)
                )
                return cur.fetchall()
