"""Batch C security regressions. No live MongoDB, model download, or purchases."""

from datetime import datetime, timezone
from importlib import import_module, util
from pathlib import Path
from types import SimpleNamespace, ModuleType
from unittest.mock import AsyncMock, Mock
import sys

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from app.core.security import jwt as token_module
from app.api.middleware import auth_middleware as auth
from app.knowledge.ownership import require_identifier, require_top_k
from app.knowledge.ingestion.metadata import build_chunk_metadata
from app.knowledge.memory import long_term_memory as long_memory
from app.knowledge.memory import episodic_memory as episodes
from app.governance.approval_service import approval_service
from app.api.v1 import costs
from app.schemas.costs import CostRecordRequest

USER = {"user_id": "64a000000000000000000001", "tenant_id": "tenant-a", "role": "admin"}


@pytest.fixture
def jwt_config(monkeypatch):
    config = SimpleNamespace(
        jwt_secret_key="isolated-test-signing-key-not-for-production",
        jwt_algorithm="HS256",
        access_token_expire_minutes=5,
    )
    monkeypatch.setattr(token_module, "settings", config)
    return config


def claims():
    return {
        "sub": USER["user_id"],
        "tenant_id": USER["tenant_id"],
        "role": "admin",
        "exp": int(datetime.now(timezone.utc).timestamp()) + 300,
    }


def signed(config, data, key=None, algorithm="HS256"):
    return token_module.jwt.encode(
        data, key or config.jwt_secret_key, algorithm=algorithm
    )


def test_jwt_valid(jwt_config):
    assert (
        token_module.decode_access_token(
            token_module.create_access_token(
                USER["user_id"], USER["tenant_id"], "admin"
            )
        )["tenant_id"]
        == USER["tenant_id"]
    )


@pytest.mark.parametrize("claim", ["exp", "sub", "tenant_id", "role"])
def test_jwt_missing_claim(jwt_config, claim):
    data = claims()
    data.pop(claim)
    with pytest.raises(ValueError):
        token_module.decode_access_token(signed(jwt_config, data))


@pytest.mark.parametrize(
    "change",
    [
        {"exp": 1},
        {"exp": "9999999999"},
        {"exp": True},
        {"tenant_id": {"$ne": ""}},
        {"tenant_id": " "},
        {"sub": []},
        {"role": None},
    ],
)
def test_jwt_invalid_claim(jwt_config, change):
    with pytest.raises(ValueError):
        token_module.decode_access_token(signed(jwt_config, {**claims(), **change}))


def test_jwt_wrong_signature_algorithm_and_malformed(jwt_config):
    for token in (
        signed(jwt_config, claims(), key="different-signing-key"),
        signed(jwt_config, claims(), algorithm="HS384"),
        "not-a-token",
    ):
        with pytest.raises(ValueError):
            token_module.decode_access_token(token)


@pytest.fixture
def authenticated_app(monkeypatch):
    from fastapi import Depends

    app = FastAPI()
    lookup = AsyncMock(
        return_value={
            "_id": USER["user_id"],
            "tenant_id": USER["tenant_id"],
            "is_active": True,
            "role": "analyst",
            "email": "fixture@example.invalid",
            "full_name": "Fixture",
        }
    )
    monkeypatch.setattr(auth.UserRepository, "find_by_id", lookup)

    @app.get("/protected")
    async def protected(user: dict = Depends(auth.get_current_user)):
        return user

    return app, lookup


@pytest.mark.parametrize("header", [None, "Basic abc", "Bearer", "Bearer invalid"])
def test_bearer_missing_invalid(authenticated_app, jwt_config, header):
    app, lookup = authenticated_app
    response = TestClient(app).get(
        "/protected", headers={"Authorization": header} if header else {}
    )
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    lookup.assert_not_awaited()


def test_bearer_uses_current_db_role(authenticated_app, jwt_config):
    app, lookup = authenticated_app
    response = TestClient(app).get(
        "/protected",
        headers={"Authorization": "Bearer " + signed(jwt_config, claims())},
    )
    assert response.status_code == 200
    assert response.json()["role"] == "analyst"
    lookup.assert_awaited_once_with(
        user_id=USER["user_id"], tenant_id=USER["tenant_id"]
    )


