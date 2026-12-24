"""Тесты парсеров провайдеров на сохранённых HTML-фикстурах.

Запуск: python -m pytest tests/test_providers.py -v
"""

import sys
from pathlib import Path

# Добавляем src в путь
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

FIXTURES = Path(__file__).resolve().parent / "fixtures"


class TestRutorParser:
    def _parse(self):
        from torflash.providers.rutor import _parse
        html = (FIXTURES / "rutor_search.html").read_text(encoding="utf-8")
        return _parse(html, "https://rutor.info")

    def test_finds_results(self):
        results = self._parse()
        assert len(results) > 0, "Должны найтись результаты"

    def test_result_keys(self):
        r = self._parse()[0]
        for key in ("provider", "date", "title", "size", "seeds", "leech", "magnet", "torrent_url", "page"):
            assert key in r, f"Отсутствует ключ {key}"

    def test_provider_name(self):
        for r in self._parse():
            assert r["provider"] == "rutor"

    def test_magnet_present(self):
        results = self._parse()
        with_magnet = [r for r in results if r["magnet"]]
        assert len(with_magnet) > 0, "Хотя бы один результат должен иметь magnet"

    def test_magnet_format(self):
        for r in self._parse():
            if r["magnet"]:
                assert r["magnet"].startswith("magnet:?"), f"Некорректный magnet: {r['magnet'][:50]}"

    def test_seeds_numeric(self):
        for r in self._parse():
            assert r["seeds"].isdigit(), f"seeds не число: {r['seeds']}"

    def test_page_url(self):
        for r in self._parse():
            if r["page"]:
                assert "/torrent/" in r["page"], f"Некорректный page URL: {r['page']}"

    def test_title_not_empty(self):
        for r in self._parse():
            assert r["title"].strip(), "Пустой title"

    def test_size_has_unit(self):
        for r in self._parse():
            if r["size"]:
                assert any(u in r["size"] for u in ("MB", "GB", "TB", "KB")), \
                    f"Размер без единицы: {r['size']}"


class TestNnmParser:
    def _parse(self):
        from torflash.providers.nnm import _parse
        html = (FIXTURES / "nnm_search.html").read_text(encoding="utf-8")
        return _parse(html)

    def test_finds_results(self):
        results = self._parse()
        assert len(results) > 0, "Должны найтись результаты"

    def test_result_keys(self):
        r = self._parse()[0]
        for key in ("provider", "date", "title", "size", "seeds", "leech", "torrent_url", "page"):
            assert key in r, f"Отсутствует ключ {key}"

    def test_provider_name(self):
        for r in self._parse():
            assert r["provider"] == "nnm"

    def test_torrent_url_present(self):
        results = self._parse()
        with_url = [r for r in results if r["torrent_url"]]
        assert len(with_url) > 0, "Хотя бы один результат должен иметь torrent_url"

    def test_date_format(self):
        for r in self._parse():
            if r["date"]:
                assert len(r["date"]) == 10, f"Дата не в формате YYYY-MM-DD: {r['date']}"
                assert r["date"][4] == "-" and r["date"][7] == "-"

    def test_seeds_numeric(self):
        for r in self._parse():
            assert r["seeds"].isdigit(), f"seeds не число: {r['seeds']}"

    def test_title_not_empty(self):
        for r in self._parse():
            assert r["title"].strip(), "Пустой title"


