"""诗词导入的公共实现（CSV / JSON / txt / md）

从 `poems.views` 抽出来的原因：导入逻辑现在有两个入口 ——

1. 诗词库管理页的「批量导入」（POST /api/v1/poems/import）；
2. 资料管理页上传诗词数据文件后的「导入诗词库」
   （POST /api/v1/knowledge/documents/{id}/poem-import）。

两处必须用同一套解析、校验、去重规则，否则同一份文件从两个入口导入会得到
不同结果。本模块只管「把文件变成 Poem 记录」，不碰 HTTP，方便直接单测。

去重口径（与既有行为一致）：标题 + 正文完全相同视为重复，计入 skipped；
标题相同正文不同会照常入库，并在 same_title 里提示，由人判断是否录重。
"""
from __future__ import annotations

import csv
import io
import json
import re

from poets.models import Poet

from .models import Poem
from .serializers import PoemImportSerializer

# 朝代枚举的「宽松写法」→ 标准值。
# 导入是给人填 Excel 的，写「唐代」「宋朝」比选下拉更自然；但库里必须只存标准值，
# 否则前端朝代下拉筛不到、M6 诗人页的朝代分组也会漏。手工新增仍严格要求标准值。
DYNASTY_ALIASES = {
    '唐代': '唐', '唐朝': '唐',
    '宋代': '宋', '宋朝': '宋',
    '汉代': '汉', '汉朝': '汉',
    '秦代': '秦', '秦朝': '秦',
    '隋代': '隋', '隋朝': '隋',
    '元代': '元', '元朝': '元',
    '明代': '明', '明朝': '明',
    '清代': '清', '清朝': '清',
    '先秦时期': '先秦',
}


def normalize_dynasty(value):
    """把朝代别名折成模型 choices 里的标准值；认不出就原样返回，交给序列化器报错。"""
    text = (value or '').strip()
    return DYNASTY_ALIASES.get(text, text)


def first_error(errors):
    """把 DRF 的嵌套错误压成一句人话"""
    if isinstance(errors, dict):
        for field, value in errors.items():
            msg = first_error(value)
            return msg if field == 'non_field_errors' else f'{field}: {msg}'
        return '参数校验失败'
    if isinstance(errors, list) and errors:
        return first_error(errors[0])
    return str(errors)


# ---------------------------------------------------------------------------
# CSV / JSON 解析
# ---------------------------------------------------------------------------

def parse_json_rows(raw: bytes) -> list[dict]:
    try:
        payload = json.loads(raw.decode('utf-8-sig'))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError('JSON 解析失败：{0}'.format(exc)) from exc

    if isinstance(payload, dict):
        payload = payload.get('items', [])
    if not isinstance(payload, list):
        raise ValueError('JSON 内容必须是数组或 {"items": [...]}')
    return [row for row in payload if isinstance(row, dict)]


def parse_csv_rows(raw: bytes) -> list[dict]:
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError as exc:
        raise ValueError('CSV 需为 UTF-8 编码') from exc

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or 'title' not in reader.fieldnames:
        raise ValueError('CSV 表头必须包含 title 与 content')

    rows = []
    for record in reader:
        row = {(key or '').strip(): (value or '').strip() for key, value in record.items()}
        tags = row.get('tags') or ''
        row['tags'] = [t.strip() for t in tags.replace('|', ',').split(',') if t.strip()] if tags else []
        if row.get('poet_id') and not str(row['poet_id']).isdigit():
            row.pop('poet_id')
        rows.append(row)
    return rows


def parse_file_rows(filename: str, raw: bytes) -> list[dict]:
    """按扩展名解析 CSV / JSON 文件。"""
    name = (filename or '').lower()
    if name.endswith('.json'):
        return parse_json_rows(raw)
    if name.endswith('.csv'):
        return parse_csv_rows(raw)
    raise ValueError('仅支持 .json 或 .csv 数据文件')


# ---------------------------------------------------------------------------
# txt / md 固定排版解析
# ---------------------------------------------------------------------------
#
# 约定（写进资料管理页的提示文案）：
#
#     《静夜思》
#     李白 · 唐
#     床前明月光
#     疑是地上霜
#                          ← 空行分隔下一首
#     《春望》
#     作者：杜甫  朝代：唐
#     国破山河在
#     ...
#
# 识别规则刻意保守：只认带书名号《》的标题行，正文一直收到下一个标题或空行，
# 这样讲义里那些「## 一、李白的浪漫主义」小标题不会被误当成诗词。

