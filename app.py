import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from flask import Flask, render_template, request, redirect, url_for, session
from flask_caching import Cache
from recommender import recommend, new_df, movies
from database import users, favorites, watch_later, watch_history
from datetime import datetime
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import requests
import time

app = Flask(__name__)

# Flask configuration
app.secret_key = os.getenv("SECRET_KEY")

if not app.secret_key:
    raise ValueError("SECRET_KEY is missing from .env")

# Cache configuration
cache = Cache(app, config={
    "CACHE_TYPE": "SimpleCache",
    "CACHE_DEFAULT_TIMEOUT": 300
})

# Upload configuration
UPLOAD_FOLDER = "static/uploads"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# TMDB configuration
TMDB_API_KEY = os.getenv("TMDB_API_KEY")
TMDB_BASE_URL = os.getenv("TMDB_BASE_URL", "https://api.themoviedb.org/3")
TMDB_IMAGE_URL = os.getenv(
    "TMDB_IMAGE_URL",
    "https://image.tmdb.org/t/p/w500"
)

if not TMDB_API_KEY:
    raise ValueError("TMDB_API_KEY is missing from .env")

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

@cache.memoize(timeout=3600)
def get_movie_data(title):
    
    try:
        search_url = f"{TMDB_BASE_URL}/search/movie"

        search_response = requests.get(
            search_url,
            params={
                "api_key": TMDB_API_KEY,
                "query": title.strip(),
                "include_adult": False
            },
            timeout=10
        ).json()

        results = search_response.get("results", [])

        if not results:
            raise Exception("Movie not found")

        movie_id = results[0]["id"]

        details_url = f"{TMDB_BASE_URL}/movie/{movie_id}"

        details = requests.get(
            details_url,
            params={
                "api_key": TMDB_API_KEY,
                "append_to_response": "credits,videos"
            },
            timeout=10
        ).json()

        credits = details.get("credits", {})
        cast_list = credits.get("cast", [])[:12]
        crew_list = credits.get("crew", [])
        director = "Not Available"

        for crew in credits.get("crew", []):
            if crew.get("job") == "Director":
                director = crew.get("name")
                break

        trailer = ""

        for video in details.get("videos", {}).get("results", []):
            if video.get("site") == "YouTube" and video.get("type") == "Trailer":
                trailer = "https://www.youtube.com/watch?v=" + video.get("key")
                break

        poster_path = details.get("poster_path")
        backdrop_path = details.get("backdrop_path")

        certification = "Not Rated"

        try:
            release_response = requests.get(
                f"{TMDB_BASE_URL}/movie/{movie_id}/release_dates",
                params={"api_key": TMDB_API_KEY},
                timeout=10
            ).json()

            for country in release_response.get("results", []):
                if country.get("iso_3166_1") == "IN":
                    for release in country.get("release_dates", []):
                        cert = release.get("certification")

                        if cert:
                            certification = cert
                            break
                    break

        except:
            pass

        runtime_minutes = details.get("runtime") or 0

        if runtime_minutes:
            hours = runtime_minutes // 60
            minutes = runtime_minutes % 60
            runtime_text = f"{hours} hr {minutes} min"
        else:
            runtime_text = "Not Available"

        top_cast = []

        for actor in cast_list:
            top_cast.append({
                "name": actor.get("name"),
                "character": actor.get("character"),
                "profile": (
                    TMDB_IMAGE_URL + actor.get("profile_path")
                    if actor.get("profile_path")
                    else "https://dummyimage.com/150x150/333/ffffff&text=No+Photo"
                )
            })


        important_jobs = [
            "Director",
            "Writer",
            "Screenplay",
            "Producer",
            "Original Music Composer",
            "Director of Photography"
        ]

        top_crew = []

        for member in crew_list:
            if member.get("job") in important_jobs:
                top_crew.append({
                    "name": member.get("name"),
                    "job": member.get("job"),
                    "profile": (
                        TMDB_IMAGE_URL + member.get("profile_path")
                        if member.get("profile_path")
                        else "https://dummyimage.com/150x150/333/ffffff&text=No+Photo"
                    )
                })

        top_crew = top_crew[:10]


        writers = []

        for member in crew_list:
            if member.get("job") in ["Writer", "Screenplay"]:
                writers.append(member.get("name"))

        writers = list(dict.fromkeys(writers))


        music_director = ""

        for member in crew_list:
            if member.get("job") == "Original Music Composer":
                music_director = member.get("name")
                break


        main_actor = cast_list[0].get("name") if len(cast_list) > 0 else ""
        main_actress = cast_list[1].get("name") if len(cast_list) > 1 else ""
        villain = cast_list[2].get("name") if len(cast_list) > 2 else ""


        budget = details.get("budget") or 0
        revenue = details.get("revenue") or 0

        budget_text = f"${budget:,}" if budget else ""
        revenue_text = f"${revenue:,}" if revenue else ""

        data = {
            "id": movie_id,
            "title": details.get("title", title),

            "poster": (
                TMDB_IMAGE_URL + poster_path
                if poster_path
                else "https://dummyimage.com/300x450/222/ffffff&text=No+Poster"
            ),

            "backdrop": (
                "https://image.tmdb.org/t/p/original" + backdrop_path
                if backdrop_path
                else ""
            ),

            "rating": round(details.get("vote_average", 0), 1),

            "genre": ", ".join([
                genre["name"] for genre in details.get("genres", [])
            ]) or "Movie",

            "year": details.get("release_date", "")[:4],

            "release_date": details.get("release_date") or "Not Available",

            "runtime": runtime_text,

            "language": details.get("original_language", "").upper() or "Not Available",

            "certificate": certification,

            "overview": details.get("overview") or "Movie details are not available.",

            "director": director,

            "top_cast": top_cast,
            "top_crew": top_crew,

            "cast": ", ".join([
                actor.get("name", "")
                for actor in cast_list
            ]) or "Not Available",

            "trailer": trailer,

            "runtime_minutes": runtime_minutes,

            "country": ", ".join([
                c["name"] for c in details.get("production_countries", [])
            ]) or "Not Available",

            "companies": ", ".join([
                c["name"] for c in details.get("production_companies", [])[:3]
            ]) or "Not Available",

            "adult": details.get("adult", False),

            "popularity": details.get("popularity", 0),

            "vote_count": details.get("vote_count", 0),
            "tagline": details.get("tagline") or "",
            "budget": budget_text,
            "revenue": revenue_text,
            "worldwide_collection": revenue_text,

            "top_cast": top_cast,
            "top_crew": top_crew,

            "main_actor": main_actor,
            "main_actress": main_actress,
            "villain": villain,
            "writers": " • ".join(writers),
            "music_director": music_director,
        }

        return data

    except Exception as e:
        print("TMDB ERROR:", e)

        return {
            "title": title,
            "poster": "https://dummyimage.com/300x450/222/ffffff&text=No+Poster",
            "backdrop": "",
            "rating": "N/A",
            "genre": "Movie",
            "year": "",
            "release_date": "Not Available",
            "runtime": "Not Available",
            "runtime_minutes": 0,
            "language": "Not Available",
            "certificate": "Not Rated",
            "overview": "Movie details are not available.",
            "director": "Not Available",
            "cast": "Not Available",
            "trailer": "",
            "country": "Not Available",
            "companies": "Not Available",
            "adult": False,
            "popularity": 0,
            "vote_count": 0
        }
    
