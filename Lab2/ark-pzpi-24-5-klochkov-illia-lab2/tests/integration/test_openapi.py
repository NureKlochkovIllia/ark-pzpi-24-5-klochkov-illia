from app.main import app


def test_every_operation_is_described():
    operations = [
        operation for path in app.openapi()["paths"].values() for operation in path.values()
    ]
    assert operations
    assert all(operation.get("summary") for operation in operations)