_TITLE_RE = re.compile(r'^《(.+?)》\s*(.*)$')
_HEADING_TITLE_RE = re.compile(r'^#{1,6}\s*《(.+?)》\s*(.*)$')
_AUTHOR_LABEL_RE = re.compile(r'^作者[:：]\s*(.+)$')
_DYNASTY_LABEL_RE = re.compile(r'^朝代[:：]\s*(.+)$')
_DYNASTY_POET_RE = re.compile(r'^(先秦|汉|魏晋|南北朝|隋|唐|五代|宋|元|明|清)\s*[·•・]\s*([\u4e00-\u9fa5]{2,8})$')
_POET_DYNASTY_DOT_RE = re.compile(r'^([\u4e00-\u9fa5]{2,8})\s*[·•・]\s*(先秦|汉|魏晋|南北朝|隋|唐|五代|宋|元|明|清)$')
_POET_DYNASTY_PAREN_RE = re.compile(r'^([\u4e00-\u9fa5]{2,8})\s*[（(]\s*([\u4e00-\u9fa5]{1,4})\s*[)）]$')
_POET_ONLY_RE = re.compile(r'^[\u4e00-\u9fa5]{2,6}$')


def _known_poet(name: str) -> bool:
    """平台里已有的诗人（用于认出「李白」这种纯姓名行）。"""
    return Poet.objects.filter(name=name).exists()


def _split_meta(line: str):
    """尝试把一行解析成 (poet_name, dynasty)；不是作者行就返回 (None, None)。"""
    text = line.strip()
    if not text:
        return None, None

    match = _AUTHOR_LABEL_RE.match(text)
    if match:
        return match.group(1).strip(), None

    match = _DYNASTY_LABEL_RE.match(text)
    if match:
        return None, normalize_dynasty(match.group(1))

    match = _DYNASTY_POET_RE.match(text)
    if match:
        return match.group(2), match.group(1)

    match = _POET_DYNASTY_DOT_RE.match(text)
    if match:
        return match.group(1), match.group(2)

    match = _POET_DYNASTY_PAREN_RE.match(text)
    if match:
        return match.group(1), normalize_dynasty(match.group(2))

    # 纯姓名行（如「李白」）：必须能在诗人库里查到才认。
    # 只靠「2-6 个汉字」判断会把「床前明月光」这种五言句当成作者，必须靠数据兜底。
    if _POET_ONLY_RE.match(text) and _known_poet(text):
        return text, None
    return None, None


def parse_poem_text(text: str) -> list[dict]:
    """把 txt/md 的固定排版拆成 [{title, content, poet_name, dynasty}]。

    没识别到任何《标题》时抛 ValueError —— 与其硬塞一条垃圾数据，
    不如让管理员回去改排版（预览会显示这条错误原因）。
    """
    rows: list[dict] = []
    current = None
    pending_meta = False  # 刚读到标题，下一行可能是作者/朝代
    body: list[str] = []

    def flush():
        if current is None:
            return
        content = '\n'.join(line for line in body if line.strip()).strip()
        rows.append({
            'title': current['title'],
            'content': content,
            'poet_name': current.get('poet_name', ''),
            'dynasty': current.get('dynasty', ''),
        })

    for raw_line in (text or '').splitlines():
        line = raw_line.strip()

        title_match = _HEADING_TITLE_RE.match(line) or _TITLE_RE.match(line)
        if title_match:
            flush()
            tail = title_match.group(2).strip()
            current = {'title': title_match.group(1).strip()}
            body = []
            pending_meta = True
            if tail:
                poet, dynasty = _split_meta(tail)
                if poet:
                    current['poet_name'] = poet
                if dynasty:
                    current['dynasty'] = dynasty
            continue

        if current is None:
            continue  # 第一首之前的说明文字直接忽略

        if not line:
            if body:
                # 空行出现在正文之后：一首诗结束
                flush()
                current = None
                body = []
                pending_meta = False
            continue

        if pending_meta:
            poet, dynasty = _split_meta(line)
            # 只有「短且像人名/朝代」的行才当元信息，否则视为正文首句
            if (poet or dynasty) and len(line) <= 30:
                if poet and not current.get('poet_name'):
                    current['poet_name'] = poet
                if dynasty and not current.get('dynasty'):
                    current['dynasty'] = dynasty
                continue
            pending_meta = False

        body.append(line)

    flush()

    if not rows:
        raise ValueError('没有识别到诗词，请确认每首以《标题》开头，作者写在下一行')
    return rows


