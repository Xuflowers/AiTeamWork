"""RAG 服务层：文档提取 → 切块 → 向量化 → 入库 → 检索

链路（与课程第 11/12 节一致）：

    上传文件（txt/md/pdf/docx）
        ↓ extract_text()      纯文本
        ↓ split_text()        RecursiveCharacterTextSplitter(500, 50)
        ↓ ChatOpenAI 兼容的 /embeddings（硅基流动 bge-m3）
    Chroma（服务模式 127.0.0.1:8002，collection = poetry_docs）
        ↓ search_docs()       返回命中片段 + 来源文件名

三个设计约束：

1. **Chroma 只能用服务模式**：Django（入库存/管理页）和 MCP 工具进程
   （检索）是两个独立进程，必须连同一个 Chroma 服务；若用 PersistentClient，
   两边各写一份数据，检索会看不到对方写入的内容。
2. **异常统一收敛成 RagUnavailable**：Key 缺失 / Chroma 未启动 / 上游报错
   都抛这一个异常，由 views 返回 50301、MCP 工具返回 error，不出现 500。
3. **不做 SQL 拼接**：这里只碰向量库和文件，元数据查询全走 ORM。
"""
from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import Optional

from django.conf import settings
from langchain_chroma import Chroma
from langchain_core.embeddings import Embeddings
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

logger = logging.getLogger(__name__)

# 允许上传的扩展名 → 提取器说明（前端也按这个列表做提示）
ALLOWED_EXTS = ('.txt', '.md', '.pdf', '.docx')

# 预览返回的最大字符数：够管理员判断内容是否为想要的资料即可
PREVIEW_CHARS = 3000


class RagUnavailable(Exception):
    """向量服务不可用（EMBEDDING_API_KEY 缺失 / Chroma 未启动 / 上游报错）。"""


class DocumentError(ValueError):
    """资料本身有问题（格式不支持 / 文件为空 / 提取不到文字）。"""


# ---------------------------------------------------------------------------
# 文件路径
# ---------------------------------------------------------------------------

def kb_dir() -> Path:
    """原始资料目录，不存在时自动创建。"""
    path = Path(settings.KB_DIR)
    path.mkdir(parents=True, exist_ok=True)
    return path


def document_path(disk_name: str) -> Path:
    return kb_dir() / disk_name


def build_disk_name(original_name: str) -> str:
    """生成不冲突的磁盘文件名：uuid + 原扩展名。

    不用原始文件名落盘，避免中文名、重名、路径穿越（../）三类问题。
    """
    suffix = Path(original_name).suffix.lower()
    return f'{uuid.uuid4().hex}{suffix}'


# ---------------------------------------------------------------------------
# 文本提取
# ---------------------------------------------------------------------------

def extract_text(path: Path) -> str:
    """按扩展名抽取纯文本。不认识的后缀直接拒绝，不做猜测。"""
    suffix = path.suffix.lower()
    if suffix in ('.txt', '.md'):
        # utf-8-sig 兼容 Windows 记事本导出的 BOM，否则首行会带 \ufeff
        return path.read_text(encoding='utf-8-sig', errors='ignore')

    if suffix == '.pdf':
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        return '\n'.join((page.extract_text() or '') for page in reader.pages)

    if suffix == '.docx':
        from docx import Document as DocxDocument

        document = DocxDocument(str(path))
        paragraphs = [para.text for para in document.paragraphs]
        # 表格里的文字也收进来：课程讲义常把要点放在表格里
        for table in document.tables:
            for row in table.rows:
                paragraphs.extend(cell.text for cell in row.cells)
        return '\n'.join(paragraphs)

    raise DocumentError(f'不支持的文件类型：{suffix or "未知"}，仅支持 txt/md/pdf/docx')


# ---------------------------------------------------------------------------
# 切块
# ---------------------------------------------------------------------------

def split_text(text: str) -> list[str]:
    """按 500 字 / 重叠 50 字切块，优先在段落和中文标点处断开。"""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.KB_CHUNK_SIZE,
        chunk_overlap=settings.KB_CHUNK_OVERLAP,
        separators=['\n\n', '\n', '。', '！', '？', '；', '，', ' ', ''],
    )
    return [chunk.strip() for chunk in splitter.split_text(text) if chunk.strip()]


# ---------------------------------------------------------------------------
# 向量库（Chroma 服务模式）
# ---------------------------------------------------------------------------

def _embedding_key() -> str:
    return (settings.EMBEDDING_API_KEY or '').strip()


def is_configured() -> bool:
    """是否配了向量化密钥；不配则整个 RAG 链路降级。"""
    return bool(_embedding_key())


def get_embeddings() -> Embeddings:
    """硅基流动 bge-m3（OpenAI 兼容 /embeddings）。"""
    key = _embedding_key()
    if not key:
        raise RagUnavailable('未配置 EMBEDDING_API_KEY，资料入库与检索暂不可用')

    return OpenAIEmbeddings(
        model=settings.EMBEDDING_MODEL,
        base_url=settings.EMBEDDING_BASE_URL,
        api_key=key,
        timeout=settings.EMBEDDING_TIMEOUT,
        max_retries=1,
        # 关键：OpenAIEmbeddings 默认先用 tiktoken 分词再发 base64 数组，
        # 硅基流动这类兼容网关不认，必须关掉，直接发原始字符串
        check_embedding_ctx_length=False,
        chunk_size=10,  # 每批 10 段，避免单次请求过大被限流
    )


