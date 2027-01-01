from fastapi.testclient import TestClient


def register(client: TestClient, email: str, name: str) -> dict:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "secure-password-123", "display_name": name},
    )
    assert response.status_code == 201, response.text
    return response.json()


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_two_account_couple_journey(client: TestClient) -> None:
    first = register(client, "Alex@example.com", "Alex")
    second = register(client, "sam@example.com", "Sam")
    first_auth = auth(first["access_token"])
    second_auth = auth(second["access_token"])

    profile = client.get("/api/v1/users/me", headers=first_auth)
    assert profile.status_code == 200
    assert profile.json()["email"] == "alex@example.com"
    assert profile.json()["interests"] == []

    updated = client.patch(
        "/api/v1/users/me", json={"display_name": "Alex Rivera"}, headers=first_auth
    )
    assert updated.status_code == 200
    assert updated.json()["display_name"] == "Alex Rivera"

    interests = client.put(
        "/api/v1/users/interests",
        json={"interests": ["travel", "food", "music", "travel"]},
        headers=first_auth,
    )
    assert interests.status_code == 200
    assert {item["slug"] for item in interests.json()["interests"]} == {"travel", "food", "music"}

    created = client.post("/api/v1/couples", json={"name": "Alex + Sam"}, headers=first_auth)
    assert created.status_code == 201, created.text
    couple = created.json()
    assert len(couple["members"]) == 1
    assert couple["invite_code"]

    invite = client.post("/api/v1/couples/invite", headers=first_auth)
    assert invite.status_code == 200
    assert invite.json()["invite_code"] == couple["invite_code"]

    accepted = client.post(
        "/api/v1/couples/accept",
        json={"invite_code": invite.json()["invite_code"].lower()},
        headers=second_auth,
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["id"] == couple["id"]
    assert {member["email"] for member in accepted.json()["members"]} == {
        "alex@example.com",
        "sam@example.com",
    }

    first_couple = client.get("/api/v1/couples/me", headers=first_auth)
    second_couple = client.get("/api/v1/couples/me", headers=second_auth)
    assert first_couple.status_code == second_couple.status_code == 200
    assert len(first_couple.json()["members"]) == len(second_couple.json()["members"]) == 2

    third = register(client, "taylor@example.com", "Taylor")
    full_couple = client.post(
        "/api/v1/couples/accept",
        json={"invite_code": invite.json()["invite_code"]},
        headers=auth(third["access_token"]),
    )
    assert full_couple.status_code == 409


def test_auth_validation_and_authorization(client: TestClient) -> None:
    first = register(client, "person@example.com", "Person")
    duplicate = client.post(
        "/api/v1/auth/register",
        json={
            "email": "PERSON@example.com",
            "password": "secure-password-123",
            "display_name": "Duplicate",
        },
    )
    assert duplicate.status_code == 409

    bad_login = client.post(
        "/api/v1/auth/login", json={"email": "person@example.com", "password": "wrong-password"}
    )
    assert bad_login.status_code == 401
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "PERSON@example.com", "password": "secure-password-123"},
    )
    assert login.status_code == 200
    assert login.json()["access_token"]

    assert client.get("/api/v1/users/me").status_code == 401
    assert client.get("/api/v1/users/me", headers=auth("not-a-jwt")).status_code == 401
    assert (
        client.put(
            "/api/v1/users/interests",
            json={"interests": ["unknown-interest"]},
            headers=auth(first["access_token"]),
        ).status_code
        == 422
    )

    invalid_email = client.post(
        "/api/v1/auth/register",
        json={
            "email": "not-an-email",
            "password": "secure-password-123",
            "display_name": "Invalid",
        },
    )
    assert invalid_email.status_code == 422


def test_couple_membership_conflicts(client: TestClient) -> None:
    first = register(client, "owner@example.com", "Owner")
    second = register(client, "partner@example.com", "Partner")
    first_auth = auth(first["access_token"])
    second_auth = auth(second["access_token"])

    no_couple_invite = client.post("/api/v1/couples/invite", headers=second_auth)
    assert no_couple_invite.status_code == 404
    created = client.post("/api/v1/couples", headers=first_auth, json={"name": "Pair"})
    assert created.status_code == 201
    code = created.json()["invite_code"]
    assert (
        client.post("/api/v1/couples", headers=first_auth, json={"name": "Another"}).status_code
        == 409
    )

    assert (
        client.post(
            "/api/v1/couples/accept", headers=first_auth, json={"invite_code": code}
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/v1/couples/accept", headers=second_auth, json={"invite_code": "bad-invite"}
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/couples/accept", headers=second_auth, json={"invite_code": code}
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/couples/accept", headers=second_auth, json={"invite_code": code}
        ).status_code
        == 409
    )
