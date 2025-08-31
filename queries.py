import time
import json
import redis

redis_db = redis.Redis(host="localhost", port=6379, db=0)

def load_title(movie_key):
    if isinstance(movie_key, bytes):
        movie_key = movie_key.decode()
    data = redis_db.get(movie_key)
    if data:
        try:
            movie = json.loads(data)
            return movie.get("title", "Unknown Title")
        except:
            return "Invalid JSON"
    return "Not Found"


# 1. Query movies by Director
def query_by_director(director="Christopher Nolan"):
    start = time.perf_counter()
    movie_ids = redis_db.smembers(f"director:{director}")
    titles = [load_title(mid) for mid in movie_ids]
    end = time.perf_counter()
    print(f"[Director: {director}] Found {len(titles)} movies in {end - start:.4f} seconds")

# 2. Query movies by Production Country
def query_by_country(country="United States of America"):
    start = time.perf_counter()
    movie_ids = redis_db.smembers(f"country:{country}")
    titles = [load_title(mid) for mid in movie_ids]
    end = time.perf_counter()
    print(f"[Country: {country}] Found {len(titles)} movies in {end - start:.4f} seconds")

# 3. Movies that are both Crime and Thriller
def query_crime_and_thriller():
    start = time.perf_counter()
    movie_ids = redis_db.sinter("genre:Crime", "genre:Thriller")
    titles = [load_title(mid) for mid in movie_ids]
    end = time.perf_counter()
    print(f"[Crime AND Thriller] Found {len(titles)} movies in {end - start:.4f} seconds")

# 4. Movies by Nolan after 2010
def query_nolan_after_2010():
    start = time.perf_counter()
    movies = []
    for year in range(2011, 2025):
        year_ids = redis_db.smembers(f"year:{year}")
        nolan_ids = redis_db.smembers("director:Christopher Nolan")
        common = year_ids.intersection(nolan_ids)
        for mid in common:
            movies.append(load_title(mid))
    end = time.perf_counter()
    print(f"[Nolan movies after 2010] Found {len(movies)} movies in {end - start:.4f} seconds")

# 5. Movies with both Christian Bale and Heath Ledger
def query_bale_and_ledger():
    start = time.perf_counter()
    movie_ids = redis_db.sinter("actor:Christian Bale", "actor:Heath Ledger")
    titles = [load_title(mid) for mid in movie_ids]
    end = time.perf_counter()
    print(f"[Christian Bale AND Heath Ledger] Found {len(titles)} movies in {end - start:.4f} seconds")

# 6. Top 5 highest revenue movies
def top_5_revenue():
    start = time.perf_counter()
    movie_ids = redis_db.zrevrange("top_revenue:all", 0, 4, withscores=True)
    titles = [(load_title(mid), score) for mid, score in movie_ids]
    end = time.perf_counter()
    print("Top 5 movies by Revenue:")
    for i, (title, revenue) in enumerate(titles, 1):
        print(f"{i}. {title} — Revenue: {revenue}")
    print(f"Query time: {end - start:.4f} seconds")

# 7. Top 3 movies per director
def top_movies_by_director(director="Christopher Nolan", top_n=3):
    start = time.perf_counter()
    movie_ids = redis_db.zrevrange(f"top_rated_director:{director}", 0, top_n-1, withscores=True)
    titles = [(load_title(mid), score) for mid, score in movie_ids]
    end = time.perf_counter()
    print(f"Top {top_n} movies by {director}:")
    for i, (title, rating) in enumerate(titles, 1):
        print(f"{i}. {title} — Rating: {rating}")
    print(f"Query time: {end - start:.4f} seconds")

# 8. Average rating per year
def avg_rating_per_year(year="2015"):
    start = time.perf_counter()
    ids = redis_db.smembers(f"year:{year}")
    ratings, count = 0, 0
    for mid in ids:
        movie = json.loads(redis_db.get(mid))
        if movie and movie.get("vote_average"):
            ratings += float(movie["vote_average"])
            count += 1
    avg = ratings / count if count else 0
    end = time.perf_counter()
    print(f"Average rating for movies in {year}: {avg:.2f} (calculated in {end - start:.4f} seconds)")

# 9. Count movies per Certificate
def count_movies_by_certificate(cert="PG-13"):
    start = time.perf_counter()
    count = redis_db.scard(f"certificate:{cert}")
    end = time.perf_counter()
    print(f"Movies with Certificate '{cert}': {count} (queried in {end - start:.4f} seconds)")

# 10. Top 5 most common keywords
def top_keywords(top_n=5):
    start = time.perf_counter()
    keywords = redis_db.zrevrange("keyword_count", 0, top_n-1, withscores=True)
    end = time.perf_counter()
    print(f"Top {top_n} Keywords:")
    for i, (kw, score) in enumerate(keywords, 1):
        print(f"{i}. {kw.decode()} — used in {int(score)} movies")
    print(f"Query time: {end - start:.4f} seconds")

if __name__ == "__main__":
    print("=== New Queries ===")
    query_by_director("Christopher Nolan")
    query_by_country("United States of America")
    query_crime_and_thriller()
    query_nolan_after_2010()
    query_bale_and_ledger()
    top_5_revenue()
    top_movies_by_director("Christopher Nolan", top_n=3)
    avg_rating_per_year("2015")
    count_movies_by_certificate("PG-13")
    top_keywords(5)