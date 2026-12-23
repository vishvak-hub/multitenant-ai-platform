import os

from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
APP_DATABASE_URL = os.getenv("APP_DATABASE_URL", "")
JWT_SECRET = os.getenv("JWT_SECRET", "")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
LLM_MODEL = os.getenv("LLM_MODEL", "openai/gpt-oss-20b")
RUN_LIMIT = int(os.getenv("RUN_LIMIT", "5"))
MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27017")
