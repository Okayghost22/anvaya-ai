
def test_home_endpoint(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "running"


def test_health_endpoint(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_upload_csv(client, auth_headers):
    csv_data = (
        "Region,Category,Revenue,Units_Sold\n"
        "North,Electronics,1200,2\n"
        "South,Furniture,800,1\n"
    )

    response = client.post(
        "/api/upload",
        headers=auth_headers,
        files={
            "file": (
                "test_sales.csv",
                csv_data.encode(),
                "text/csv"
            )
        }
    )

    assert response.status_code == 200
    data = response.json()

    assert data["dataset_id"] is not None
    assert data["rows"] == 2
    assert data["columns_count"] == 4
    assert data["filename"] == "test_sales.csv"


def test_reject_non_csv(client, auth_headers):
    response = client.post(
        "/api/upload",
        headers=auth_headers,
        files={
            "file": (
                "test.txt",
                b"not a csv",
                "text/plain"
            )
        }
    )

    assert response.status_code == 400


def test_clean_dataset(client, auth_headers):
    csv_data = (
        "Region,Revenue,Units\n"
        "North,100,2\n"
        "North,100,2\n"
        "South,,4\n"
    )

    response = client.post(
        "/api/clean",
        headers=auth_headers,
        files={
            "file": (
                "dirty.csv",
                csv_data.encode(),
                "text/csv"
            )
        }
    )

    assert response.status_code == 200
    data = response.json()

    assert data["original_rows"] == 3
    assert data["cleaned_rows"] == 2
    assert data["duplicates_removed"] == 1
    assert data["missing_values_after"] == 0


def test_list_datasets(client, auth_headers):
    csv_data = "Region,Revenue\nNorth,100\n"

    client.post(
        "/api/upload",
        headers=auth_headers,
        files={
            "file": (
                "sales.csv",
                csv_data.encode(),
                "text/csv"
            )
        }
    )

    response = client.get("/api/datasets", headers=auth_headers)

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["filename"] == "sales.csv"


def test_delete_dataset(client, auth_headers):
    csv_data = "Region,Revenue\nNorth,100\n"

    upload = client.post(
        "/api/upload",
        headers=auth_headers,
        files={
            "file": (
                "sales.csv",
                csv_data.encode(),
                "text/csv"
            )
        }
    )

    dataset_id = upload.json()["dataset_id"]

    response = client.delete(f"/api/datasets/{dataset_id}", headers=auth_headers)
    assert response.status_code == 200

    missing = client.delete(f"/api/datasets/{dataset_id}", headers=auth_headers)
    assert missing.status_code == 404


def test_reject_empty_csv(client, auth_headers):
    response = client.post(
        "/api/upload",
        headers=auth_headers,
        files={"file": ("empty.csv", b"ColA,ColB\n", "text/csv")},
    )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_reject_malformed_csv(client, auth_headers):
    response = client.post(
        "/api/upload",
        headers=auth_headers,
        files={
            "file": (
                "malformed.csv",
                b"\xff\xfe\x00\x00invalid-binary",
                "text/csv",
            )
        },
    )
    assert response.status_code == 400


def test_reject_oversized_csv(client, auth_headers):
    oversized = b"A,B\n" + (b"1,2\n" * (2_650_000))
    assert len(oversized) > 10 * 1024 * 1024

    response = client.post(
        "/api/upload",
        headers=auth_headers,
        files={"file": ("huge.csv", oversized, "text/csv")},
    )
    assert response.status_code == 400
    assert "10 mb" in response.json()["detail"].lower()


def test_clean_dataset_handles_categorical_missing_values(client, auth_headers):
    csv_data = (
        "Region,Category,Revenue\n"
        "North,Electronics,100\n"
        "North,,200\n"
        ",Furniture,\n"
    )
    response = client.post(
        "/api/clean",
        headers=auth_headers,
        files={"file": ("cat.csv", csv_data.encode(), "text/csv")},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["missing_values_before"] == 3
    assert body["missing_values_after"] == 0
