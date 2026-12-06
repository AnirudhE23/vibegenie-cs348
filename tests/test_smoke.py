def test_new_user_has_empty_library(client):
    response = client.get("/api/library")

    assert response.status_code == 200
    assert response.json() == []
