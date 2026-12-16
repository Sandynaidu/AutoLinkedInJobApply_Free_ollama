'''
Tests for LinkedIn's December 2026 redesign of job search, job details and Easy Apply.

The markup these mirror was captured from a live logged-in session on 2026-12-16. The
redesign has no stable class names, so the bot keys on componentkey prefixes, ARIA labels
and visible text instead (modules/linkedin_pages.py).

License: MIT  (https://opensource.org/license/mit)
'''

import sys
import types
from urllib.parse import parse_qs, urlparse

import pytest
from selenium.common.exceptions import NoSuchElementException

from modules import linkedin_pages as lp


@pytest.fixture(scope="module")
def bot():
    '''Import runAiBot with a stubbed browser session, so importing it never opens Chrome.'''
    fake_chrome = types.ModuleType("modules.open_chrome")
    fake_chrome.options = fake_chrome.driver = fake_chrome.actions = fake_chrome.wait = None
    sys.modules["modules.open_chrome"] = fake_chrome
    import runAiBot
    return runAiBot


# ------------------------------------ search URL ------------------------------------
def query(url):
    return {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}


def test_search_url_carries_every_filter_the_page_accepts():
    url = lp.build_search_url("QA Manager", "Bengaluru, Karnataka, India", "Past week", "Most recent", True)
    assert url.startswith("https://www.linkedin.com/jobs/search-results/?")
    assert query(url) == {"keywords": "QA Manager", "geoId": "105214831", "f_TPR": "r604800",
                          "f_AL": "true", "sortBy": "DD"}


def test_unknown_location_is_passed_by_name_and_empty_filters_are_left_out():
    params = query(lp.build_search_url("SDET", "Pune, Maharashtra, India", "Any time", "", False))
    assert params == {"keywords": "SDET", "location": "Pune, Maharashtra, India"}


@pytest.mark.parametrize("location, geo_id", [("India", "102713980"), ("Worldwide", "92000000"), ("bangalore", "105214831")])
def test_known_locations_use_geo_ids(location, geo_id):
    assert query(lp.build_search_url("QA", location))["geoId"] == geo_id


# ----------------------------------- filter names -----------------------------------
def test_old_experience_levels_map_onto_the_new_checkboxes():
    labels = lp.filter_labels(["Mid-Senior level", "Director", "Executive", "Senior"], lp.EXPERIENCE_LEVEL_LABELS)
    assert labels == ["Senior", "Manager", "Director", "Executive"]     # de-duplicated, order kept


@pytest.mark.parametrize("text, literal", [
    ("Hybrid", "'Hybrid'"),
    ("Women's Health", '"Women\'s Health"'),
    ('He said "hi"', "'He said \"hi\"'"),
    ("It's \"odd\"", "concat('It', \"'\", 's \"odd\"')"),
])
def test_xpath_literal_handles_any_quotes(text, literal):
    assert lp.xpath_literal(text) == literal


# ------------------------------------- job cards ------------------------------------
def test_job_id_comes_from_the_card_componentkey():
    assert lp.job_id_from_componentkey("job-card-component-ref-4501140664") == "4501140664"
    assert lp.job_id_from_componentkey("something-else") is None
    assert lp.job_id_from_componentkey(None) is None


def test_verified_card_text_is_parsed():
    text = ("QA/QC Lead (Verified job)\nQA/QC Lead \nClean Beauty Private Limited\nBengaluru (On-site)\n"
            "Actively reviewing applicants\nPosted 1 hour ago\n1 hour ago")
    assert lp.parse_job_card_text(text) == {"title": "QA/QC Lead", "company": "Clean Beauty Private Limited",
                                            "work_location": "Bengaluru", "work_style": "On-site", "applied": False}


def test_unverified_applied_card_is_parsed():
    card = lp.parse_job_card_text("Head of QA\nHead of QA\nUtimaco\nAachen\nApplied 2 days ago")
    assert (card["title"], card["company"], card["work_location"], card["work_style"], card["applied"]) == \
        ("Head of QA", "Utimaco", "Aachen", "Unknown", True)