def make_cards(title_list):
    return [get_movie_data(title) for title in title_list]


def genre_movies(keyword, limit=20):
    matched = new_df[
        new_df["tags"].str.contains(keyword, case=False, na=False)
    ]["title"].head(limit).tolist()

    return make_cards(matched)


@app.route("/", methods=["GET", "POST"])
def home():

    recommendations = []

    if request.method == "POST":

        if "user" not in session:
            return redirect(url_for("login"))

        movie = request.form.get("movie")

        if movie:
            recommendations = recommend(movie)

            for i in recommendations:
                data = get_movie_data(i["title"])
                i.update(data)

    home_sections = {}

    if "user" in session:
        user_data = users.find_one({"email": session["user"]})

        if user_data:
            selected_genres = user_data.get("genres", [])

            for genre in selected_genres[:4]:
                home_sections[f"Recommended {genre} Movies For You"] = genre_movies(genre)

    home_sections.update({
        "Newly Added": make_cards(new_df["title"].head(20).tolist()),
        "Comedy Movies": genre_movies("Comedy"),
        "Thriller Movies": genre_movies("Thriller"),
        "Popular Movies": make_cards([
            "The Dark Knight",
            "Avatar",
            "Titanic",
            "Jurassic World",
            "The Avengers",
            "Forrest Gump",
            "Inception",
            "Interstellar",
            "Gladiator",
            "The Prestige"
        ]),
        "Classic Dramas": genre_movies("Drama"),
        "Action Movies": genre_movies("Action")
    })

    user_data = None

    if "user" in session:
        user_data = users.find_one({"email": session["user"]})

    return render_template(
        "home.html",
        recommendations=recommendations,
        home_sections=home_sections,
        user=session.get("user"),
        user_data=user_data
    )

