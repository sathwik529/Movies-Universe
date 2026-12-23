
import pandas as pd
import ast
from pathlib import Path
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics.pairwise import cosine_similarity

BASE_DIR = Path(__file__).resolve().parent

# Load datasets
movies = pd.read_csv(BASE_DIR / "tmdb_5000_movies.csv")
credits = pd.read_csv(BASE_DIR / "tmdb_5000_credits.csv")

# Merge datasets
movies = movies.merge(credits, on="title")

# Keep required columns
movies = movies[
    ["title", "overview", "genres", "keywords", "cast", "crew"]
]

# Remove missing values
movies.dropna(inplace=True)
movies.reset_index(drop=True, inplace=True)


# Convert genres and keywords
def convert(text):
    return [
        item["name"]
        for item in ast.literal_eval(text)
    ]


movies["genres"] = movies["genres"].apply(convert)
movies["keywords"] = movies["keywords"].apply(convert)


# Extract top 3 cast members
def convert_cast(text):
    return [
        item["name"]
        for item in ast.literal_eval(text)[:3]
    ]


movies["cast"] = movies["cast"].apply(convert_cast)


# Extract director
def fetch_director(text):
    return [
        item["name"]
        for item in ast.literal_eval(text)
        if item["job"] == "Director"
    ]


movies["crew"] = movies["crew"].apply(fetch_director)


# Process overview
movies["overview"] = movies["overview"].apply(
    lambda text: text.split()
)


# Remove spaces from names
for column in ["genres", "keywords", "cast", "crew"]:
    movies[column] = movies[column].apply(
        lambda items: [item.replace(" ", "") for item in items]
    )


# Create tags
movies["tags"] = (
    movies["overview"]
    + movies["genres"]
    + movies["keywords"]
    + movies["cast"]
    + movies["crew"]
)


# Create recommendation dataframe
new_df = movies[["title", "tags"]].copy()

new_df["tags"] = new_df["tags"].apply(
    lambda items: " ".join(items)
)


# Vectorization - KEEP DATA SPARSE
cv = CountVectorizer(
    max_features=5000,
    stop_words="english"
)

vectors = cv.fit_transform(new_df["tags"])


# Precompute lowercase titles for faster searching
title_indices = {}

for index, title in enumerate(new_df["title"]):
    title_lower = title.lower()

    if title_lower not in title_indices:
        title_indices[title_lower] = index


# Recommendation function
def recommend(movie):

    movie = movie.strip().lower()

    if movie not in title_indices:
        return [
            {
                "title": "Movie not found",
                "overview": "No movie available"
            }
        ]

    movie_index = title_indices[movie]

    # Calculate similarity only for the selected movie
    distances = cosine_similarity(
        vectors[movie_index],
        vectors
    ).ravel()

    # Get top 5 similar movies, excluding selected movie
    movie_indices = sorted(
        range(len(distances)),
        key=lambda index: distances[index],
        reverse=True
    )

    movie_indices = [
        index for index in movie_indices
        if index != movie_index
    ][:5]

    recommendations = []

    for index in movie_indices:

        movie_data = movies.iloc[index]

        recommendations.append({
            "title": movie_data["title"],
            "overview": " ".join(
                movie_data["overview"]
            )[:150]
        })

    return recommendations
