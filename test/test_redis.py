import redis

try:
    r = redis.Redis(host='192.168.2.105', port=6379, db=0)
    r.ping()
    print("Connected to Redis")
except redis.ConnectionError as e:
    print(f"Could not connect to Redis: {e}")
