"""
收藏接口：用一个 path 挂一个 view，靠 @api_view(['POST', 'DELETE']) 分发。
加上 GET /favorites/ 列表。
"""
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from poems.models import Poem
from poetry_platform.codes import CODE_NOT_FOUND

from .models import Favorite


def _ok(data=None, message='ok', code=0, status_code=None):
    """统一响应体"""
    resp = Response({'code': code, 'message': message, 'data': data})
    if status_code is not None:
        resp.status_code = status_code
    return resp


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def list_favorites(request):
    """GET /api/v1/favorites/ —— 我的收藏列表"""
    qs = Favorite.objects.filter(user_id=request.user.pk).select_related('poem', 'poem__poet')
    data = [
        {
            'poem_id': f.poem_id,
            'title': f.poem.title,
            'author': f.poem.poet.name,
            'dynasty': f.poem.dynasty,
            'created_at': f.created_at.isoformat(),
        }
        for f in qs
    ]
    return _ok(data)


@api_view(['POST', 'DELETE'])
@permission_classes([IsAuthenticated])
def favorite_detail(request, poem_id):
    """POST /api/v1/favorites/{poemId} —— 收藏（幂等）
       DELETE /api/v1/favorites/{poemId} —— 取消收藏"""
    poem = Poem.objects.filter(pk=poem_id).first()
    if not poem:
        return _ok(message='诗词不存在', code=CODE_NOT_FOUND, status_code=status.HTTP_404_NOT_FOUND)

    if request.method == 'POST':
        fav, created = Favorite.objects.get_or_create(
            user_id=request.user.pk, poem_id=poem_id,
        )
        if created:
            return _ok({'favorited': True, 'poem_id': poem_id}, message='收藏成功')
        return _ok({'favorited': True, 'poem_id': poem_id}, message='已在收藏中')

    # DELETE
    deleted, _ = Favorite.objects.filter(
        user_id=request.user.pk, poem_id=poem_id
    ).delete()
    if deleted:
        return _ok({'favorited': False, 'poem_id': poem_id}, message='已取消收藏')
    return _ok({'favorited': False, 'poem_id': poem_id}, message='未收藏过该诗词')
