"""M3 闯关 —— 关卡规则常量与推导（SPEC §3.3）

关卡与题目都不落库：
- 关卡数 = ⌊诗词总数 / 5⌋
- 每关 5 题，每题 20 分，满分 100，≥ 60 分通关
- 难度星级按关卡序号递进（SPEC 未规定算法，此处为展示用约定）
"""
from poems.models import Poem

QUESTIONS_PER_LEVEL = 5
POINTS_PER_QUESTION = 20
MAX_SCORE = QUESTIONS_PER_LEVEL * POINTS_PER_QUESTION  # 100
PASS_SCORE = 60

MAX_DIFFICULTY = 5


def level_count(total_poems: int) -> int:
    """关卡数 = ⌊诗词总数 / 5⌋（不足 5 首不成关）。"""
    return total_poems // QUESTIONS_PER_LEVEL


def total_levels() -> int:
    """当前诗词库能生成的关卡总数。"""
    return level_count(Poem.objects.count())


def difficulty_stars(level_index: int) -> int:
    """关卡难度星级 1–5：每两关递增一星，第 9 关起固定 5 星。"""
    return min(MAX_DIFFICULTY, 1 + level_index // 2)