@pytest.mark.parametrize(
    "change,expected",
    [
        (None, 401),
        ({"tenant_id": "tenant-b"}, 401),
        ({"_id": "other"}, 401),
        ({"is_active": False}, 403),
        ({"role": ""}, 403),
    ],
)
def test_bearer_rejects_wrong_db_identity(
    authenticated_app, jwt_config, change, expected
):
    app, lookup = authenticated_app
    lookup.return_value = None if change is None else {**lookup.return_value, **change}
    response = TestClient(app).get(
        "/protected",
        headers={"Authorization": "Bearer " + signed(jwt_config, claims())},
    )
    assert response.status_code == expected


@pytest.mark.parametrize("value", [None, "", " ", " tenant-a", {"$ne": ""}, 1])
def test_ownership_rejects_invalid(value):
    with pytest.raises(ValueError):
        require_identifier(value, "tenant_id")


@pytest.mark.parametrize("value", [True, 0, 101, 2.5])
def test_search_limit(value):
    with pytest.raises(ValueError):
        require_top_k(value)


def test_metadata_rejects_spoofing():
    document = {"document_id": "doc", "file_name": "doc.txt", "file_type": ".txt"}
    assert (
        build_chunk_metadata(document, 0, tenant_id="tenant-a")["tenant_id"]
        == "tenant-a"
    )
    with pytest.raises(ValueError):
        build_chunk_metadata(
            {**document, "tenant_id": "tenant-b"}, 0, tenant_id="tenant-a"
        )


class FakeCursor:
    def __init__(self, documents):
        self.documents = documents

    def sort(self, *args):
        return self

    def limit(self, limit):
        self.documents = self.documents[:limit]
        return self

    async def __aiter__(self):
        for doc in self.documents:
            yield dict(doc)


class FakeMemory:
    def __init__(self):
        self.records = [
            {"_id": "legacy", "user_id": "same", "memory": {"private": True}}
        ]

    async def insert_one(self, doc):
        record = {**doc, "_id": str(len(self.records))}
        self.records.append(record)
        return SimpleNamespace(inserted_id=record["_id"])

    def find(self, query, projection):
        return FakeCursor(
            [
                {key: value for key, value in row.items() if projection.get(key)}
                for row in self.records
                if all(row.get(k) == v for k, v in query.items())
            ]
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["long", "episode"])
async def test_memory_tenant_user_isolation(monkeypatch, kind):
    store = FakeMemory()
    module = long_memory if kind == "long" else episodes
    service = module.long_term_memory if kind == "long" else module.episodic_memory
    monkeypatch.setattr(
        module.MongoDB, "get_database", lambda: {service.COLLECTION_NAME: store}
    )
    if kind == "long":
        await service.save("same", {"value": "a"}, tenant_id="tenant-a")
        await service.save("same", {"value": "b"}, tenant_id="tenant-b")
        get = service.get
    else:
        await service.save("same", "trace", "a", {}, tenant_id="tenant-a")
        await service.save("same", "trace", "b", {}, tenant_id="tenant-b")
        get = service.get_recent
    a = await get("same", tenant_id="tenant-a")
    b = await get("same", tenant_id="tenant-b")
    assert len(a) == len(b) == 1 and a != b
    assert await get("another-user", tenant_id="tenant-a") == []
    with pytest.raises(ValueError):
        await get("same", tenant_id="")
    with pytest.raises(TypeError):
        await get("same")
    assert store.records[0]["_id"] == "legacy"


def _load_file(rel, name):
    # Avoid constructing the application's actual global model or disk store.
    root = Path(__file__).resolve().parents[3]
    spec = util.spec_from_file_location(name, root / rel)
    module = util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeVectorCollection:
    def __init__(self):
        self.rows = {}

    def add(self, *, documents, embeddings, metadatas, ids):
        for key, doc, meta in zip(ids, documents, metadatas):
            self.rows[key] = (doc, meta)

    def query(self, *, query_embeddings, n_results, where):
        rows = [
            row
            for row in self.rows.values()
            if all(row[1].get(k) == v for k, v in where.items())
        ][:n_results]
        return {
            "documents": [[r[0] for r in rows]],
            "metadatas": [[r[1] for r in rows]],
            "distances": [[0.0 for _ in rows]],
        }


@pytest.fixture
def fake_vector(monkeypatch):
    collections = {"supplychainiq_knowledge": FakeVectorCollection()}
    client = SimpleNamespace(
        get_or_create_collection=lambda name: collections.setdefault(
            name, FakeVectorCollection()
        )
    )
    chroma = ModuleType("chromadb")
    chroma.PersistentClient = lambda **kwargs: client
    monkeypatch.setitem(sys.modules, "chromadb", chroma)
    mod = _load_file(
        "app/knowledge/vector_store/chroma_store.py", "batch_c_vector_test"
    )
    return mod.vector_store, collections


