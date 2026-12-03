"""poems 视图 —— M2 诗词库管理（SPEC §4.2 接口 #4–7 + G12 批量导入）

统一响应体（SPEC §4.1）::

    {"code": 0, "message": "ok", "data": {}}

错误码（SPEC §4.3）: 40001 参数校验失败 / 40101 未登录 / 40301 无权限 / 40401 资源不存在
"""
import csv
import io
import json

from django.conf import settings
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Q
from rest_framework.decorators import api_view
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from poets.models import Poet

from .models import Poem
from .serializers import (
    PoemDetailSerializer,
    PoemImportSerializer,
    PoemListSerializer,
)


# --------------------------------------------------------------------------
# 统一响应与权限
# --------------------------------------------------------------------------

def _ok(data=None, message="ok", code=0):
    """成功响应 —— 与 review/views.py 的 _ok 保持一致"""
    return Response({'code': code, 'message': message, 'data': data})


def _err(message, code, http_status=400):
    """失败响应"""
    return Response({'code': code, 'message': message, 'data': None},
                    status=http_status)


def _first_error(errors):
    """把 DRF 的嵌套错误压成一句人话"""
    if isinstance(errors, dict):
        for field, value in errors.items():
            msg = _first_error(value)
            return msg if field == 'non_field_errors' else f'{field}: {msg}'
        return '参数校验失败'
    if isinstance(errors, list) and errors:
        return _first_error(errors[0])
    return str(errors)


def _current_user(request):
    """取当前用户。

    TODO(M1): users 应用的 JWTAuthentication 尚未实现
    （backend/users/authentication.py 的 authenticate 目前直接 return None），
    在 JWT 落地前沿用 review/views.py 的演示账号策略，一律视为演示管理员 id=1；
    JWT 合入后本函数改为直接返回 request.user 即可，调用方无需改动。
    """
    user = getattr(request, 'user', None)
    if user is not None and getattr(user, 'is_authenticated', False):
        return user
    if not settings.DEBUG:
        return None
    return User.objects.filter(pk=1).first()


def _require_admin(request):
    """写操作（新增/修改/删除/导入）的角色校验（DEVELOPMENT.md 安全红线第 4 条）

    通过返回 None，不通过返回错误 Response。
    """
    user = _current_user(request)
    if user is None:
        return _err('未登录', 40101, 401)
    if not (getattr(user, 'is_staff', False) or getattr(user, 'is_superuser', False)):
        return _err('无权限：仅管理员可维护诗词库', 40301, 403)
    return None


# --------------------------------------------------------------------------
# 接口 #4 GET /api/v1/poems —— 列表 / 筛选（朝代、作者、标签、关键字、分页）
# --------------------------------------------------------------------------

class PoemPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'size'
    max_page_size = 100


@api_view(['GET', 'POST'])
def poem_collection(request):
    """接口 #4 GET（列表）与 #5 POST（新增）共用 /api/v1/poems"""
    if request.method == 'POST':
        return _poem_create(request)
    return _poem_list(request)


def _poem_list(request):
    """诗词列表。

    查询参数：
    - page     页码，默认 1
    - size     每页条数，默认 10，最大 100
    - dynasty  按朝代筛选（精确，如「唐」）
    - poet     按作者筛选：传 id 精确匹配，传姓名按名字模糊匹配
    - tag      按标签筛选（tags 数组里包含该值）
    - keyword  标题或正文模糊搜索
    """
    queryset = Poem.objects.select_related('poet').all()

    dynasty = (request.query_params.get('dynasty') or '').strip()
    if dynasty:
        queryset = queryset.filter(dynasty=dynasty)

    poet = (request.query_params.get('poet') or '').strip()
    if poet:
        if poet.isdigit():
            queryset = queryset.filter(poet_id=int(poet))
        else:
            queryset = queryset.filter(poet__name__icontains=poet)

    tag = (request.query_params.get('tag') or '').strip()
    if tag:
        queryset = queryset.filter(tags__contains=[tag])

    keyword = (request.query_params.get('keyword') or '').strip()
    if keyword:
        queryset = queryset.filter(Q(title__icontains=keyword) | Q(content__icontains=keyword))

    paginator = PoemPagination()
    page = paginator.paginate_queryset(queryset, request)
    serializer = PoemListSerializer(page, many=True)
    return _ok({
        'list': serializer.data,
        'total': paginator.page.paginator.count,
        'page': paginator.page.number,
        'size': paginator.page_size,
    })


