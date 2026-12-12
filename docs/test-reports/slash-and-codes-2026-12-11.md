# 修复：#63 POST 不带斜杠 500 + #64 裸业务码 — 测试报告

> 分支：`fix/slash-and-codes-63-64`（基于 `develop` `f94bb3b`）
> 日期：2026-12-11
> 关联 issue：[#63](https://github.com/Xuflowers/AiTeamWork/issues/63)、[#64](https://github.com/Xuflowers/AiTeamWork/issues/64)
> 授权：组长 @Xuflowers 在两个 issue 中书面授权跨模块修改（`review/` `poets/` `favorites/` 原属组长名下）

---

## 一、修复前后对照

### #63 结尾斜杠：POST 从 500 变 200

修复前（`develop` `6901d75` 实测）：

```
POST   /api/v1/review/init            -> 500  <!DOCTYPE html>（RuntimeError 错误页）
POST   /api/v1/review/init/           -> 200  {"code":0,...,"created":1}
POST   /api/v1/review/record          -> 500
POST   /api/v1/favorites/1            -> 500
DELETE /api/v1/favorites/1            -> 301
GET    /api/v1/review                 -> 301
GET    /api/v1/poets                  -> 301
```

修复后：

```
POST   /api/v1/review/init            -> 200  {"code":0,"message":"ok","data":{"created":1,"skipped":0}}
POST   /api/v1/review/init/           -> 200  {"code":0,"message":"ok","data":{"created":0,"skipped":1}}
POST   /api/v1/review/record          -> 200
POST   /api/v1/favorites/1            -> 200  {"code":0,"message":"收藏成功","data":{"favorited":true,"poem_id":1}}
POST   /api/v1/favorites/1/           -> 200
DELETE /api/v1/favorites/1            -> 200
DELETE /api/v1/favorites/1/           -> 200
GET    /api/v1/review                 -> 200
GET    /api/v1/poets                  -> 200
```

注意 `review/init` 两次调用返回 `created:1` 然后 `skipped:1` —— **两种写法打到同一个 view，幂等语义一致**，证明不是各注册了一个空壳。

`resolve()` 逐个路径确认（`url_name` 显示命中的是哪条 pattern）：

```
/api/v1/review        -> OK  name=review-list-noslash
/api/v1/review/       -> OK  name=review-list
/api/v1/review/init   -> OK  name=review-init-noslash
/api/v1/review/init/  -> OK  name=review-init
/api/v1/poets         -> OK  name=poet-list-noslash
/api/v1/poets/1       -> OK  name=poet-timeline-noslash
/api/v1/favorites/1   -> OK  name=favorite-detail-noslash
/api/v1/favorites/1/  -> OK  name=favorite-detail
```

### #64 业务码：裸数字改五位数

```
修复前：{"code":404,"message":"诗词不存在","data":null}
修复后：{"code":40401,"message":"诗词不存在","data":null}
```

两种路径写法返回一致（都走同一 view）。

---

## 二、改动清单

### 代码（5 个文件）

| 文件 | 改动 |
| --- | --- |
| `backend/review/urls.py` | 4 条 pattern 各补 `-noslash` 别名 |
| `backend/poets/urls.py` | 3 条 pattern 各补 `-noslash` 别名 |
| `backend/favorites/urls.py` | 2 条 pattern 各补 `-noslash` 别名 |
| `backend/review/views.py` | `code=400` → `CODE_BAD_REQUEST`；`code=404` → `CODE_NOT_FOUND` |
| `backend/poets/views.py` | 同上，两处 |
| `backend/favorites/views.py` | `code=404` → `CODE_NOT_FOUND` |

### 新增（2 个文件）

| 文件 | 内容 |
| --- | --- |
| `backend/poetry_platform/codes.py` | 业务码与 HTTP 状态常量（SPEC §4.3 全量） |
| `backend/poetry_platform/test_url_slash.py` | **18 个回归测试**，覆盖三个 app × 两种写法 × 两种方法 |

### 测试修正（1 处）

`backend/poets/tests.py:110` 原本断言 `resp.data["code"] == 404`，这是把**错误的实现**当成预期钉住了。改为 `40401`。

> 这一条值得单说：这个测试一直绿，恰恰因为它断言的是错的。测试通过不等于行为正确（issue #64 就是这么潜伏下来的）。

### 文档（3 处）

| 文件 | 改动 |
| --- | --- |
| `docs/技术规范.md` §4.1 | 新增「路径结尾斜杠」约定：所有接口双注册，说明 `APPEND_SLASH` 为何救不了 POST |
| `docs/技术规范.md` §4.3 | 新增业务码实现位置：统一用 `poetry_platform/codes.py`，禁止硬编码 |
| `docs/技术规范.md` §2 | `favorites/` 注释改掉误写的「T5/T6 收藏（v1.4 合入）」→ 实际 commit |
| `docs/技术规范.md` §7 | G10 拆成三子项完成度（过期 ✅ / 刷新 ❌ / 续期 ❌）+ G11 取舍 |
| `docs/分工表.md` | 4 处 `backend/apps/xxx/` 改为 `backend/xxx/`，补 v1.5 共享行 |

---

## 三、测试证据

### 新增测试单独跑

```powershell
cd backend
.\.venv\Scripts\python.exe manage.py test poetry_platform.test_url_slash --noinput -v2
```

```
test_init_without_trailing_slash_works ... ok
test_init_with_trailing_slash_works ... ok
test_both_spellings_hit_same_view ... ok
test_record_without_trailing_slash_works ... ok
test_list_both_spellings_work ... ok
test_stats_both_spellings_work ... ok
test_init_bad_payload_returns_40001 ... ok
test_record_without_init_returns_40401 ... ok
test_list_both_spellings_work (Poets) ... ok
test_detail_both_spellings_work ... ok
test_events_both_spellings_work ... ok
test_detail_not_found_returns_40401 ... ok
test_list_bad_page_returns_40001 ... ok
test_add_without_trailing_slash_works ... ok
test_remove_without_trailing_slash_works ... ok
test_add_and_remove_with_trailing_slash_still_work ... ok
test_list_both_spellings_work (Favorites) ... ok
test_nonexistent_poem_returns_40401 ... ok

Ran 18 tests in 2.774s

OK
```

### 全量回归

```powershell
.\.venv\Scripts\python.exe manage.py test --noinput
```

```
Ran 238 tests in 70.491s

OK
```

**基线 220 → 238**（+18 新增），**零失败，零既有用例被改红**。

---

## 四、为什么要写 `-noslash` 而不是去掉斜杠

组长在 #63 里指定了这个方案，这里记一下原因（避免日后有人"优化"回去）：

**不能只删斜杠**：`APPEND_SLASH` 是单向的 —— 只在 URL 不以 `/` 结尾时补斜杠。
反过来没人管：注册了 `review/init` 而不注册 `review/init/`，前端现有的
`api/review.js` 写的 `/review/init/` 就会 404。

前端 4 个调用全带斜杠：

```js
request.get('/review/')
request.post('/review/init/')
request.post('/review/record/')
request.get('/review/stats/')
```

所以只能**加法**，不能**替换**。

---

## 五、常量放哪儿的决策

组长原话是「按 `poems/views.py` 里的 `CODE_VALIDATION_FAILED = 40001` / `CODE_NOT_FOUND = 40401` 常量来」。

**实查后发现 `poems/views.py` 并没有这组常量** —— 它用的是内联字面量：

```python
return _err('诗词不存在', 40401, 404)
return _err(_first_error(serializer.errors), 40001, 400)
```

真正有 `CODE_` 常量的是 `backend/ai/views.py:37-41`（`CODE_BAD_REQUEST` / `CODE_NOT_FOUND` /
`CODE_AI_UNAVAILABLE` 等），但那是 ai 模块内部的，其他 app 导入它会形成反向依赖。

**因此新建 `backend/poetry_platform/codes.py`**，放在项目配置层而非任一 app 内，
四个 app 都能 import 且互不依赖。命名沿用 `ai/views.py` 的 `CODE_*` 风格。

这次只让 `review` / `poets` / `favorites` 用上新常量。`ai/views.py` 自己那套**没动**
（它本就符合规范，改动它属于无谓 churn）；`poems/views.py` 的内联字面量也没动
（yefan123123 的模块，且值是对的，只是风格不统一）。若日后统一，可另开单。

---

## 六、遗留

- `poems/views.py` 仍是内联 `40001` / `40401` 字面量，未使用 `codes.py`。
  值正确、行为正确，只是风格与本次引入的常量不一致。不阻塞。
- 前端 `api/review.js` 用的是带斜杠路径，本次未改（两种写法现在都能通）。若要统一，
  建议照 SPEC 口径改成不带斜杠，减少一次 301 —— 但这是前端改动，不属本次范围。
