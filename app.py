"""A small, local reading inbox. See docs/sources.md for the upstream examples."""

import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, StrictBool, field_validator
from sqlalchemy.exc import IntegrityError
from sqlmodel import Field, Session, SQLModel, create_engine, select

ROOT = Path(__file__).resolve().parent


class PaperCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=240)
    doi: str = Field(max_length=255)

    @field_validator("doi")
    @classmethod
    def normalize_doi(cls, value: str) -> str:
        # 只检查常用写法，不联网核实论文是否存在。
        doi = value.lower().removeprefix("https://doi.org/")
        if not re.fullmatch(r"10\.\d{4,9}/\S+", doi):
            raise ValueError("请输入类似 10.1234/example 的 DOI")
        return doi


class PaperUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    is_read: StrictBool


class Paper(SQLModel, table=True):
    __table_args__ = {"sqlite_autoincrement": True}
    id: int | None = Field(default=None, primary_key=True)
    title: str
    doi: str = Field(unique=True)
    is_read: bool = False


class PaperPublic(SQLModel):
    id: int
    title: str
    doi: str
    is_read: bool


class SearchPage(BaseModel):
    keyword: str
    page: int
    size: int
    offset: int
    items: list[PaperPublic]


def create_app(db_url: str = f"sqlite:///{ROOT / 'citedock.db'}") -> FastAPI:
    engine = create_engine(db_url, connect_args={"check_same_thread": False})

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        SQLModel.metadata.create_all(engine)
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(title="CiteDock", version="1.0", lifespan=lifespan)

    def get_session():
        with Session(engine) as session:
            yield session

    SessionDep = Annotated[Session, Depends(get_session)]

    @app.get("/", include_in_schema=False)
    def workshop():
        return FileResponse(ROOT / "workshop.html")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/info")
    def info():
        print("info check")
        return {
            "name": app.title,
            "version": app.version,
            "author": "shijinkun",
        }

    @app.get("/hello/{name}")
    def hello(name: str):
        print(name)
        return {"message": f"你好，{name}"}

    @app.get("/pagination")
    def pagination(
        page: int = Query(default=1, ge=1),
        size: int = Query(default=10, ge=1, le=100),
    ):
        offset = (page - 1) * size
        print("执行成功")
        return {"page": page, "size": size, "offset": offset}

    @app.get("/search", response_model=SearchPage)
    def search(
        session: SessionDep,
        keyword: str = Query(pattern=r"\S"),
        page: int = Query(default=1, ge=1),
        size: int = Query(default=20, ge=1, le=50),
    ):
        offset = (page - 1) * size
        query = (
            select(Paper)
            .where(Paper.title.contains(keyword, autoescape=True))
            .order_by(Paper.id.desc())
            .offset(offset)
            .limit(size)
        )
        return {
            "keyword": keyword,
            "page": page,
            "size": size,
            "offset": offset,
            "items": session.exec(query).all(),
        }

    @app.get("/papers", response_model=list[PaperPublic])
    def list_papers(
        session: SessionDep,
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=20, ge=1, le=100),
    ):
        query = select(Paper).order_by(Paper.id.desc())
        return session.exec(query.offset(offset).limit(limit)).all()

    @app.post("/papers", response_model=PaperPublic, status_code=201)
    def create_paper(data: PaperCreate, response: Response, session: SessionDep):
        paper = Paper.model_validate(data)
        session.add(paper)
        try:
            session.commit()
        except IntegrityError as error:
            # 两次请求可能同时到达，由数据库的唯一约束决定谁写入成功。
            session.rollback()
            if "UNIQUE constraint failed: paper.doi" in str(error.orig):
                raise HTTPException(409, "这个 DOI 已经收藏过了") from error
            raise
        session.refresh(paper)
        response.headers["Location"] = f"/papers/{paper.id}"
        return paper

    def find_paper(paper_id: int, session: SessionDep):
        paper = session.get(Paper, paper_id)
        if paper is None:
            raise HTTPException(404, "找不到这篇论文")
        return paper

    ExistingPaper = Annotated[Paper, Depends(find_paper)]

    @app.get("/papers/{paper_id}", response_model=PaperPublic)
    def get_paper(paper: ExistingPaper):
        return paper

    @app.patch("/papers/{paper_id}", response_model=PaperPublic)
    def update_paper(data: PaperUpdate, paper: ExistingPaper, session: SessionDep):
        paper.is_read = data.is_read
        session.commit()
        session.refresh(paper)
        return paper

    @app.delete("/papers/{paper_id}", status_code=204)
    def delete_paper(paper: ExistingPaper, session: SessionDep):
        session.delete(paper)
        session.commit()

    return app


app = create_app()