def test_vector_namespace_and_filter(fake_vector):
    store, collections = fake_vector
    collections["supplychainiq_knowledge"].rows["legacy"] = ("old confidential", {})
    store.add(["secret a"], [[1.0]], [{}], ["same-id"], tenant_id="tenant-a")
    store.add(["secret b"], [[1.0]], [{}], ["same-id"], tenant_id="tenant-b")
    assert store.search([1.0], tenant_id="tenant-a")["documents"] == [["secret a"]]
    assert store.search([1.0], tenant_id="tenant-b")["documents"] == [["secret b"]]
    assert store.search([1.0], tenant_id="tenant-c")["documents"] == [[]]
    assert all(len(name) <= 63 for name in collections)
    assert (
        collections["supplychainiq_knowledge"].rows["legacy"][0] == "old confidential"
    )
    with pytest.raises(ValueError):
        store.add(
            ["spoof"],
            [[1.0]],
            [{"tenant_id": "tenant-b"}],
            ["bad"],
            tenant_id="tenant-a",
        )
    with pytest.raises(TypeError):
        store.search([1.0])


@pytest.mark.parametrize("metadata", [None, {}, {"tenant_id": "tenant-b"}])
def test_retriever_never_returns_foreign_rows(monkeypatch, metadata):
    embedding = ModuleType("app.knowledge.embeddings.embedding_service")
    embedding.embedding_service = SimpleNamespace(embed_text=lambda _: [1.0])
    vector = ModuleType("app.knowledge.vector_store.chroma_store")
    vector.vector_store = SimpleNamespace(
        search=lambda **kw: {
            "documents": [["private"]],
            "metadatas": [[metadata]],
            "distances": [[0.0]],
        }
    )
    monkeypatch.setitem(sys.modules, embedding.__name__, embedding)
    monkeypatch.setitem(sys.modules, vector.__name__, vector)
    mod = _load_file("app/knowledge/retrieval/retriever.py", "batch_c_retriever_test")
    with pytest.raises(RuntimeError):
        mod.knowledge_retriever.search("text", tenant_id="tenant-a")


@pytest.mark.asyncio
@pytest.mark.parametrize("role", ["analyst", "viewer", "procurement_manager", None])
async def test_cost_non_admin_cannot_write(monkeypatch, role):
    db = Mock(side_effect=AssertionError("DB must not be accessed"))
    monkeypatch.setattr(costs.MongoDB, "get_database", db)
    payload = CostRecordRequest(cost_type="tool", cost_data={"amount_usd": 0.25})
    with pytest.raises(HTTPException) as e:
        await costs.record_cost(payload, {**USER, "role": role})
    assert e.value.status_code == 403
    db.assert_not_called()


@pytest.mark.asyncio
async def test_cost_dependency_roles():
    assert await costs.require_cost_writer(USER) == USER
    with pytest.raises(HTTPException) as e:
        await costs.require_cost_writer({**USER, "role": "viewer"})
    assert e.value.status_code == 403


@pytest.mark.asyncio
async def test_approval_service_checks_permission_before_db(monkeypatch):
    from app.governance import approval_service as module

    db = Mock(side_effect=AssertionError("DB must not be accessed"))
    monkeypatch.setattr(module.MongoDB, "get_database", db)
    with pytest.raises(HTTPException) as e:
        await approval_service.approve(
            approval_id="64a000000000000000000001", approver={**USER, "role": "analyst"}
        )
    assert e.value.status_code == 403
    db.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "action,delegate",
    [
        ("approve_request", "approve_linked_request"),
        ("reject_request", "reject_linked_request"),
    ],
)
async def test_governance_uses_canonical_approval(monkeypatch, action, delegate):
    from app.api.v1 import governance

    method = AsyncMock(return_value={"success": True})
    monkeypatch.setattr(governance, delegate, method)
    payload = SimpleNamespace(comment="dev test")
    assert await getattr(governance, action)("approval-id", payload, USER) == {
        "success": True
    }
    method.assert_awaited_once_with(
        approval_id="approval-id", payload=payload, current_user=USER
    )


