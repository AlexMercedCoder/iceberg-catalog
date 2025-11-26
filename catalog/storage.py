from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any, Tuple
from sqlalchemy import create_engine, select, delete
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.exc import IntegrityError

from catalog.models import Base, NamespaceModel, TableModel, CustomMetadataModel, CatalogPropertyModel

class CatalogStorage(ABC):
    @abstractmethod
    def create_namespace(self, catalog_name: str, namespace: List[str], properties: Dict[str, str]) -> None:
        pass

    @abstractmethod
    def get_namespace(self, catalog_name: str, namespace: List[str]) -> Optional[Dict[str, Any]]:
        pass

    @abstractmethod
    def list_namespaces(self, catalog_name: str, parent: Optional[List[str]] = None) -> List[List[str]]:
        pass

    @abstractmethod
    def drop_namespace(self, catalog_name: str, namespace: List[str]) -> None:
        pass
    
    @abstractmethod
    def update_namespace_properties(self, catalog_name: str, namespace: List[str], removals: List[str], updates: Dict[str, str]) -> Dict[str, Any]:
        pass

    @abstractmethod
    def create_table(self, catalog_name: str, namespace: List[str], table_name: str, metadata_location: str) -> None:
        pass

    @abstractmethod
    def get_table(self, catalog_name: str, namespace: List[str], table_name: str) -> Optional[str]:
        """Returns metadata_location"""
        pass
    
    @abstractmethod
    def list_tables(self, catalog_name: str, namespace: List[str]) -> List[str]:
        pass

    @abstractmethod
    def drop_table(self, catalog_name: str, namespace: List[str], table_name: str) -> None:
        pass
    
    @abstractmethod
    def update_table(self, catalog_name: str, namespace: List[str], table_name: str, metadata_location: str) -> None:
        pass
    
    @abstractmethod
    def rename_table(self, catalog_name: str, source_namespace: List[str], source_table: str, dest_namespace: List[str], dest_table: str) -> None:
        pass

    @abstractmethod
    def set_custom_metadata(self, catalog_name: str, key: str, value: Any) -> None:
        pass

    @abstractmethod
    def get_custom_metadata(self, catalog_name: str, key: str) -> Optional[Any]:
        pass

    @abstractmethod
    def delete_custom_metadata(self, catalog_name: str, key: str) -> None:
        pass

    @abstractmethod
    def get_catalog_properties(self, catalog_name: str) -> Dict[str, str]:
        pass

    @abstractmethod
    def update_catalog_properties(self, catalog_name: str, updates: Dict[str, str]) -> None:
        pass


