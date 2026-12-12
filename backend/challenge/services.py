"""M3 闯关 —— 关卡规则、题目生成与推导（SPEC §3.2 / §3.3）

关卡与题目都不落库：
- 关卡数 = ⌊诗词总数 / 5⌋
- 每关 5 题，每题 20 分，满分 100，≥ 60 分通关
- 五种题型互不重复：choice / judge / fill / match / arrange（SPEC §3.2）

出题可重现：随机源以 `level-{levelIndex}` 为种子，同一关连续请求返回
同一批题目与顺序，为提交判分时服务端重建题目做准备。
"""
import random

from poems.models import Poem

QUESTIONS_PER_LEVEL = 5
POINTS_PER_QUESTION = 20
MAX_SCORE = QUESTIONS_PER_LEVEL * POINTS_PER_QUESTION  # 100
PASS_SCORE = 60

MAX_DIFFICULTY = 5

QUESTION_TYPES = ['choice', 'judge', 'fill', 'match', 'arrange']

TYPE_LABELS = {
    'choice': '选择题',
    'judge': '判断题',
    'fill': '填空题',
    'match': '匹配题',
    'arrange': '排序题',
}


def total_levels() -> int:
    """当前诗词库能生成的关卡总数 = ⌊诗词总数 / 5⌋（不足 5 首不成关）。"""
    return Poem.objects.count() // QUESTIONS_PER_LEVEL


