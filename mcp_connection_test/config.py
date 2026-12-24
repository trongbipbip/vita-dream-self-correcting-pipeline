from dataclasses import dataclass
import os
from dotenv import load_dotenv
load_dotenv()
@dataclass(frozen=True)
class Settings:
    url: str = os.getenv('DREAM_MCP_URL', 'https://dream.vita.day/api/mcp')
    client_id: str = os.getenv('DREAM_OAUTH_CLIENT_ID', '')
    client_secret: str = os.getenv('DREAM_OAUTH_CLIENT_SECRET', '')
    timeout: float = float(os.getenv('CONNECTION_TIMEOUT', '30'))
settings = Settings()