class TestRutorMeta:
    def _fetch(self):
        import re
        from torflash.meta import (
            _extract_poster, _extract_description, _extract_screenshots,
            _extract_year, _extract_magnet_and_hash, _extract_title,
        )
        html = (FIXTURES / "rutor_detail.html").read_text(encoding="utf-8")
        details_m = re.search(r'(?is)<table\s+id="details".*?</table>', html)
        details = details_m.group(0) if details_m else html
        host = "rutor.info"
        return {
            "html": html,
            "details": details,
            "host": host,
            "poster": _extract_poster(details, host),
            "screenshots": _extract_screenshots(details, host, _extract_poster(details, host)),
            "description": _extract_description(details),
            "title": _extract_title(html),
            "year": _extract_year(_extract_title(html), _extract_description(details)),
            "magnet_hash": _extract_magnet_and_hash(html),
        }

    def test_poster_url(self):
        data = self._fetch()
        assert data["poster"], "Постер не найден"
        assert data["poster"].startswith("https://"), f"Постер не HTTPS: {data['poster']}"

    def test_screenshots_found(self):
        data = self._fetch()
        assert len(data["screenshots"]) > 0, "Скриншоты не найдены"

    def test_screenshots_not_contain_poster(self):
        data = self._fetch()
        assert data["poster"] not in data["screenshots"], "Постер не должен быть в скриншотах"

    def test_screenshots_no_cdn_junk(self):
        data = self._fetch()
        for url in data["screenshots"]:
            assert "cdnbunny" not in url, f"CDN-мусор в скриншотах: {url}"
            assert not url.endswith(".gif"), f"GIF в скриншотах: {url}"

    def test_description_not_empty(self):
        data = self._fetch()
        assert len(data["description"]) > 50, "Описание слишком короткое"

    def test_title_not_empty(self):
        data = self._fetch()
        assert data["title"].strip(), "Пустой заголовок"

    def test_magnet_and_hash(self):
        magnet, info_hash = self._fetch()["magnet_hash"]
        assert magnet.startswith("magnet:?"), f"Некорректный magnet: {magnet[:50]}"
        assert len(info_hash) == 40, f"Hash не 40 символов: {info_hash}"

    def test_year_extracted(self):
        data = self._fetch()
        assert data["year"], "Год не извлечён"
        assert data["year"].isdigit() and len(data["year"]) == 4


class TestNnmMeta:
    """NNM-Club (phpBB) — постер/скриншоты лениво грузятся через <var>-теги,
    а сырые <img> — это chrome форума (RSS, баннер «1 апреля», смайлы, аватары)."""

    def _page(self):
        return (FIXTURES / "nnm_detail.html").read_text(encoding="utf-8")

    def test_poster_is_real_content(self):
        from torflash.meta_phpbb import _extract_images
        poster, _ = _extract_images(self._page())
        assert poster.startswith("http"), "Постер не найден"
        assert "nnmstatic.win/forum/images/" not in poster, "Постер — chrome форума"
        assert not poster.endswith(".gif"), f"Постер — gif-мусор: {poster}"

    def test_screenshots_found(self):
        from torflash.meta_phpbb import _extract_images
        _, shots = _extract_images(self._page())
        assert len(shots) > 0, "Скриншоты не найдены"

    def test_no_chrome_junk_in_images(self):
        from torflash.meta_phpbb import _extract_images
        poster, shots = _extract_images(self._page())
        for u in [poster, *shots]:
            low = u.lower()
            assert "rss.png" not in low, f"RSS-иконка попала в картинки: {u}"
            assert "1april" not in low, f"Сезонный баннер попал в картинки: {u}"
            assert "/images/smiles/" not in low, f"Смайл попал в картинки: {u}"
            assert "kinopoisk.ru/rating" not in low, f"Рейтинг-бейдж попал: {u}"
            assert not low.endswith(".gif"), f"GIF-мусор в картинках: {u}"

    def test_poster_not_in_screenshots(self):
        from torflash.meta_phpbb import _extract_images
        poster, shots = _extract_images(self._page())
        assert poster not in shots, "Постер не должен дублироваться в скриншотах"

    def test_proxy_links_unwrapped(self):
        from torflash.meta_phpbb import _extract_images
        poster, shots = _extract_images(self._page())
        for u in [poster, *shots]:
            assert "image.php?link=" not in u, f"Прокси не развёрнут: {u}"

    def test_description_excludes_author_column(self):
        from torflash.meta_phpbb import _extract_description
        desc = _extract_description(self._page())
        assert len(desc) > 50, "Описание слишком короткое"
        assert "Стаж" not in desc, "Колонка автора попала в описание"

    def test_magnet_present(self):
        from torflash.meta import _extract_magnet_and_hash
        magnet, info_hash = _extract_magnet_and_hash(self._page())
        assert magnet.startswith("magnet:?"), f"Некорректный magnet: {magnet[:50]}"
        assert len(info_hash) == 40, f"Hash не 40 символов: {info_hash}"


class TestSizeParser:
    def test_parse_gb(self):
        from torflash.helpers import parse_size_text
        assert parse_size_text("1.5 GB") == int(1.5 * 1024**3)

    def test_parse_mb(self):
        from torflash.helpers import parse_size_text
        assert parse_size_text("700 MB") == 700 * 1024**2

    def test_parse_empty(self):
        from torflash.helpers import parse_size_text
        assert parse_size_text("") == 0

    def test_parse_comma(self):
        from torflash.helpers import parse_size_text
        assert parse_size_text("1,5 GB") == int(1.5 * 1024**3)


