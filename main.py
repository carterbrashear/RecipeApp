import os
from flask import Flask, request, session, redirect, url_for, render_template, flash, Response, make_response
from jinja2 import DictLoader

# imports for my classes
from controllers import DatabaseManager, UserController, RecipeController

# Template loader helper function
def _load_template_contents():
    mappings = {}
    base_path = "webfiles"
    
    # Defaults
    for key in ['layout', 'feed', 'recipe', 'login', 'log']:
        mappings[key] = ""

    # File mapping
    file_map = {
        'layout': 'layout_template.j2',
        'feed': 'feed_template.j2',
        'recipe': 'recipe_template.j2',
        'login': 'login_template.j2',
        'log': 'log_template.j2'
    }

    for key, fname in file_map.items():
        try:
            with open(os.path.join(base_path, fname), 'r', encoding='utf-8') as f:
                mappings[key] = f.read()
        except FileNotFoundError:
            mappings[key] = "" 

    return mappings

# Initialize flask
app = Flask(__name__, template_folder="webfiles")
app.secret_key = "only-here-for-dev-purposes"
app.jinja_env.filters['zip'] = zip

# Load web templates
template_contents = _load_template_contents()
app.jinja_loader = DictLoader(template_contents)

# Class instantiation
db_manager = DatabaseManager()
user_repo = UserController(db_manager)
recipe_repo = RecipeController(db_manager)
try:
    conn = db_manager.get_connection()
    conn.close()
    print("Database initialized successfully.")
except Exception as e:
    print(f"Database initialization failed: {e}")


# ROUTES
@app.route('/')
def index():
    return redirect(url_for('feed'))

@app.route('/feed')
def feed():
    # Filters
    category = request.args.get('category') or None
    subcategory = request.args.get('subcategory') or None

    # Normalize 'all' or empty values to None
    if category in ('', 'all'): category = None
    if subcategory in ('', 'all'): subcategory = None

    # Validate subcategory belongs to chosen category
    valid_subcategories = recipe_repo.get_subcategories(category)
    if subcategory and subcategory not in valid_subcategories:
        subcategory = None

    # Returns a list of Recipe Objects
    recipes = recipe_repo.get_feed(limit=150, category=category, subcategory=subcategory)

    # Options for dropdowns
    categories = recipe_repo.get_categories()
    subcategories = valid_subcategories

    resp = make_response(render_template('feed',
                           recipes=recipes,
                           categories=categories,
                           subcategories=subcategories,
                           selected_category=category,
                           selected_subcategory=subcategory))
    # This fixed some stale pages issues. idk why
    resp.cache_control.no_store = True
    resp.cache_control.no_cache = True
    resp.headers['Pragma'] = 'no-cache'
    return resp


@app.route('/search')
def search():
    query = request.args.get('query', '')
    if not query:
        return redirect(url_for('feed'))
    
    # Filters
    category = request.args.get('category') or None
    subcategory = request.args.get('subcategory') or None

    if category in ('', 'all'): category = None
    if subcategory in ('', 'all'): subcategory = None

    valid_subcategories = recipe_repo.get_subcategories(category)
    if subcategory and subcategory not in valid_subcategories:
        subcategory = None

    # Returns a list of Recipe Objects
    recipes = recipe_repo.search(query, category=category, subcategory=subcategory)

    # Options for dropdowns
    categories = recipe_repo.get_categories()
    subcategories = valid_subcategories

    resp = make_response(render_template('feed',
                           recipes=recipes,
                           search_query=query,
                           categories=categories,
                           subcategories=subcategories,
                           selected_category=category,
                           selected_subcategory=subcategory))
    resp.cache_control.no_store = True
    resp.cache_control.no_cache = True
    resp.headers['Pragma'] = 'no-cache'
    return resp


@app.route('/recipe/<int:recipe_id>')
def recipe_page(recipe_id):
    recipe = recipe_repo.get_full_recipe(recipe_id)
    
    if not recipe:
        return "Recipe not found", 404

    user_id = session.get('user_id')
    is_liked, like_count = recipe_repo.get_like_status(user_id, recipe_id)
    log_count = 0
    if user_id:
        log_count = recipe_repo.get_log_count(user_id, recipe_id)
    comments = recipe_repo.get_comments(recipe_id)

    return render_template('recipe',
                           recipe=recipe,
                           ingredients=recipe.ingredients,
                           directions=recipe.directions,
                           is_liked=is_liked,
                           like_count=like_count,
                           log_count=log_count,
                           comments=comments)


