from werkzeug.security import check_password_hash

class Ingredient:
    def __init__(self, name):
        self.name = name

class Direction:
    def __init__(self, number, content):
        self.number = number
        self.contents = content 

class User:
    def __init__(self, user_id, username, password_hash):
        self.user_id = user_id
        self.username = username
        self.password_hash = password_hash

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Recipe:
    def __init__(self, recipe_id, title, category, subcategory, description):
        self.recipe_id = recipe_id
        self.title = title
        self.category = category
        self.subcategory = subcategory
        self.description = description
        self.ingredients = [] 
        self.directions = []

    def set_ingredients_from_strings(self, str_list):
        self.ingredients = [Ingredient(name) for name in str_list]

    def set_directions_from_db(self, direction_rows):
        self.directions = [Direction(row['number'], row['contents']) for row in direction_rows]
