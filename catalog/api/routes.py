from fastapi import APIRouter, Depends, HTTPException, Request, status, Response
from typing import Optional, List, Dict, Any
import uuid
import json
import os

from catalog.models import (
    CatalogConfig,
    CreateNamespaceRequest, CreateNamespaceResponse,
    GetNamespaceResponse,
    UpdateNamespacePropertiesRequest, UpdateNamespacePropertiesResponse,
    ListNamespacesResponse,
    ListTablesResponse, TableIdentifier,
    CreateTableRequest, CreateTableResponse, LoadTableResponse,
    RegisterTableRequest, RenameTableRequest,
    CommitTransactionRequest, CommitTableResponse
)
from catalog.storage import CatalogStorage, SQLiteStorage
from catalog.auth import AuthenticationProvider, NoOpAuthentication
from catalog.io import get_file_io

# Dependency Injection
_storage_instance = SQLiteStorage()

def get_storage() -> CatalogStorage:
    return _storage_instance

def get_auth() -> AuthenticationProvider:
    return NoOpAuthentication()

# --- Routers ---
config_router = APIRouter()
catalog_router = APIRouter()

# --- Config ---

@config_router.get("/v1/config", response_model=CatalogConfig)
async def get_config(warehouse: Optional[str] = None):
    default_warehouse = os.getenv("CATALOG_WAREHOUSE", "/tmp/warehouse")
    return CatalogConfig(
        overrides={},
        defaults={
            "warehouse": warehouse or default_warehouse,
        }
    )

# --- Namespaces ---


@catalog_router.get("/namespaces", response_model=ListNamespacesResponse)
async def list_namespaces(
    parent: Optional[str] = None, 
    prefix: str = "default", # Default if not provided (e.g. /v1/namespaces)
    storage: CatalogStorage = Depends(get_storage)
):
    parent_parts = parent.split("\x1f") if parent else None
    try:
        namespaces = storage.list_namespaces(prefix, parent_parts)
        return ListNamespacesResponse(namespaces=namespaces)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@catalog_router.post("/namespaces", response_model=CreateNamespaceResponse)
async def create_namespace(
    request: CreateNamespaceRequest, 
    prefix: str = "default",
    storage: CatalogStorage = Depends(get_storage)
):
    print(f"DEBUG: create_namespace prefix={prefix} request={request}")
    try:
        storage.create_namespace(prefix, request.namespace, request.properties or {})
        return CreateNamespaceResponse(namespace=request.namespace, properties=request.properties)
    except Exception as e:
        raise HTTPException(status_code=409, detail=str(e))

@catalog_router.get("/namespaces/{namespace}", response_model=GetNamespaceResponse)
async def get_namespace(
    namespace: str, 
    prefix: str = "default",
    storage: CatalogStorage = Depends(get_storage)
):
    ns_parts = namespace.split("\x1f")
    ns = storage.get_namespace(prefix, ns_parts)
    if not ns:
        raise HTTPException(status_code=404, detail="Namespace not found")
    return GetNamespaceResponse(namespace=ns["namespace"], properties=ns["properties"])

@catalog_router.delete("/namespaces/{namespace}")
async def drop_namespace(
    namespace: str, 
    prefix: str = "default",
    storage: CatalogStorage = Depends(get_storage)
):
    ns_parts = namespace.split("\x1f")
    try:
        storage.drop_namespace(prefix, ns_parts)
        return Response(status_code=204)
    except ValueError as e:
        if "not empty" in str(e):
             raise HTTPException(status_code=409, detail=str(e))
        raise HTTPException(status_code=404, detail=str(e))

@catalog_router.post("/namespaces/{namespace}/properties", response_model=UpdateNamespacePropertiesResponse)
async def update_namespace_properties(
    namespace: str, 
    request: UpdateNamespacePropertiesRequest, 
    prefix: str = "default",
    storage: CatalogStorage = Depends(get_storage)
):
    ns_parts = namespace.split("\x1f")
    try:
        result = storage.update_namespace_properties(prefix, ns_parts, request.removals or [], request.updates or {})
        return UpdateNamespacePropertiesResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

# --- Tables ---

@catalog_router.get("/namespaces/{namespace}/tables", response_model=ListTablesResponse)
async def list_tables(
    namespace: str, 
    prefix: str = "default",
    storage: CatalogStorage = Depends(get_storage)
):
    ns_parts = namespace.split("\x1f")
    try:
        table_names = storage.list_tables(prefix, ns_parts)
        identifiers = [TableIdentifier(namespace=ns_parts, name=t) for t in table_names]
        return ListTablesResponse(identifiers=identifiers)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@catalog_router.post("/namespaces/{namespace}/tables", response_model=CreateTableResponse)
