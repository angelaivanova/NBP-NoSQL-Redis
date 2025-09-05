import redis
import json
import ast

redis_db = redis.Redis(host='localhost', port=6379, db=0)

def categorize_rating(vote_avg):
    if vote_avg >= 8:
        return "excellent"
    elif vote_avg >= 6:
        return "good"
    else:
        return "average"

def categorize_budget(budget):
    if budget >= 200_000_000:
        return "blockbuster"
    elif budget >= 100_000_000:
        return "big_budget"
    else:
        return "normal"

def categorize_runtime(runtime):
    if runtime >= 180:
        return "very_long"
    elif runtime >= 140:
        return "long"
    elif runtime >= 100:
        return "medium"
    else:
        return "short"

def aggregate_data():
    print("Cleaning up old aggregation keys...")
    for prefix in [
        "genre:", "actor:", "year:", "top_rated:", "director:",
        "country:", "certificate:", "top_revenue:", "top_rated_director:",
        "keyword_count", "roi:", "profit:", "category:"
    ]:
        for key in redis_db.scan_iter(f"{prefix}*"):
            redis_db.delete(key)
    print("Cleanup complete.")

    LIMIT = 5000  #limit
    processed = 0
    cursor = 0
    print("Starting data aggregation...")

    while True:
        cursor, keys = redis_db.scan(cursor=cursor, match="movie:*", count=1000)
        for key in keys:
            if processed >= LIMIT:
                break
            data = redis_db.get(key)
            if not data:
                continue

            try:
                movie = json.loads(data)
                movie_id = str(movie.get("id"))
                movie_key = f"movie:{movie_id}"

                vote_avg = float(movie.get("vote_average", 0) or 0)
                revenue = float(movie.get("revenue", 0) or 0)
                budget = float(movie.get("budget", 0) or 0)
                runtime = float(movie.get("runtime", 0) or 0)

                # release year
                year_raw = movie.get("release_year")
                year = None
                try:
                    if isinstance(year_raw, (int, float)):
                        year = str(int(year_raw))
                    elif isinstance(year_raw, str) and year_raw.strip().isdigit():
                        year = str(int(year_raw.strip()))
                except:
                    year = None

                # main actor
                main_cast = movie.get("Star1")

                # genres
                genres_raw = movie.get("genres_list", "[]")
                try:
                    genres = ast.literal_eval(genres_raw) if isinstance(genres_raw, str) else genres_raw
                    genres = [str(g).strip() for g in genres if g]
                except:
                    genres = []

                # director
                director = movie.get("Director")

                # countries
                countries_raw = movie.get("production_countries", "")
                countries = [c.strip() for c in str(countries_raw).split(",") if c.strip()]

                # certificate
                certificate = movie.get("Certificate")

                # keywords
                keywords_raw = movie.get("keywords", "[]")
                try:
                    keywords = ast.literal_eval(keywords_raw) if isinstance(keywords_raw, str) else keywords_raw
                    keywords = [str(k).strip() for k in keywords if k]
                except:
                    keywords = []

                if movie_id:
                    # actor aggregation
                    if main_cast and isinstance(main_cast, str):
                        actor_clean = main_cast.strip()
                        if actor_clean:
                            redis_db.sadd(f"actor:{actor_clean}", movie_key)

                    # genres
                    for genre in genres:
                        if genre:
                            redis_db.sadd(f"genre:{genre}", movie_key)
                            redis_db.zadd(f"top_rated:{genre}", {movie_key: vote_avg})
                    # Add to global top-rated ZSET
                    redis_db.zadd("top_rated:all", {movie_key: vote_avg})

                    # year
                    if year:
                        redis_db.sadd(f"year:{year}", movie_key)

                    # director
                    if director and isinstance(director, str):
                        director_clean = director.strip()
                        if director_clean:
                            redis_db.sadd(f"director:{director_clean}", movie_key)
                            redis_db.zadd(f"top_rated_director:{director_clean}", {movie_key: vote_avg})

                    # country
                    for country in countries:
                        redis_db.sadd(f"country:{country}", movie_key)

                    # certificate
                    if certificate and isinstance(certificate, str):
                        cert_clean = certificate.strip()
                        if cert_clean:
                            redis_db.sadd(f"certificate:{cert_clean}", movie_key)

                    # revenue ranking
                    redis_db.zadd("top_revenue:all", {movie_key: revenue})

                    # ROI + Profit zsets
                    if budget > 0 and revenue > 0:
                        roi = revenue / budget
                        profit = revenue - budget
                        redis_db.zadd("roi:all", {movie_key: roi})
                        redis_db.zadd("profit:all", {movie_key: profit})

                    # keyword frequency
                    for kw in keywords:
                        if kw:
                            redis_db.zincrby("keyword_count", 1, kw)

                    # category tagging
                    redis_db.sadd(f"category:rating:{categorize_rating(vote_avg)}", movie_key)
                    redis_db.sadd(f"category:budget:{categorize_budget(budget)}", movie_key)
                    redis_db.sadd(f"category:runtime:{categorize_runtime(runtime)}", movie_key)

                processed += 1
                if processed % 100 == 0:
                    print(f"Processed {processed} movies...")

            except Exception as e:
                print(f"Error processing {key.decode()}: {e}")

        if cursor == 0 or processed >= LIMIT:
            break

    print(f"Aggregation completed for {processed} movies.")


if __name__ == "__main__":
    aggregate_data()