class SQLiteStorage(CatalogStorage):
    def __init__(self, db_path: str = "catalog.db"):
        self.engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
        Base.metadata.create_all(self.engine)
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)

    # ... (existing methods) ...

    def get_catalog_properties(self, catalog_name: str) -> Dict[str, str]:
        with self.SessionLocal() as session:
            stmt = select(CatalogPropertyModel).where(CatalogPropertyModel.catalog_name == catalog_name)
            props = session.execute(stmt).scalars().all()
            return {p.key: p.value for p in props}

    def update_catalog_properties(self, catalog_name: str, updates: Dict[str, str]) -> None:
        with self.SessionLocal() as session:
            for k, v in updates.items():
                stmt = select(CatalogPropertyModel).where(
                    CatalogPropertyModel.catalog_name == catalog_name,
                    CatalogPropertyModel.key == k
                )
                existing = session.execute(stmt).scalar_one_or_none()
                if existing:
                    existing.value = v
                else:
                    new_prop = CatalogPropertyModel(catalog_name=catalog_name, key=k, value=v)
                    session.add(new_prop)
            session.commit()

    def _get_namespace_model(self, session: Session, catalog_name: str, namespace: List[str]) -> Optional[NamespaceModel]:
        if not namespace:
            return None
        
        parent_id = None
        current_ns = None
        
        for part in namespace:
            stmt = select(NamespaceModel).where(
                NamespaceModel.catalog_name == catalog_name,
                NamespaceModel.name == part, 
                NamespaceModel.parent_id == parent_id
            )
            current_ns = session.execute(stmt).scalar_one_or_none()
            if not current_ns:
                return None
            parent_id = current_ns.id
            
        return current_ns

    def create_namespace(self, catalog_name: str, namespace: List[str], properties: Dict[str, str]) -> None:
        with self.SessionLocal() as session:
            parent_id = None
            for i, part in enumerate(namespace):
                stmt = select(NamespaceModel).where(
                    NamespaceModel.catalog_name == catalog_name,
                    NamespaceModel.name == part, 
                    NamespaceModel.parent_id == parent_id
                )
                existing = session.execute(stmt).scalar_one_or_none()
                
                if not existing:
                    # Only the last part gets the properties
                    props = properties if i == len(namespace) - 1 else {}
                    new_ns = NamespaceModel(catalog_name=catalog_name, name=part, parent_id=parent_id, properties=props)
                    session.add(new_ns)
                    session.commit()
                    session.refresh(new_ns)
                    parent_id = new_ns.id
                else:
                    parent_id = existing.id
            
    def get_namespace(self, catalog_name: str, namespace: List[str]) -> Optional[Dict[str, Any]]:
        with self.SessionLocal() as session:
            ns = self._get_namespace_model(session, catalog_name, namespace)
            if ns:
                return {"namespace": namespace, "properties": ns.properties}
            return None

    def list_namespaces(self, catalog_name: str, parent: Optional[List[str]] = None) -> List[List[str]]:
        with self.SessionLocal() as session:
            parent_id = None
            if parent:
                parent_ns = self._get_namespace_model(session, catalog_name, parent)
                if not parent_ns:
                    raise ValueError("Parent namespace not found")
                parent_id = parent_ns.id
            
            # We need to filter by catalog_name for top level too
            stmt = select(NamespaceModel).where(
                NamespaceModel.catalog_name == catalog_name,
                NamespaceModel.parent_id == parent_id
            )
            children = session.execute(stmt).scalars().all()
            
            base = parent if parent else []
            return [base + [child.name] for child in children]

    def drop_namespace(self, catalog_name: str, namespace: List[str]) -> None:
        with self.SessionLocal() as session:
            ns = self._get_namespace_model(session, catalog_name, namespace)
            if ns:
                # Check if empty
                if ns.children or ns.tables:
                     raise ValueError("Namespace is not empty")
                session.delete(ns)
                session.commit()
            else:
                raise ValueError("Namespace not found")

    def update_namespace_properties(self, catalog_name: str, namespace: List[str], removals: List[str], updates: Dict[str, str]) -> Dict[str, Any]:
        with self.SessionLocal() as session:
            ns = self._get_namespace_model(session, catalog_name, namespace)
            if not ns:
                raise ValueError("Namespace not found")
            
            props = dict(ns.properties)
            removed = []
            if removals:
                for k in removals:
                    if k in props:
                        del props[k]
                        removed.append(k)
            
            updated_keys = []
            if updates:
                for k, v in updates.items():
                    props[k] = v
                    updated_keys.append(k)
            
            ns.properties = props
            session.commit()
            
            return {"updated": updated_keys, "removed": removed, "missing": []}

    def create_table(self, catalog_name: str, namespace: List[str], table_name: str, metadata_location: str) -> None:
        with self.SessionLocal() as session:
            ns = self._get_namespace_model(session, catalog_name, namespace)
            if not ns:
                raise ValueError("Namespace not found")
            
            # Check if table exists
            stmt = select(TableModel).where(TableModel.name == table_name, TableModel.namespace_id == ns.id)
            existing = session.execute(stmt).scalar_one_or_none()
            if existing:
                raise ValueError("Table already exists")
            
            new_table = TableModel(name=table_name, namespace_id=ns.id, metadata_location=metadata_location)
            session.add(new_table)
            session.commit()

    def get_table(self, catalog_name: str, namespace: List[str], table_name: str) -> Optional[str]:
        with self.SessionLocal() as session:
            ns = self._get_namespace_model(session, catalog_name, namespace)
            if not ns:
                return None
            
            stmt = select(TableModel).where(TableModel.name == table_name, TableModel.namespace_id == ns.id)
            table = session.execute(stmt).scalar_one_or_none()
            if table:
                return table.metadata_location
            return None

    def list_tables(self, catalog_name: str, namespace: List[str]) -> List[str]:
        with self.SessionLocal() as session:
            ns = self._get_namespace_model(session, catalog_name, namespace)
            if not ns:
                raise ValueError("Namespace not found")
            
            stmt = select(TableModel).where(TableModel.namespace_id == ns.id)
            tables = session.execute(stmt).scalars().all()
            return [t.name for t in tables]

    def drop_table(self, catalog_name: str, namespace: List[str], table_name: str) -> None:
        with self.SessionLocal() as session:
            ns = self._get_namespace_model(session, catalog_name, namespace)
            if not ns:
                raise ValueError("Namespace not found")
            
            stmt = select(TableModel).where(TableModel.name == table_name, TableModel.namespace_id == ns.id)
            table = session.execute(stmt).scalar_one_or_none()
            if not table:
                raise ValueError("Table not found")
            
            session.delete(table)
            session.commit()

    def update_table(self, catalog_name: str, namespace: List[str], table_name: str, metadata_location: str) -> None:
        with self.SessionLocal() as session:
            ns = self._get_namespace_model(session, catalog_name, namespace)
            if not ns:
                raise ValueError("Namespace not found")
            
            stmt = select(TableModel).where(TableModel.name == table_name, TableModel.namespace_id == ns.id)
            table = session.execute(stmt).scalar_one_or_none()
            if not table:
                raise ValueError("Table not found")
            
            table.metadata_location = metadata_location
            session.commit()

    def rename_table(self, catalog_name: str, source_namespace: List[str], source_table: str, dest_namespace: List[str], dest_table: str) -> None:
        with self.SessionLocal() as session:
            src_ns = self._get_namespace_model(session, catalog_name, source_namespace)
            if not src_ns:
                raise ValueError("Source namespace not found")
            
            stmt = select(TableModel).where(TableModel.name == source_table, TableModel.namespace_id == src_ns.id)
            table = session.execute(stmt).scalar_one_or_none()
            if not table:
                raise ValueError("Source table not found")
            
            dest_ns = self._get_namespace_model(session, catalog_name, dest_namespace)
            if not dest_ns:
                raise ValueError("Destination namespace not found")
            
            # Check if dest table exists
            stmt_dest = select(TableModel).where(TableModel.name == dest_table, TableModel.namespace_id == dest_ns.id)
            existing_dest = session.execute(stmt_dest).scalar_one_or_none()
            if existing_dest:
                raise ValueError("Destination table already exists")
            
            table.name = dest_table
            table.namespace_id = dest_ns.id
            session.commit()

    def set_custom_metadata(self, catalog_name: str, key: str, value: Any) -> None:
        # We need to scope custom metadata by catalog too?
        # The user said "should be able to handle multiple catalogs".
        # Custom metadata is "outside of Apache Iceberg tables".
        # But presumably it should also be scoped.
        # However, CustomMetadataModel only has key/value.
        # I should probably update CustomMetadataModel too or just prefix the key.
        # Let's prefix the key with catalog_name for simplicity in this iteration, 
        # or update the model. Updating model is cleaner.
        
        # Wait, I didn't update CustomMetadataModel in the previous step.
        # I'll just prefix the key: "{catalog_name}/{key}"
        
        full_key = f"{catalog_name}/{key}"
        
        with self.SessionLocal() as session:
            stmt = select(CustomMetadataModel).where(CustomMetadataModel.key == full_key)
            existing = session.execute(stmt).scalar_one_or_none()
            
            if existing:
                existing.value = value
            else:
                new_meta = CustomMetadataModel(key=full_key, value=value)
                session.add(new_meta)
            session.commit()

    def get_custom_metadata(self, catalog_name: str, key: str) -> Optional[Any]:
        full_key = f"{catalog_name}/{key}"
        with self.SessionLocal() as session:
            stmt = select(CustomMetadataModel).where(CustomMetadataModel.key == full_key)
            meta = session.execute(stmt).scalar_one_or_none()
            return meta.value if meta else None

    def delete_custom_metadata(self, catalog_name: str, key: str) -> None:
        full_key = f"{catalog_name}/{key}"
        with self.SessionLocal() as session:
            stmt = select(CustomMetadataModel).where(CustomMetadataModel.key == full_key)
            meta = session.execute(stmt).scalar_one_or_none()
            if meta:
                session.delete(meta)
                session.commit()
