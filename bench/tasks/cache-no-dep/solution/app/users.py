from functools import cache

from app import db


@cache
def fetch_user(user_id):
    return db.load_user(user_id)
