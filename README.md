# Python Iceberg REST Catalog

A Python-based implementation of the Apache Iceberg REST Catalog API.

## Features

- **Standard Iceberg REST API**: Supports namespaces, tables, and config endpoints.
- **Pluggable Storage**: Comes with SQLite storage for metadata, extensible to other DBs.
- **Pluggable I/O**: Supports S3 and local filesystem via PyIceberg's FileIO.
- **Custom Metadata**: Extension endpoints to store arbitrary JSON metadata.
- **Extensible Auth**: Interface for custom authentication logic.

## Setup

1. **Install Dependencies**:
   ```bash
   pip install -e .
   ```

2. **Run the Server**:
   ```bash
   uvicorn main:app --reload
   ```
   The server will start at `http://127.0.0.1:8000`.

## Usage with PyIceberg

You can connect to this catalog using `pyiceberg`:

```python
from pyiceberg.catalog import load_catalog

catalog = load_catalog(
    "my_catalog",
    **{
        "uri": "http://127.0.0.1:8000",
        "warehouse": "/tmp/warehouse", # For local testing
    }
)

# Create a namespace
catalog.create_namespace("my_ns")

# Create a table
from pyiceberg.schema import Schema
from pyiceberg.types import NestedField, StringType

schema = Schema(NestedField(1, "data", StringType(), required=True))
catalog.create_table("my_ns.my_table", schema=schema)

# List tables
print(catalog.list_tables("my_ns"))
```

## API Endpoints

### Standard Iceberg
- `GET /v1/config`
- `GET /v1/{prefix}/namespaces`
- `POST /v1/{prefix}/namespaces`
- `GET /v1/{prefix}/namespaces/{namespace}`
- `DELETE /v1/{prefix}/namespaces/{namespace}`
- `POST /v1/{prefix}/namespaces/{namespace}/properties`
- `GET /v1/{prefix}/namespaces/{namespace}/tables`
- `POST /v1/{prefix}/namespaces/{namespace}/tables`
- `GET /v1/{prefix}/namespaces/{namespace}/tables/{table}`
- `DELETE /v1/{prefix}/namespaces/{namespace}/tables/{table}`
- `POST /v1/{prefix}/tables/rename`

### Extensions
- `GET /v1/{prefix}/ext/metadata/{key}`: Get custom metadata.
- `POST /v1/{prefix}/ext/metadata/{key}`: Set custom metadata (JSON body).
- `DELETE /v1/{prefix}/ext/metadata/{key}`: Delete custom metadata.

## Extending the Catalog

### Storage
Implement the `CatalogStorage` abstract base class in `catalog/storage.py` to add support for Postgres, MySQL, etc.

### Authentication
Implement the `AuthenticationProvider` abstract base class in `catalog/auth.py` to add OAuth2, Basic Auth, etc.
