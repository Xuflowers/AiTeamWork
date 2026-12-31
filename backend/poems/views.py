"""poems 视图 —— M2 诗词库管理（SPEC §4.2 接口 #4–7 + G12 批量导入）

统一响应体（SPEC §4.1）::

    {"code": 0, "message": "ok", "data": {}}

错误码（SPEC §4.3）: 40001 参数校验失败 / 40101 未登录 / 40301 无权限 / 40401 资源不存在
"""
from django.db import transaction
from django.db.models import Q
from django.core.paginator import EmptyPage, InvalidPage
from rest_framework.decorators import api_view
from rest_framework.exceptions import NotFound
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from poets.models import Poet

from .importing import (
    first_error as _first_error,
    import_rows,
    normalize_dynasty as _normalize_dynasty,
    parse_file_rows,
)
from .models import Poem
from .serializers import (
    PoemDetailSerializer,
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


def _current_user(request):
    """取当前用户。

    M1 的 JWTAuthentication 已合入 develop，request.user 就是真实登录用户，
    DEBUG 下回退演示账号（id=1）的策略必须去掉，否则匿名也能改诗词库。
    """
    user = getattr(request, 'user', None)
    if user is not None and getattr(user, 'is_authenticated', False):
        return user
    return None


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

    def paginate_queryset(self, queryset, request, view=None):
        """页码越界当作「空页」，而不是 404。

        DRF 默认页码超出末页（含 page=abc）会抛 NotFound，前端拿到 404 只能落进
        catch 显示「诗词列表加载失败」；用户其实只是删光了最后一页，或手滑改了 URL
        里的 page。这里统一返回空列表，并让 self.page 指向末页，保证 total / page
        字段照常可用，前端就能走到正常的空态（本页空了还会自动退一页重取）。
        """
        try:
            return super().paginate_queryset(queryset, request, view=view)
        except NotFound:
            self.paginator = self.django_paginator_class(
                queryset, self.get_page_size(request))
            try:
                self.page = self.paginator.page(self.paginator.num_pages or 1)
            except (EmptyPage, InvalidPage):
                return []
            return []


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

    # 筛选也走别名归一：用户把「唐代」写进 URL / 分享链接时仍能筛到「唐」的数据
    dynasty = _normalize_dynasty(request.query_params.get('dynasty'))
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
    # 越界页会走到「空页」分支，此时 paginator.page 仍指向末页；只有空库等极端
    # 情况下才拿不到 page 对象，兜底补上 total/page，别让列表接口反手抛 500。
    total = queryset.count() if paginator.page is None else paginator.page.paginator.count
    number = 1 if paginator.page is None else paginator.page.number
    return _ok({
        'list': serializer.data,
        'total': total,
        'page': number,
        'size': paginator.page_size,
    })


# --------------------------------------------------------------------------
# 接口 #5 POST /api/v1/poems —— 新增诗词（G3 手工录入）
# --------------------------------------------------------------------------

def _with_normalized_dynasty(data):
    """返回一份新的请求数据，只把 dynasty 折成标准值，其余字段原样保留。

    手工新增/修改仍按严格口径校验（写「宋朝」照样报错），但允许「宋朝」→「宋」
    这种等价写法先归一化，避免用户在两处入口（下拉 / 手打）之间来回踩。
    """
    if not isinstance(data, dict):
        return data
    value = data.get('dynasty')
    if not isinstance(value, str):
        return data
    normalized = _normalize_dynasty(value)
    if normalized == value:
        return data
    payload = data.copy()
    payload['dynasty'] = normalized
    return payload


def _poem_create(request):
    denied = _require_admin(request)
    if denied:
        return denied

    serializer = PoemDetailSerializer(data=_with_normalized_dynasty(request.data))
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
    serializer = PoemDetailSerializer(
        poem, data=_with_normalized_dynasty(request.data), partial=partial)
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
    标题相同但正文不同不算重复（同一诗题下确有不同作品），会照常入库并在
    same_title 里列出，让用户自己判断是不是录重了。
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

    result = import_rows(rows)
    return _ok(result, message='导入完成：新增 {0} 条，跳过重复 {1} 条，失败 {2} 条'.format(
        result['created'], result['skipped'], result['failed']))


def _read_import_rows(request):
    """把请求体解析成 list[dict]，失败抛 ValueError"""
    upload = request.FILES.get('file')
    if upload is not None:
        return parse_file_rows(upload.name, upload.read())

    if isinstance(request.data, list):
        return [r for r in request.data if isinstance(r, dict)]

    if isinstance(request.data, dict):
        items = request.data.get('items')
        if isinstance(items, list):
            return [r for r in items if isinstance(r, dict)]
        if request.data.get('title'):
            return [request.data]

    raise ValueError('请求体格式不正确：请上传 file（.json/.csv）或提供 items 数组')
