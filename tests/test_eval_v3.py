from __future__ import annotations

from eval.generate_eval_set import generate_eval_set
from eval.question_bank import CURATED_FACT_CHECK, CURATED_OPINION


def test_eval_v3_no_internal_filenames():
    banned = ("aliens.md", "bashar.md", "multimodal 语料", "aliens 汇编", "技术汇报与科学汇报")
    for pool in (CURATED_FACT_CHECK, CURATED_OPINION):
        for question, _, _ in pool:
            lower = question.lower()
            for phrase in banned:
                assert phrase not in question and phrase not in lower


def test_eval_set_has_100_items():
    items = generate_eval_set()
    assert len(items) == 100


def test_eval_set_includes_roswell():
    items = generate_eval_set()
    roswell_qs = [i for i in items if "罗斯威尔" in i["question"] or "roswell" in i["question"].lower()]
    assert len(roswell_qs) >= 3
