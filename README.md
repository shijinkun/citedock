# CiteDock

[![API tests](https://github.com/shijinkun/citedock/actions/workflows/test.yml/badge.svg)](https://github.com/shijinkun/citedock/actions/workflows/test.yml)
**Python 3.14 · FastAPI · SQLModel · SQLite**

一个本地运行的论文待读箱。用它观察重复提交的后果。如果收藏按钮被连点两次，怎样让数据库里只留一篇论文？

[三小时实操课](docs/day-01.md) · [七日路线与 40 个概念](docs/week.md) · [上游项目对照](docs/sources.md) · [并发测试](tests/test_api.py)

![HTTP 实验室中，同一 DOI 的第二次提交收到 409，页面列出本轮实际请求](docs/workshop.png)

## 两次请求，一条记录

| 请求 | 结果 | 数据库变化 |
| --- | --- | --- |
| 首次 `POST /papers`，DOI 为 `10.1234/HTTP` | `201 Created`，响应头 Location 给出新地址 | 新增一条，默认未读 |
| 改标题，再提交 `https://doi.org/10.1234/http` | `409 Conflict` | 原记录保持不变 |
| `PATCH /papers/{id}`，发送 `{"is_read":true}` | `200 OK` | 同一篇变为已读 |
| `DELETE /papers/{id}` 后再次查询该编号 | 删除得到 `204`，查询得到 `404` | 指定的记录已删除 |

同一篇论文的两种 DOI 写法会被规范成同一个值。两个请求即使同时到达，SQLite 的唯一约束也只允许其中一次写入。应用回滚冲突的事务，返回 409。这个约束适用于当前的单人收藏箱。若支持多用户，需要重新设计用户隔离和唯一性范围。

## 启动

需 Python 3.14 和 Git。在 Windows PowerShell 执行以下命令。已有项目和虚拟环境时，进入项目目录，只运行最后一行。

```powershell
git clone https://github.com/shijinkun/citedock.git
Set-Location citedock
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8765
```

<details>
<summary>macOS / Linux</summary>

```bash
git clone https://github.com/shijinkun/citedock.git
cd citedock
python3.14 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8765
```

</details>

启动后打开 [HTTP 实验室](http://127.0.0.1:8765/)，预测并发送 8 个请求。也可以用 [Swagger UI](http://127.0.0.1:8765/docs) 自己改参数，或直接访问 [健康检查](http://127.0.0.1:8765/health)。停止自己启动的服务时按 `Ctrl+C`。

打开 [GET /info](http://127.0.0.1:8765/info) 对比 `print` 和 `return`。服务端终端会打印 `info check`，浏览器会收到包含项目名称、版本和作者的 JSON。名称和版本与 API 文档共用同一份配置。

试试 [GET /hello/xiaoming](http://127.0.0.1:8765/hello/xiaoming)，再把地址末尾的 `xiaoming` 换成 `123`。路径参数 `name` 的类型为 `str`，数字也会被当成文字。练习用的名字会出现在地址和服务端终端里，请用虚构昵称。

用 [GET /pagination?page=3&size=10](http://127.0.0.1:8765/pagination?page=3&size=10) 计算分页偏移量。第 3 页前面有 2 页，每页 10 条，所以要跳过 20 条。实际取数用 [GET /papers?offset=20&limit=10](http://127.0.0.1:8765/papers?offset=20&limit=10)，不足 21 条时会得到空数组。

分页计算默认从第 1 页开始，每页 10 条。`page` 必须是正整数，`size` 必须是 1 到 100 之间的整数，包含两端。试试 [page=0](http://127.0.0.1:8765/pagination?page=0)，观察 FastAPI 在计算前返回的 422 响应。错误中的 `loc` 指出哪个参数需要修改。

用 [GET /search?keyword=AI](http://127.0.0.1:8765/search?keyword=AI) 搜索本地收藏的论文标题。关键词必填，不能全为空白。`%` 和 `_` 也按普通字符匹配。`page` 从 1 开始，`size` 允许 1 到 50，默认每页 20 条。返回的 `items` 按编号降序排列，没有匹配结果时为 `[]`。

- **本地数据** 保存在 `citedock.db`，重启后仍在。练习会删除本轮自动创建的示例，中途刷新可能留下示例。数据库不会提交到 Git。
- **适用范围** 仅用于单机学习，未实现登录或权限控制。请用虚构数据并保持监听地址为 `127.0.0.1`。DOI 只做常用格式检查。
- **网络依赖** 主页的练习无需外部脚本。Swagger UI 会从 CDN 加载界面资源。

## 用五篇示例论文练习 SQL 分页

在项目目录另开一个 PowerShell 窗口，运行以下命令。[演示服务](practice/search_demo.py) 使用端口 8766 和独立的临时数据库，按 `Ctrl+C` 退出后清除示例。原来 8765 上的收藏不受影响。

```powershell
.\.venv\Scripts\python.exe -m practice.search_demo
```

打开 [全部五篇论文](http://127.0.0.1:8766/papers)。搜索 `AI` 时，编号 4 的《数据库入门》会被过滤。按 `id DESC` 排序后，剩下 5、3、2、1。每页两条，依次查看[第 1 页](http://127.0.0.1:8766/search?keyword=AI&page=1&size=2)、[第 2 页](http://127.0.0.1:8766/search?keyword=AI&page=2&size=2)和[第 3 页](http://127.0.0.1:8766/search?keyword=AI&page=3&size=2)的 `items`。

第二页的查询可以用下面的 SQL 理解。将 `DESC` 改成 `ASC`，想想跳过前两条后会剩下哪些编号。

```sql
SELECT id, title
FROM paper
WHERE title LIKE '%AI%'
ORDER BY id DESC
LIMIT 2 OFFSET 2;
```

## 验证行为

保持服务窗口打开，在项目目录另开 PowerShell。测试会创建独立的临时数据库，也可以在未启动服务时运行。

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests
.\.venv\Scripts\python.exe -m pytest -q tests -k simultaneous
```

[GitHub Actions](.github/workflows/test.yml) 在推送到 main 和提交拉取请求时运行正式测试。第一条命令覆盖增删改查、无效输入、重复写入、分页、并发和重启持久化。第二条单独验证两个线程同时提交时的两个状态码和最终行数。

[附加练习](docs/day-01.md#filter) 让列表按已读状态筛选。单独的验收脚本在起始版本会指出缺少的功能，不属于正式测试套件。

## 从源码开始读

1. 在 [app.py](app.py) 找到 `health` 和 `list_papers`，看路径怎样对应一个 Python 函数。
2. 从 `create_paper` 追到 `normalize_doi` 和 `Paper.doi`，区分输入校验与数据库约束。
3. 打开 [测试](tests/test_api.py)，找到 `test_two_simultaneous_submissions_save_once`，把每个断言翻译成一句话。

项目改编了 [FastAPI 全栈模板](https://github.com/fastapi/full-stack-fastapi-template) 与 [SQLModel 官方示例](https://github.com/fastapi/sqlmodel) 的部分结构。[来源说明](docs/sources.md) 列出固定版本、改动及两份上游 MIT 许可。