# --------------------------------------------------------------------------
# 接口 #5 POST /api/v1/poems —— 新增诗词（G3 手工录入）
# --------------------------------------------------------------------------

def _poem_create(request):
    denied = _require_admin(request)
    if denied:
        return denied

    serializer = PoemDetailSerializer(data=request.data)
    if not serializer.is_valid():
        return _err(_first_error(serializer.errors), 40001, 400)

    poem = serializer.save()
    return _ok(PoemDetailSerializer(poem).data, message='新增成功')


# --------------------------------------------------------------------------
# 接口 #6 PUT /api/v1/poems/{id} —— 修改诗词
# --------------------------------------------------------------------------

@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
def poem_detail(request, pk):
    """单个诗词：GET 详情、#6 PUT/PATCH 修改、#7 DELETE 删除 —— 同一路径按方法分派"""
    if request.method == 'GET':
        return _poem_retrieve(request, pk)
    if request.method == 'DELETE':
        return _poem_delete(request, pk)
    return _poem_update(request, pk)


def _poem_retrieve(request, pk):
    """详情查询（登录用户均可读，编辑回填与前台阅读都用它）"""
    poem = Poem.objects.select_related('poet').filter(pk=pk).first()
    if poem is None:
        return _err('诗词不存在', 40401, 404)
    return _ok(PoemDetailSerializer(poem).data)


def _poem_update(request, pk):
    denied = _require_admin(request)
    if denied:
        return denied

    poem = Poem.objects.filter(pk=pk).first()
    if poem is None:
        return _err('诗词不存在', 40401, 404)

    partial = request.method == 'PATCH'
    serializer = PoemDetailSerializer(poem, data=request.data, partial=partial)
    if not serializer.is_valid():
        return _err(_first_error(serializer.errors), 40001, 400)

    poem = serializer.save()
    return _ok(PoemDetailSerializer(poem).data, message='修改成功')


# --------------------------------------------------------------------------
# 接口 #7 DELETE /api/v1/poems/{id} —— 删除诗词
# --------------------------------------------------------------------------

def _poem_delete(request, pk):
    """删除诗词。

    需求文档 F4：删除后关联的闯关 / 复习记录要有兜底处理。
    ReviewItem.poem 是 CASCADE（review 模块由 M4 负责人维护，不在 M2 的目录边界内），
    因此这里在删除前先统计受影响的复习记录条数并随响应返回，让前端二次确认弹窗
    能明确告知用户「将同时移除 N 条复习记录」，删除本身由数据库级联完成。
    """
    denied = _require_admin(request)
    if denied:
        return denied

    poem = Poem.objects.filter(pk=pk).first()
    if poem is None:
        return _err('诗词不存在', 40401, 404)

    review_count = poem.review_items.count()
    title = poem.title

    with transaction.atomic():
        poem.delete()

    message = f'已删除《{title}》'
    if review_count:
        message += f'，同时移除 {review_count} 条关联复习记录'

    return _ok({'id': pk, 'title': title, 'deleted_review_items': review_count},
               message=message)


# --------------------------------------------------------------------------
# G12 POST /api/v1/poems/import —— 批量导入（JSON / CSV）
# --------------------------------------------------------------------------