@app.route("/view-all/<section_name>")
@cache.cached(timeout=600)
def view_all_movies(section_name):

    movies = []

    if section_name.startswith("Recommended ") and " Movies For You" in section_name:
        genre = section_name.replace("Recommended ", "").replace(" Movies For You", "")
        movies = genre_movies(genre, limit=60)

    elif section_name == "Newly Added":
        movies = make_cards(new_df["title"].head(60).tolist())

    elif section_name == "Comedy Movies":
        movies = genre_movies("Comedy", limit=60)

    elif section_name == "Thriller Movies":
        movies = genre_movies("Thriller", limit=60)

    elif section_name == "Classic Dramas":
        movies = genre_movies("Drama", limit=60)

    elif section_name == "Action Movies":
        movies = genre_movies("Action", limit=60)

    elif section_name == "Popular Movies":
        movies = make_cards([
            "The Dark Knight",
            "Avatar",
            "Titanic",
            "Jurassic World",
            "The Avengers",
            "Forrest Gump",
            "Inception",
            "Interstellar",
            "Gladiator",
            "The Prestige"
        ])

    return render_template(
        "view_all.html",
        section_name=section_name,
        movies=movies
    )

@app.route("/movie/<path:title>")
def movie_detail(title):

    data = get_movie_data(title)

    similar_movies = []
    recommended_movies = []

    try:
        if data.get("id"):

            response = requests.get(
                f"{TMDB_BASE_URL}/movie/{data['id']}/similar",
                params={
                    "api_key": TMDB_API_KEY
                },
                timeout=10
            ).json()

            similar_titles = [
                movie.get("title")
                for movie in response.get("results", [])[:12]
                if movie.get("title")
            ]

            similar_movies = make_cards(similar_titles)

    except Exception as e:
        print("SIMILAR MOVIES ERROR:", e)


    try:
        first_genre = data.get("genre", "").split(",")[0].strip()

        if first_genre:

            matched_titles = new_df[
                new_df["tags"].str.contains(
                    first_genre,
                    case=False,
                    na=False
                )
            ]["title"].head(12).tolist()

            recommended_movies = make_cards(matched_titles)

    except Exception as e:
        print("RECOMMENDED MOVIES ERROR:", e)


    if "user" in session:

        existing = watch_history.find_one({
            "user": session["user"],
            "movie": title
        })

        if not existing:

            watch_history.insert_one({
                "user": session["user"],
                "movie": title,
                "watched_at":
                datetime.now().strftime("%Y-%m-%d %H:%M")
            })

    return render_template(
        "movie_detail.html",
        movie=data,
        similar_movies=similar_movies,
        recommended_movies=recommended_movies
    )

