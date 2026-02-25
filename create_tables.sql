CREATE TABLE Recipe (
    recipe_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    subcategory TEXT NOT NULL,
    description TEXT UNIQUE NOT NULL,
    num_ingredients SMALLINT,
    num_steps SMALLINT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    -- For search optimization
    search_vector tsvector GENERATED ALWAYS AS (
      setweight(to_tsvector('english', coalesce(title, '')), 'A') ||
      setweight(to_tsvector('english', coalesce(description, '')), 'B')
    ) STORED
);

-- Creating the index for the search vector
CREATE INDEX idx_recipe_search ON Recipe USING GIN (search_vector);

CREATE TABLE Ingredient (
    ingredient_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    recipe_id BIGINT NOT NULL,
    name TEXT NOT NULL,
    CONSTRAINT fk_recipe
        FOREIGN KEY (recipe_id)
        REFERENCES Recipe (recipe_id)
        ON DELETE CASCADE
);

CREATE TABLE Direction (
    recipe_id BIGINT NOT NULL,
    contents TEXT NOT NULL,
    number SMALLINT NOT NULL,
    CONSTRAINT fk_recipe
        FOREIGN KEY (recipe_id)
        REFERENCES Recipe (recipe_id)
        ON DELETE CASCADE,
    PRIMARY KEY (recipe_id, number)
);

CREATE TABLE Cook (
    user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_name TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL
);

CREATE TABLE Log (
    user_id BIGINT NOT NULL,
    date_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    recipe_id BIGINT NOT NULL,
    CONSTRAINT fk_cook
        FOREIGN KEY (user_id)
        REFERENCES Cook (user_id)
        ON DELETE CASCADE,
    CONSTRAINT fk_recipe 
        FOREIGN KEY (recipe_id)
        REFERENCES Recipe (recipe_id)
        ON DELETE CASCADE,
    PRIMARY KEY (user_id, date_time)
);

CREATE TABLE Likes (
    user_id BIGINT NOT NULL,
    recipe_id BIGINT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_cook
        FOREIGN KEY (user_id)
        REFERENCES Cook (user_id)
        ON DELETE CASCADE,
    CONSTRAINT fk_recipe 
        FOREIGN KEY (recipe_id)
        REFERENCES Recipe (recipe_id)
        ON DELETE CASCADE,
    PRIMARY KEY (user_id, recipe_id)
);

CREATE TABLE Comment (
    comment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL,
    recipe_id BIGINT NOT NULL,
    comment TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_cook
        FOREIGN KEY (user_id)
        REFERENCES Cook (user_id)
        ON DELETE CASCADE,
    CONSTRAINT fk_recipe 
        FOREIGN KEY (recipe_id)
        REFERENCES Recipe (recipe_id)
        ON DELETE CASCADE
);