async def create_table(
    namespace: str, 
    request: CreateTableRequest, 
    prefix: str = "default",
    storage: CatalogStorage = Depends(get_storage)
):
    ns_parts = namespace.split("\x1f")
    
    try:
        warehouse = os.getenv("CATALOG_WAREHOUSE", "/tmp/warehouse")
        # Include catalog name in path to avoid collision
        location = request.location or f"{warehouse}/{prefix}/{'/'.join(ns_parts)}/{request.name}"
        table_uuid = uuid.uuid4()
        
        metadata = {
            "format-version": 2,
            "table-uuid": str(table_uuid),
            "location": location,
            "last-sequence-number": 0,
            "last-updated-ms": 0,
            "last-column-id": 0,
            "current-schema-id": 0,
            "schemas": [request.schema_],
            "partition-specs": [request.partition_spec] if request.partition_spec else [{"spec-id": 0, "fields": []}],
            "default-spec-id": 0,
            "last-partition-id": 0,
            "properties": request.properties or {},
            "snapshots": [],
            "snapshot-log": [],
            "metadata-log": [],
            "sort-orders": [],
            "default-sort-order-id": 0
        }
        
        if "schema-id" not in metadata["schemas"][0]:
            metadata["schemas"][0]["schema-id"] = 0
            
        metadata_location = f"{location}/metadata/00000-{table_uuid}.metadata.json"
        
        if not request.stage_create:
            io = get_file_io({})
            out_file = io.new_output(metadata_location)
            with out_file.create() as f:
                f.write(json.dumps(metadata).encode('utf-8'))
            
            storage.create_table(prefix, ns_parts, request.name, metadata_location)
            
        return CreateTableResponse(
            metadata_location=metadata_location,
            metadata=metadata,
            config={}
        )

    except Exception as e:
        if "already exists" in str(e):
             raise HTTPException(status_code=409, detail=str(e))
        raise HTTPException(status_code=400, detail=str(e))

@catalog_router.get("/namespaces/{namespace}/tables/{table}", response_model=LoadTableResponse)
async def load_table(
    namespace: str, 
    table: str, 
    prefix: str = "default",
    storage: CatalogStorage = Depends(get_storage)
):
    ns_parts = namespace.split("\x1f")
    metadata_location = storage.get_table(prefix, ns_parts, table)
    if not metadata_location:
        raise HTTPException(status_code=404, detail="Table not found")
    
    try:
        io = get_file_io({})
        inp_file = io.new_input(metadata_location)
        with inp_file.open() as f:
            metadata = json.loads(f.read().decode('utf-8'))
            
        return LoadTableResponse(
            metadata_location=metadata_location,
            metadata=metadata,
            config={}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read metadata: {e}")

@catalog_router.delete("/namespaces/{namespace}/tables/{table}")
async def drop_table(
    namespace: str, 
    table: str, 
    prefix: str = "default",
    storage: CatalogStorage = Depends(get_storage)
):
    ns_parts = namespace.split("\x1f")
    try:
        storage.drop_table(prefix, ns_parts, table)
        return Response(status_code=204)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@catalog_router.post("/tables/rename")
async def rename_table(
    request: RenameTableRequest, 
    prefix: str = "default",
    storage: CatalogStorage = Depends(get_storage)
):
    try:
        storage.rename_table(
            prefix,
            request.source.namespace, request.source.name,
            request.destination.namespace, request.destination.name
        )
        return Response(status_code=204)
    except ValueError as e:
        if "not found" in str(e):
            raise HTTPException(status_code=404, detail=str(e))
        raise HTTPException(status_code=409, detail=str(e))

# --- Custom Metadata ---

@catalog_router.get("/ext/metadata/{key}")
async def get_custom_metadata(
    key: str, 
    prefix: str = "default",
    storage: CatalogStorage = Depends(get_storage)
):
    val = storage.get_custom_metadata(prefix, key)
    if val is None:
        raise HTTPException(status_code=404, detail="Metadata key not found")
    return {"key": key, "value": val}

@catalog_router.post("/ext/metadata/{key}")
async def set_custom_metadata(
    key: str, 
    request: Request,
    prefix: str = "default",
    storage: CatalogStorage = Depends(get_storage)
):
    body = await request.json()
    storage.set_custom_metadata(prefix, key, body)
    return {"key": key, "value": body}

@catalog_router.delete("/ext/metadata/{key}")
async def delete_custom_metadata(
    key: str, 
    prefix: str = "default",
    storage: CatalogStorage = Depends(get_storage)
):
    storage.delete_custom_metadata(prefix, key)
    return Response(status_code=204)

# --- Commit (Simplified) ---
@catalog_router.post("/namespaces/{namespace}/tables/{table}", response_model=CommitTableResponse)
async def commit_table(
    namespace: str,
    table: str,
    request: CommitTransactionRequest,
    prefix: str = "default",
    storage: CatalogStorage = Depends(get_storage)
):
    ns_parts = namespace.split("\x1f")
    current_loc = storage.get_table(prefix, ns_parts, table)
    if not current_loc:
        raise HTTPException(status_code=404, detail="Table not found")
        
    io = get_file_io({})
    inp_file = io.new_input(current_loc)
    with inp_file.open() as f:
        metadata = json.loads(f.read().decode('utf-8'))
    
    return CommitTableResponse(
        metadata_location=current_loc,
        metadata=metadata
    )