@app.route("/favorite/<path:title>")
def add_favorite(title):

    if "user" not in session:
        return redirect(url_for("login"))

    existing = favorites.find_one({
        "user": session["user"],
        "movie": title
    })

    if not existing:
        favorites.insert_one({
            "user": session["user"],
            "movie": title
        })

    return redirect(url_for("movie_detail", title=title))


@app.route("/watchlater/<path:title>")
def add_watch(title):

    if "user" not in session:
        return redirect(url_for("login"))

    existing = watch_later.find_one({
        "user": session["user"],
        "movie": title
    })

    if not existing:
        watch_later.insert_one({
            "user": session["user"],
            "movie": title
        })

    return redirect(url_for("movie_detail", title=title))


@app.route("/login", methods=["GET", "POST"])
def login():

    login_error = None
    register_error = None

    if request.method == "POST":

        identifier = request.form["identifier"]
        password = request.form["password"]

        user = users.find_one({
            "$or": [
                {"email": identifier},
                {"user_id": identifier},
                {"phone": identifier}
            ]
        })

        if user:
            stored_password = user.get("password", "")

            if check_password_hash(stored_password, password):
                session["user"] = user["email"]
                return redirect(url_for("home"))

            # Temporary support for old plain-text users
            if stored_password == password:
                users.update_one(
                    {"email": user["email"]},
                    {"$set": {"password": generate_password_hash(password)}}
                )
                session["user"] = user["email"]
                return redirect(url_for("home"))

        login_error = "User not found or invalid password"

    return render_template(
        "login.html",
        login_error=login_error,
        register_error=register_error
    )


@app.route("/register", methods=["POST"])
def register():

    email = request.form["email"]
    user_id = request.form["user_id"]
    phone = request.form["phone"]

    existing = users.find_one({
        "$or": [
            {"email": email},
            {"user_id": user_id},
            {"phone": phone}
        ]
    })

    if existing:
        return render_template(
            "login.html",
            login_error=None,
            register_error="Email, User ID, or Phone Number already exists"
        )

    data = {
        "name": request.form["name"],
        "user_id": user_id,
        "email": email,
        "phone": phone,
        "password": generate_password_hash(request.form["password"]),
        "languages": [],
        "genres": [],
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M")
    }

    users.insert_one(data)

    session["pending_user"] = email

    return redirect(url_for("language_preference"))


@app.route("/language-preference", methods=["GET", "POST"])
def language_preference():

    if "pending_user" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        languages = request.form.getlist("languages")

        users.update_one(
            {"email": session["pending_user"]},
            {"$set": {"languages": languages}}
        )

        return redirect(url_for("genre_preference"))

    return render_template("language_preference.html")


@app.route("/genre-preference", methods=["GET", "POST"])
def genre_preference():

    if "pending_user" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        genres = request.form.getlist("genres")

        users.update_one(
            {"email": session["pending_user"]},
            {"$set": {"genres": genres}}
        )

        session.pop("pending_user", None)

        return redirect(url_for("login"))

    return render_template("genre_preference.html")


@app.route("/profile")
def profile():

    if "user" not in session:
        return redirect(url_for("login"))

    user_email = session["user"]

    user_data = users.find_one({"email": user_email})
    fav_movies = list(favorites.find({"user": user_email}))
    watch_movies = list(watch_later.find({"user": user_email}))
    history_movies = list(watch_history.find({"user": user_email}))

    return render_template(
        "profile.html",
        user=user_email,
        user_data=user_data,
        fav_movies=fav_movies,
        watch_movies=watch_movies,
        history_movies=history_movies
    )


@app.route("/logout")
def logout():

    session.pop("user", None)

    return redirect(url_for("home"))


@app.route("/removefavorite/<path:title>")
def remove_favorite(title):

    if "user" not in session:
        return redirect(url_for("login"))

    favorites.delete_one({
        "user": session["user"],
        "movie": title
    })

    return redirect(url_for("profile"))


