"""教学支持：作业设计建议与提交要求模板。

设计建议与模板均为"辅助建议，不自动改作业"。
"""

DISCLAIMER = "辅助建议，不自动改作业；最终由教师决定。"


def design_suggestions(
    *,
    assignment_title: str,
    question_types: list[str] | None = None,
    rejection_count: int = 0,
    answer_copy_avg: float = 0.0,
) -> dict:
    """基于题型、历史打回、答案重合，给出"易被 AI 直接复现"提示与改造建议。"""
    tips: list[str] = []
    types = question_types or []
    if types and "SINGLE_CHOICE" in types:
        tips.append("选择题与填空类题目易被 AI 直接复现，建议增加情境判断或开放作答。")
    if rejection_count > 0:
        tips.append(f"该作业已有 {rejection_count} 次打回记录，建议补充过程稿、反思说明以留痕。")
    if answer_copy_avg > 0.5:
        tips.append("历史答案与原文重合度偏高，建议改为要求转述、比较或举反例的题型。")
    if not tips:
        tips.append("当前题型结构较完整，可适度加入审辨性、迁移性任务以降低直接复现风险。")
    return {
        "assignment_title": assignment_title,
        "tips": tips,
        "note": DISCLAIMER,
    }


def submission_templates() -> str:
    """生成"迭代稿/AI 日志/反思说明/审辨任务"提交要求模板（Markdown）。"""
    return (
        "## 提交要求模板\n\n"
        "> 辅助建议，不自动改作业；教师可在班级发布前自行编辑。\n\n"
        "### 1. 迭代稿（ITERATION）\n"
        "- 至少提交 2 个版本，体现修改过程与改动说明。\n\n"
        "### 2. AI 使用日志（AI_LOG）\n"
        "- 如使用生成式 AI，请记录提问、采纳与核验过程。\n\n"
        "### 3. 反思说明（REFLECTION）\n"
        "- 用 150 字以上说明本文的写作思路、资料来源与自我核对。\n\n"
        "### 4. 审辨任务（CRITICAL_TASK）\n"
        "- 针对文中一个观点提出反驳或补充，并说明理由。\n"
    )