class TestRutorSearchUrl:
    def test_slash_does_not_split_the_query_into_path_segments(self):
        from torflash.providers.rutor import search_url
        # quote() по умолчанию оставлял «/», и сайт искал только «DC».
        assert search_url("https://rutor.info", "AC/DC live") == "https://rutor.info/search/AC%20DC%20live"

    def test_category_url(self):
        from torflash.providers.rutor import search_url
        assert search_url("https://rutor.info", "a/b", 4) == "https://rutor.info/search/0/4/000/0/a%20b"

    def test_other_reserved_characters_are_encoded(self):
        from torflash.providers.rutor import search_url
        url = search_url("https://rutor.info", "Fast & Furious 50%? #1")
        assert url == "https://rutor.info/search/Fast%20%26%20Furious%2050%25%3F%20%231"

    def test_cyrillic(self):
        from torflash.providers.rutor import search_url
        assert search_url("http://x", "Брат 2").endswith("/search/%D0%91%D1%80%D0%B0%D1%82%202")


class TestRutorDates:
    def test_listing_date_becomes_iso(self):
        from torflash.providers.rutor import _iso_date
        assert _iso_date("16 Май 26") == "2026-05-16"
        assert _iso_date("16\xa0Май\xa026") == "2026-05-16"
        assert _iso_date("06 Янв 09") == "2009-01-06"
        assert _iso_date("1 дек 2025") == "2025-12-01"

    def test_every_month(self):
        from torflash.providers.rutor import _iso_date
        names = ["Янв", "Фев", "Мар", "Апр", "Май", "Июн", "Июл", "Авг", "Сен", "Окт", "Ноя", "Дек"]
        assert [_iso_date(f"05 {n} 24") for n in names] == [f"2024-{m:02d}-05" for m in range(1, 13)]

    def test_unknown_text_is_kept(self):
        from torflash.providers.rutor import _iso_date
        for text in ("вчера", "", "32 Май 26", "16 Foo 26"):
            assert _iso_date(text) == text

    def test_parsed_dates_sort_chronologically(self):
        from torflash.providers.rutor import _parse
        html = (FIXTURES / "rutor_search.html").read_text(encoding="utf-8")
        dates = [r["date"] for r in _parse(html, "https://rutor.info")]
        # Формат как у остальных источников — и текстовая сортировка колонки
        # совпадает с хронологической.
        assert all(len(d) == 10 and d[4] == "-" and d[7] == "-" for d in dates)
        assert "2026-05-16" in dates


RT_ROW = """
<tr class="tCenter hl-tr" data-topic_id="6543210">
 <td class="t-title"><a data-topic_id="6543210" class="med tLink tt-text ts-text hl-tags bold"
     href="viewtopic.php?t=6543210">Фильм / Movie (2024) BDRip 1080p</a></td>
 <td class="tor-size"><a class="small tr-dl dl-stub" href="dl.php?t=6543210">4.37 GB</a></td>
 <td><b class="seedmed">15</b></td><td><b class="leechmed">3</b></td>
 <td data-ts_text="1700000000"><p>14-Ноя-23</p></td>
</tr>
"""
RT_LOGGED_IN = '<a id="logged-in-username" href="profile.php">user</a>'
RT_RESULTS = f"<html>{RT_LOGGED_IN}<table>{RT_ROW}</table></html>"
RT_NOTHING_FOUND = f"<html>{RT_LOGGED_IN}<p>Не найдено</p></html>"
RT_GUEST = ('<html><form id="login-form-full" action="login.php" method="post">'
            '<input type="text" name="login_username"><input type="password" name="login_password">'
            '</form></html>')
RT_CAPTCHA = RT_GUEST.replace("</form>", '<input type="hidden" name="cap_sid" value="x"></form>')


class _RtResponse:
    def __init__(self, text):
        self.text = text

    def raise_for_status(self):
        pass