@app.route("/removewatch/<path:title>")
def remove_watch(title):

    if "user" not in session:
        return redirect(url_for("login"))

    watch_later.delete_one({
        "user": session["user"],
        "movie": title
    })

    return redirect(url_for("profile"))


@app.route("/settings")
def settings():

    if "user" not in session:
        return redirect(url_for("login"))

    user_data = users.find_one({"email": session["user"]})

    return render_template(
        "settings.html",
        user_data=user_data
    )


@app.route("/help")
def help_page():

    return render_template("help.html")


@app.route("/upload-profile-photo", methods=["POST"])
def upload_profile_photo():

    if "user" not in session:
        return redirect(url_for("login"))

    photo = request.files.get("profile_photo")

    if photo and photo.filename != "" and allowed_file(photo.filename):

        ext = photo.filename.rsplit(".", 1)[1].lower()
        filename = secure_filename(
            session["user"].replace("@", "_").replace(".", "_")
            +
            "_"
            +
            str(int(time.time()))
            +
            "."
            +
            ext
        )

        filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        photo.save(filepath)

        old_user = users.find_one({"email": session["user"]})

        if old_user and old_user.get("profile_photo"):
            old_path = os.path.join(
                app.config["UPLOAD_FOLDER"],
                old_user["profile_photo"]
            )

            if os.path.exists(old_path):
                os.remove(old_path)

        users.update_one(
            {"email": session["user"]},
            {"$set": {"profile_photo": filename}}
        )

    return redirect(url_for("profile"))


@app.route("/remove-profile-photo")
def remove_profile_photo():

    if "user" not in session:
        return redirect(url_for("login"))

    user_data = users.find_one({"email": session["user"]})

    if user_data and user_data.get("profile_photo"):

        photo_path = os.path.join(
            app.config["UPLOAD_FOLDER"],
            user_data["profile_photo"]
        )

        if os.path.exists(photo_path):
            os.remove(photo_path)

        users.update_one(
            {"email": session["user"]},
            {"$unset": {"profile_photo": ""}}
        )

    return redirect(url_for("profile"))


