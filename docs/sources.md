# 两个上游项目与本地改编

下面的链接固定到阅读过的版本。星数是本次从 GitHub API 读到的快照，会随时间变化。

## FastAPI 全栈模板 · 46,533 ★

先读 [Item 模型](https://github.com/fastapi/full-stack-fastapi-template/blob/7578e890e346fad139e34ce8900fd6b72ef7ccb1/backend/app/models.py#L69-L105)，再看 [items 路由](https://github.com/fastapi/full-stack-fastapi-template/blob/7578e890e346fad139e34ce8900fd6b72ef7ccb1/backend/app/api/routes/items.py#L48-L113) 和 [SessionDep](https://github.com/fastapi/full-stack-fastapi-template/blob/7578e890e346fad139e34ce8900fd6b72ef7ccb1/backend/app/api/deps.py#L21-L26)。

在 [app.py](../app.py) 里找四个名字。PaperCreate 是创建时允许提交的两个字段，PaperUpdate 只允许更新已读状态，Paper 定义数据库表，PaperPublic 定义对外返回的结构。试着在创建请求中多写一个 `"id": 999`，观察程序怎样阻止调用方指定数据库编号。这个单人练习省去了模板的用户、权限和前端工程。

[上游 MIT 许可原文](upstream/fastapi-full-stack-fastapi-template-LICENSE.txt)

## SQLModel · 18,881 ★

对照官方教程里的 [SQLite、Session 和 CRUD](https://github.com/fastapi/sqlmodel/blob/6fdfe76eaa1b10e796f6f02dd9ed66bf53da6826/docs_src/tutorial/fastapi/app_testing/tutorial001/main.py#L31-L104) 与 [测试](https://github.com/fastapi/sqlmodel/blob/6fdfe76eaa1b10e796f6f02dd9ed66bf53da6826/docs_src/tutorial/fastapi/app_testing/tutorial001/test_main.py#L9-L58)。

CiteDock 将教程里的英雄列表改成论文收藏。每个请求借用一个 Session，在应用启动时建表。测试用 create_app 传入单独的临时数据库，因此可以重建应用，检查文件中的记录能否跨重启保留。

[上游 MIT 许可原文](upstream/fastapi-sqlmodel-LICENSE.txt)

## 在本地验证改动

1. 某人提交 `10.1234/HTTP`，另一人提交 `https://doi.org/10.1234/http`。查看 normalize_doi 如何把两种常用写法变成同一个键。练习只校验基本格式，不保证编号真实存在。
2. 找到 Paper.doi 的唯一约束。两个请求可能同时看见“尚未收藏”，因此要让数据库在写入时做最终判断。冲突后回滚并返回 409。
3. 运行 `python -m pytest -q tests -k simultaneous`。在 [并发测试](../tests/test_api.py) 中查找 Barrier，解释为什么同时出发，并检查两个响应与最终记录数。一次测试不能覆盖所有可能的时序。

以上是对两份示例的局部改编。仓库保留上游许可，未直接导入完整模板或复制上游提交历史。
