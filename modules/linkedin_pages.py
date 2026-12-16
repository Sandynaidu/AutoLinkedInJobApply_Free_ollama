'''
Locators and pure helpers for LinkedIn's redesigned job pages (seen December 2026).

LinkedIn moved job search to /jobs/search-results/ and rebuilt the job details pane and
the Easy Apply dialog. Every class name on those pages is now a random token that changes
between builds, so nothing here uses classes. What these pages do keep stable:

* `componentkey` attributes with meaningful prefixes (job cards, form fields, sections),
* ARIA labels on inputs and buttons,
* visible text: section headings, button labels.

The old locators are kept beside these as fallbacks, so the bot works with either layout.

License: MIT  (https://opensource.org/license/mit)
'''

from urllib.parse import urlencode

# --- Search results -----------------------------------------------------------------

SEARCH_URL = "https://www.linkedin.com/jobs/search-results/"

# The new page honours these query parameters. Workplace type (f_WT) and experience
# level (f_E) are silently dropped from the URL, so those are clicked in "All filters".
DATE_POSTED_PARAM = {"Past 24 hours": "r86400", "Past week": "r604800", "Past month": "r2592000"}
SORT_BY_PARAM = {"Most recent": "DD", "Most relevant": "R"}

# LinkedIn geo IDs for locations that are commonly searched. A location missing here is
# passed by name, which LinkedIn resolves itself when it can.
KNOWN_GEO_IDS = {
    "bengaluru, karnataka, india": "105214831",
    "bengaluru": "105214831",
    "bangalore": "105214831",
    "india": "102713980",
    "worldwide": "92000000",
}


def build_search_url(keywords: str, location: str = "", date_posted: str = "",
                     sort_by: str = "", easy_apply_only: bool = False) -> str:
    '''The search-results URL for `keywords`, with every filter the URL can carry.'''
    params = {"keywords": keywords.strip()}
    location = (location or "").strip()
    if location:
        geo_id = KNOWN_GEO_IDS.get(location.lower())
        if geo_id: params["geoId"] = geo_id
        else: params["location"] = location
    if date_posted in DATE_POSTED_PARAM: params["f_TPR"] = DATE_POSTED_PARAM[date_posted]
    if easy_apply_only: params["f_AL"] = "true"
    if sort_by in SORT_BY_PARAM: params["sortBy"] = SORT_BY_PARAM[sort_by]
    return f"{SEARCH_URL}?{urlencode(params)}"


# Experience levels were renamed. Old config values are mapped onto the new checkboxes so
# existing configs keep working; the new names pass through unchanged.
EXPERIENCE_LEVEL_LABELS = {
    "Internship": ["Entry-level"],
    "Entry level": ["Entry-level"],
    "Associate": ["Entry-level"],
    "Mid-Senior level": ["Senior", "Manager"],
}


def filter_labels(values: list[str], mapping: dict[str, list[str]] | None = None) -> list[str]:
    '''Checkbox labels to tick for the configured `values`, de-duplicated, order kept.'''
    labels = []
    for value in values or []:
        for label in (mapping or {}).get(value, [value]):
            if label not in labels: labels.append(label)
    return labels


def xpath_literal(text: str) -> str:
    '''`text` as an XPath 1.0 string literal, whatever quotes it contains.'''
    if "'" not in text: return f"'{text}'"
    if '"' not in text: return f'"{text}"'
    parts = text.split("'")
    return "concat(" + ", \"'\", ".join(f"'{p}'" for p in parts) + ")"


# Old cards are <li data-occludable-job-id>; new ones are role=button divs whose
# componentkey ends in the job id.
JOB_CARD_XPATH = ("//div[@role='button'][starts-with(@componentkey,'job-card-component-ref-')]"
                  " | //li[@data-occludable-job-id]")
NEW_CARD_PREFIX = "job-card-component-ref-"
NEXT_PAGE_XPATH = "//button[@data-testid='pagination-controls-next-button-visible']"
CURRENT_PAGE_XPATH = "//button[starts-with(@aria-label,'Page ')][@aria-current='true' or @aria-current='page']"


def job_id_from_componentkey(componentkey: str | None) -> str | None:
    if componentkey and componentkey.startswith(NEW_CARD_PREFIX):
        return componentkey[len(NEW_CARD_PREFIX):]
    return None


def parse_job_card_text(text: str) -> dict:
    '''
    Title, company, location and work style from a new job card's visible text.

    The card reads, one item per line: title (with " (Verified job)" when verified), the
    title again, company, "Location (Work style)", then insights such as "Applied",
    "Actively reviewing applicants" or "Posted 1 hour ago".
    '''
    lines = [line.strip() for line in (text or "").split("\n") if line.strip()]
    title = lines[0].removesuffix("(Verified job)").strip() if lines else "Unknown"
    rest = lines[1:]
    while rest and rest[0].removesuffix("(Verified job)").strip() == title:
        rest = rest[1:]
    company = rest[0] if rest else "Unknown"
    work_location = rest[1] if len(rest) > 1 else "Unknown"
    work_style = "Unknown"
    if "(" in work_location and work_location.endswith(")"):
        work_style = work_location[work_location.rfind("(") + 1:-1]
        work_location = work_location[:work_location.rfind("(")].strip()
    applied = any(line == "Applied" or line.startswith("Applied ") for line in rest)
    return {"title": title, "company": company, "work_location": work_location,
            "work_style": work_style, "applied": applied}


# --- Job details (the pane beside the results, and /jobs/view/<id>) ----------------

def about_company_xpath(job_id: str) -> str:
    '''The "About the company" section, keyed to the job, so a stale pane never matches.'''
    return f"//*[@componentkey='JobDetails_AboutTheCompany_{job_id}']"


DESCRIPTION_XPATH = "(//h2[normalize-space()='About the job']/following::*[@data-testid='expandable-text-box'])[1]"
# The line under the title: "Location · 1 day ago · Over 100 applicants". Cards in the list
# also say "5 days ago", so it is found as the nearest " ago" line above the job's own
# Easy Apply / Save buttons rather than anywhere on the page.
TOP_CARD_XPATH = ("((//button[@aria-label='Easy Apply to this job'] | //button[normalize-space()='Save'])[1]"
                  "/ancestor::*[.//p[contains(normalize-space(),' ago')]][1]//p[contains(normalize-space(),' ago')])[1]")
SHOW_RESULTS_XPATH = ("//*[self::button or self::a or @role='button'][normalize-space()='Show results']"
                      " | //button[contains(translate(@aria-label, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'apply current filters to show')]")
HIRER_LINK_XPATH = "//p[normalize-space()='Meet the hiring team']/following-sibling::div//a[contains(@href,'/in/')]"
EASY_APPLY_BUTTON_XPATH = ".//button[@aria-label='Easy Apply to this job']"


# --- Easy Apply dialog --------------------------------------------------------------

EASY_APPLY_MODAL_XPATH = ("//*[@data-testid='dialog'][starts-with(normalize-space(),'Apply to')]"
                          " | //div[contains(concat(' ', normalize-space(@class), ' '), ' jobs-easy-apply-modal ')]")
FORM_FIELD_XPATH = ".//div[starts-with(@componentkey,'easyApplyFieldFocus')]"
RADIO_GROUP_XPATH = './/fieldset[@role="radiogroup"]'
MODAL_CLOSE_XPATH = ".//button[@data-test-modal-close-btn] | //*[@data-testid='dialog']//button[@aria-label='Dismiss']"


def clean_label(text: str | None) -> str:
    '''A question label without the required-field asterisk or stray whitespace.'''
    return " ".join((text or "").split()).rstrip("*").strip()
