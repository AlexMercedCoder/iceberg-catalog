from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import Column, String, Integer, ForeignKey, JSON, UniqueConstraint
from sqlalchemy.orm import declarative_base, relationship

# --- Pydantic Models (API) ---

class CatalogConfig(BaseModel):
    overrides: Dict[str, str]
    defaults: Dict[str, str]

class CreateNamespaceRequest(BaseModel):
    namespace: List[str]
    properties: Optional[Dict[str, str]] = None

class CreateNamespaceResponse(BaseModel):
    namespace: List[str]
    properties: Optional[Dict[str, str]] = None

class GetNamespaceResponse(BaseModel):
    namespace: List[str]
    properties: Optional[Dict[str, str]] = None

class UpdateNamespacePropertiesRequest(BaseModel):
    removals: Optional[List[str]] = None
    updates: Optional[Dict[str, str]] = None

class UpdateNamespacePropertiesResponse(BaseModel):
    updated: List[str]
    removed: List[str]
    missing: Optional[List[str]] = None

class ListNamespacesResponse(BaseModel):
    namespaces: List[List[str]]
    next_page_token: Optional[str] = Field(None, alias="next-page-token")
    model_config = ConfigDict(populate_by_name=True)

class TableIdentifier(BaseModel):
    namespace: List[str]
    name: str

class ListTablesResponse(BaseModel):
    identifiers: List[TableIdentifier]
    next_page_token: Optional[str] = Field(None, alias="next-page-token")
    model_config = ConfigDict(populate_by_name=True)

class CreateTableRequest(BaseModel):
    name: str
    location: Optional[str] = None
    schema_: Dict[str, Any] = Field(..., alias="schema")
    partition_spec: Optional[Dict[str, Any]] = Field(None, alias="partition-spec")
    write_order: Optional[Dict[str, Any]] = Field(None, alias="write-order")
    stage_create: bool = Field(False, alias="stage-create")
    properties: Optional[Dict[str, str]] = None
    model_config = ConfigDict(populate_by_name=True)

class CreateTableResponse(BaseModel):
    metadata_location: str = Field(..., alias="metadata-location")
    metadata: Dict[str, Any]
    config: Optional[Dict[str, str]] = None
    model_config = ConfigDict(populate_by_name=True)

class LoadTableResponse(BaseModel):
    metadata_location: str = Field(..., alias="metadata-location")
    metadata: Dict[str, Any]
    config: Optional[Dict[str, str]] = None
    model_config = ConfigDict(populate_by_name=True)

class RegisterTableRequest(BaseModel):
    name: str
    metadata_location: str = Field(..., alias="metadata-location")
    model_config = ConfigDict(populate_by_name=True)

class RenameTableRequest(BaseModel):
    source: TableIdentifier
    destination: TableIdentifier

class CommitTransactionRequest(BaseModel):
    table_identifier: TableIdentifier = Field(..., alias="table-identifier")
    requirements: List[Dict[str, Any]]
    updates: List[Dict[str, Any]]
    model_config = ConfigDict(populate_by_name=True)

class CommitTableResponse(BaseModel):
    metadata_location: str = Field(..., alias="metadata-location")
    metadata: Dict[str, Any]
    model_config = ConfigDict(populate_by_name=True)

# --- SQLAlchemy Models (DB) ---

Base = declarative_base()

class NamespaceModel(Base):
    __tablename__ = "namespaces"

    id = Column(Integer, primary_key=True, index=True)
    catalog_name = Column(String, nullable=False, default="default") # Scope by catalog
    name = Column(String, nullable=False) # The last part of the namespace
    parent_id = Column(Integer, ForeignKey("namespaces.id"), nullable=True)
    properties = Column(JSON, default={})

    # For nested namespaces
    children = relationship("NamespaceModel", backref="parent", remote_side=[id])
    tables = relationship("TableModel", back_populates="namespace")

    __table_args__ = (
        UniqueConstraint('catalog_name', 'name', 'parent_id', name='uix_namespace_catalog_name_parent'),
    )

class TableModel(Base):
    __tablename__ = "tables"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    namespace_id = Column(Integer, ForeignKey("namespaces.id"), nullable=False)
    metadata_location = Column(String, nullable=False)
    
    namespace = relationship("NamespaceModel", back_populates="tables")

    __table_args__ = (
        UniqueConstraint('name', 'namespace_id', name='uix_table_name_namespace'),
    )

class CustomMetadataModel(Base):
    __tablename__ = "custom_metadata"
    
    key = Column(String, primary_key=True, index=True)
    value = Column(JSON, nullable=False)

class CatalogPropertyModel(Base):
    __tablename__ = "catalog_properties"

    catalog_name = Column(String, primary_key=True)
    key = Column(String, primary_key=True)
    value = Column(String, nullable=False)
