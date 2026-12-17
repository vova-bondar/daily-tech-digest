from digest.site import build_site


def test_build_site_renders_pages_and_newest_first_index(tmp_path):
    digests = tmp_path / "digests"
    digests.mkdir()
    (digests / "2026-12-16.md").write_text("# Дайджест за 16 декабря 2026\n", encoding="utf-8")
    (digests / "2026-12-17.md").write_text(
        "# Дайджест за 17 декабря 2026\n\n## SQL\n\n### [Статья](https://example.com)\n",
        encoding="utf-8",
    )

    days = build_site(digests, tmp_path / "site")

    assert days == ["2026-12-17", "2026-12-16"]
    page = (tmp_path / "site" / "2026-12-17.html").read_text(encoding="utf-8")
    assert "<title>Дайджест за 17 декабря 2026</title>" in page
    assert '<a href="https://example.com">Статья</a>' in page
    index = (tmp_path / "site" / "index.html").read_text(encoding="utf-8")
    assert index.index("2026-12-17") < index.index("2026-12-16")


def test_build_site_without_digests_makes_empty_index(tmp_path):
    (tmp_path / "digests").mkdir()

    assert build_site(tmp_path / "digests", tmp_path / "site") == []
    assert (tmp_path / "site" / "index.html").exists()
