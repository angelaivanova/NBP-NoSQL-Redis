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

# 1. Top-rated movies (rating >= min_rating) using Redis ZSET
def top_rated_movies(min_rating=8.0, limit=20):
    start = time.perf_counter()

    # Get movies with rating >= min_rating
    movie_keys = redis_db.zrevrangebyscore("top_rated:all", "+inf", min_rating, withscores=True)
    top_movies = []

    for movie_key, rating in movie_keys:
        data = redis_db.get(movie_key)
        if not data:
            continue
        try:
            movie = json.loads(data)
            top_movies.append((
                movie.get("title", "Unknown Title"),
                float(movie.get("vote_average", 0)),
                int(movie.get("vote_count", 0)),
                movie.get("release_year", "Unknown")
            ))
        except:
            continue

    # Sort by rating DESC, vote_count DESC
    top_movies.sort(key=lambda x: (x[1], x[2]), reverse=True)
    end = time.perf_counter()

    print(f"Top-rated movies (rating >= {min_rating}):")
    for i, (title, rating, vote_count, year) in enumerate(top_movies[:limit], 1):
        print(f"{i}. {title} ({year}) — Rating: {rating}, Votes: {vote_count}")
    print(f"Query time: {end - start:.4f} seconds")



# 2. Movies with large budgets (> 100 million) using Redis ZSET 'profit:all'
def movies_with_large_budgets(min_budget=100_000_000, limit=10):
    start = time.perf_counter()

    # Get movies with profit (revenue-budget) in descending order
    all_movies = redis_db.zrevrange("profit:all", 0, -1, withscores=False)
    results = []

    for movie_key in all_movies:
        data = redis_db.get(movie_key)
        if not data:
            continue
        try:
            movie = json.loads(data)
            budget = float(movie.get("budget", 0))
            revenue = float(movie.get("revenue", 0))
            if budget > min_budget:
                profit = revenue - budget
                results.append({
                    "title": movie.get("title", "Unknown Title"),
                    "budget": budget,
                    "revenue": revenue,
                    "profit": profit
                })
        except:
            continue
        if len(results) >= limit:
            break

    end = time.perf_counter()
    print(f"Top {limit} movies with budget > {min_budget}:")
    for i, movie in enumerate(results, 1):
        print(f"{i}. {movie['title']} — Budget: {movie['budget']}, Revenue: {movie['revenue']}, Profit: {movie['profit']}")
    print(f"Query time: {end - start:.4f} seconds")

# 3. Query movies by Production Country
def query_by_country(country="United States of America"):
    start = time.perf_counter()
    movie_ids = redis_db.smembers(f"country:{country}")
    titles = [load_title(mid) for mid in movie_ids]
    end = time.perf_counter()
    print(f"[Country: {country}] Found {len(titles)} movies in {end - start:.4f} seconds")

# 4. Movies with runtime categories and profitability
def movies_with_runtime_and_profitability(limit=25):
    start = time.perf_counter()
    results = []

    # Scan all movies
    cursor = 0
    while True:
        cursor, keys = redis_db.scan(cursor=cursor, match="movie:*", count=1000)
        for key in keys:
            movie_data = redis_db.get(key)
            if not movie_data:
                continue
            try:
                movie = json.loads(movie_data)
                budget = float(movie.get("budget", 0))
                revenue = float(movie.get("revenue", 0))
                runtime = movie.get("runtime")
                title = movie.get("title", "Unknown Title")
                runtime_category = movie.get("runtime_category", "Unknown")

                if budget <= 0 or revenue <= 0:
                    continue

                # Calculate profitability
                if revenue > 2 * budget:
                    profitability = "highly_profitable"
                elif revenue > budget:
                    profitability = "profitable"
                else:
                    profitability = "not_profitable"

                results.append({
                    "title": title,
                    "runtime": runtime,
                    "budget": budget,
                    "revenue": revenue,
                    "runtime_category": runtime_category,
                    "profitability": profitability,
                    "profit": revenue - budget
                })
            except:
                continue

        if cursor == 0:
            break

    # Sort by profit descending
    results.sort(key=lambda x: x["profit"], reverse=True)
    end = time.perf_counter()

    print(f"Top {limit} movies by profitability:")
    for i, movie in enumerate(results[:limit], 1):
        print(f"{i}. {movie['title']} — Runtime: {movie['runtime']}, "
              f"Budget: {movie['budget']}, Revenue: {movie['revenue']}, "
              f"Runtime Category: {movie['runtime_category']}, "
              f"Profitability: {movie['profitability']}, Profit: {movie['profit']}")
    print(f"Query time: {end - start:.4f} seconds")


# 5. Movies by Nolan after 2010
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


# 6. Count movies per Certificate
def count_movies_by_certificate(cert="PG-13"):
    start = time.perf_counter()
    count = redis_db.scard(f"certificate:{cert}")
    end = time.perf_counter()
    print(f"Movies with Certificate '{cert}': {count} (queried in {end - start:.4f} seconds)")

