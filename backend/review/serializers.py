from rest_framework import serializers
from .models import ReviewItem


class ReviewItemSerializer(serializers.ModelSerializer):
    """复习项列表 / 详情序列化器"""
    poem_title = serializers.CharField(source='poem.title', read_only=True)
    poet_name = serializers.CharField(source='poem.poet.name', read_only=True, default='')

    class Meta:
        model = ReviewItem
        fields = [
            'id', 'user_id', 'poem', 'poem_title', 'poet_name',
            'wrong_count', 'right_count', 'mastery',
            'next_review_at', 'last_review_at', 'is_due',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class ReviewRecordSerializer(serializers.Serializer):
    """POST /api/v1/review/record —— 答题结果上报"""
    poem_id = serializers.IntegerField()
    is_correct = serializers.BooleanField()


class ReviewListQuerySerializer(serializers.Serializer):
    """复习列表查询参数"""
    only_due = serializers.BooleanField(default=False, help_text='仅返回到期（next_review_at<=now）的复习项')
    sort = serializers.ChoiceField(['mastery_asc', 'next_review', 'wrong_count'], default='mastery_asc')