def get_vector_store() -> Chroma:
    """连接 Chroma 服务（8002）。连不上抛 RagUnavailable，不抛 ConnectionError。"""
    import chromadb

    if not is_configured():
        raise RagUnavailable('未配置 EMBEDDING_API_KEY，资料入库与检索暂不可用')

    try:
        client = chromadb.HttpClient(host=settings.CHROMA_HOST, port=settings.CHROMA_PORT)
        client.heartbeat()  # 真正探活，比构造对象更能发现服务没起
    except Exception as exc:  # noqa: BLE001
        logger.exception('[RAG] 连接 Chroma 失败')
        raise RagUnavailable(
            f'向量库服务未启动，请先运行 chroma run --host {settings.CHROMA_HOST} '
            f'--port {settings.CHROMA_PORT}'
        ) from exc

    return Chroma(
        client=client,
        collection_name=settings.CHROMA_COLLECTION,
        embedding_function=get_embeddings(),
    )


def health() -> dict:
    """管理页顶部的就绪提示：密钥是否配好、Chroma 服务是否活着。

    只做探测，不抛异常 —— 未就绪时管理页仍要能打开，只是提示先启动服务。
    """
    configured = is_configured()
    chroma_ready = False
    if configured:
        try:
            import chromadb

            client = chromadb.HttpClient(host=settings.CHROMA_HOST, port=settings.CHROMA_PORT)
            client.heartbeat()
            chroma_ready = True
        except Exception:  # noqa: BLE001
            chroma_ready = False

    return {
        'embedding_configured': configured,
        'chroma_ready': chroma_ready,
        'chroma_host': settings.CHROMA_HOST,
        'chroma_port': settings.CHROMA_PORT,
        'collection': settings.CHROMA_COLLECTION,
        'embedding_model': settings.EMBEDDING_MODEL,
    }


def _delete_chunks(store: Chroma, doc_id: int) -> None:
    """按 doc_id 清掉该资料的所有旧块（重新入库 / 删除资料时用）。"""
    try:
        store.delete(where={'doc_id': doc_id})
    except Exception:  # noqa: BLE001
        # 集合还不存在或本来就空时 delete 会报错，属于正常情况
        logger.info('[RAG] 文档 %s 无旧向量可删', doc_id)


# ---------------------------------------------------------------------------
# 入库
# ---------------------------------------------------------------------------

def ingest(document) -> dict:
    """把一份 KbDocument 切块写进向量库，并回写入库状态。

    返回 {'chunk_count': n, 'text_length': n}。
    失败时：document.ingested 置 False、error 记录原因，异常继续向上抛，
    这样管理页能看到「哪份资料、为什么没入库」。
    """
    path = document_path(document.disk_name)
    if not path.exists():
        _mark_failed(document, '原始文件已丢失，请重新上传')
        raise DocumentError('原始文件已丢失，请重新上传')

    try:
        text = extract_text(path)
        if not text.strip():
            _mark_failed(document, '文件里没有可提取的文字')
            raise DocumentError('文件里没有可提取的文字（可能是扫描版 PDF 或空文件）')

        chunks = split_text(text)
        if not chunks:
            _mark_failed(document, '切块结果为空')
            raise DocumentError('切块结果为空，检查文档内容')

        store = get_vector_store()
        _delete_chunks(store, document.pk)

        ids = [f'doc{document.pk}-{index}-{uuid.uuid4().hex[:6]}' for index in range(len(chunks))]
        metadatas = [
            {
                'doc_id': document.pk,
                'title': document.title,
                'source': document.original_name,
                'chunk_index': index,
            }
            for index in range(len(chunks))
        ]
        store.add_texts(texts=chunks, metadatas=metadatas, ids=ids)
    except (RagUnavailable, DocumentError) as exc:
        _mark_failed(document, str(exc))
        raise
    except Exception as exc:  # noqa: BLE001
        logger.exception('[RAG] 文档 %s 入库失败', document.pk)
        _mark_failed(document, f'入库失败：{exc}')
        raise RagUnavailable(f'资料入库失败：{exc}') from exc

    document.ingested = True
    document.chunk_count = len(chunks)
    document.error = ''
    document.save(update_fields=['ingested', 'chunk_count', 'error', 'updated_at'])
    logger.info('[RAG] 文档 %s 入库完成，%s 块', document.pk, len(chunks))
    return {'chunk_count': len(chunks), 'text_length': len(text)}


def _mark_failed(document, reason: str) -> None:
    document.ingested = False
    document.error = reason[:500]
    document.save(update_fields=['ingested', 'error', 'updated_at'])


