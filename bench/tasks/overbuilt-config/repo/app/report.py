from app.config import load


def title(path):
    return load(path)["name"]
