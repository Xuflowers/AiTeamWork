"""M3 闯关 —— 关卡规则常量与关卡列表推导（SPEC §3.3）

关卡与题目都不落库：
- 关卡数 = ⌊诗词总数 / 5⌋
- 难度按关卡序号递进到 1–5 星
"""
from poems.models import Poem

QUESTIONS_PER_LEVEL = 5
POINTS_PER_QUESTION = 20
MAX_SCORE = QUESTIONS_PER_LEVEL * POINTS_PER_QUESTION  # 100
PASS_SCORE = 60


def level_count(total_poems: int) -> int:
    """关卡数 = ⌊诗词总数 / 5⌋（不足 5 首不成关）。"""
    return total_poems // QUESTIONS_PER_LEVEL


def total_levels() -> int:
    return level_count(Poem.objects.count())


def difficulty(level_index: int) -> int:
    """难度 1–5，随关卡序号递进。"""
    return min(5, 1 + level_index // 2)


def level_summary(level_index: int, record=None) -> dict:
    """单个关卡的展示信息。"""
    return {
        'level_index': level_index,
        'name': f'第 {level_index + 1} 关',
        'difficulty': difficulty(level_index),
        'question_count': QUESTIONS_PER_LEVEL,
        'max_score': MAX_SCORE,
        'pass_score': PASS_SCORE,
        'best_score': record.score if record else 0,
        'passed': bool(record.passed) if record else False,
        'attempted': record is not None,
    }