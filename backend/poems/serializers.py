"""poems 序列化器 —— M2 诗词库（SPEC §4.2 接口 #4–7 + G12）"""
from rest_framework import serializers

from poets.models import Poet
from .models import Poem


class PoemListSerializer(serializers.ModelSerializer):
    """列表用：不带正文，避免一次返回几十首全文把响应撑大"""

    poet_name = serializers.CharField(source='poet.name', read_only=True, default='')
    # 卡片式列表（渲染风格规约 §5.6）要露出正文首行做预览，但整篇正文太大，
    # 所以只给前 80 字；完整正文仍走详情接口 #22。
    content_preview = serializers.SerializerMethodField()

    class Meta:
        model = Poem
        fields = [
            'id', 'title', 'poet', 'poet_name', 'dynasty',
            'tags', 'content_preview', 'created_at', 'updated_at',
        ]

    def get_content_preview(self, obj):
        text = (obj.content or '').strip().replace('\r\n', '\n')
        first_line = text.split('\n')[0].strip()
        if len(first_line) > 80:
            return first_line[:80] + '…'
        return first_line


class PoemDetailSerializer(serializers.ModelSerializer):
    """详情 / 新增 / 修改用：含正文、译文、赏析"""

    poet_name = serializers.CharField(source='poet.name', read_only=True, default='')

    class Meta:
        model = Poem
        fields = [
            'id', 'title', 'poet', 'poet_name', 'dynasty',
            'content', 'translation', 'appreciation', 'tags',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def validate_title(self, value):
        value = (value or '').strip()
        if not value:
            raise serializers.ValidationError('标题不能为空')
        return value

    def validate_content(self, value):
        value = (value or '').strip()
        if not value:
            raise serializers.ValidationError('诗词正文不能为空')
        return value

    def validate_tags(self, value):
        if value is None:
            return []
        if not isinstance(value, list):
            raise serializers.ValidationError('tags 必须是数组')
        return [str(t) for t in value]

    def validate_dynasty(self, value):
        """朝代留空时从诗人档案继承（模型 save 里也会兜一次）"""
        if value:
            return value
        poet = None
        if self.instance is not None:
            poet = self.instance.poet
        poet_id = self.initial_data.get('poet')
        if poet_id:
            poet = Poet.objects.filter(pk=poet_id).first() or poet
        return (poet.dynasty if poet else '') or ''


class PoemImportSerializer(serializers.Serializer):
    """G12 批量导入 —— 单条校验用

    一条诗词的最小信息：title + content；poet 可以写 poet_id，也可以写 poet_name（按名字找，找不到就建）。

    与手工新增（PoemDetailSerializer）共用同一套朝代选项：早先这里是裸 CharField，
    导入能塞进「宋朝」这种 options 里没有的值，和 POST /api/v1/poems 的校验口径不一致，
    脏数据会从导入这条缝进来并污染朝代筛选。现改为 ChoiceField，与模型 choices 同源。
    """

    title = serializers.CharField(max_length=200)
    content = serializers.CharField()
    dynasty = serializers.ChoiceField(
        choices=Poet.Dynasties.choices,
        required=False,
        allow_blank=True,
        default='',
    )
    poet_id = serializers.IntegerField(required=False, allow_null=True)
    poet_name = serializers.CharField(max_length=50, required=False, allow_blank=True, default='')
    translation = serializers.CharField(required=False, allow_blank=True, default='')
    appreciation = serializers.CharField(required=False, allow_blank=True, default='')
    tags = serializers.ListField(child=serializers.CharField(), required=False, default=list)

    #: 这些字段写成空串时按「没填」处理。
    #: CSV 里留空的单元格会被解析成 ''，而 poet_id 是 IntegerField —— 早先 '' 不被剔除，
    #: 整行直接报「请填写合法的整数值」，用户按提示做模板反而踩坑。
    BLANK_AS_MISSING = ('poet_id', 'poet_name', 'dynasty', 'translation', 'appreciation')

    def to_internal_value(self, data):
        cleaned = dict(data)
        for key in self.BLANK_AS_MISSING:
            value = cleaned.get(key)
            if value is None or (isinstance(value, str) and not value.strip()):
                cleaned.pop(key, None)
        return super().to_internal_value(cleaned)


class PoemImportResultSerializer(serializers.Serializer):
    """G12 批量导入 —— 结果汇总"""

    created = serializers.IntegerField()
    skipped = serializers.IntegerField()
    failed = serializers.IntegerField()
    errors = serializers.ListField(child=serializers.DictField(), default=list)
