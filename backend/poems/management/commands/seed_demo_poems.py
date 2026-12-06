# -*- coding: utf-8 -*-
"""演示数据种子：把「古诗词平台」的四位唐代诗人与五首名篇写入数据库。

为什么要有这个命令
------------------
之前演示库里出现过 `poem01 / poem02 / poem03` 这种占位标题、`LiBai / DuFu`
这种英文作者名，还有「《春晓》挂在李白名下」这种错配，以及《静夜思》
正文只有半首。手工改库不可复现，别的组员拉到代码后还是错的。

这个命令幂等：按 **诗名** 定位已有记录并就地修正（id 不变，不破坏
闯关/复习记录的外键），已存在且内容正确时什么都不做。

用法：
    python manage.py seed_demo_poems
    python manage.py seed_demo_poems --dry-run   # 只打印将要做什么

数据来源为公有领域古诗，不含任何真实用户信息（DEVELOPMENT.md §九）。
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from poems.models import Poem
from poets.models import Poet


POETS = [
    # name, dynasty, birth, death, bio
    ('李白', '唐', 701, 762, '字太白，号青莲居士，唐代浪漫主义诗人，后世称诗仙。'),
    ('杜甫', '唐', 712, 770, '字子美，自号少陵野老，唐代现实主义诗人，后世称诗圣。'),
    ('孟浩然', '唐', 689, 740, '名浩，字浩然，唐代山水田园诗人。'),
    ('王之涣', '唐', 688, 742, '盛唐边塞诗人，存诗仅六首，皆有名。'),
]

POEMS = [
    {
        'title': '静夜思',
        'poet': '李白',
        'dynasty': '唐',
        'content': '床前明月光，疑是地上霜。举头望明月，低头思故乡。',
        'translation': '明亮的月光洒在床前，好像地上泛起了一层白霜。我抬起头来望着天上的明月，低下头来思念远方的故乡。',
        'appreciation': '以明白如话的语言写旅居在外的思乡之情，二十字而情景俱到。',
        'tags': ['思乡', '五言绝句'],
    },
    {
        'title': '望庐山瀑布',
        'poet': '李白',
        'dynasty': '唐',
        'content': '日照香炉生紫烟，遥看瀑布挂前川。飞流直下三千尺，疑是银河落九天。',
        'translation': '阳光照着香炉峰升起紫色云烟，远远望去瀑布像一条白练挂在山前。水流飞泻直下三千尺，让人疑心是银河从九天之上倾落。',
        'appreciation': '以夸张和比喻写瀑布之壮，想象奇伟，气势飞动。',
        'tags': ['写景', '七言绝句'],
    },
    {
        'title': '春晓',
        'poet': '孟浩然',
        'dynasty': '唐',
        'content': '春眠不觉晓，处处闻啼鸟。夜来风雨声，花落知多少。',
        'translation': '春天睡得香甜，不知不觉天已大亮，醒来听到处处鸟啼。回想夜里风雨声声，不知落了多少花。',
        'appreciation': '写春晨初醒的一瞬感受，语浅意远，惜春之情含而不露。',
        'tags': ['春景', '五言绝句'],
    },
    {
        'title': '春望',
        'poet': '杜甫',
        'dynasty': '唐',
        'content': '国破山河在，城春草木深。感时花溅泪，恨别鸟惊心。烽火连三月，家书抵万金。白头搔更短，浑欲不胜簪。',
        'translation': '长安沦陷而山河依旧，春天的城中草木丛生。感伤时局，看到花开也落泪；怅恨离别，听到鸟鸣也心惊。战火接连数月，一封家书抵得上万两黄金。满头白发越搔越短，简直插不住发簪了。',
        'appreciation': '以乐景写哀情，由国破写到家散，层层推进，沉郁顿挫。',
        'tags': ['忧国', '五言律诗'],
    },
    {
        'title': '登鹳雀楼',
        'poet': '王之涣',
        'dynasty': '唐',
        'content': '白日依山尽，黄河入海流。欲穷千里目，更上一层楼。',
        'translation': '夕阳依着山峦缓缓落下，黄河朝着大海奔流而去。想要看尽千里之外的风光，就要再登上一层高楼。',
        'appreciation': '由景入理，前两句写景阔大，后两句翻出新意，成为千古传诵的励志名句。',
        'tags': ['哲理', '五言绝句'],
    },
]

# 历史上出现过、现在要清掉的占位数据
PLACEHOLDER_POEM_TITLES = ['poem01', 'poem02', 'poem03']
PLACEHOLDER_POET_NAMES = ['LiBai', 'DuFu', 'SuShi']


class Command(BaseCommand):
    help = '写入/修正演示用的诗人与诗词数据（幂等）'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='只打印将要进行的改动，不落库',
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        prefix = '[dry-run] ' if dry_run else ''

        def ensure_poets():
            """返回 {名字: Poet}。dry-run 下只读取，不新建。"""
            poets = {}
            for name, dynasty, birth, death, bio in POETS:
                if dry_run:
                    poet = Poet.objects.filter(name=name).first()
                    if poet is None:
                        self.stdout.write(f'{prefix}将新建诗人 {name}（{dynasty}）')
                        poets[name] = None
                        continue
                else:
                    poet, created = Poet.objects.get_or_create(
                        name=name,
                        defaults={
                            'dynasty': dynasty,
                            'birth_year': birth,
                            'death_year': death,
                            'bio': bio,
                        },
                    )
                    if created:
                        self.stdout.write(f'{prefix}新建诗人 {name}（{dynasty}）id={poet.pk}')
                        poets[name] = poet
                        continue

                fields = [
                    field for field, value in (
                        ('dynasty', dynasty),
                        ('birth_year', birth),
                        ('death_year', death),
                        ('bio', bio),
                    )
                    if getattr(poet, field) != value
                ]
                if fields:
                    if not dry_run:
                        for field, value in (
                            ('dynasty', dynasty),
                            ('birth_year', birth),
                            ('death_year', death),
                            ('bio', bio),
                        ):
                            setattr(poet, field, value)
                        poet.save(update_fields=fields)
                    self.stdout.write(f'{prefix}修正诗人 {name} 的 {"、".join(fields)}')
                poets[name] = poet
            return poets

        with transaction.atomic():
            poets = ensure_poets()

            for item in POEMS:
                existing = Poem.objects.filter(title=item['title']).first()
                poet = poets.get(item['poet'])
                fields = {
                    'poet': poet,
                    'dynasty': item['dynasty'],
                    'content': item['content'],
                    'translation': item['translation'],
                    'appreciation': item['appreciation'],
                    'tags': item['tags'],
                }
                if existing is None:
                    if not dry_run:
                        Poem.objects.create(title=item['title'], **fields)
                    self.stdout.write(f'{prefix}新增《{item["title"]}》（{item["poet"]}）')
                    continue
                changed = [k for k, v in fields.items() if getattr(existing, k) != v]
                if changed:
                    if not dry_run:
                        for key, value in fields.items():
                            setattr(existing, key, value)
                        existing.save()
                    self.stdout.write(f'{prefix}修正《{item["title"]}》的 {"、".join(changed)}')

            # 清理占位数据：先摘掉引用，再删
            # 先取成 list：边迭代 queryset 边删除会跳行
            placeholders = list(Poem.objects.filter(title__in=PLACEHOLDER_POEM_TITLES))
            for poem in placeholders:
                if not dry_run:
                    poem.delete()
                self.stdout.write(f'{prefix}删除占位诗词 {poem.title}（id={poem.pk}）')

            for poet in list(Poet.objects.filter(name__in=PLACEHOLDER_POET_NAMES)):
                if Poem.objects.filter(poet=poet).exists():
                    self.stdout.write(
                        self.style.WARNING(f'占位诗人 {poet.name} 仍被诗词引用，未删除')
                    )
                    continue
                if not dry_run:
                    poet.delete()
                self.stdout.write(f'{prefix}删除占位诗人 {poet.name}')

        total_poems = Poem.objects.count()
        total_poets = Poet.objects.count()
        self.stdout.write(
            self.style.SUCCESS(
                f'{prefix}完成：诗人 {total_poets} 位，诗词 {total_poems} 首'
            )
        )