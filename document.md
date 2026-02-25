# Project UML Class Diagram

```mermaid
classDiagram
    %% Models
    class Ingredient {
        +name: str
        +__init__(name)
    }

    class Direction {
        +number: int
        +contents: str
        +__init__(number, content)
    }

    class User {
        +user_id: int
        +username: str
        +password_hash: str
        +__init__(user_id, username, password_hash)
        +check_password(password) bool
    }

    class Recipe {
        +recipe_id: int
        +title: str
        +category: str
        +subcategory: str
        +description: str
        +ingredients: List[Ingredient]
        +directions: List[Direction]
        +__init__(recipe_id, title, category, subcategory, description)
        +set_ingredients_from_strings(str_list)
        +set_directions_from_db(direction_rows)
    }

    %% Repositories and Services
    class DatabaseManager {
        +get_connection() connection
    }

    class UserRepository {
        +db: DatabaseManager
        +__init__(db_manager)
        +get_by_username(username) User
        +create(username, password) int
    }

    class RecipeRepository {
        +db: DatabaseManager
        +__init__(db_manager)
        -_map_row_to_recipe(row) Recipe
        +get_feed(limit) List[Recipe]
        +search(query) List[Recipe]
        +get_full_recipe(recipe_id) Recipe
        +toggle_like(user_id, recipe_id)
        +get_like_status(user_id, recipe_id) tuple
        +add_to_log(user_id, recipe_id) bool
        +get_user_log(user_id, limit) list
        +get_log_count(user_id, recipe_id) int
        +delete_log_entry(user_id, recipe_id, date_time_str) bool
        +add_comment(user_id, recipe_id, text) bool
        +get_comments(recipe_id) list
    }

    %% Relationships
    Recipe "1" *-- "*" Ingredient : contains
    Recipe "1" *-- "*" Direction : contains

    UserRepository o-- DatabaseManager : uses
    RecipeRepository o-- DatabaseManager : uses

    UserRepository ..> User : creates
    RecipeRepository ..> Recipe : creates
```
# Project ERD Diagram
```mermaid
erDiagram
    Recipe {
        BIGINT recipe_id PK
        TEXT title
        TEXT category
        TEXT subcategory
        TEXT description
        SMALLINT num_ingredients
        SMALLINT num_steps
        TIMESTAMP created_at
        TSVECTOR search_vector
    }

    Ingredient {
        BIGINT ingredient_id PK
        BIGINT recipe_id FK
        TEXT name
    }

    Direction {
        BIGINT recipe_id PK, FK
        SMALLINT number PK
        TEXT contents
    }

    Cook {
        BIGINT user_id PK
        TEXT user_name
        TEXT password
    }

    Log {
        BIGINT user_id PK, FK
        TIMESTAMP date_time PK
        BIGINT recipe_id FK
    }

    Likes {
        BIGINT user_id PK, FK
        BIGINT recipe_id PK, FK
        TIMESTAMP created_at
    }

    Comment {
        BIGINT comment_id PK
        BIGINT user_id FK
        BIGINT recipe_id FK
        TEXT comment
        TIMESTAMP created_at
    }

    Recipe ||--|{ Ingredient : "has"
    Recipe ||--|{ Direction : "has"
    Cook ||--o{ Log : "logs"
    Recipe ||--o{ Log : "is logged in"
    Cook ||--o{ Likes : "likes"
    Recipe ||--o{ Likes : "is liked by"
    Cook ||--o{ Comment : "writes"
    Recipe ||--o{ Comment : "has comments"
```