def test_clean_label_drops_the_required_asterisk():
    assert lp.clean_label("  Mobile phone number*\n") == "Mobile phone number"
    assert lp.clean_label(None) == ""


# ------------------------------- Easy Apply form fields -------------------------------
class Fake:
    def __init__(self, text="", attrs=None, children=None, selected=False):
        self.text, self.attrs, self.children, self.selected = text, attrs or {}, children or {}, selected
        self.typed = ""

    def get_attribute(self, name): return self.attrs.get(name, self.typed if name == "value" else None)
    def get_dom_attribute(self, name): return self.attrs.get(name)
    def is_selected(self): return self.selected
    def clear(self): self.typed = ""
    def send_keys(self, keys): self.typed += str(keys)

    def find_element(self, by, locator):
        if locator in self.children:
            found = self.children[locator]
            return found[0] if isinstance(found, list) else found
        raise NoSuchElementException(locator)

    def find_elements(self, by, locator):
        found = self.children.get(locator)
        return found if isinstance(found, list) else ([found] if found else [])


class FakeDriver:
    '''Answers the one script radio_option_text runs: the option's sibling text.'''
    def __init__(self): self.clicked = []
    def execute_script(self, script, element):
        if "click" in script: self.clicked.append(element); return None
        return element.attrs["option_text"]


class BrokenMouse:
    '''The redesign hides the radio input; a mouse click on it fails like this.'''
    def move_to_element(self, element): raise Exception("element not interactable")


@pytest.fixture
def quiet(bot, monkeypatch):
    monkeypatch.setattr(bot, "print_lg", lambda *a, **k: None)
    monkeypatch.setattr(bot, "human_type", lambda element, text: element.send_keys(text))
    monkeypatch.setattr(bot, "veteran_status", "No")
    driver = FakeDriver()
    monkeypatch.setattr(bot, "driver", driver)
    monkeypatch.setattr(bot, "actions", BrokenMouse())
    return driver


def redesigned_radio(question_text, options):
    '''A redesigned radio field: the <label for> is empty; the option text is beside it.'''
    inputs = [Fake(attrs={"id": f"_r_{i}_", "aria-label": question_text, "value": None, "option_text": text})
              for i, text in enumerate(options)]
    children = {"input": inputs, ".//input": inputs[0]}
    for option in inputs:
        children[f'.//label[@for="{option.attrs["id"]}"]'] = Fake(text="")
    radio = Fake(children=children)
    question = Fake(children={lp.RADIO_GROUP_XPATH: radio, "p": [Fake(text=question_text + "*")]})
    return Fake(children={lp.FORM_FIELD_XPATH: [question]}), inputs


def test_redesigned_radio_is_read_and_answered(bot, quiet):
    modal, inputs = redesigned_radio("Are you a protected veteran?", ["Yes", "No"])

    answered = bot.answer_questions(modal, set(), "Remote")

    assert quiet.clicked == [inputs[1]], "should click 'No' through JavaScript once the mouse click fails"
    (label, answer, kind, _), = [q for q in answered if q[2] == "radio"]
    assert "Are you a protected veteran?" in label and '"Yes"' in label and '"No"' in label
    assert answer.startswith('"No"')


def test_redesigned_text_field_is_labelled_by_aria_label(bot, quiet, monkeypatch):
    monkeypatch.setattr(bot, "notice_period", "30")
    field = Fake(attrs={"id": "_r_47_", "aria-label": "Notice Period", "type": "text"})
    question = Fake(children={".//input[@type='text']": field})
    modal = Fake(children={lp.FORM_FIELD_XPATH: [question]})

    answered = bot.answer_questions(modal, set(), "Remote")

    assert field.typed == "30"
    assert ("notice period", "30", "text", "") in answered
