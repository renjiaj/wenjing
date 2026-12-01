"""services 层补充单测，提升覆盖率（教学支持/答案检测/校准/可解释/过程留痕/策略/引导）。"""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.models.governance import RoutingPolicy
from app.models.user import User
from app.services import (
    answer_detector,
    bootstrap,
    calibration,
    explainability,
    policy,
    process_trace,
    teaching_support,
)

REF = "人工智能技术正在深刻改变社会生活并推动教育高质量发展不断取得新的进步"
ARTICLE = "今天天气晴朗我们一起去公园散步并讨论了周末的计划安排和出行路线"


async def _make_engine():
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    return engine


def test_teaching_support_branches() -> None:
    rich = teaching_support.design_suggestions(
        assignment_title="A",
        question_types=["SINGLE_CHOICE"],
        rejection_count=2,
        answer_copy_avg=0.7,
    )
    assert rich["tips"] and rich["note"]
    plain = teaching_support.design_suggestions(assignment_title="B")
    assert plain["tips"]
    markdown = teaching_support.submission_templates()
    assert "AI 使用日志" in markdown and "反思说明" in markdown


def test_answer_detector_pass_and_reasons() -> None:
    passed = answer_detector.assess_answer(
        REF, reference_answer=REF, article_text=ARTICLE, ai_score=0.1
    )
    assert passed["passed"] is True and passed["reasons"] == []

    high_ai = answer_detector.assess_answer(
        REF, reference_answer=REF, article_text=ARTICLE, ai_score=0.9
    )
    assert high_ai["passed"] is False

    irrelevant = "完全无关的回答内容用于测试切题度不足的场景谢谢配合"
    low_relevance = answer_detector.assess_answer(
        irrelevant, reference_answer=REF, article_text=ARTICLE, ai_score=0.1
    )
    assert low_relevance["passed"] is False

    copied = answer_detector.assess_answer(
        ARTICLE, reference_answer=REF, article_text=ARTICLE, ai_score=0.1
    )
    assert copied["passed"] is False

    short = answer_detector.assess_answer(
        "太短", reference_answer=REF, article_text=ARTICLE, ai_score=0.1
    )
    assert short["passed"] is False


def test_calibration_branches() -> None:
    high = calibration.threshold_calibration_suggestions(
        total=100, rejected=50, manual=5, current_high_threshold=60
    )
    assert high["applied"] is False and high["suggestions"]

    low = calibration.threshold_calibration_suggestions(
        total=100, rejected=1, manual=1, current_high_threshold=60
    )
    assert low["suggestions"]

    manual_high = calibration.threshold_calibration_suggestions(
        total=10, rejected=1, manual=5, current_high_threshold=60
    )
    assert manual_high["suggestions"]

    stable = calibration.threshold_calibration_suggestions(
        total=10, rejected=1, manual=1, current_high_threshold=60
    )
    assert any("稳定" in item for item in stable["suggestions"])


def test_explainability_json_and_markdown() -> None:
    detection = {
        "route_tier": "NEEDS_MANUAL_REVIEW",
        "confidence": 0.6,
        "abstain": False,
        "degraded": False,
    }
    evidence = {
        "route_tier": "NEEDS_MANUAL_REVIEW",
        "confidence": 0.6,
        "abstain": False,
        "abstain_reason": None,
        "limitations": ["限制A"],
        "engine_versions": {"stat": "v1"},
        "threshold_snapshot": {"global": {"high": 60}},
        "created_at": "2026-01-01",
    }
    as_json = explainability.build_report(
        submission_id="s1", status="ARTICLE_REJECTED", detection=detection, evidence=evidence
    )
    assert as_json["route_tier"] and "不构成学术不端结论" in as_json["conclusion"]

    as_md = explainability.build_report(
        submission_id="s1",
        status="ARTICLE_REJECTED",
        detection=detection,
        evidence=evidence,
        format="md",
    )
    assert "# 可解释报告" in as_md and "限制A" in as_md


async def test_process_trace_functions() -> None:
    engine = await _make_engine()
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            event = await process_trace.append_event(
                session,
                submission_id="sub1",
                student_id="stu1",
                event_type="NOTE",
                payload={"x": 1},
                client_meta={"a": "b"},
            )
            log = await process_trace.add_ai_log(
                session,
                submission_id="sub1",
                student_id="stu1",
                prompt="p",
                response="r",
                verification="v",
            )
            artifact = await process_trace.add_artifact(
                session,
                submission_id="sub1",
                artifact_type="NOTE",
                filename="f.txt",
                content="c",
            )
            await session.commit()

            timeline = await process_trace.timeline(session, "sub1")
            assert len(timeline) == 1 and timeline[0]["event_type"] == "NOTE"
            assert process_trace.summarize(timeline)["total"] == 1
            assert event.id and log.id and artifact.id
    finally:
        await engine.dispose()


async def test_policy_resolution_and_overrides() -> None:
    engine = await _make_engine()
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            default = await policy.resolve_policy(
                session, course_id="c1", assignment_id="a1"
            )
            assert default["thresholds"]["high_threshold"] == 60.0

            session.add(RoutingPolicy(scope="GLOBAL", high_threshold=70))
            session.add(RoutingPolicy(scope="COURSE", scope_id="c1", high_threshold=65))
            session.add(
                RoutingPolicy(scope="ASSIGNMENT", scope_id="a1", high_threshold=50)
            )
            await session.commit()

            resolved = await policy.resolve_policy(
                session, course_id="c1", assignment_id="a1"
            )
            assert resolved["thresholds"]["high_threshold"] == 50
            assert set(resolved["snapshot"].keys()) == {"global", "course", "assignment"}
    finally:
        await engine.dispose()


async def test_bootstrap_create_and_early_return() -> None:
    engine = await _make_engine()
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as session:
            await bootstrap.bootstrap_admin(session)
            first = await session.scalar(select(func.count()).select_from(User))
            await bootstrap.bootstrap_admin(session)
            second = await session.scalar(select(func.count()).select_from(User))
            assert first == 1 and second == 1
    finally:
        await engine.dispose()
