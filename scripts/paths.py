"""Library source, input and runtime locations."""
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
SRC = ROOT / 'src'
CONTENT = ROOT / 'content'
PEOPLE = CONTENT / 'people.json'
CACHE_DIR = ROOT / 'cache'
FEED_CACHE = CACHE_DIR / 'people-updates.json'
THUMBNAILS = CACHE_DIR / 'thumbnails.json'
DIST = ROOT / 'dist'