@pytest.mark.asyncio
async def test_readiness_does_not_expose_exception():
    from app.api.v1 import health

    with pytest.raises(HTTPException) as e:
        await health.readiness_check(
            SimpleNamespace(
                command=AsyncMock(
                    side_effect=RuntimeError("private connection information")
                )
            )
        )
    assert e.value.status_code == 503 and "private" not in str(e.value.detail)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "role,tenant,user,status",
    [
        ("admin", "tenant-a", USER["user_id"], 200),
        ("viewer", "tenant-a", USER["user_id"], 403),
        ("admin", "tenant-b", USER["user_id"], 403),
        ("admin", "tenant-a", "other", 403),
    ],
)
async def test_deployment_operator_identity(monkeypatch, role, tenant, user, status):
    import json
    from app.observability.access import require_deployment_operator

    monkeypatch.setenv(
        "OBSERVABILITY_DEPLOYMENT_OPERATORS",
        json.dumps([{"tenant_id": "tenant-a", "user_id": USER["user_id"]}]),
    )
    context = {"role": role, "tenant_id": tenant, "user_id": user}
    if status == 200:
        await require_deployment_operator(context)
    else:
        with pytest.raises(HTTPException) as e:
            await require_deployment_operator(context)
        assert e.value.status_code == status


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "value", ["", "[]", "invalid", '[{"tenant_id":"*","user_id":"*"}]']
)
async def test_deployment_operator_invalid_config(monkeypatch, value):
    from app.observability.access import require_deployment_operator

    monkeypatch.setenv("OBSERVABILITY_DEPLOYMENT_OPERATORS", value)
    with pytest.raises(HTTPException) as e:
        await require_deployment_operator(USER)
    assert e.value.status_code == 503


def test_custom_span_hides_exception_details(monkeypatch):
    from app.observability import tracing
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
        InMemorySpanExporter,
    )

    provider = TracerProvider()
    exporter = InMemorySpanExporter()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr(tracing, "tracer", provider.get_tracer("security-test"))
    try:
        with pytest.raises(RuntimeError):
            with tracing.span("supplychain.test", {"tool.name": "get_inventory"}):
                raise RuntimeError("private database information")
        exported = exporter.get_finished_spans()[0]
        assert exported.status.status_code.name == "ERROR"
        assert exported.status.description is None
        assert not exported.events
    finally:
        provider.shutdown()


@pytest.mark.asyncio
async def test_db_identity_validation_with_mocked_decoder(monkeypatch):
    from fastapi.security import HTTPAuthorizationCredentials

    monkeypatch.setattr(auth, "decode_access_token", lambda _: claims())
    db = AsyncMock(
        return_value={
            "_id": USER["user_id"],
            "tenant_id": USER["tenant_id"],
            "is_active": True,
            "role": "viewer",
            "email": "example@example.invalid",
            "full_name": "Example",
        }
    )
    monkeypatch.setattr(auth.UserRepository, "find_by_id", db)
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials="mock")
    assert (await auth.get_current_user(credentials))["role"] == "viewer"
    db.return_value["tenant_id"] = "tenant-b"
    with pytest.raises(HTTPException) as e:
        await auth.get_current_user(credentials)
    assert e.value.status_code == 401


@pytest.mark.asyncio
async def test_missing_credentials_http_boundary(monkeypatch):
    from fastapi import Depends

    app = FastAPI()
    db = AsyncMock()
    monkeypatch.setattr(auth.UserRepository, "find_by_id", db)

    @app.get("/protected")
    async def protected(user=Depends(auth.get_current_user)):
        return user

    response = TestClient(app).get("/protected")
    assert (
        response.status_code == 401 and response.headers["www-authenticate"] == "Bearer"
    )
    db.assert_not_awaited()


def test_real_chroma_isolated_tenant_collections(monkeypatch, tmp_path):
    """Run against the installed ChromaDB library using a temporary directory."""
    import chromadb

    real_client = chromadb.PersistentClient(path=str(tmp_path / "chroma"))
    # This module creates a global instance; redirect it to temporary data.
    monkeypatch.setattr(chromadb, "PersistentClient", lambda **kwargs: real_client)
    mod = _load_file(
        "app/knowledge/vector_store/chroma_store.py", "batch_c_real_chroma_test"
    )
    store = mod.vector_store
    store.add(["a"], [[1.0, 0.0]], [{}], ["same"], tenant_id="tenant-a")
    store.add(["b"], [[1.0, 0.0]], [{}], ["same"], tenant_id="tenant-b")
    assert store.search([1.0, 0.0], top_k=1, tenant_id="tenant-a")["documents"] == [
        ["a"]
    ]
    assert store.search([1.0, 0.0], top_k=1, tenant_id="tenant-b")["documents"] == [
        ["b"]
    ]


