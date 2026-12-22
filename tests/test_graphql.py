"""Тесты GraphQL API: директивы доступа, Query и Mutation."""

from fastapi.testclient import TestClient

STRONG_PASSWORD = "GraphQL!Strong#Vault2026"


def _gql(client: TestClient, query: str, variables: dict | None = None, token: str | None = None):
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    resp = client.post(
        "/graphql/",
        json={"query": query, "variables": variables or {}},
        headers=headers,
    )
    assert resp.status_code in (200, 400)
    return resp.json()


def test_me_requires_authentication(client: TestClient, regular_user):
    _, token = regular_user

    unauth = _gql(client, "{ me { email } }")
    assert unauth["errors"][0]["message"] == "Authentication required"

    auth = _gql(client, "{ me { email isAdmin } }", token=token)
    assert "errors" not in auth
    assert auth["data"]["me"]["email"] == "user@example.com"
    assert auth["data"]["me"]["isAdmin"] is False


def test_users_requires_admin(client: TestClient, regular_user, admin_user):
    _, user_token = regular_user
    _, admin_token = admin_user

    forbidden = _gql(client, "{ users { email } }", token=user_token)
    assert forbidden["errors"][0]["message"] == "Admin only"

    allowed = _gql(client, '{ users(search: "example.com") { email } }', token=admin_token)
    assert "errors" not in allowed
    emails = [u["email"] for u in allowed["data"]["users"]]
    assert "user@example.com" in emails
    assert "admin@example.com" in emails


def test_graphql_register_create_client_and_disable_user(client: TestClient, regular_user, admin_user):
    target_user, target_token = regular_user
    _, admin_token = admin_user

    # 1. Публичная мутация registerUser
    reg = _gql(
        client,
        """
        mutation Register($email: String!, $password: String!) {
            registerUser(email: $email, password: $password) {
                accessToken
                tokenType
            }
        }
        """,
        variables={"email": "newgql@example.com", "password": STRONG_PASSWORD},
    )
    assert "errors" not in reg
    assert reg["data"]["registerUser"]["accessToken"]

    # 2. Админ создаёт OAuth-клиента
    created = _gql(
        client,
        """
        mutation CreateClient($name: String!, $isConfidential: Boolean!) {
            createClient(name: $name, isConfidential: $isConfidential) {
                id
                clientId
                name
                isConfidential
            }
        }
        """,
        variables={"name": "Demo App", "isConfidential": True},
        token=admin_token,
    )
    assert "errors" not in created
    assert created["data"]["createClient"]["name"] == "Demo App"
    assert created["data"]["createClient"]["isConfidential"] is True
    assert created["data"]["createClient"]["clientId"].startswith("vault_")

    # 3. Админ деактивирует обычного пользователя
    disabled = _gql(
        client,
        """
        mutation Disable($userId: ID!) {
            disableUser(userId: $userId) {
                id
                isActive
            }
        }
        """,
        variables={"userId": str(target_user.id)},
        token=admin_token,
    )
    assert "errors" not in disabled
    assert disabled["data"]["disableUser"]["isActive"] is False

    # Деактивированный пользователь больше не проходит /auth/me
    me_after = client.get("/auth/me", headers={"Authorization": f"Bearer {target_token}"})
    assert me_after.status_code == 401

    # 4. События аудита доступны админу
    audit = _gql(client, "{ auditEvents(limit: 20) { eventType } }", token=admin_token)
    assert "errors" not in audit
    types = [ev["eventType"] for ev in audit["data"]["auditEvents"]]
    assert "client.created" in types
    assert "user.disabled" in types