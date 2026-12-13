"""T3.1 数据清理：删测试 + 删不完整内容 + 繁体诗人合并简体

幂等设计：每条操作先检查目标状态，已做过就跳过。
组员 migrate 一次就同步，重复 migrate 不报错。
"""
from django.db import migrations


def cleanup_poems_and_poets(apps, schema_editor):
    Poem = apps.get_model('poems', 'Poem')
    Poet = apps.get_model('poets', 'Poet')

    # 1. 删测试数据
    Poem.objects.filter(id__in=[3, 4]).delete()

    # 2. 早发白帝城去重：留完整版
    # id=2 只有前两句(17字符)，id=97 完整(32字符) → 删 id=2
    try:
        p2 = Poem.objects.get(id=2)
        p97 = Poem.objects.filter(id=97).first()
        if p97 and len(p2.content) < len(p97.content):
            p2.delete()
    except Poem.DoesNotExist:
        pass  # 已删过

    # 3. 繁体诗人 → 简体（先 rename 单条，再 merge 重叠）
    rename_map = [
        ('駱賓王', '骆宾王'),
        ('陳子昂', '陈子昂'),
        ('李商隱', '李商隐'),
        ('明皇帝', '李隆基'),
    ]
    for trad, simp in rename_map:
        Poet.objects.filter(name=trad).update(name=simp)

    # 4. 重叠合并：繁体诗人已经和简体重名了 → 跳过（上面 rename 已处理）
    # 但要清理可能残留的 empty poet（迁移 0 首的情况）
    overlap_pairs = [
        ('王昌齡', '王昌龄'),
        ('王之渙', '王之涣'),
    ]
    for trad_name, simp_name in overlap_pairs:
        # rename 可能已经把 trad 和 simp 合成一个 name 了
        # 查是否有两个同 name 的 poet
        poets = Poet.objects.filter(name=simp_name)
        if poets.count() > 1:
            keep = poets.first()
            for p in poets[1:]:
                # 把 poem 改指向 keep
                Poem.objects.filter(poet=p).update(poet=keep)
                p.delete()


def noop_reverse(apps, schema_editor):
    # 不可逆 — 历史数据已丢失
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('poems', '0002_alter_poem_options_poem_created_at_poem_dynasty_and_more'),
        ('poets', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(cleanup_poems_and_poets, noop_reverse),
    ]
