# 第 1 日 · 从一条请求到一次改动

今天用 3 小时学会读请求、判断响应，并给列表加一个筛选条件。按自己完成的步骤往下走，已经验证过的操作无需重复。中间两次休息也计入 180 分钟。

| 时间 | 动手做什么 | 留下什么证据 |
| --- | --- | --- |
| 00–20 分钟 | 比较空列表和不存在的记录 | 两组状态码与响应体 |
| 20–45 分钟 | 创建、重复提交、输入错误 | 201、409、422 各一个例子 |
| 45–65 分钟 | 更新、删除、再查询 | 能区别“设为已读”和“切换状态” |
| 65–75 分钟 | 休息 | 离开屏幕 |
| 75–100 分钟 | 拆解网址，观察 DNS、TCP/IP 和 HTTPS | 画一次请求的路径 |
| 100–120 分钟 | 沿着 URL 找到 Python 和数据库 | 指出查列表、查详情、避免重复的三处代码 |
| 120–130 分钟 | 休息 | 离开屏幕 |
| 130–165 分钟 | 自己动手增加已读筛选 | 练习验收从未通过变成通过 |
| 165–180 分钟 | 运行测试，检查 Git 改动，口述复盘 | 一次有明确目的的改动 |

## 1 · 两个 GET，为什么结果不同

