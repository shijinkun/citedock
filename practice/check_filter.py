"""在项目根目录运行 python -m practice.check_filter，使用独立的临时数据库。"""

from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient


def check_filters(client):
    def add_paper(name):
        data = {"title": name, "doi": f"10.1234/{name}"}
        response = client.post("/papers", json=data)
        if response.status_code != 201:
            raise SystemExit(f"准备失败，新增论文返回了 HTTP {response.status_code}。")
        return response.json()["id"]

    unread = add_paper("HTTP")
    read = add_paper("DNS")
    updated = client.patch(f"/papers/{read}", json={"is_read": True})
    if updated.status_code != 200 or updated.json()["is_read"] is not True:
        raise SystemExit("准备失败，请检查标记已读的 PATCH 接口。")

    def expect(query, expected_ids, goal):
        path = "/papers" + query
        response = client.get(path)
        if response.status_code != 200:
            raise SystemExit(f"未通过「{goal}」 GET {path} 返回了 HTTP {response.status_code}。")
        ids = [paper["id"] for paper in response.json()]
        if sorted(ids) != sorted(expected_ids):
            raise SystemExit(
                f"未通过「{goal}」 GET {path} 应返回论文编号 {expected_ids}，实际为 {ids}。"
            )
        return ids

    order = expect("", [read, unread], "不传参数时返回全部")
    expect("?is_read=false", [unread], "只看未读")
    expect("?is_read=true", [read], "只看已读")
    expect("?limit=1", order[:1], "保留原有分页")
    for state, paper_id in (("false", unread), ("true", read)):
        expect(f"?is_read={state}&limit=1", [paper_id], "先筛选，再取第一页")
        expect(f"?is_read={state}&offset=1", [], "先筛选，再跳过第一篇")


def main():
    from app import create_app

    with TemporaryDirectory() as folder:
        db = Path(folder) / "practice.db"
        with TestClient(create_app(f"sqlite:///{db}")) as client:
            check_filters(client)
    print("全部通过！已读、未读、全部和筛选后的分页都符合预期。")


if __name__ == "__main__":
    try:
        main()
    except SyntaxError as error:
        raise SystemExit(f"请检查 {error.filename} 第 {error.lineno} 行附近的语法。") from None
    except Exception as error:
        raise SystemExit(f"验收中断，请检查接口代码。{type(error).__name__} {error}") from None