# 7. Detailed yearly report with aggregations
def yearly_report(start=2010, end=2023):
    start1 = time.perf_counter()
    results = {}
    for year in range(start, end + 1):
        movie_ids = redis_db.smembers(f"year:{year}")
        total, rating_sum, budget_sum, revenue_sum, runtime_sum, profit_sum = 0, 0, 0, 0, 0, 0
        high_rated = 0

        for mid in movie_ids:
            movie = json.loads(redis_db.get(mid))
            if not movie:
                continue
            budget, revenue, rating, runtime = movie.get("budget", 0), movie.get("revenue", 0), movie.get("vote_average", 0), movie.get("runtime", 0)
            if budget > 0 and revenue > 0:
                total += 1
                rating_sum += rating
                budget_sum += budget
                revenue_sum += revenue
                runtime_sum += runtime
                profit_sum += (revenue - budget)
                if rating > 7.0:
                    high_rated += 1

        if total > 0:
            results[year] = {
                "total_movies": total,
                "avg_rating": rating_sum / total,
                "avg_budget": budget_sum / total,
                "avg_revenue": revenue_sum / total,
                "total_revenue": revenue_sum,
                "avg_runtime": runtime_sum / total,
                "high_rated_movies": high_rated,
                "avg_profit": profit_sum / total
            }
    end1 = time.perf_counter()
    print(results)
    print(f"Query time: {end1 - start1:.4f} seconds")

# 8. Top 5 most common keywords
def top_keywords(top_n=5):
    start = time.perf_counter()
    keywords = redis_db.zrevrange("keyword_count", 0, top_n-1, withscores=True)
    end = time.perf_counter()
    print(f"Top {top_n} Keywords:")
    for i, (kw, score) in enumerate(keywords, 1):
        print(f"{i}. {kw.decode()} — used in {int(score)} movies")
    print(f"Query time: {end - start:.4f} seconds")

# 9. Average rating per year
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

# # 1. Query movies by Director (former)
# def query_by_director(director="Christopher Nolan"):
#     start = time.perf_counter()
#     movie_ids = redis_db.smembers(f"director:{director}")
#     titles = [load_title(mid) for mid in movie_ids]
#     end = time.perf_counter()
#     print(f"[Director: {director}] Found {len(titles)} movies in {end - start:.4f} seconds")
# # 3. Movies that are both Crime and Thriller (former)
# def query_crime_and_thriller():
#     start = time.perf_counter()
#     movie_ids = redis_db.sinter("genre:Crime", "genre:Thriller")
#     titles = [load_title(mid) for mid in movie_ids]
#     end = time.perf_counter()
#     print(f"[Crime AND Thriller] Found {len(titles)} movies in {end - start:.4f} seconds")
# # 5. Movies with both Christian Bale and Heath Ledger (former)
# def query_bale_and_ledger():
#     start = time.perf_counter()
#     movie_ids = redis_db.sinter("actor:Christian Bale", "actor:Heath Ledger")
#     titles = [load_title(mid) for mid in movie_ids]
#     end = time.perf_counter()
#     print(f"[Christian Bale AND Heath Ledger] Found {len(titles)} movies in {end - start:.4f} seconds")
#
# # 6. Top 5 highest revenue movies (former)
# def top_5_revenue():
#     start = time.perf_counter()
#     movie_ids = redis_db.zrevrange("top_revenue:all", 0, 4, withscores=True)
#     titles = [(load_title(mid), score) for mid, score in movie_ids]
#     end = time.perf_counter()
#     print("Top 5 movies by Revenue:")
#     for i, (title, revenue) in enumerate(titles, 1):
#         print(f"{i}. {title} — Revenue: {revenue}")
#     print(f"Query time: {end - start:.4f} seconds")
#
# # 7. Top 3 movies per director (former)
# def top_movies_by_director(director="Christopher Nolan", top_n=3):
#     start = time.perf_counter()
#     movie_ids = redis_db.zrevrange(f"top_rated_director:{director}", 0, top_n-1, withscores=True)
#     titles = [(load_title(mid), score) for mid, score in movie_ids]
#     end = time.perf_counter()
#     print(f"Top {top_n} movies by {director}:")
#     for i, (title, rating) in enumerate(titles, 1):
#         print(f"{i}. {title} — Rating: {rating}")
#     print(f"Query time: {end - start:.4f} seconds")

if __name__ == "__main__":
    print("=== Queries ===")
    top_rated_movies(8,20)
    movies_with_large_budgets(min_budget=100_000_000, limit=10)
    query_by_country("United States of America")


    movies_with_runtime_and_profitability(limit=25)
    query_nolan_after_2010()
    count_movies_by_certificate("PG-13")


    yearly_report()
    top_keywords(5)
    avg_rating_per_year("2015")

    #query_by_director("Christopher Nolan")
    #query_crime_and_thriller()
    #query_bale_and_ledger()
    #top_5_revenue()
    #top_movies_by_director("Christopher Nolan", top_n=3)





