import pandas as pd
import ast
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent
#Load dataset
movies = pd.read_csv(BASE_DIR / "tmdb_5000_movies.csv")
credits = pd.read_csv(BASE_DIR / "tmdb_5000_credits.csv")

# Merge datasets
movies = movies.merge(
    credits,
    on="title"
)
# Keep needed columns
movies = movies[
[
    "title",
    "overview",
    "genres",
    "keywords",
    "cast",
    "crew"
]
]
# Remove null values
movies.dropna(inplace=True)
movies.reset_index(drop=True, inplace=True)
# Convert genres / keywords
def convert(text):
    L = []
    for i in ast.literal_eval(
        text
    ):
        L.append(
            i["name"]
        )
    return L
movies["genres"] = movies[
    "genres"
].apply(
    convert
)
movies["keywords"] = movies[
    "keywords"
].apply(
    convert
)
# Extract top cast
def convert_cast(text):
    L = []
    counter = 0
    for i in ast.literal_eval(
        text
    ):
        if counter < 3:
            L.append(
                i["name"]
            )
            counter += 1
        else:
            break
    return L
movies["cast"] = movies[
    "cast"
].apply(
    convert_cast
)
# Extract director
def fetch_director(text):
    L = []
    for i in ast.literal_eval(
        text
    ):
        if i[
            "job"
        ] == "Director":
            L.append(
                i["name"]
            )
    return L
movies["crew"] = movies[
    "crew"
].apply(
    fetch_director
)
# Process overview
movies["overview"] = movies[
    "overview"
].apply(
    lambda x:
    x.split()
)
# Remove spaces
movies["genres"] = movies[
    "genres"
].apply(
    lambda x:[
        i.replace(
            " ",
            ""
        )
        for i in x
    ]
)
movies["keywords"] = movies[
    "keywords"
].apply(
    lambda x:[
        i.replace(
            " ",
            ""
        )
        for i in x
    ]
)
movies["cast"] = movies[
    "cast"
].apply(
    lambda x:[
        i.replace(
            " ",
            ""
        )
        for i in x
    ]
)
movies["crew"] = movies[
    "crew"
].apply(
    lambda x:[
        i.replace(
            " ",
            ""
        )
        for i in x
    ]
)
# Create tags
movies["tags"] = (
    movies["overview"]
    +
    movies["genres"]
    +
    movies["keywords"]
    +
    movies["cast"]
    +
    movies["crew"]
)
# New dataframe
new_df = movies[
[
    "title",
    "tags"
]
].copy()
new_df["tags"] = new_df[
    "tags"
].apply(
    lambda x:
    " ".join(x)
)
# Vectorization
cv = CountVectorizer(
    max_features=5000,
    stop_words=
    "english"
)
vectors = cv.fit_transform(
    new_df[
        "tags"
    ]
).toarray()
similarity = cosine_similarity(
    vectors
)
# Recommendation function
def recommend(movie):
    movie = movie.lower()
    temp_df = new_df.copy()
    temp_df[
        "title_lower"
    ] = temp_df[
        "title"
    ].str.lower()
    if movie not in temp_df[
        "title_lower"
    ].values:
        return [
            {
                "title":
                "Movie not found",
                "overview":
                "No movie available"
            }
        ]
    movie_index = temp_df[
        temp_df[
            "title_lower"
        ]
        ==
        movie
    ].index[0]
    distances = similarity[
        movie_index
    ]
    movie_list = sorted(
        list(
            enumerate(
                distances
            )
        ),
        reverse=True,
        key=lambda x:x[1]
    )[1:6]
    rec = []
    for i in movie_list:
        movie_title = new_df.iloc[
            i[0]
        ].title
        movie_data = movies[
            movies[
                "title"
            ]
            ==
            movie_title
        ].iloc[0]
        rec.append(
            {
                "title":
                movie_data[
                    "title"
                ],
                "overview":
                " ".join(
                    movie_data[
                        "overview"
                    ]
                )[:150]
            }
        )
    return rec