def difficulty_stars(level_index: int) -> int:
    """关卡难度星级 1–5：每两关递增一星，第 9 关起固定 5 星。"""
    return min(MAX_DIFFICULTY, 1 + level_index // 2)


def split_lines(content: str):
    """把诗词正文切成句子列表，过滤过短的碎片。"""
    if not content:
        return []
    normalized = content.replace('\r\n', '\n').replace('\r', '\n')
    raw = normalized.split('\n')
    if len([chunk for chunk in raw if chunk.strip()]) <= 1:
        for separator in '。！？；':
            normalized = normalized.replace(separator, separator + '\n')
        raw = normalized.split('\n')

    lines = []
    for chunk in raw:
        piece = chunk.strip().strip('，,；;')
        if len(piece) >= 2:
            lines.append(piece)
    return lines


def poet_name(poem) -> str:
    """取诗词作者名；无作者时留空。"""
    poet = getattr(poem, 'poet', None)
    return poet.name if poet else ''


def question_id(poem_id: int, question_type: str) -> str:
    return f'{poem_id}:{question_type}'


def _build_choice(poem, rng, pool):
    """选择题：给出一句诗，问它出自哪一首（四选一）。"""
    lines = split_lines(poem.content)
    if not lines:
        return None

    stem_line = rng.choice(lines)
    correct = poem.title

    others = [other.title for other in pool if other.pk != poem.pk and other.title != correct]
    if len(others) < 3:
        return None
    rng.shuffle(others)
    options = others[:3] + [correct]
    rng.shuffle(options)

    letters = ['A', 'B', 'C', 'D']
    return {
        'stem': f'「{stem_line}」出自下列哪一首诗词？',
        'options': options,
        'answer': letters[options.index(correct)],
        'analysis': f'该句出自《{correct}》，作者 {poet_name(poem)}。',
        'payload': {},
    }


def _build_judge(poem, rng, pool):
    """判断题：一半概率给出真实归属，一半故意张冠李戴。"""
    lines = split_lines(poem.content)
    if not lines:
        return None

    stem_line = rng.choice(lines)
    others = [other.title for other in pool if other.pk != poem.pk]

    if rng.random() < 0.5 or not others:
        shown, answer = poem.title, '对'
        analysis = f'「{stem_line}」确实出自《{poem.title}》。'
    else:
        shown = rng.choice(others)
        answer = '错'
        analysis = f'「{stem_line}」出自《{poem.title}》，并非《{shown}》。'

    return {
        'stem': f'判断：「{stem_line}」出自《{shown}》。',
        'options': None,
        'answer': answer,
        'analysis': analysis,
        'payload': {},
    }


def _build_fill(poem, rng, pool):
    """填空题：挖去一句的后半段，题干以 ____ 标出空缺。"""
    lines = [line for line in split_lines(poem.content) if len(line) >= 4]
    if not lines:
        return None

    line = rng.choice(lines)
    cut = max(1, len(line) // 2)
    visible, hidden = line[:cut], line[cut:]
    if not hidden:
        return None

    return {
        'stem': f'补全诗句：{visible}____',
        'options': None,
        'answer': hidden,
        'analysis': f'完整诗句为「{line}」，出自《{poem.title}》。',
        'payload': {},
    }


def _build_match(poem, rng, pool):
    """匹配题：四首诗词与其作者连线，answer 为「标题 → 作者」映射。"""
    candidates = [poem]
    others = [other for other in pool if other.pk != poem.pk and other.poet_id]
    rng.shuffle(others)
    candidates.extend(others[:3])

    if len(candidates) < 4:
        return None

    mapping = {}
    for item in candidates:
        if not item.title or item.title in mapping:
            return None
        mapping[item.title] = poet_name(item) or '佚名'

    left = [item.title for item in candidates]
    right = sorted({author for author in mapping.values()})
    if len(right) < 2:
        return None
    rng.shuffle(left)
    rng.shuffle(right)

    return {
        'stem': '将下列诗词与其作者正确连线。',
        'options': {'left': left, 'right': right},
        'answer': mapping,
        'analysis': '；'.join(f'《{t}》—— {a}' for t, a in mapping.items()) + '。',
        'payload': {},
    }


def _build_arrange(poem, rng, pool):
    """排序题：把打乱的句子排回正确顺序，answer 为正确顺序数组。"""
    lines = split_lines(poem.content)
    if len(lines) < 3:
        return None

    correct = lines[:4]
    shuffled = correct[:]
    rng.shuffle(shuffled)
    if shuffled == correct and len(correct) > 1:
        shuffled = shuffled[1:] + shuffled[:1]

    return {
        'stem': f'把《{poem.title}》的句子按正确顺序排列。',
        'options': {'items': shuffled},
        'answer': correct,
        'analysis': f'正确顺序：{" / ".join(correct)}',
        'payload': {},
    }


BUILDERS = {
    'choice': _build_choice,
    'judge': _build_judge,
    'fill': _build_fill,
    'match': _build_match,
    'arrange': _build_arrange,
}


def _candidate_poems(level_index: int, pool):
    """按关卡种子打乱后的候选诗词池（供题型降级时依次尝试）。"""
    picker = random.Random(f'level-{level_index}')
    shuffled = pool[:]
    picker.shuffle(shuffled)
    return shuffled


def _attempt(poem, question_type, level_index, pool):
    """尝试为某首诗生成某题型；素材不足返回 None。"""
    question = BUILDERS[question_type](
        poem, random.Random(f'{level_index}|{poem.pk}|{question_type}'), pool,
    )
    if question is None:
        return None
    question['question_id'] = question_id(poem.pk, question_type)
    question['type'] = question_type
    question['type_label'] = TYPE_LABELS[question_type]
    return question


def build_level(level_index: int):
    """生成第 N 关的 5 道题。

    优先让五种题型各出现一次。题库不完整时（诗词缺作者、正文过短等），
    某题型可能凑不出素材，此时**降级**：先换别的诗词试同题型，仍不行就用
    其他可用题型补位，最后才允许同题型在不同诗词上重复，务必凑满 5 题，
    不因题库不完整而整关崩掉（#39）。

    返回 `(questions, error)`；关卡越界、或素材少到出不满 5 题时 questions 为 None。
    """
    pool = list(Poem.objects.select_related('poet').order_by('pk'))
    if level_index < 0 or level_index >= total_levels():
        return None, f'关卡不存在：共 {total_levels()} 关'

    picker = random.Random(f'level-{level_index}')
    preferred_types = QUESTION_TYPES[:]
    picker.shuffle(preferred_types)

    candidates = _candidate_poems(level_index, pool)
    questions = []
    used_poem_ids = set()

    def take(poem, question_type):
        question = _attempt(poem, question_type, level_index, pool)
        if question is None:
            return False
        questions.append(question)
        used_poem_ids.add(poem.pk)
        return True

    # 第一轮：五种题型各取一道，每题用不同的诗词
    for question_type in preferred_types:
        if len(questions) >= QUESTIONS_PER_LEVEL:
            break
        for poem in candidates:
            if poem.pk not in used_poem_ids and take(poem, question_type):
                break

    # 第二轮：用尚未出现的题型补位（题型不重复，题目不重复）
    if len(questions) < QUESTIONS_PER_LEVEL:
        used_types = {question['type'] for question in questions}
        spare_types = [t for t in QUESTION_TYPES if t not in used_types]
        for question_type in spare_types:
            if len(questions) >= QUESTIONS_PER_LEVEL:
                break
            for poem in candidates:
                if poem.pk not in used_poem_ids and take(poem, question_type):
                    break

    # 第三轮：题型也不得不重复时，同题型换不同诗词再出
    if len(questions) < QUESTIONS_PER_LEVEL:
        for question_type in QUESTION_TYPES:
            if len(questions) >= QUESTIONS_PER_LEVEL:
                break
            for poem in candidates:
                if len(questions) >= QUESTIONS_PER_LEVEL:
                    break
                if poem.pk not in used_poem_ids and take(poem, question_type):
                    break

    if len(questions) < QUESTIONS_PER_LEVEL:
        return None, (
            '题库数据不足：仅能出 %d 题，需要 %d 题'
            % (len(questions), QUESTIONS_PER_LEVEL)
        )

    return questions, None


def public_question(question: dict) -> dict:
    """出题时下发给前端的字段——不含答案与解析。"""
    return {
        'question_id': question['question_id'],
        'type': question['type'],
        'type_label': question['type_label'],
        'stem': question['stem'],
        'options': question.get('options'),
        'payload': question.get('payload') or {},
    }


# --------------------------------------------------------------------------
# 判分（SPEC §3.3）
# --------------------------------------------------------------------------

def normalize_text(value) -> str:
    """去掉空白与常见中英文标点，便于用户手输比对时容错。"""
    text = str(value or '')
    for char in ' \t\r\n\u3000，,。.；;！!？?、：:“”"\'（）()《》<>':
        text = text.replace(char, '')
    return text


def _is_correct(question_type: str, expected, actual) -> bool:
    """按题型比较用户作答与正确答案。"""
    if actual is None:
        return False

    if question_type in ('choice', 'judge'):
        return str(actual).strip().upper() == str(expected).strip().upper()

    if question_type == 'fill':
        return normalize_text(actual) == normalize_text(expected)

    if question_type == 'arrange':
        if not isinstance(actual, list) or not isinstance(expected, list):
            return False
        if len(actual) != len(expected):
            return False
        return [normalize_text(item) for item in actual] == [
            normalize_text(item) for item in expected
        ]

    if question_type == 'match':
        if not isinstance(actual, dict) or not isinstance(expected, dict):
            return False
        if set(actual.keys()) != set(expected.keys()):
            return False
        return all(
            normalize_text(actual[key]) == normalize_text(expected[key])
            for key in expected
        )

    return False


def grade_level(level_index: int, answers):
    """按关卡序号重建题目并判分。

    参数 ``answers`` 为 ``[{question_id, answer}, ...]``；返回
    ``(graded, error)``，``graded`` 含得分与逐题明细。只统计该关真实存在的题目，
    多传或伪造的题目标识被忽略，不会被计入得分。
    """
    questions, error = build_level(level_index)
    if error:
        return None, error

    submitted = {}
    for item in answers:
        submitted[str(item.get('question_id', ''))] = item.get('answer')

    details = []
    score = 0
    correct_count = 0

    for question in questions:
        qid = question['question_id']
        user_answer = submitted.get(qid)
        correct = _is_correct(question['type'], question['answer'], user_answer)
        points = POINTS_PER_QUESTION if correct else 0

        score += points
        if correct:
            correct_count += 1

        details.append({
            'question_id': qid,
            # poem_id 显式下发：结果页要按题调 #26 AI 讲解，而 #26 需要 poem_id。
            # 不让前端从 question_id 反解——那个格式对前端不透明（SPEC §4.2 #10）。
            'poem_id': int(str(qid).split(':', 1)[0]),
            'type': question['type'],
            'type_label': question['type_label'],
            'stem': question['stem'],
            'your_answer': user_answer,
            'correct_answer': question['answer'],
            'correct': correct,
            'analysis': question['analysis'],
            'points': points,
        })

    return {
        'score': score,
        'max_score': MAX_SCORE,
        'pass_score': PASS_SCORE,
        'passed': score >= PASS_SCORE,
        'correct_count': correct_count,
        'details': details,
    }, None
