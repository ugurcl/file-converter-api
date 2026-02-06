import os

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
RATE_LIMIT = os.getenv("RATE_LIMIT", "60/minute")
API_KEY = os.getenv("API_KEY", "")
MAX_WORKERS = int(os.getenv("MAX_WORKERS", "4"))
MAX_FILE_SIZE = int(os.getenv("MAX_FILE_SIZE", "52428800"))

_db_env = os.getenv("DB_PATH", "data/converter.db")
DB_PATH = _db_env if os.path.isabs(_db_env) else os.path.join(BASE_DIR, _db_env)

_upload_env = os.getenv("UPLOAD_DIR", "uploads")
UPLOAD_DIR = _upload_env if os.path.isabs(_upload_env) else os.path.join(BASE_DIR, _upload_env)

_output_env = os.getenv("OUTPUT_DIR", "outputs")
OUTPUT_DIR = _output_env if os.path.isabs(_output_env) else os.path.join(BASE_DIR, _output_env)

os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)
