'''
Tests for the `title_must_match` job-title filter in runAiBot.py.

License: MIT  (https://opensource.org/license/mit)
'''

import sys
import types

import pytest


@pytest.fixture(scope="module")
def bot():
    '''Import runAiBot with a stubbed browser session, so importing it never opens Chrome.'''
    fake_chrome = types.ModuleType("modules.open_chrome")
    fake_chrome.options = fake_chrome.driver = fake_chrome.actions = fake_chrome.wait = None
    sys.modules["modules.open_chrome"] = fake_chrome
    import runAiBot
    return runAiBot


@pytest.mark.parametrize("title, phrases, expected", [
    ("QA Manager", ["QA Manager"], "QA Manager"),
    ("Manager - QA, Payments", ["QA Manager"], "QA Manager"),                         # any order
    ("Quality Assurance Manager", ["QA Manager"], "QA Manager"),                      # QA synonym
    ("QA Head", ["Head of QA"], "Head of QA"),                                        # filler "of" dropped
    ("Sr.QA Engineer", ["Senior QA Engineer"], "Senior QA Engineer"),                 # Sr. = Senior, no space
    ("Vice President, Quality Assurance", ["VP QA"], "VP QA"),
    ("Software Development Engineer in Test II", ["SDET"], "SDET"),
    ("SDET-2", ["SDET"], "SDET"),
    ("Senior Software Engineer", ["QA Manager", "Senior QA Engineer"], None),
    ("QA Engineer", ["Senior QA Engineer"], None),                                    # every word needed
    ("Associate QA Manager", ["QA Manager"], "QA Manager"),
    ("anything", [], None),
])
def test_title_matches(bot, title, phrases, expected):
    assert bot.title_matches(title, phrases) == expected


def test_shipped_default_is_off():
    from config import search
    import config.search as module
    # The shipped default must be empty so existing users see no change in behaviour.
    assert "title_must_match = []" in open(module.__file__).read()


# ------------------------- description_must_have keyword filter -------------------------
JD = "We need a QA Manager with Selenium and Playwright experience, plus API testing in a FinTech setting."


@pytest.mark.parametrize("words, expected", [
    (["Selenium", "Appium", "API testing"], ["Selenium", "API testing"]),
    (["selenium", "SELENIUM"], ["selenium", "SELENIUM"]),     # case-insensitive, entries kept as given
    (["Java"], []),                                          # whole words only
    ([], []),
])
def test_find_keywords(bot, words, expected):
    assert bot.find_keywords(JD, words) == expected


@pytest.mark.parametrize("keywords, count, skipped", [
    (["Selenium", "Playwright", "Appium"], 2, False),   # 2 of 3 found
    (["Selenium", "Appium", "Gatling"], 2, True),       # only 1 found
    (["Appium"], 1, True),
    (["Appium", "FinTech"], 1, False),                  # any one is enough
    (["Selenium"], 5, False),                           # count capped at list length
    ([], 2, False),                                     # empty list = filter off
])
def test_description_must_have(bot, monkeypatch, keywords, count, skipped):
    class Desc:
        text = JD
    monkeypatch.setattr(bot, "description_must_have", keywords)
    monkeypatch.setattr(bot, "description_must_have_count", count)
    monkeypatch.setattr(bot, "bad_words", [])
    monkeypatch.setattr(bot, "security_clearance", True)
    monkeypatch.setattr(bot, "current_experience", -1)
    monkeypatch.setattr(bot, "print_lg", lambda *a, **k: None)
    monkeypatch.setattr(bot, "find_by_class", lambda *a, **k: Desc())
    _, _, skip, reason, _ = bot.get_job_description()
    assert skip is skipped
    if skipped: assert reason.startswith("Too few required keywords")
