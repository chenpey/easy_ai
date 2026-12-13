from app import db


def fetch_user(user_id):
    return db.load_user(user_id)
