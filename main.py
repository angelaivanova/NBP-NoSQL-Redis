import pandas as pd
import redis
import json

#loading dataset
df = pd.read_csv("IMDB TMDB Movie Metadata Big Dataset (1M).csv", low_memory=False, nrows=5000)

df = df.dropna(subset=["id", "title"])

redis_db = redis.Redis(host='localhost', port=6379, db=0)

for _, row in df.iterrows():
    key = f"movie:{int(row['id'])}"
    value = json.dumps(row.dropna().to_dict())
    redis_db.set(key, value)


print("Data loaded into Redis.")