# ---------------------------------------------------------------------------
# 校验与写库
# ---------------------------------------------------------------------------

def validate_rows(rows: list[dict]) -> list[dict]:
    """逐条校验，返回 [{row, error, exists}]。

    error 为 None 表示可以入库；exists=True 表示标题+正文已存在（重复）。
    预览和导入共用本函数，保证「预览看到能导的」和「实际导进去的」一致。
    """
    results = []
    for row in rows:
        candidate = row
        if isinstance(row, dict) and 'dynasty' in row:
            candidate = {**row, 'dynasty': normalize_dynasty(row.get('dynasty'))}

        serializer = PoemImportSerializer(data=candidate)
        if not serializer.is_valid():
            results.append({'row': candidate, 'error': first_error(serializer.errors), 'exists': False})
            continue

        data = serializer.validated_data
        title = data['title'].strip()
        content = data['content'].strip()
        exists = Poem.objects.filter(title=title, content=content).exists()
        results.append({
            'row': candidate,
            'error': None,
            'exists': exists,
            'data': data,
            'title': title,
            'content': content,
        })
    return results


def resolve_poet(data):
    """按 poet_id 或 poet_name 定位诗人；poet_name 未命中时自动建档

    自动建档的诗人同样只能落标准朝代值：早先这里直接把 data['dynasty'] 写进
    Poet.dynasty，导入「宋朝」会顺手造出一个朝代越界的诗人，往后下拉框里
    就带着脏选项。归一化后仍不是合法值的，退到「其他」。
    """
    poet_id = data.get('poet_id')
    if poet_id:
        return Poet.objects.filter(pk=poet_id).first()

    name = (data.get('poet_name') or '').strip()
    if not name:
        return None

    poet = Poet.objects.filter(name=name).first()
    if poet is None:
        dynasty = normalize_dynasty(data.get('dynasty'))
        valid = {choice for choice, _label in Poet.Dynasties.choices}
        poet = Poet.objects.create(
            name=name,
            dynasty=dynasty if dynasty in valid else Poet.Dynasties.OTHER,
        )
    return poet


def import_rows(rows: list[dict]) -> dict:
    """把校验通过的条目写进诗词库，返回统计结果（结构供两个入口共用）。"""
    created = 0
    skipped = 0
    errors = []
    same_title = []

    for index, checked in enumerate(validate_rows(rows), start=1):
        if checked['error']:
            errors.append({
                'index': index,
                'title': str(checked['row'].get('title', ''))[:50],
                'reason': checked['error'],
            })
            continue

        if checked['exists']:
            skipped += 1
            continue

        data = checked['data']
        title = checked['title']
        content = checked['content']

        if Poem.objects.filter(title=title).exists():
            same_title.append(title[:50])

        poet = resolve_poet(data)
        if data.get('poet_id') and poet is None:
            errors.append({
                'index': index,
                'title': title[:50],
                'reason': '诗人 id={0} 不存在'.format(data['poet_id']),
            })
            continue

        try:
            Poem.objects.create(
                title=title,
                content=content,
                dynasty=(data.get('dynasty') or (poet.dynasty if poet else '') or ''),
                poet=poet,
                translation=data.get('translation') or '',
                appreciation=data.get('appreciation') or '',
                tags=data.get('tags') or [],
            )
            created += 1
        except Exception as exc:  # noqa: BLE001 —— 单条失败不中断整批
            errors.append({'index': index, 'title': title[:50], 'reason': str(exc)})

    return {
        'created': created,
        'skipped': skipped,
        'failed': len(errors),
        'errors': errors[:50],
        'same_title': same_title[:20],
    }