按 [启动说明](../README.md#启动) 运行项目。浏览器负责发请求，运行在本机的 Python 程序负责接收和回答。API 就是它们约定的沟通方式。按 Windows 键，搜索 PowerShell 并打开，在项目目录外也可以运行下列命令。

```powershell
curl.exe -i http://127.0.0.1:8765/papers
curl.exe -i http://127.0.0.1:8765/papers/0
```

`-i` 让 curl 显示响应头。第一行有**状态码**，空行后是**响应体**。直接用浏览器打开链接，通常只会看到响应体。

- `GET /papers` 表示读整个集合。成功得到 200。新数据库里返回 `[]`，有数据时方括号里有一项或多项。
- `GET /papers/0` 表示按编号找一篇。本项目自动生成的编号从 1 开始，因此 0 返回 404，响应体是 `{"detail":"找不到这篇论文"}`。

把集合想成一个书架。空书架仍然存在，而指定编号的书可能不在。收到 404 说明有 HTTP 服务回答了你。如果端口上没有程序接收连接，通常连状态码都看不到。

## 2 · 先猜，再发送

先在 [HTTP 实验室](http://127.0.0.1:8765/) 走一轮。左边是发出去的请求，右边是返回的响应。记录哪一步猜错了。若你想手动改数据，用 [API 文档](http://127.0.0.1:8765/docs) 操作。

1. 展开绿色的 `POST /papers`，点 `Try it out`，选中输入框里原有的全部文本，替换成下面的 JSON。JSON 用一对花括号表示一个对象，每一项由字段名和值组成。DOI 是标识一篇论文等数字对象的编号，这里只用虚构数据。

   ```json
   {"title": "我的第一篇论文", "doi": "10.1234/day1"}
   ```

2. 点 `Execute`，只看 **Server response** 下面实际返回的 **Code**。首次应为 201，记下响应中的 `id`。下方的 **Responses** 区列举接口可能的结果。如果这个 DOI 以前用过，换一个新后缀再做一轮。
3. 原样再发一次。随后只改标题，再发一次。两次都应看到 409。刷新 [列表](http://127.0.0.1:8765/papers)，原记录仍在，标题不变。
4. 换成 `{"doi":"10.1234/missing-title"}`。请求体缺少必填字段，FastAPI 返回 422。在错误的 `loc` 中找 `title`。这一次还没走到写数据库的步骤。

**判断依据** 201 代表资源已经创建，409 代表和已有数据冲突，422 在本例中代表输入无法通过校验。409 和 422 都以 4 开头，解决方法不同。一个要检查是否重复，另一个要修正输入。

## 3 · 用一个编号完成增删改查

在文档中展开对应操作，点 `Try it out`，把刚才记下的数字填进 `paper_id`，无需输入花括号。只用你自己生成的练习记录。

| 方法与路径 | 操作 | 核对 |
| --- | --- | --- |
| `GET /papers/{paper_id}` | 读取详情 | 200，初始 `is_read` 是 false |
| `PATCH /papers/{paper_id}` | 用 `{"is_read":true}` 连续发送两次 | 两次均应为 200，编号不变，最后都是 true |
| `DELETE /papers/{paper_id}` | 删除这条练习记录 | 204，没有响应体 |
| `GET /papers/{paper_id}` | 原编号再查一次 | 404 |

这种用路径指向资源、用方法说明动作的设计体现了 REST 的一种常见做法。PATCH 在这里表示修改部分字段。这个接口目前只支持修改已读状态。

<details>
<summary>如果第一次更新成功，但浏览器没收到响应，再试一次安全吗？</summary>

这里发送的是“设为已读”。重复执行，最终仍是已读。这种性质叫幂等。如果接口设计成“把当前状态反过来”，连续执行两次会回到原状态。判断幂等要看动作的预期效果，不能只看方法名或两次状态码是否相同。

</details>

## 4 · 从网址找到后端

拆开 `http://127.0.0.1:8765/papers?limit=1`。其中 `http` 是协议，`127.0.0.1` 是本机回环 IP，`8765` 是服务监听的端口，`/papers` 是路径，问号后的 `limit=1` 是查询参数，要求最多返回一条。

```powershell
Resolve-DnsName github.com -Type A
curl.exe -I --http1.1 https://github.com
curl.exe -i "http://127.0.0.1:8765/papers?limit=1"
```

- **DNS** 第一条命令将域名解析成 IP 地址。结果可能因网络和时间变化。直接访问本机数字地址时省去了域名查询。
- **TCP/IP** IP 负责寻址和转发数据包。第二条命令指定 HTTP/1.1，在常规直连场景下通过 TCP 建立可靠、有序的字节流。连接的目标端口默认是 443。HTTP/3 另用基于 UDP 的 QUIC。
- **HTTPS** 在这个连接上，TLS 会验证服务器证书并保护传输的内容。`-I` 发出 HEAD 请求，只看响应头。公开网站使用 HTTPS，本机这次练习使用 HTTP。浏览器到服务器的加密不能替代应用里的登录检查。
- **HTTP** 第三条命令把查询参数发给本地服务，检查数组长度是否不超过 1。即使外网不可用，本地练习仍可进行。

合上笔记，画出第一次直接访问 HTTPS 站点时，从域名到收到响应会经历哪些步骤。再圈出访问本地数字地址的 HTTP 服务时可以省去的步骤。

## 5 · 找到自己的第一段后端代码

打开 [app.py](../app.py)，用 `Ctrl+F` 搜名字。一次只看一小段。

1. 找到 `@app.get("/health")`。这一行告诉框架，收到对应的 GET 请求时，运行下方的 `health` 函数。打开 [健康检查](http://127.0.0.1:8765/health)，把返回值与代码逐字对照。
2. 找到 `list_papers`。函数括号中的是参数，缩进部分是要执行的代码。`select(Paper)` 指定查论文表，`order_by` 指定顺序，`offset` 跳过若干条，`limit` 限制返回的条数。`session.exec` 真正执行查询。
3. 找到 `find_paper` 中的 `if paper is None`。再去看 `list_papers`。想想为什么只有前者会因“没有找到”返回 404。
4. 找到 `normalize_doi`、`unique=True` 和 `except IntegrityError`。依次是统一编号写法、在数据库阻止重复、把冲突转成 HTTP 响应。对照[两份上游源码](sources.md)，指出哪一条规则是本项目增加的。

<a id="filter"></a>

## 6 · 第一处改动，只看未读

**验收条件** `GET /papers` 继续返回全部，`?is_read=false` 只显示未读，`?is_read=true` 只显示已读。筛选必须发生在分页之前。

进入已有的项目目录。可以在文件资源管理器中打开项目文件夹，点击顶部地址栏，输入 `powershell` 并回车。用下面的命令确认当前目录中有 app.py，检查分支状态。若已有其他改动，先分清哪些属于本次练习。

```powershell
Get-Item .\app.py
git status --short --branch
.\.venv\Scripts\python.exe -m practice.check_filter
```

起始版本会显示“未通过「只看未读」”。验收程序在临时库里造了一条未读和一条已读记录。现在 API 忽略了 `is_read`，所以它们都出现了。这个预期中的失败给出了改动的目标。

打开 app.py，定位 `def list_papers(`。先独立试 5 分钟。每次保存后重新运行最后一条命令。验收程序直接加载保存过的代码，无需重启正在运行的服务。

<details>
<summary>提示一 · 需要三种情况，布尔值却只有两种</summary>

布尔值 True 和 False 分别表示已读和未读。Python 里的 None 可以表示调用者没有传入参数。用 `is_read: bool | None = None` 接住这三种情况。

</details>

<details>
<summary>提示二 · 为什么不能写 if is_read</summary>

因为 False 恰好代表你想筛选的未读记录。`if is_read` 会把它跳过。应该问调用者有没有传值，也就是 `if is_read is not None`。

</details>

<details>
<summary>自己试过后再看 · 最小改动</summary>

在 `list_papers` 的 `session: SessionDep,` 下一行增加参数，缩进与 offset 相同。

```python
        is_read: bool | None = None,
```

在 `query = select(Paper).order_by(Paper.id.desc())` 与 `return session.exec(...)` 两行之间增加判断。保持与 query 所在行相同的起始缩进。

```python
        if is_read is not None:
            query = query.where(Paper.is_read == is_read)
```

`Paper.is_read` 是数据库的一列，右边的 `is_read` 是本次请求传来的值。先缩小符合条件的记录集合，再跳过 offset 条并取 limit 条。

</details>

如果希望浏览器立刻读到改后的代码，另开 PowerShell，在项目目录使用 8767 端口启动练习版。若已有同一服务运行在 8765，两个进程共用项目数据库。只在练习版做读取检查。

```powershell
.\.venv\Scripts\python.exe -m uvicorn app:app --reload --host 127.0.0.1 --port 8767
```

对比 [全部](http://127.0.0.1:8767/papers)、[未读](http://127.0.0.1:8767/papers?is_read=false) 与 [已读](http://127.0.0.1:8767/papers?is_read=true)。若数据库为空，三个页面都会显示空列表，以临时库验收为准。练完在自己启动的服务窗口按 `Ctrl+C`。

## 7 · 让改动经得起复查

```powershell
.\.venv\Scripts\python.exe -m practice.check_filter
.\.venv\Scripts\python.exe -m pytest -q tests
git diff -- app.py
git status --short
```

前两条分别检查新要求和原有功能。第三条会显示你亲手改了哪几行。确认变更都属于这项练习，再在本地保存这次改动。

```powershell
git add -- app.py
git diff --cached -- app.py
git commit -m "feat: filter papers by reading state before pagination"
```

`git add` 选中要记录的文件，`git commit` 在本地创建版本。拥有远程仓库写权限时，`git push` 才会把版本传到 GitHub。发布前再检查一次范围，并把通过的筛选用例加入正式测试，让后续每次改动都能验证它。

**下课前，试着不用术语讲清三件事**

1. 同样没查到数据，什么时候会得到 `200 + []`，什么时候会得到 404？
2. 按钮连点两次，即使网页没有拦住第二次，数据库为什么仍能只留一行？
3. 服务器上只有一篇未读论文，最新的一篇却是已读。先取第一条再筛选，会漏掉什么？

能举出自己的例子，再进入[第 2 日的数据库实验](week.md)。
