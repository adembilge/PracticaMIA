from typing import Literal, NotRequired, TypedDict


class Citation(TypedDict):
    chunk_id: str
    title: str
    url: str
    heading: str
    fetched_at: str
    topic: NotRequired[str]
    # kept with the answer, because a recrawl removes the chunk it came from
    passage: NotRequired[str]


class AgentState(TypedDict):
    question: str
    language: Literal["en", "it"]
    unsupported_language: bool
    topic: str
    history: list[dict]
    document: str
    chunks: list[dict]
    retrieval_round: int
    refined_query: str | None
    answer: str
    citations: list[Citation]
    insufficient: bool
    route: Literal["end", "retrieve", "generate"]