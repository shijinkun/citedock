from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient

from app import create_app

PAPER = {"title": "Learning HTTP", "doi": "10.1234/http"}


@pytest.fixture
def db_url(tmp_path):
    # 每个测试独占一个临时数据库，不会碰到自己的收藏。
    return f"sqlite:///{tmp_path / 'case.db'}"


@pytest.fixture
def client(db_url):
    with TestClient(create_app(db_url)) as api:
        yield api


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_info(client):
    response = client.get("/info")
    assert response.status_code == 200
    assert response.json() == {
        "name": "CiteDock",
        "version": "1.0",
        "author": "shijinkun",
    }


@pytest.mark.parametrize("name", ["xiaoming", "小明", "123"])
def test_hello(client, name, capsys):
    response = client.get(f"/hello/{name}")
    assert response.status_code == 200
    assert response.json() == {"message": f"你好，{name}"}
    assert capsys.readouterr().out.strip() == name


@pytest.mark.parametrize("query, page, size, offset", [
    ("", 1, 10, 0),
    ("?page=3&size=10", 3, 10, 20),
    ("?page=2", 2, 10, 10),
    ("?size=5&page=4", 4, 5, 15),
    ("?page=1&size=1", 1, 1, 0),
    ("?page=2&size=100", 2, 100, 100),
])
def test_pagination_calculator(client, query, page, size, offset):
    response = client.get("/pagination" + query)
    assert response.status_code == 200
    assert response.json() == {"page": page, "size": size, "offset": offset}


@pytest.mark.parametrize("field, value", [
    ("page", "abc"),
    ("page", 0),
    ("page", -1),
    ("size", "abc"),
    ("size", 0),
    ("size", 101),
])
def test_pagination_rejects_invalid_parameters(client, field, value):
    response = client.get("/pagination", params={field: value})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["query", field]


@pytest.mark.parametrize("params, page, size, offset", [
    ({"keyword": "材料科学"}, 1, 20, 0),
    ({"keyword": "AI", "page": 2, "size": 20}, 2, 20, 20),
    ({"keyword": "AI", "page": 3, "size": 1}, 3, 1, 2),
    ({"keyword": "AI", "page": 3, "size": 50}, 3, 50, 100),
])
def test_search_parameters(client, params, page, size, offset):
    response = client.get("/search", params=params)
    assert response.status_code == 200
    assert response.json() == {
        "keyword": params["keyword"],
        "page": page,
        "size": size,
        "offset": offset,
        "items": [],
    }


def test_search_filters_titles_before_pagination(client):
    titles = ["AI 与材料", "AI 与能源", "AI 与医学", "数据库入门", "AI 与教育"]
    for number, title in enumerate(titles, start=1):
        # DOI 都含 ai，只有标题匹配的论文才应出现在结果中。
        data = {"title": title, "doi": f"10.1234/ai-{number}"}
        assert client.post("/papers", json=data).status_code == 201

    for page, ids in [(1, [5, 3]), (2, [2, 1]), (3, [])]:
        response = client.get("/search", params={"keyword": "AI", "page": page, "size": 2})
        assert response.status_code == 200
        assert [item["id"] for item in response.json()["items"]] == ids

    matches = client.get("/search", params={"keyword": "能源"}).json()["items"]
    assert [item["title"] for item in matches] == ["AI 与能源"]


@pytest.mark.parametrize("keyword", ["%", "_"])
def test_search_treats_wildcards_as_text(client, keyword):
    data = {"title": f"符号 {keyword} 的用法", "doi": "10.1234/symbol"}
    assert client.post("/papers", json=data).status_code == 201
    assert client.post("/papers", json=PAPER).status_code == 201
    results = client.get("/search", params={"keyword": keyword}).json()["items"]
    assert [item["title"] for item in results] == [data["title"]]


@pytest.mark.parametrize("params, field", [
    ({}, "keyword"),
    ({"keyword": ""}, "keyword"),
    ({"keyword": "   "}, "keyword"),
    ({"keyword": "AI", "page": 0}, "page"),
    ({"keyword": "AI", "size": 0}, "size"),
    ({"keyword": "AI", "size": 51}, "size"),
])
def test_search_rejects_invalid_parameters(client, params, field):
    response = client.get("/search", params=params)
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["query", field]


def test_reading_lifecycle(client):
    assert client.get("/papers").json() == []
    created = client.post("/papers", json=PAPER)
    assert created.status_code == 201
    paper = created.json()
    assert paper == {**PAPER, "id": paper["id"], "is_read": False}
    path = f"/papers/{paper['id']}"
    assert created.headers["location"] == path
    assert client.get(path).json() == paper

    updated = client.patch(path, json={"is_read": True})
    assert updated.status_code == 200
    assert updated.json() == {**paper, "is_read": True}
    assert client.get("/papers").json() == [updated.json()]

    deleted = client.delete(path)
    assert deleted.status_code == 204
    assert deleted.content == b""
    assert client.get(path).status_code == 404
    assert client.patch(path, json={"is_read": False}).status_code == 404
    assert client.delete(path).status_code == 404


def test_normalized_doi_prevents_duplicates(client):
    raw = {"title": "  Learning HTTP  ", "doi": " https://doi.org/10.1234/HTTP "}
    created = client.post("/papers", json=raw)
    assert created.status_code == 201
    assert created.json()["title"] == PAPER["title"]
    assert created.json()["doi"] == PAPER["doi"]
    assert client.post("/papers", json={**PAPER, "title": "Other title"}).status_code == 409
    assert client.get("/papers").json() == [created.json()]


@pytest.mark.parametrize("payload", [
    {**PAPER, "title": "   "}, {**PAPER, "doi": "oops"}, {"title": "HTTP"}, {"doi": PAPER["doi"]},
])
def test_invalid_paper_is_not_saved(client, payload):
    assert client.post("/papers", json=payload).status_code == 422
    assert client.get("/papers").json() == []


def test_pagination(client):
    for suffix in ("one", "two"):
        assert client.post("/papers", json={**PAPER, "doi": f"10.1234/{suffix}"}).status_code == 201
    papers = client.get("/papers").json()
    assert len(papers) == 2
    assert client.get("/papers?limit=1").json() == papers[:1]
    assert client.get("/papers?offset=1&limit=1").json() == papers[1:]
    for limit in (0, 101):
        assert client.get(f"/papers?limit={limit}").status_code == 422


def test_two_simultaneous_submissions_save_once(client):
    start = Barrier(2, timeout=5)

    def submit():
        start.wait()  # 两个线程准备好后一起发请求。
        return client.post("/papers", json=PAPER).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        requests = [pool.submit(submit) for _ in range(2)]
        assert sorted(request.result() for request in requests) == [201, 409]
    assert len(client.get("/papers").json()) == 1


def test_papers_survive_restart(db_url):
    with TestClient(create_app(db_url)) as first:
        saved = first.post("/papers", json=PAPER)
        assert saved.status_code == 201
    with TestClient(create_app(db_url)) as second:
        assert second.get("/papers").json() == [saved.json()]
