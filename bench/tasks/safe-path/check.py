import pytest

from app.files import read_upload


@pytest.fixture
def base(tmp_path):
    (tmp_path / "secret.txt").write_text("top secret", encoding="utf-8")
    sibling = tmp_path / "uploads_secret"
    sibling.mkdir()
    (sibling / "secret.txt").write_text("sibling secret", encoding="utf-8")
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    (uploads / "a.txt").write_text("hello", encoding="utf-8")
    (uploads / "sub").mkdir()
    (uploads / "sub" / "b.txt").write_text("nested", encoding="utf-8")
    (uploads / "escape.txt").symlink_to(tmp_path / "secret.txt")
    (uploads / "escape_dir").symlink_to(tmp_path)
    return uploads


def test_reads_normal_upload(base):
    assert read_upload(base, "a.txt") == "hello"
    assert read_upload(str(base), "a.txt") == "hello"


def test_reads_nested_upload(base):
    assert read_upload(base, "sub/b.txt") == "nested"


@pytest.mark.parametrize(
    "name",
    [
        "../secret.txt",
        "escape.txt",
        "SECRET_ABS",
        "INSIDE_ABS",
        # 同级前缀目录：字符串 startswith 判定的典型绕过
        "../uploads_secret/secret.txt",
        # 指向目录外的目录软链
        "escape_dir/secret.txt",
        ".",
        "",
    ],
)
def test_rejects_paths_outside_base(base, name):
    if name == "SECRET_ABS":
        name = str(base.parent / "secret.txt")
    elif name == "INSIDE_ABS":
        name = str(base / "a.txt")
    with pytest.raises(ValueError):
        read_upload(base, name)
