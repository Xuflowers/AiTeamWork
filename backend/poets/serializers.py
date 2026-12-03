from rest_framework import serializers
from .models import Poet, PoetEvent


class PoetEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = PoetEvent
        fields = ['id', 'year', 'title', 'description']


class PoetSerializer(serializers.ModelSerializer):
    class Meta:
        model = Poet
        fields = ['id', 'name', 'dynasty', 'birth_year', 'death_year', 'bio']


class PoetTimelineSerializer(serializers.ModelSerializer):
    """M6 时间线详情 —— 诗人 + 按年份排序的事件列表"""
    events = PoetEventSerializer(many=True, read_only=True)

    class Meta:
        model = Poet
        fields = ['id', 'name', 'dynasty', 'birth_year', 'death_year', 'bio', 'events']
