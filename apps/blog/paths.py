"""Library source, input and runtime locations."""
from pathlib import Path

APP = Path(__file__).resolve().parent
ROOT = APP.parents[1]
KNOWLEDGE = ROOT / 'knowledge'
PEOPLE = KNOWLEDGE / 'information-diet/people.json'
STATE = ROOT / 'state/blog'
CACHE = STATE / 'people-updates.json'
THUMBNAILS = STATE / 'thumbnails.json'
PAGE = STATE / 'index.html'
BLOG = STATE / 'blog'
