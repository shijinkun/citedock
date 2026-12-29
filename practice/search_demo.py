"""在项目根目录运行 python -m practice.search_demo，按 Ctrl+C 退出。"""

from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn
from sqlmodel import Session, SQLModel, create_engine

from app import Paper, create_app


def seed_papers(db_url: str) -> None:
    titles = ["AI 与材料", "AI 与能源", "AI 与医学", "数据库入门", "AI 与教育"]
    engine = create_engine(db_url)
    try:
        SQLModel.metadata.create_all(engine)
        with Session(engine) as session:
            for paper_id, title in enumerate(titles, start=1):
                doi = f"10.0000/citedock-demo-{paper_id}"
                session.add(Paper(id=paper_id, title=title, doi=doi))
            session.commit()
    finally:
        engine.dispose()


def main() -> None:
    with TemporaryDirectory(prefix="citedock-demo-") as folder:
        db_url = f"sqlite:///{Path(folder) / 'demo.db'}"
        seed_papers(db_url)
        app = create_app(db_url)

        print("演示使用临时数据库，按 Ctrl+C 退出并清除演示数据。")
        for page in (1, 2):
            print(f"http://127.0.0.1:8766/search?keyword=AI&page={page}&size=2", flush=True)
        uvicorn.run(app, host="127.0.0.1", port=8766)


if __name__ == "__main__":
    main()
