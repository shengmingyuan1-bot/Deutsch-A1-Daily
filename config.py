"""Public technical-preview configuration, isolated from the personal edition."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# This edition deliberately has no LAN/public bind configuration.
HOST = '127.0.0.1'
PORT = os.environ.get('A1_DAILY_PUBLIC_PORT', '8766')
CONTENT_PACK_ID = 'public-demo-library-20261201'


def configured_path(name, default):
    value = Path(os.environ.get(name, str(default))).expanduser()
    return value if value.is_absolute() else ROOT / value


DB_PATH = configured_path('A1_DAILY_PUBLIC_DB_PATH', ROOT / 'data' / 'public-study.db')
AUDIO_CACHE = configured_path('A1_DAILY_PUBLIC_AUDIO_CACHE', ROOT / 'audio_cache')
