from pathlib import Path

from subject_cache import cache_key, load_cache, resolve_subjects, save_cache
from subjects import SUBJECT_NAMES, SUBJECTS, TAG_TOOL, clean_subjects

# --- Subject cache -------------------------------------------------------------


def never_called():
    raise AssertionError("tagger must not be called on a cache hit")


def resolve(key, cache, tag):
    return resolve_subjects(key, cache, tag, clean_subjects)


def test_cache_hit_skips_tagging():
    cache = {"handbook/severance.md": ["severance_and_termination"]}
    subjects, hit = resolve("handbook/severance.md", cache, never_called)
    assert subjects == ["severance_and_termination"]
    assert hit


def test_invalid_cached_entry_is_retagged_not_indexed():
    for stale in (
        ["severence_and_termination"],  # hand-edited typo
        ["severance_and_termination", "old_renamed_subject"],  # partly stale
        [],
        "severance_and_termination",  # not a list
    ):
        cache = {"handbook/severance.md": stale}
        subjects, hit = resolve(
            "handbook/severance.md", cache, lambda: ["severance_and_termination"]
        )
        assert (subjects, hit) == (["severance_and_termination"], False), stale
        assert cache["handbook/severance.md"] == ["severance_and_termination"]


def test_cache_miss_tags_and_writes_entry(tmp_path):
    cache_file = tmp_path / "tags.json"
    cache = load_cache(cache_file)  # missing file -> empty cache
    calls = []

    def tag():
        calls.append(1)
        return ["time_off_and_leave"]

    subjects, hit = resolve("handbook/stateFMLA.md", cache, tag)
    save_cache(cache_file, cache)
    assert (subjects, hit, len(calls)) == (["time_off_and_leave"], False, 1)
    assert load_cache(cache_file) == {"handbook/stateFMLA.md": ["time_off_and_leave"]}


def test_deleting_an_entry_forces_retag(tmp_path):
    cache = {"a.md": ["pay_and_benefits"]}
    del cache["a.md"]
    subjects, hit = resolve("a.md", cache, lambda: ["managing_people"])
    assert (subjects, hit) == (["managing_people"], False)


def test_keys_are_posix_paths_relative_to_data_dir():
    data_dir = Path("C:/repo/data")
    path = data_dir / "manager_playbook" / "1-1s.md"
    assert cache_key(path, data_dir) == "manager_playbook/1-1s.md"


# --- Subject vocabulary and tool output ----------------------------------------


def test_vocabulary_is_the_nine_subjects():
    assert SUBJECT_NAMES == (
        "pay_and_benefits",
        "time_off_and_leave",
        "severance_and_termination",
        "hiring_and_onboarding",
        "careers_titles_and_promotions",
        "performance_and_feedback",
        "managing_people",
        "devices_security_and_systems",
        "company_culture_and_norms",
    )
    assert all(desc.strip() for desc in SUBJECTS.values())


def test_moonlighting_described_explicitly():
    text = " ".join(SUBJECTS.values()).lower()
    assert "moonlighting" in text
    assert "conflict" in text


def test_tag_tool_restricts_to_enum_and_1_to_3_items():
    schema = TAG_TOOL["toolSpec"]["inputSchema"]["json"]["properties"]["subjects"]
    assert schema["items"]["enum"] == list(SUBJECT_NAMES)
    assert (schema["minItems"], schema["maxItems"]) == (1, 3)


def test_clean_subjects_drops_invalid_duplicates_and_extras():
    raw = [
        "pay_and_benefits",
        "typo_subject",
        "pay_and_benefits",
        "managing_people",
        "time_off_and_leave",
        "hiring_and_onboarding",
    ]
    assert clean_subjects(raw) == [
        "pay_and_benefits",
        "managing_people",
        "time_off_and_leave",
    ]
    assert clean_subjects("pay_and_benefits") == []
    assert clean_subjects(None) == []
