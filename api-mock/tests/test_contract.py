from conftest import bootstrap_catalog, upload


def test_health_and_generated_openapi_are_v11(api):
    client, _ = api
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "version": "0.1.0",
        "contract_version": "1.1.0",
        "features": ["queue", "catalog", "history", "report"],
    }

    schema = client.get("/openapi.json").json()
    assert schema["info"]["version"] == "0.1.0"
    assert "/mock/reset" not in schema["paths"]
    assert "x-mock-scenario" not in str(schema["paths"]["/submissions"]["post"])
    assert "/catalog/entries/{entry_id}/history" in schema["paths"]
    assert "verdict" in schema["components"]["schemas"]["DecisionRequest"]["properties"]
    assert schema["components"]["schemas"]["ErrorResponse"]["properties"].keys() == {
        "code",
        "message",
        "details",
    }


def test_query_validation_uses_uniform_error_response(api):
    client, _ = api
    response = client.get("/submissions?page=0")
    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"
    assert response.json()["message"]
    assert isinstance(response.json()["details"], list)


def test_mock_reset_clears_all_persisted_state_and_restores_initial_upload_behavior(
    api, xlsx_bytes
):
    client, store = api
    bootstrap_catalog(client, xlsx_bytes)
    upload_response = upload(client, xlsx_bytes, scenario="new_dataset").json()
    submission_id = upload_response["submission_id"]
    job_id = upload_response["job_id"]
    decision = client.post(
        f"/submissions/{submission_id}/decision", json={"action": "accept"}
    )
    assert decision.status_code == 200
    dataset_id = client.get("/catalog/datasets").json()["items"][0]["dataset_id"]
    with store._connection() as conn:
        for table in (
            "history",
            "decisions",
            "jobs",
            "entries",
            "datasets",
            "submissions",
        ):
            assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] > 0

    response = client.post("/mock/reset")

    assert response.status_code == 204
    with store._connection() as conn:
        for table in (
            "history",
            "decisions",
            "jobs",
            "entries",
            "datasets",
            "submissions",
        ):
            assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0

    assert client.get(f"/submissions/{submission_id}").status_code == 404
    assert client.get(f"/submissions/{submission_id}/file").status_code == 404
    assert client.get(f"/jobs/{job_id}").status_code == 404
    assert client.get(f"/catalog/datasets/{dataset_id}/entries").status_code == 404
    assert client.get("/catalog/datasets").json()["total"] == 0
    assert client.get("/reports/submissions").json()["total"] == 0

    next_upload_response = upload(client, xlsx_bytes, scenario="bootstrap")
    next_upload = next_upload_response.json()
    next_submission = client.get(
        f"/submissions/{next_upload['submission_id']}"
    ).json()
    assert next_submission["proposal"]["verdict"] == "new_dataset"
    assert next_submission["status"] == "accepted"
    dataset = client.get("/catalog/datasets").json()["items"][0]
    entry = client.get(
        f"/catalog/datasets/{dataset['dataset_id']}/entries"
    ).json()["items"][0]
    assert entry["file_name"] == "Jumlah_Penduduk_BPS_2023_Baseline.xlsx"
    history = client.get(f"/catalog/entries/{entry['entry_id']}/history").json()
    assert history["total"] == 1