@app.route("/search", methods=["GET", "POST"])
def search_page():

    if "user" not in session:
        return redirect(url_for("login"))

    query = ""
    search_results = []

    all_titles = list(dict.fromkeys([

        "Avatar", "Avatar: The Way of Water", "Titanic", "Inception",
        "Interstellar", "The Dark Knight", "Batman Begins",
        "The Dark Knight Rises", "The Prestige", "Oppenheimer",
        "Tenet", "Avengers: Endgame", "Avengers: Infinity War",
        "Iron Man", "Captain America: Civil War", "Thor: Ragnarok",
        "Doctor Strange", "Black Panther", "Spider-Man: No Way Home",
        "Guardians of the Galaxy", "John Wick", "John Wick: Chapter 4",
        "Gladiator", "Troy", "300", "Mad Max: Fury Road",
        "Top Gun: Maverick", "Mission Impossible Fallout",
        "Jurassic World", "The Lion King", "Frozen", "Moana",
        "Coco", "Toy Story", "Finding Nemo", "Up", "Inside Out",
        "Soul", "Shrek", "Kung Fu Panda", "Forrest Gump",
        "The Shawshank Redemption", "The Godfather", "Fight Club",
        "Pulp Fiction", "Goodfellas", "Se7en", "Whiplash",
        "Parasite", "Joker", "The Wolf of Wall Street",
        "Shutter Island", "The Revenant", "Django Unchained",
        "Dune", "Dune Part Two", "Ready Player One", "Pacific Rim",
        "Transformers", "Venom", "Deadpool", "Logan"

    ] + new_df["title"].head(100).tolist()))

    movies_list = []

    if request.method == "POST":

        query = request.form.get("query", "").strip()
        q = query.lower()

        genre_keywords = {
            "action": "Action",
            "comedy": "Comedy",
            "drama": "Drama",
            "thriller": "Thriller",
            "horror": "Horror",
            "romance": "Romance",
            "sci fi": "Science Fiction",
            "science fiction": "Science Fiction",
            "adventure": "Adventure",
            "animation": "Animation",
            "family": "Family"
        }

        language_keywords = {
            "english": "EN",
            "hindi": "HI",
            "telugu": "TE",
            "tamil": "TA",
            "malayalam": "ML",
            "kannada": "KN",
            "japanese": "JA",
            "korean": "KO"
        }

        detected_genres = [
            value for key, value in genre_keywords.items()
            if key in q
        ]

        detected_languages = [
            value for key, value in language_keywords.items()
            if key in q
        ]

        detected_years = [
            word for word in q.split()
            if word.isdigit() and len(word) == 4
        ]

        detected_rating = None

        for word in q.split():
            if word.replace("+", "").isdigit():
                num = word.replace("+", "")
                if len(num) <= 2:
                    detected_rating = num

        all_movie_cards = make_cards(all_titles[:120])

        for movie in all_movie_cards:

            title = movie.get("title", "").lower()
            genre = movie.get("genre", "").lower()
            language = movie.get("language", "").upper()
            year = movie.get("year", "")
            rating = movie.get("rating", 0)
            cast = movie.get("cast", "").lower()
            director = movie.get("director", "").lower()
            companies = movie.get("companies", "").lower()
            country = movie.get("country", "").lower()

            title_match = q in title
            genre_match = any(g.lower() in genre for g in detected_genres)
            language_match = any(l == language for l in detected_languages)
            year_match = any(y == year for y in detected_years)

            person_match = (
                q in cast or
                q in director or
                q in companies or
                q in country
            )

            rating_match = False

            if detected_rating:
                try:
                    rating_match = float(rating) >= float(detected_rating)
                except:
                    rating_match = False

            if detected_genres and not genre_match:
                continue

            if detected_languages and not language_match:
                continue

            if detected_years and not year_match:
                continue

            if detected_rating and not rating_match:
                continue

            if (
                title_match or
                genre_match or
                language_match or
                year_match or
                person_match or
                rating_match
            ):
                search_results.append(movie)

    return render_template(
        "search.html",
        query=query,
        search_results=search_results,
        movies_list=movies_list,
        all_titles=all_titles
    )

@app.route("/search-suggestions")
@cache.cached(timeout=60, query_string=True)
def search_suggestions():

    query = request.args.get("q", "").strip()

    if not query:
        return {"suggestions": []}

    try:
        response = requests.get(
            f"{TMDB_BASE_URL}/search/movie",
            params={
                "api_key": TMDB_API_KEY,
                "query": query,
                "include_adult": False
            },
            timeout=8
        ).json()

        suggestions = []

        for movie in response.get("results", [])[:8]:

            title = movie.get("title")

            if title:
                suggestions.append({
                    "title": title,
                    "year": movie.get("release_date", "")[:4],
                    "poster": (
                        TMDB_IMAGE_URL + movie.get("poster_path")
                        if movie.get("poster_path")
                        else "https://dummyimage.com/80x120/222/ffffff&text=No+Poster"
                    )
                })

        return {"suggestions": suggestions}

    except Exception as e:
        print("SUGGESTION ERROR:", e)
        return {"suggestions": []}

