"""题目生成（模板兜底）。

本阶段优先保证稳定性：直接生成 3 道单选 + 2 道简答的模板题；
若接入 LLM 失败也可回退到本模板。
"""


def generate_questions(article_text: str) -> list[dict]:
    """生成 3 单选 + 2 简答的模板题（reference_answer 供切题度比对）。"""
    single_choice = [
        {
            "question_type": "SINGLE_CHOICE",
            "stem": "本文的中心论题最接近以下哪一项？",
            "options": [
                "A. 文章的主要观点与论证方向",
                "B. 与文章无关的题外话",
                "C. 作者的个人经历细节",
                "D. 其他",
            ],
            "reference_answer": "A",
        },
        {
            "question_type": "SINGLE_CHOICE",
            "stem": "本文论证过程中最可能使用的方式是？",
            "options": [
                "A. 举例与说理相结合",
                "B. 只罗列数据",
                "C. 只讲故事",
                "D. 只下结论",
            ],
            "reference_answer": "A",
        },
        {
            "question_type": "SINGLE_CHOICE",
            "stem": "下列关于本文结论的表述，最准确的是？",
            "options": [
                "A. 结论由前文分析自然得出",
                "B. 结论与前文无关",
                "C. 结论互相矛盾",
                "D. 没有结论",
            ],
            "reference_answer": "A",
        },
    ]
    short_answer = [
        {
            "question_type": "SHORT_ANSWER",
            "stem": "请用你自己的话概括本文的核心观点，并说明作者是如何论证的。",
            "options": None,
            "reference_answer": "概括核心观点，并说明作者通过举例、对比或说理展开论证。",
        },
        {
            "question_type": "SHORT_ANSWER",
            "stem": "如果要反驳本文的某个观点，你会从哪个角度入手？请简要说明理由。",
            "options": None,
            "reference_answer": "从论据充分性、反例或逻辑漏洞等角度提出反驳并给出理由。",
        },
    ]
    return single_choice + short_answer
