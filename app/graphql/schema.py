"""Сборка исполняемой GraphQL-схемы Ariadne и ASGI-приложения."""

from pathlib import Path

from ariadne import load_schema_from_path, make_executable_schema
from ariadne.asgi import GraphQL
from starlette.types import Receive, Scope, Send

from app.config import settings
from app.graphql.context import get_context_value
from app.graphql.directives import IsAdminDirective, IsAuthenticatedDirective
from app.graphql.resolvers import audit_event_type, client_type, mutation, query, user_type

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.graphql"
type_defs = load_schema_from_path(str(SCHEMA_PATH))

schema = make_executable_schema(
    type_defs,
    query,
    mutation,
    user_type,
    client_type,
    audit_event_type,
    directives={
        "isAuthenticated": IsAuthenticatedDirective,
        "isAdmin": IsAdminDirective,
    },
    convert_names_case=True,
)


class SessionClosingGraphQLApp:
    """Лёгкая ASGI-обёртка над Ariadne GraphQL, закрывающая сессию БД после каждого запроса."""

    def __init__(self, asgi_app: GraphQL) -> None:
        self._app = asgi_app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await self._app(scope, receive, send)
        finally:
            state = scope.get("state")
            if isinstance(state, dict):
                db = state.pop("graphql_db", None)
                if db is not None:
                    db.close()


_raw_graphql_app = GraphQL(
    schema,
    context_value=get_context_value,
    debug=settings.environment == "development",
)

graphql_app = SessionClosingGraphQLApp(_raw_graphql_app)