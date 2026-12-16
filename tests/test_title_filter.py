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