@app.route('/login', methods=['GET', 'POST'])
def login_page():
    if request.method == 'POST':
        action = request.form.get('action')
        username = request.form.get('username')
        password = request.form.get('password')

        if action == 'register':
            # Create user via Repository
            user_id = user_repo.create(username, password)
            if user_id:
                session['user_id'] = user_id
                session['username'] = username
                flash('Account created! You are logged in.')
                return redirect(url_for('feed'))
            else:
                flash('Username already exists or error occurred.')

        elif action == 'login':
            # Fetch User Object
            user = user_repo.get_by_username(username)
            
            # Check password using the User Model's method
            if user and user.check_password(password):
                session['user_id'] = user.user_id
                session['username'] = user.username
                flash('Login successful!')
                return redirect(url_for('feed'))
            else:
                flash('Invalid username or password.')

    return render_template('login')


@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.')
    return redirect(url_for('feed'))


@app.route('/like/<int:recipe_id>', methods=['POST'])
def like(recipe_id):
    if 'user_id' not in session:
        flash("Please login to like recipes.")
        return redirect(url_for('login_page'))

    recipe_repo.toggle_like(session['user_id'], recipe_id)
    return redirect(url_for('recipe_page', recipe_id=recipe_id))


@app.route('/comment/<int:recipe_id>', methods=['POST'])
def add_comment(recipe_id):
    if 'user_id' not in session:
        flash("Please login to comment.")
        return redirect(url_for('login_page'))

    text = request.form.get('comment', '').strip()
    if not text:
        flash('Comment cannot be empty.')
        return redirect(url_for('recipe_page', recipe_id=recipe_id))

    # Make sure comment isn't unreasonably long
    if len(text) > 2000:
        flash('Comment is too long (max 2000 characters).')
        return redirect(url_for('recipe_page', recipe_id=recipe_id))

    ok = recipe_repo.add_comment(session['user_id'], recipe_id, text)
    if not ok:
        flash('Failed to add comment. Please try again later.')
    else:
        flash('Comment posted!')
    return redirect(url_for('recipe_page', recipe_id=recipe_id))


@app.route('/log/<int:recipe_id>', methods=['POST'])
def add_to_log(recipe_id):
    if 'user_id' not in session:
        flash("Please login to log recipes.")
        return redirect(url_for('login_page'))

    ok = recipe_repo.add_to_log(session['user_id'], recipe_id)
    if ok:
        flash('Recipe added to your log!')
    else:
        flash('Failed to add recipe to your log. Please try again later.')
    return redirect(url_for('recipe_page', recipe_id=recipe_id))


@app.route('/my-log')
def my_log():
    if 'user_id' not in session:
        flash('Please login to view your log.')
        return redirect(url_for('login_page'))

    entries = recipe_repo.get_user_log(session['user_id'])
    return render_template('log', entries=entries)


@app.route('/log/<int:recipe_id>/delete', methods=['POST'])
def delete_log_entry(recipe_id):
    if 'user_id' not in session:
        flash('Please login to modify your log.')
        return redirect(url_for('login_page'))

    date_time_str = request.form.get('date_time_str')
    if not date_time_str:
        flash('Missing log entry identifier.')
        return redirect(url_for('my_log'))

    ok = recipe_repo.delete_log_entry(session['user_id'], recipe_id, date_time_str)
    if ok:
        flash('Log entry removed.')
    else:
        flash('Failed to remove log entry. Please try again later.')
    return redirect(url_for('my_log'))


@app.route("/style.css")
def style():
    file_path = "webfiles/style.css"
    try:
        with open(file_path, "r") as file:
            content = file.read()
            return Response(content, mimetype="text/css")
    except FileNotFoundError:
        return "", 404


if __name__ == '__main__':
    app.run(debug=True, host="0.0.0.0")