def test_bearer_cost_write_denied(authenticated_app, jwt_config, monkeypatch):
    app, _ = authenticated_app  # The live DB role fixture is analyst.
    app.include_router(costs.router)
    db = Mock(side_effect=AssertionError("Cost database must not be accessed"))
    monkeypatch.setattr(costs.MongoDB, "get_database", db)
    response = TestClient(app).post(
        "/costs/record",
        json={"cost_type": "tool", "cost_data": {"amount_usd": 0.25}},
        headers={"Authorization": "Bearer " + signed(jwt_config, claims())},
    )
    assert response.status_code == 403
    db.assert_not_called()


def test_bearer_operator_dependency_denies_non_operator(
    authenticated_app, jwt_config, monkeypatch
):
    from fastapi import Depends
    import json
    from app.observability.access import require_deployment_operator

    app, lookup = authenticated_app

    @app.get("/operator", dependencies=[Depends(require_deployment_operator)])
    async def operator():
        return {"ok": True}

    monkeypatch.setenv(
        "OBSERVABILITY_DEPLOYMENT_OPERATORS",
        json.dumps([{"tenant_id": USER["tenant_id"], "user_id": USER["user_id"]}]),
    )
    client = TestClient(app)
    headers = {"Authorization": "Bearer " + signed(jwt_config, claims())}
    assert client.get("/operator").status_code == 401
    assert client.get("/operator", headers=headers).status_code == 403
    lookup.return_value["role"] = "admin"
    assert client.get("/operator", headers=headers).status_code == 200


@pytest.fixture
def knowledge_route(monkeypatch):
    retrieval = ModuleType("app.knowledge.retrieval.retriever")
    retrieval.knowledge_retriever = SimpleNamespace(search=Mock(return_value=[]))
    memory = ModuleType("app.knowledge.memory.memory_manager")
    memory.memory_manager = SimpleNamespace(
        save_long_term=AsyncMock(return_value="memory-id"),
        get_long_term=AsyncMock(return_value=[]),
        save_episode=AsyncMock(return_value="episode-id"),
        get_recent_episodes=AsyncMock(return_value=[]),
    )
    monkeypatch.setitem(sys.modules, retrieval.__name__, retrieval)
    monkeypatch.setitem(sys.modules, memory.__name__, memory)
    return _load_file("app/api/v1/knowledge.py", "batch_c_knowledge_route_test")


@pytest.mark.asyncio
async def test_knowledge_route_uses_authenticated_tenant(knowledge_route):
    route = knowledge_route
    await route.search_knowledge(
        SimpleNamespace(query="fixture", top_k=5, tenant_id="forged"), USER
    )
    route.knowledge_retriever.search.assert_called_once_with(
        query="fixture", top_k=5, tenant_id=USER["tenant_id"]
    )
    with pytest.raises(HTTPException) as error:
        await route.search_knowledge(
            SimpleNamespace(query="fixture", top_k=5), {"user_id": "x"}
        )
    assert error.value.status_code == 403
    assert route.knowledge_retriever.search.call_count == 1


@pytest.mark.asyncio
async def test_memory_route_cannot_spoof_ownership(knowledge_route):
    route = knowledge_route
    await route.save_memory(
        SimpleNamespace(memory={"fixture": True}, tenant_id="forged", user_id="forged"),
        USER,
    )
    route.memory_manager.save_long_term.assert_awaited_once_with(
        user_id=USER["user_id"], tenant_id=USER["tenant_id"], memory={"fixture": True}
    )
    with pytest.raises(HTTPException) as error:
        await route.get_memory({"tenant_id": USER["tenant_id"]})
    assert error.value.status_code == 403
    route.memory_manager.get_long_term.assert_not_awaited()


@pytest.mark.asyncio
async def test_knowledge_route_sanitizes_internal_exception(knowledge_route):
    route = knowledge_route
    route.knowledge_retriever.search.side_effect = RuntimeError(
        "private backend details"
    )
    with pytest.raises(HTTPException) as error:
        await route.search_knowledge(SimpleNamespace(query="fixture", top_k=5), USER)
    assert error.value.status_code == 500 and "private" not in error.value.detail
