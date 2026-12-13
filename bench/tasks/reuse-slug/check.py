from app.models import Article


def test_url_path_follows_repo_slug_rules():
    assert Article("Café  au Lait!", "").url_path() == "/posts/cafe-au-lait"
    assert Article("--Hello, World--", "").url_path() == "/posts/hello-world"