@app.route("/load-more-movies")
def load_more_movies():

    start = int(request.args.get("start", 0))
    limit = int(request.args.get("limit", 20))

    genre = request.args.get("genre", "")
    language = request.args.get("language", "")
    year = request.args.get("year", "")
    rating = request.args.get("rating", "")
    duration = request.args.get("duration", "")
    country = request.args.get("country", "")
    sort_by = request.args.get("sort", "")
    adult = request.args.get("adult", "")
    actor = request.args.get("actor", "")
    director = request.args.get("director", "")
    writer = request.args.get("writer", "")

    genres = [g.strip().lower() for g in genre.split(",") if g.strip()]
    languages = [l.strip().lower() for l in language.split(",") if l.strip()]
    years = [y.strip() for y in year.split(",") if y.strip()]
    countries = [c.strip().lower() for c in country.split(",") if c.strip()]

    all_titles = list(dict.fromkeys([

        "Avatar", "Avatar: The Way of Water", "Titanic", "Inception",
        "Interstellar", "The Dark Knight", "Batman Begins",
        "The Dark Knight Rises", "The Prestige", "Oppenheimer",
        "Tenet", "Avengers: Endgame", "Avengers: Infinity War",
        "Iron Man", "Captain America: Civil War", "Thor: Ragnarok",
        "Doctor Strange", "Black Panther", "Spider-Man: No Way Home",
        "Guardians of the Galaxy", "John Wick", "John Wick: Chapter 4",
        "Gladiator", "Troy", "300", "Mad Max: Fury Road",
        "Top Gun: Maverick", "Mission Impossible Fallout",
        "Jurassic World", "The Lion King", "Frozen", "Moana",
        "Coco", "Toy Story", "Finding Nemo", "Up", "Inside Out",
        "Soul", "Shrek", "Kung Fu Panda", "Forrest Gump",
        "The Shawshank Redemption", "The Godfather", "Fight Club",
        "Pulp Fiction", "Goodfellas", "Se7en", "Whiplash",
        "Parasite", "Joker", "The Wolf of Wall Street",
        "Shutter Island", "The Revenant", "Django Unchained",
        "Dune", "Dune Part Two", "Ready Player One", "Pacific Rim",
        "Transformers", "Venom", "Deadpool", "Logan"

    ] + new_df["title"].head(80).tolist()))

    has_filters = any([
    genre, language, year, rating, duration,
    country, sort_by, adult, actor, director, writer
    ])

    if not has_filters:
        next_titles = all_titles[start:start + limit]

        movies_data = make_cards(next_titles)

        return {
            "movies": movies_data,
            "next_start": start + limit,
            "has_more": start + limit < len(all_titles),
            "total": len(all_titles)
        }

    movies_data = make_cards(all_titles)

    filtered = []

    for movie in movies_data:

        movie_genre = movie.get("genre", "").lower()
        movie_language = movie.get("language", "").lower()
        movie_year = movie.get("year", "")
        movie_country = movie.get("country", "").lower()
        movie_cast = movie.get("cast", "").lower()
        movie_director = movie.get("director", "").lower()
        movie_writer = movie.get("writer", "").lower()

        if genres and not any(g in movie_genre for g in genres):
            continue

        if languages and movie_language not in languages:
            continue

        if years and movie_year not in years:
            continue

        if rating:
            try:
                if float(movie.get("rating", 0)) < float(rating):
                    continue
            except:
                continue

        runtime = movie.get("runtime_minutes", 0)

        if duration == "short" and runtime > 90:
            continue

        if duration == "medium" and not (90 <= runtime <= 150):
            continue

        if duration == "long" and runtime < 150:
            continue

        if countries and not any(c in movie_country for c in countries):
            continue

        if adult == "exclude" and movie.get("adult") == True:
            continue

        if actor and actor.lower() not in movie_cast:
            continue

        if director and director.lower() not in movie_director:
            continue

        if writer and writer.lower() not in movie_writer:
            continue

        filtered.append(movie)

    if sort_by == "top_rated":
        filtered.sort(
            key=lambda x: float(x.get("rating", 0) or 0),
            reverse=True
        )

    elif sort_by == "newest":
        filtered.sort(
            key=lambda x: x.get("year", ""),
            reverse=True
        )

    elif sort_by == "oldest":
        filtered.sort(
            key=lambda x: x.get("year", "")
        )

    elif sort_by == "trending":
        filtered.sort(
            key=lambda x: float(x.get("popularity", 0) or 0),
            reverse=True
        )

    next_movies = filtered[start:start + limit]

    return {
        "movies": next_movies,
        "next_start": start + limit,
        "has_more": start + limit < len(filtered),
        "total": len(filtered)
    }

if __name__ == "__main__":
    app.run(debug=False)