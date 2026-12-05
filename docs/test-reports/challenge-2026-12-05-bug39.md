# 修复 #39：题库不完整时部分关卡无法出题 — 测试证据

- 执行时间：2026-12-05 23:34（Asia/Shanghai）
- 环境：Windows / Python 3.11.4 / Django 4.2.30 / MySQL 8.0
- 接缝：HTTP API 边界（/api/v1/challenge/{levelIndex}）

## 问题复现

按 #39 描述造数据（89 首诗词，31 首无作者，28 首正文不足 3 行），修复前：

    总数=89 无作者=31 总关卡=17
    第1关: FAIL
    第2关: FAIL
    第3关: OK
    第4关: OK
    第5关: FAIL
    第6关: OK
    第7关: FAIL
    第8关: FAIL
    ...（共 11 关失败）

根因：`build_level` 先随机抽 5 首诗，再把五种题型**按位置**分配给这 5 首诗。
某首诗不具备对应题型的素材时（无作者 → match；正文不足 3 行 → arrange），
直接 `return None`，整个关卡失败。

## 修复方案

services.bbuild_level 改为**三轮分配 + 题型降级**：

1. 第一轮：五种题型各取一道，每题用不同诗词；某题型在某首诗词上失败就换下一首
2. 第二轮：用尚未出现的题型补位（题型不重复，题目不重复）
3. 第三轮：题型也不得不重复时，同题型换不同诗词再出

只有素材少到连 5 题都凑不出，才返回 404。素材充足时仍保证五种题型各一。

## 1. 接口测试

命令：.venv\Scripts\python.exe manage.py test challenge --noinput -v 2

    Ran 48 tests in 19.321s

    OK

新增 6 个健壮性用例（LevelGenerationRobustnessTests）：

    test_every_level_generates_five_questions_with_imperfect_data
    test_degraded_level_has_unique_types_and_no_duplicate_questions
    test_level_is_still_reproducible_with_imperfect_data
    test_answers_still_hidden_when_degraded
    test_submit_still_grades_when_degraded
    test_only_short_poems_still_starts_with_an_error_not_crash

## 2. 完整回归

    Ran 167 tests in 54.476s

    OK

## 3. 真实接口验证（按 #39 的 89 首数据）

    第 1关: HTTP 200  题数=5  题型=['arrange','choice','match','judge','fill']
    第 2关: HTTP 200  题数=5  题型=['judge','choice','fill','arrange','match']
    第 3关: HTTP 200  题数=5  题型=['fill','judge','match','arrange','choice']
    第 4关: HTTP 200  题数=5  题型=['judge','match','choice','fill','arrange']
    第 5关: HTTP 200  题数=5  题型=['arrange','match','fill','judge','choice']
    第 6关: HTTP 200  题数=5  题型=['choice','fill','judge','match','arrange']
    第 7关: HTTP 200  题数=5  题型=['choice','match','judge','fill','arrange']
    第 8关: HTTP 200  题数=5  题型=['judge','fill','arrange','match','choice']
    第 9关: HTTP 200  题数=5  题型=['match','choice','judge','fill','arrange']
    第10关: HTTP 200  题数=5  题型=['judge','fill','arrange','match','choice']
    第11关: HTTP 200  题数=5  题型=['match','fill','choice','judge','arrange']
    第12关: HTTP 200  题数=5  题型=['judge','arrange','fill','choice','match']
    第13关: HTTP 200  题数=5  题型=['match','judge','arrange','choice','fill']
    第14关: HTTP 200  题数=5  题型=['choice','match','arrange','judge','fill']
    第15关: HTTP 200  题数=5  题型=['match','judge','choice','fill','arrange']
    第16关: HTTP 200  题数=5  题型=['choice','arrange','judge','fill','match']
    第17关: HTTP 200  题数=5  题型=['judge','arrange','fill','match','choice']

    === OK=17 FAIL=0 ===

17 关全部通过，且五种题型仍然各出现一次。

## 4. 提交判分链路复验（此前失败的第 2 关）

    第2关 build_level: OK
    第2关提交: HTTP 200
      score=100 passed=True correct=5 details=5
    成绩: total=1 passed=1 best=100

## 5. 极限数据下的降级验证

四种数据集各 20 首，每关均能出满 5 题：

| 数据集 | 关卡数 | 结果 |
| --- | --- | --- |
| 全部无作者（match 不可用） | 4 | OK=4 FAIL=0 |
| 全部两行正文（arrange 不可用） | 4 | OK=4 FAIL=0 |
| 全部单句正文（arrange+fill 不可用） | 4 | OK=4 FAIL=0 |
| 全部完整 + 4 位诗人 | 4 | OK=4 FAIL=0，五种题型齐全 |

素材确实不足以出满 5 题时，返回 404 + 40401 并给出「仅能出 N 题」的明确提示，不返回 500。

## 覆盖的验收点

- [x] 89 首不完整数据下 17 关全部能出满 5 题（修复前 11 关失败）
- [x] 素材充足时五种题型仍各出现一次
- [x] 降级后题型不重复（第二轮）、题目不重复
- [x] 降级后同一关仍可重现（随机种子固定）
- [x] 降级后仍不下发答案与解析
- [x] 降级关卡仍可正常提交判分
- [x] 素材完全不足时返回 404 + 40401，不抛 500