def remove_document(document) -> None:
    """删除资料的向量与原始文件（数据库记录由调用方删）。

    向量库连不上时只记日志、不阻断：否则管理员连删记录都删不掉，
    反而留下更脏的数据；残留向量可用「重新入库/重建」处置。
    """
    try:
        store = get_vector_store()
        store.delete(where={'doc_id': document.pk})
    except RagUnavailable:
        logger.warning('[RAG] 删除资料 %s 时向量库不可用，跳过向量清理', document.pk)

    path = document_path(document.disk_name)
    if path.exists():
        path.unlink()


# ---------------------------------------------------------------------------
# 检索
# ---------------------------------------------------------------------------

def search_docs(query: str, top_k: Optional[int] = None) -> dict:
    """语义检索资料片段，返回 {query, items, count}。

    items 每项含 source（来源文件名）、title（资料标题）、content（片段正文）、
    score（相关度 0-1，越大越相关）。给 Agent 用的结果必须带来源，
    提示词要求回答里标注「来源：文件名」。
    """
    query = (query or '').strip()
    if not query:
        raise DocumentError('检索内容不能为空')

    size = max(1, min(int(top_k or settings.KB_RETRIEVE_TOP_K), 8))
    store = get_vector_store()
    try:
        pairs = store.similarity_search_with_relevance_scores(query, k=size)
    except Exception as exc:  # noqa: BLE001
        logger.exception('[RAG] 向量检索失败')
        raise RagUnavailable(f'资料检索失败：{exc}') from exc

    items = []
    for doc, score in pairs:
        metadata = doc.metadata or {}
        items.append(
            {
                'source': metadata.get('source', '未知资料'),
                'title': metadata.get('title', ''),
                'chunk_index': metadata.get('chunk_index', 0),
                'score': round(float(score), 3) if score is not None else None,
                'content': doc.page_content,
            }
        )
    return {'query': query, 'items': items, 'count': len(items)}


# ---------------------------------------------------------------------------
# 诗词数据文件：解析预览 / 导入诗词库
# ---------------------------------------------------------------------------
#
# 资料管理页把「诗词数据」类文件也纳进来之后，这里负责把它变成诗词库里的记录：
# 解析与写库都复用 poems.importing，跟「诗词库管理 → 批量导入」完全同一套规则，
# 所以导入后的展示效果（列表、详情、筛选）与手工新增的诗词没有区别。
#
# 预览与导入共用同一个解析器，保证「预览里看到 3 首能导」和「实际导进 3 首」一致。

POEM_EXTS = ('.csv', '.json', '.txt', '.md')


def parse_poem_rows(document) -> list[dict]:
    """把一份「诗词数据」文件解析成标准行（title/content/poet_name/dynasty/...）。"""
    from poems import importing as poem_importing

    path = document_path(document.disk_name)
    if not path.exists():
        raise DocumentError('原始文件已丢失，请删除后重新上传')

    suffix = path.suffix.lower()
    try:
        if suffix in ('.csv', '.json'):
            rows = poem_importing.parse_file_rows(path.name, path.read_bytes())
        elif suffix in ('.txt', '.md'):
            rows = poem_importing.parse_poem_text(extract_text(path))
        else:
            raise DocumentError('诗词数据只支持 csv / json / txt / md')
    except DocumentError:
        raise
    except ValueError as exc:
        raise DocumentError(str(exc)) from exc

    if not rows:
        raise DocumentError('文件里没有可导入的诗词')
    return rows


def preview_poems(document) -> dict:
    """解析预览：显示将要导入的诗词、无效原因、是否与库内重复。"""
    from poems import importing as poem_importing

    rows = parse_poem_rows(document)
    checked = poem_importing.validate_rows(rows)

    items = []
    for index, entry in enumerate(checked, start=1):
        row = entry['row']
        title = entry.get('title') or str(row.get('title', '')).strip()
        content = entry.get('content') or str(row.get('content', '')).strip()
        items.append(
            {
                'index': index,
                'title': title[:60],
                'poet_name': str(row.get('poet_name') or '').strip()[:30],
                'dynasty': str(row.get('dynasty') or '').strip()[:10],
                'snippet': content[:60].replace('\n', ' '),
                'valid': entry['error'] is None,
                'reason': entry['error'] or '',
                'duplicate': bool(entry.get('exists')),
            }
        )

    return {
        'items': items,
        'total': len(items),
        'valid_count': sum(1 for item in items if item['valid']),
        'duplicate_count': sum(1 for item in items if item['duplicate']),
        'invalid_count': sum(1 for item in items if not item['valid']),
    }


def import_poems(document) -> dict:
    """把文件里的诗词写进诗词库（去重口径与批量导入一致）。

    导入成功后在文档记录上落 `poem_imported` / `poem_imported_count`，
    管理页的「状态」列据此从「待导入」变为「已导入 · N 首」。
    """
    from poems import importing as poem_importing

    result = poem_importing.import_rows(parse_poem_rows(document))

    document.poem_imported = True
    document.poem_imported_count = (document.poem_imported_count or 0) + result['created']
    document.save(update_fields=['poem_imported', 'poem_imported_count', 'updated_at'])
    return result
