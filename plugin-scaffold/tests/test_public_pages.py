"""Hosted privacy, terms and support pages, and the settings that put them into effect."""

import re

import pytest
from starlette.testclient import TestClient

import public_pages
import runtime
import server


BASE = "http://127.0.0.1:8000"


def fetch(path):
    with TestClient(server.http_app(), base_url=BASE) as http:
        return http.get(path)


@pytest.mark.parametrize("path,title", [("/privacy", "WisdomTwin privacy policy"), ("/terms", "WisdomTwin terms of service"),
                                        ("/support", "WisdomTwin support")])
def test_public_pages_are_complete_static_documents(path, title):
    response = fetch(path)
    assert response.status_code == 200 and response.headers["content-type"].startswith("text/html")
    assert response.headers["content-security-policy"] == public_pages.PAGE_CSP
    page = response.text
    assert f"<title>{title}</title>" in page and f"<h1>{title}</h1>" in page
    assert 'href="mailto:privacy@wisdomtwin.ai"' in page
    assert "<script" not in page
    text = re.sub(r"<style>.*?</style>|<[^>]+>", "", page)
    assert not re.search(r"\*\*|^## |\]\(|`", text, flags=re.MULTILINE), "Markdown left unrendered"


@pytest.mark.parametrize("path", ["/privacy", "/terms"])
def test_policies_say_draft_until_the_operator_adopts_them(monkeypatch, path):
    monkeypatch.delenv("LEGAL_PAGES_EFFECTIVE_DATE", raising=False)
    # The release validator refuses a live policy page that contains this word.
    assert "Draft. This page is not in effect yet." in fetch(path).text
    monkeypatch.setenv("LEGAL_PAGES_EFFECTIVE_DATE", "2027-01-15")
    page = fetch(path).text
    assert "Effective January 15, 2027." in page
    assert "draft" not in page.lower() and "not adopted" not in page.lower()


@pytest.mark.parametrize("value", ["soon", "15/01/2027", "2027-13-01"])
def test_malformed_effective_date_stops_startup(monkeypatch, value):
    monkeypatch.setenv("LEGAL_PAGES_EFFECTIVE_DATE", value)
    with pytest.raises(RuntimeError, match="LEGAL_PAGES_EFFECTIVE_DATE"):
        runtime.validate_runtime()


def test_page_text_is_escaped(monkeypatch, tmp_path):
    (tmp_path / "page.md").write_text("# A <b> title\n\n<script>alert(1)</script> [x](javascript:alert(1)) [ok](https://example.test/)\n")
    monkeypatch.setattr(public_pages, "PAGES", {"/support": "page.md"})
    monkeypatch.setattr(public_pages, "__file__", str(tmp_path / "public_pages.py"))
    page = public_pages.render_page("/support")
    assert "<script" not in page and "&lt;script&gt;" in page
    assert 'href="javascript' not in page and '<a href="https://example.test/">ok</a>' in page
