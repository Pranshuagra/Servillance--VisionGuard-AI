
import redis

try:
    r = redis.Redis(
        host="localhost",
        port=6379,
        decode_responses=True
    )

    # Connection test
    response = r.ping()

    if response:
        print("Redis connection successful!")

    # Write test
    r.set("visionguard:test", "Redis is working")

    # Read test
    value = r.get("visionguard:test")

    print("Stored value:", value)

except redis.RedisError as error:
    print("Redis connection failed!")
    print("Error:", error)
