from changying.web.v1 import v1_html
from changying.web.v1_mastery_evidence import (
    V1_MASTERY_EVIDENCE_MARKER,
    patch_v1_mastery_evidence,
)


def test_score_thresholds_never_drive_evidence_status():
    html = patch_v1_mastery_evidence(v1_html())

    assert V1_MASTERY_EVIDENCE_MARKER in html
    assert "a.avgScore>=90?3" not in html
    assert "scoreRaw>=75" not in html
    assert "sampleCount>=2" not in html
    assert "基本掌握（当前证据）" not in html
    assert "const evidence=profile.learningEvidence||null" in html
    assert "evidenceState==='stable_evidence_available'?3" in html


def test_status_labels_describe_evidence_not_mastery():
    html = patch_v1_mastery_evidence(v1_html())

    assert "学习证据状态" in html
    assert "证据不足" in html
    assert "单项证据" in html
    assert "基础证据" in html
    assert "稳定证据集" in html
    assert "展示标准化证据覆盖程度，不等同于掌握结论" in html
    assert "仅反映已记录的学习证据，不作为对学生的单一标签评价" in html

    # The parent-facing copy can change. Pin the actual status logic instead:
    # neither the highlighted step nor its label can use scores or homework counts.
    stage = html.split("evidenceStage=", 1)[1].split(",evidenceStateLabel=", 1)[0]
    assert stage == (
        "evidenceState==='stable_evidence_available'?3:"
        "evidenceState==='basic_evidence_available'?2:"
        "evidenceState==='learning_evidence_available'?1:0"
    )
    label = html.split(",evidenceStateLabel=", 1)[1].split(",evidenceDimensionText=", 1)[0]
    assert label == (
        "evidenceState==='stable_evidence_available'?'稳定证据集可用':"
        "evidenceState==='basic_evidence_available'?'基础证据可用':"
        "evidenceState==='learning_evidence_available'?'已有学习证据':'证据不足'"
    )
    assert "${i===evidenceStage?'on':''}" in html
    assert "当前状态：${esc(evidenceStateLabel)}" in html


def test_missing_standardized_evidence_remains_evidence_insufficient():
    html = patch_v1_mastery_evidence(v1_html())

    assert "evidence?.state||'evidence_insufficient'" in html
    assert "evidenceSampleCount=Number(evidence?.sampleCount||0)" in html
    assert "暂无标准化维度" in html


def test_mastery_evidence_patch_is_idempotent():
    once = patch_v1_mastery_evidence(v1_html())
    twice = patch_v1_mastery_evidence(once)

    assert twice == once
    assert twice.count(V1_MASTERY_EVIDENCE_MARKER) == 1
