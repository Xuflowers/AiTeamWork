"""M4/M3 跨模块联动服务 —— 让闯关错题自动入复习队列。

不暴露 HTTP 接口，供 challenge 模块的 views.py 内部直接调用。
纯写操作，幂等，出错不影响闯关主流程。
"""
import logging

from django.db import transaction
from django.utils import timezone

from .models import ReviewItem

log = logging.getLogger(__name__)

#: 闯关错题首次进入复习队列的初始掌握度（低于手工 init 的 20，
#: 因为用户刚在闯关里答错过，理应从更低的起点开始复习）。
INITIAL_MASTERY_FROM_CHALLENGE = 15


def extract_wrong_poem_ids(details) -> list:
    """从闯关判分结果的 details 列表里，抽出错题对应的 poem_id 去重列表。

    每道题的 question_id 格式是 ``"poemId:questionType"``（由 challenge/services.py
    的 ``question_id`` 函数生成），取冒号前第一段就是 poem 主键。
    """
    ids = []
    seen = set()
    for item in details or []:
        if item.get('correct'):
            continue
        qid = item.get('question_id', '')
        poem_id_str = qid.split(':', 1)[0]
        if not poem_id_str.isdigit():
            continue
        poem_id = int(poem_id_str)
        if poem_id in seen:
            continue
        seen.add(poem_id)
        ids.append(poem_id)
    return ids


def enqueue_wrong_poems(user_id: int, details) -> dict:
    """把闯关答错的诗词加入当前用户的复习队列（幂等）。

    - 已存在的 ReviewItem → wrong_count += 1（记录又错了一次）
    - 不存在的 → get_or_create，初始 mastery=15、wrong_count=1、next_review_at=now
    - 空 details / 全部答对 → 直接返回零计数，不报错
    - 整体用一个 transaction 包起来：要么全部入队，要么都不入队

    不会向调用方抛异常 —— 所有错误都被 log 吞掉，保证 challenge 主流程
    即使 review 模块出问题也能正常返回判分结果。
    """
    poem_ids = extract_wrong_poem_ids(details)
    if not poem_ids:
        return {'enqueued': 0, 'updated': 0}

    created = 0
    updated = 0
    now = timezone.now()
    try:
        with transaction.atomic():
            for poem_id in poem_ids:
                item, was_new = ReviewItem.objects.get_or_create(
                    user_id=user_id,
                    poem_id=poem_id,
                    defaults={
                        'mastery': INITIAL_MASTERY_FROM_CHALLENGE,
                        'wrong_count': 1,
                        'next_review_at': now,
                    },
                )
                if was_new:
                    created += 1
                else:
                    item.wrong_count += 1
                    item.save(update_fields=['wrong_count', 'updated_at'])
                    updated += 1
    except Exception as exc:  # noqa: BLE001 —— 兜底：review 出错不影响闯关
        log.warning('enqueue_wrong_poems failed: user=%s poem_ids=%s err=%s',
                     user_id, poem_ids, exc)
        return {'enqueued': 0, 'updated': 0, 'error': str(exc)}

    return {'enqueued': created, 'updated': updated}
