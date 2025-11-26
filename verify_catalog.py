import time
import requests
import subprocess
import sys
import os
from pyiceberg.catalog import load_catalog
from pyiceberg.schema import Schema
from pyiceberg.types import NestedField, StringType, IntegerType

def run_server():
    # Start the server in the background
    env = os.environ.copy()
    env["CATALOG_WAREHOUSE"] = "/tmp/warehouse"
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "main:app", "--port", "8000"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env
    )
    time.sleep(5) # Wait for server to start
    return proc

def verify():
    print("Starting verification...")
    
    # 1. Connect to Catalog
    try:
        catalog = load_catalog(
            "local",
            **{
                "uri": "http://127.0.0.1:8000",
                "warehouse": "/tmp/warehouse",
            }
        )
        print("✅ Connected to catalog")
    except Exception as e:
        print(f"❌ Failed to connect to catalog: {e}")
        return

    # 2. Create Namespace
    ns = "test_ns"
    try:
        catalog.create_namespace(ns)
        print(f"✅ Created namespace '{ns}'")
    except Exception as e:
        print(f"⚠️ Namespace creation failed (might exist): {e}")

    # 3. Create Table
    table_name = "test_table"
    schema = Schema(
        NestedField(1, "id", IntegerType(), required=True),
        NestedField(2, "data", StringType(), required=False)
    )
    
    try:
        catalog.create_table(f"{ns}.{table_name}", schema=schema)
        print(f"✅ Created table '{ns}.{table_name}'")
    except Exception as e:
        print(f"⚠️ Table creation failed (might exist): {e}")

    # 4. List Tables
    try:
        tables = catalog.list_tables(ns)
        print(f"✅ Listed tables: {tables}")
    except Exception as e:
        print(f"❌ Failed to list tables: {e}")

    # 5. Custom Metadata (Direct API)
    key = "my_custom_key"
    value = {"foo": "bar"}
    # Using 'iceberg' as prefix (default)
    url = f"http://127.0.0.1:8000/v1/iceberg/ext/metadata/{key}"
    
    try:
        # Set
        resp = requests.post(url, json=value)
        if resp.status_code != 200:
             print(f"❌ Set failed: {resp.text}")
        else:
             print(f"✅ Set custom metadata: {resp.json()}")
        
        # Get
        resp = requests.get(url)
        if resp.status_code != 200:
             print(f"❌ Get failed: {resp.text}")
        else:
             assert resp.json()["value"] == value
             print(f"✅ Got custom metadata: {resp.json()}")
        
        # Delete
        resp = requests.delete(url)
        if resp.status_code != 204:
             print(f"❌ Delete failed: {resp.text}")
        else:
             print(f"✅ Deleted custom metadata")
        
    except Exception as e:
        print(f"❌ Custom metadata test failed: {e}")

if __name__ == "__main__":
    # Check if server is already running on 8000?
    # For simplicity, we try to run it.
    print("Launching server...")
    server_proc = run_server()
    try:
        verify()
    finally:
        server_proc.terminate()
        print("Server stopped.")
