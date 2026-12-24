from pathlib import Path
import os
from dotenv import load_dotenv
load_dotenv()
ROOT = Path(__file__).resolve().parents[1]
DATASET_PATH = ROOT / os.getenv("DATASET_PATH", "Vita_Dream_Creative_Test_Dataset_final.xlsx")
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./pipeline.db")
DB_PATH = Path(DATABASE_URL.removeprefix("sqlite:///"))
if not DB_PATH.is_absolute(): DB_PATH = ROOT / DB_PATH
VISION_PROVIDER = os.getenv("VISION_PROVIDER", "").strip().lower()
VISION_API_KEY = os.getenv("VISION_API_KEY", "")
VISION_MODEL = os.getenv("VISION_MODEL", "")
CORRECTION_PROVIDER = os.getenv("CORRECTION_PROVIDER", "chatgpt_handoff")
MAX_CORRECTION_ATTEMPTS = int(os.getenv("MAX_CORRECTION_ATTEMPTS", "3"))