class _RtSession:
    """Подделка requests.Session: логин выдаёт cookie, tracker.php отдаёт
    заранее заготовленные страницы по очереди."""

    def __init__(self, pages, login_ok=True, login_page="ok"):
        import types
        self.pages = list(pages)
        self.login_ok = login_ok
        self.login_page = login_page
        self.headers = {}
        self.proxies = {}
        self.cookies = []
        self.posts = []
        self._cookie = types.SimpleNamespace(name="bb_session")

    def post(self, url, data=None, timeout=None):
        self.posts.append(url.rsplit("/", 1)[-1])
        if url.endswith("login.php"):
            if self.login_ok:
                self.cookies = [self._cookie]
            return _RtResponse(self.login_page)
        return _RtResponse(self.pages.pop(0))


def _rutracker(monkeypatch, *sessions):
    from torflash.providers import rutracker
    queue = list(sessions)
    monkeypatch.setattr(rutracker.requests, "Session", lambda: queue.pop(0))
    provider = rutracker.RuTrackerProvider()
    provider.set_credentials("user", "secret")
    return provider


class TestRuTrackerParser:
    def test_row_is_parsed(self):
        from torflash.providers.rutracker import _parse
        (r,) = _parse(RT_RESULTS, "https://rutracker.org/forum")
        assert r["provider"] == "rutracker"
        assert r["title"] == "Фильм / Movie (2024) BDRip 1080p"
        assert r["size"] == "4.37 GB"
        assert (r["seeds"], r["leech"]) == ("15", "3")
        assert r["date"] == "2023-11-14" or r["date"] == "2023-11-15"  # зависит от часового пояса
        assert r["torrent_url"] == "https://rutracker.org/forum/dl.php?t=6543210"
        assert r["page"] == "https://rutracker.org/forum/viewtopic.php?t=6543210"
        assert r["magnet"] == ""

    def test_guest_page_is_recognised(self):
        from torflash.providers.rutracker import _is_guest_page
        assert _is_guest_page(RT_GUEST) is True
        assert _is_guest_page(RT_RESULTS) is False
        # У вошедшего форма входа в разметке тоже встречается — решает шапка.
        assert _is_guest_page(RT_LOGGED_IN + RT_GUEST) is False
        assert _is_guest_page(RT_NOTHING_FOUND) is False


class TestRuTrackerSession:
    def test_search_returns_results(self, monkeypatch):
        first = _RtSession([RT_RESULTS])
        provider = _rutracker(monkeypatch, first)
        assert len(provider.search("movie")) == 1
        assert first.posts == ["login.php", "tracker.php"]

    def test_expired_session_logs_in_again_instead_of_showing_nothing(self, monkeypatch):
        # Сессия протухла: сайт отдаёт страницу входа, строк выдачи в ней нет.
        # Раньше это выглядело как «Найдено: 0».
        stale, fresh = _RtSession([RT_RESULTS, RT_GUEST]), _RtSession([RT_RESULTS])
        provider = _rutracker(monkeypatch, stale, fresh)
        assert len(provider.search("first")) == 1
        assert len(provider.search("second")) == 1
        assert stale.posts == ["login.php", "tracker.php", "tracker.php"]
        assert fresh.posts == ["login.php", "tracker.php"]

    def test_rejected_session_is_an_error_not_an_empty_list(self, monkeypatch):
        import pytest
        provider = _rutracker(monkeypatch, _RtSession([RT_GUEST]), _RtSession([RT_GUEST]))
        with pytest.raises(RuntimeError, match="не принял сессию"):
            provider.search("movie")
        assert provider._session is None  # следующий поиск начнёт со входа

    def test_honest_empty_result_is_not_retried(self, monkeypatch):
        only = _RtSession([RT_NOTHING_FOUND])
        provider = _rutracker(monkeypatch, only)
        assert provider.search("zzzz") == []
        assert only.posts == ["login.php", "tracker.php"]

    def test_wrong_password(self, monkeypatch):
        import pytest
        provider = _rutracker(monkeypatch, _RtSession([], login_ok=False, login_page=RT_GUEST))
        with pytest.raises(RuntimeError, match="проверьте логин/пароль"):
            provider.search("movie")

    def test_captcha_is_named(self, monkeypatch):
        import pytest
        provider = _rutracker(monkeypatch, _RtSession([], login_ok=False, login_page=RT_CAPTCHA))
        with pytest.raises(RuntimeError, match="код с картинки"):
            provider.search("movie")

    def test_missing_credentials(self):
        import pytest
        from torflash.providers.rutracker import RuTrackerProvider
        with pytest.raises(RuntimeError, match="не заданы логин/пароль"):
            RuTrackerProvider().search("movie")
