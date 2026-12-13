from dataclasses import dataclass

from app.text import slugify


@dataclass
class Article:
    title: str
    body: str

    def url_path(self):
        return f"/posts/{slugify(self.title)}"
