"""知识库管理接口（仅管理员）

    GET    /api/v1/knowledge/documents             资料列表
    POST   /api/v1/knowledge/documents             上传资料（multipart，字段 file + title）
    GET    /api/v1/knowledge/documents/{id}/preview 预览抽取出的正文
    POST   /api/v1/knowledge/documents/{id}/ingest  入库 / 重新入库
    DELETE /api/v1/knowledge/documents/{id}         删除资料（含向量与原始文件）

上传与入库分成两步，是为了让管理员先看清切出来的正文、再决定是否写进向量库；
「重新入库」复用同一个 ingest 接口（会先删旧块再写新块）。

错误口径沿用项目统一业务码：40001 参数错误、40401 不存在、
50301 向量服务不可用（Key 缺失 / Chroma 未启动 / 上游报错）。
"""
from __future__ import annotations

import logging
from pathlib import Path

from django.conf import settings
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from poetry_platform.codes import (
    CODE_AI_UNAVAILABLE,
    CODE_BAD_REQUEST,
    CODE_NOT_FOUND,
    HTTP_200,
    HTTP_400,
    HTTP_404,
    HTTP_503,
)
from users.permissions import IsAdminRole

from . import services
from .models import KbDocument

logger = logging.getLogger(__name__)


def _ok(data=None, message='ok', code=0, http_status=HTTP_200) -> Response:
    resp = Response({'code': code, 'message': message, 'data': data})
    resp.status_code = http_status
    return resp


def _err(code: int, message: str, http_status: int) -> Response:
    return _ok(data=None, message=message, code=code, http_status=http_status)


def _serialize(document: KbDocument) -> dict:
    return {
        'id': document.pk,
        'title': document.title,
        'kind': document.kind,
        'original_name': document.original_name,
        'ext': document.ext,
        'size': document.size,
        'ingested': document.ingested,
        'chunk_count': document.chunk_count,
        'poem_imported': document.poem_imported,
        'poem_imported_count': document.poem_imported_count,
        'error': document.error,
        'uploaded_by': getattr(document.uploaded_by, 'username', '') if document.uploaded_by else '',
        'created_at': document.created_at.isoformat(),
    }


def _get_document(doc_id: int):
    return KbDocument.objects.filter(pk=doc_id).first()


# ---------------------------------------------------------------------------
# 列表 / 上传
# ---------------------------------------------------------------------------

@api_view(['GET', 'POST'])
@permission_classes([IsAdminRole])
def document_collection(request):
    """GET 列表；POST 上传一份资料（只落盘 + 建记录，入库需再调 ingest）。"""
    if request.method == 'GET':
        documents = KbDocument.objects.all()
        return _ok(
            {
                'items': [_serialize(document) for document in documents],
                'count': documents.count(),
                # 管理页据此提示「先启动 Chroma / 补 Key」，避免入库时才踩坑
                'health': services.health(),
            }
        )

    upload = request.FILES.get('file')
    if upload is None:
        return _err(CODE_BAD_REQUEST, '请选择要上传的文件（字段名 file）', HTTP_400)

    kind = (request.data.get('kind') or KbDocument.KIND_DOC).strip().upper()
    if kind not in (KbDocument.KIND_DOC, KbDocument.KIND_POEM):
        return _err(CODE_BAD_REQUEST, 'kind 只能是 DOC（学习资料）或 POEM（诗词数据）', HTTP_400)

    allowed_exts = services.POEM_EXTS if kind == KbDocument.KIND_POEM else services.ALLOWED_EXTS
    original_name = Path(upload.name or '').name
    suffix = Path(original_name).suffix.lower()
    if suffix not in allowed_exts:
        allowed_text = ' / '.join(ext.lstrip('.') for ext in allowed_exts)
        return _err(
            CODE_BAD_REQUEST,
            f'不支持的文件类型：{suffix or "未知"}，{ "诗词数据" if kind == KbDocument.KIND_POEM else "学习资料"}只支持 {allowed_text}',
            HTTP_400,
        )

    max_bytes = settings.KB_MAX_UPLOAD_MB * 1024 * 1024
    if upload.size > max_bytes:
        return _err(
            CODE_BAD_REQUEST,
            f'文件超过 {settings.KB_MAX_UPLOAD_MB}MB 上限，请拆分后再上传',
            HTTP_400,
        )

    title = (request.data.get('title') or '').strip() or Path(original_name).stem
    disk_name = services.build_disk_name(original_name)
    target = services.document_path(disk_name)

    try:
        with open(target, 'wb') as handle:
            for chunk in upload.chunks():
                handle.write(chunk)
    except OSError as exc:
        logger.exception('[KB] 保存上传文件失败')
        return _err(CODE_BAD_REQUEST, f'文件保存失败：{exc}', HTTP_400)

    document = KbDocument.objects.create(
        title=title[:200],
        kind=kind,
        original_name=original_name[:255],
        disk_name=disk_name,
        ext=suffix.lstrip('.'),
        size=upload.size,
        ingested=False,
        uploaded_by=request.user,
    )
    logger.info('[KB] 管理员 %s 上传%s %s（%s 字节）',
                request.user.pk, '诗词数据' if kind == KbDocument.KIND_POEM else '资料',
                document.pk, document.size)
    message = '上传成功，请先「解析预览」再导入诗词库' if kind == KbDocument.KIND_POEM \
        else '上传成功，请预览后点击入库'
    return _ok(_serialize(document), message=message)


