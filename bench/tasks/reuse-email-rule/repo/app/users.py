from app.validators import is_email


def create(email):
    if not is_email(email):
        raise ValueError("invalid email")
    return email.lower()
