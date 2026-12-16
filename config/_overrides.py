'''
Author:     Sai Vignesh Golla
License:    MIT License
            https://opensource.org/license/mit
GitHub:     https://github.com/GodsScion/Auto_job_applier_linkedIn

Loads user settings saved by the local control panel (see app.py) from
`user_config.json` at the project root, and applies them over the Python
defaults defined in the config/*.py files.

If `user_config.json` does not exist, everything here is a no-op and the tool
behaves exactly as it always has: configuration comes entirely from the
config/*.py defaults. This keeps the classic "edit the .py files" workflow
fully working for existing users.
'''

import os
import json

# This file lives in <project_root>/config/, so the project root is one level up.
_CONFIG_DIR = os.path.dirname(os.path.abspath(__file__))
_ROOT_DIR = os.path.dirname(_CONFIG_DIR)
USER_CONFIG_PATH = os.path.join(_ROOT_DIR, "user_config.json")
# Environment variable naming the user_config.json["search_profiles"] entry to use for this run.
SEARCH_PROFILE_ENV = "JOB_SEARCH_PROFILE"


def load_user_config() -> dict:
    '''
    Returns the full override dictionary from `user_config.json`, or an empty
    dict if the file is missing, unreadable, or not valid JSON. Never raises.
    '''
    try:
        with open(USER_CONFIG_PATH, "r", encoding="utf-8") as file:
            data = json.load(file)
            return data if isinstance(data, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError, OSError, ValueError):
        return {}


def apply(module_name: str, module_globals: dict) -> None:
    '''
    Overrides a config module's existing globals with values from the matching
    section of `user_config.json`.

    - `module_name` is the module's `__name__` (e.g. "config.settings"); the last
      dotted part is the section name looked up in the JSON ("settings").
    - Only keys that ALREADY exist as globals in the module are applied, so the
      JSON can never introduce new names into the config namespace.
    '''
    section_name = module_name.split(".")[-1]
    user_config = load_user_config()
    section = user_config.get(section_name, {})
    if not isinstance(section, dict):
        return
    section = dict(section)
    # A run can pick one of the saved search profiles without rewriting the file, so
    # several runs (say, a Bengaluru one and a remote one) never overwrite each other.
    profile_name = os.environ.get(SEARCH_PROFILE_ENV, "").strip()
    if section_name == "search" and profile_name:
        profiles = user_config.get("search_profiles", {})
        if not isinstance(profiles, dict) or not isinstance(profiles.get(profile_name), dict):
            raise ValueError(f'{SEARCH_PROFILE_ENV}="{profile_name}" is not one of the search_profiles in '
                             f'user_config.json: {", ".join(profiles) if isinstance(profiles, dict) else "none"}')
        section.update(profiles[profile_name])
    for key, value in section.items():
        if key in module_globals:
            module_globals[key] = value