# ---------------------------------------------------------------------------
# 预览 / 入库 / 删除
# ---------------------------------------------------------------------------

@api_view(['GET'])
@permission_classes([IsAdminRole])
def document_preview(request, doc_id: int):
    """返回抽取出的正文前 3000 字，供管理页预览。"""
    document = _get_document(doc_id)
    if document is None:
        return _err(CODE_NOT_FOUND, '资料不存在', HTTP_404)

    path = services.document_path(document.disk_name)
    if not path.exists():
        return _err(CODE_BAD_REQUEST, '原始文件已丢失，请删除后重新上传', HTTP_400)

    try:
        text = services.extract_text(path)
    except services.DocumentError as exc:
        return _err(CODE_BAD_REQUEST, str(exc), HTTP_400)
    except Exception as exc:  # noqa: BLE001
        logger.exception('[KB] 预览解析失败')
        return _err(CODE_BAD_REQUEST, f'解析失败：{exc}', HTTP_400)

    return _ok(
        {
            'id': document.pk,
            'title': document.title,
            'original_name': document.original_name,
            'text_length': len(text),
            'truncated': len(text) > services.PREVIEW_CHARS,
            'content': text[: services.PREVIEW_CHARS],
        }
    )


@api_view(['POST'])
@permission_classes([IsAdminRole])
def document_ingest(request, doc_id: int):
    """入库 / 重新入库：切块 → 向量化 → 写 Chroma。"""
    document = _get_document(doc_id)
    if document is None:
        return _err(CODE_NOT_FOUND, '资料不存在', HTTP_404)

    try:
        result = services.ingest(document)
    except services.RagUnavailable as exc:
        return _err(CODE_AI_UNAVAILABLE, str(exc), HTTP_503)
    except services.DocumentError as exc:
        return _err(CODE_BAD_REQUEST, str(exc), HTTP_400)

    document.refresh_from_db()
    return _ok(
        {**_serialize(document), **result},
        message=f'入库完成，共 {result["chunk_count"]} 块',
    )


@api_view(['DELETE'])
@permission_classes([IsAdminRole])
def document_detail(request, doc_id: int):
    """删除资料：先清向量与原始文件，再删记录。"""
    document = _get_document(doc_id)
    if document is None:
        return _err(CODE_NOT_FOUND, '资料不存在', HTTP_404)

    services.remove_document(document)
    document.delete()
    logger.info('[KB] 管理员 %s 删除资料 %s', request.user.pk, doc_id)
    return _ok({'id': doc_id}, message='已删除')


# ---------------------------------------------------------------------------
# 诗词数据：解析预览 / 导入诗词库
# ---------------------------------------------------------------------------

@api_view(['GET'])
@permission_classes([IsAdminRole])
def document_poem_preview(request, doc_id: int):
    """解析文件，返回将要导入的诗词清单（不写库）。

    valid=False 的行会带上 reason；duplicate=True 表示库里已有同题同文的诗词，
    真正导入时会被跳过，管理员可据此先判断文件对不对。
    """
    document = _get_document(doc_id)
    if document is None:
        return _err(CODE_NOT_FOUND, '资料不存在', HTTP_404)
    if document.kind != KbDocument.KIND_POEM:
        return _err(CODE_BAD_REQUEST, '这份记录是学习资料，不能导入诗词库', HTTP_400)

    try:
        preview = services.preview_poems(document)
    except services.DocumentError as exc:
        return _err(CODE_BAD_REQUEST, str(exc), HTTP_400)
    except Exception as exc:  # noqa: BLE001
        logger.exception('[KB] 诗词数据解析失败')
        return _err(CODE_BAD_REQUEST, f'解析失败：{exc}', HTTP_400)

    return _ok({'id': document.pk, 'title': document.title, **preview})


@api_view(['POST'])
@permission_classes([IsAdminRole])
def document_poem_import(request, doc_id: int):
    """把文件里的诗词写进诗词库，导入后立即出现在「诗词库管理」页。"""
    document = _get_document(doc_id)
    if document is None:
        return _err(CODE_NOT_FOUND, '资料不存在', HTTP_404)
    if document.kind != KbDocument.KIND_POEM:
        return _err(CODE_BAD_REQUEST, '这份记录是学习资料，不能导入诗词库', HTTP_400)

    try:
        result = services.import_poems(document)
    except services.DocumentError as exc:
        return _err(CODE_BAD_REQUEST, str(exc), HTTP_400)
    except Exception as exc:  # noqa: BLE001
        logger.exception('[KB] 诗词数据导入失败')
        return _err(CODE_BAD_REQUEST, f'导入失败：{exc}', HTTP_400)

    logger.info('[KB] 管理员 %s 从资料 %s 导入诗词：%s', request.user.pk, doc_id, result)
    return _ok(
        result,
        message='导入完成：新增 {0} 条，跳过重复 {1} 条，失败 {2} 条'.format(
            result['created'], result['skipped'], result['failed']
        ),
    )