@api_view(['POST'])
def poem_import(request):
    """批量导入诗词，支持 JSON 与 CSV。

    JSON 请求体两种形态（任选其一）:

        {"items": [{"title": "...", "content": "..."}, ...]}
        [{"title": "...", "content": "..."}, ...]

    CSV 上传（multipart/form-data，字段名 file），表头：
        title,content,dynasty,poet_name,translation,appreciation,tags
    其中 tags 用竖线分隔，如「唐诗|思乡」。

    去重规则：标题 + 正文完全相同视为重复，计入 skipped，不报错。
    单条失败不影响其余条目，全部结果汇总返回。
    """
    denied = _require_admin(request)
    if denied:
        return denied

    try:
        rows = _read_import_rows(request)
    except ValueError as exc:
        return _err(str(exc), 40001, 400)

    if not rows:
        return _err('没有可导入的数据', 40001, 400)

    created = 0
    skipped = 0
    errors = []

    for index, row in enumerate(rows, start=1):
        serializer = PoemImportSerializer(data=row)
        if not serializer.is_valid():
            errors.append({
                'index': index,
                'title': str(row.get('title', ''))[:50],
                'reason': _first_error(serializer.errors),
            })
            continue

        data = serializer.validated_data
        title = data['title'].strip()
        content = data['content'].strip()

        if Poem.objects.filter(title=title, content=content).exists():
            skipped += 1
            continue

        poet = _resolve_poet(data)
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

    return _ok({
        'created': created,
        'skipped': skipped,
        'failed': len(errors),
        'errors': errors[:50],
    }, message='导入完成：新增 {0} 条，跳过重复 {1} 条，失败 {2} 条'.format(
        created, skipped, len(errors)))


def _read_import_rows(request):
    """把请求体解析成 list[dict]，失败抛 ValueError"""
    upload = request.FILES.get('file')
    if upload is not None:
        raw = upload.read()
        name = (upload.name or '').lower()
        if name.endswith('.json'):
            return _parse_json_rows(raw)
        if name.endswith('.csv'):
            return _parse_csv_rows(raw)
        raise ValueError('仅支持 .json 或 .csv 文件')

    if isinstance(request.data, list):
        return [r for r in request.data if isinstance(r, dict)]

    if isinstance(request.data, dict):
        items = request.data.get('items')
        if isinstance(items, list):
            return [r for r in items if isinstance(r, dict)]
        if request.data.get('title'):
            return [request.data]

    raise ValueError('请求体格式不正确：请上传 file（.json/.csv）或提供 items 数组')


def _parse_json_rows(raw):
    try:
        payload = json.loads(raw.decode('utf-8-sig'))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError('JSON 解析失败：{0}'.format(exc)) from exc

    if isinstance(payload, dict):
        payload = payload.get('items', [])
    if not isinstance(payload, list):
        raise ValueError('JSON 内容必须是数组或 {"items": [...]}')
    return [r for r in payload if isinstance(r, dict)]


def _parse_csv_rows(raw):
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError as exc:
        raise ValueError('CSV 需为 UTF-8 编码') from exc

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or 'title' not in reader.fieldnames:
        raise ValueError('CSV 表头必须包含 title 与 content')

    rows = []
    for record in reader:
        row = {(k or '').strip(): (v or '').strip() for k, v in record.items()}
        tags = row.get('tags') or ''
        row['tags'] = [t.strip() for t in tags.replace('|', ',').split(',') if t.strip()] if tags else []
        if row.get('poet_id') and not str(row['poet_id']).isdigit():
            row.pop('poet_id')
        rows.append(row)
    return rows


def _resolve_poet(data):
    """按 poet_id 或 poet_name 定位诗人；poet_name 未命中时自动建档"""
    poet_id = data.get('poet_id')
    if poet_id:
        return Poet.objects.filter(pk=poet_id).first()

    name = (data.get('poet_name') or '').strip()
    if not name:
        return None

    poet = Poet.objects.filter(name=name).first()
    if poet is None:
        poet = Poet.objects.create(name=name, dynasty=(data.get('dynasty') or '') or '其他')
    return poet
