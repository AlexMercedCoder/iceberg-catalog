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
        [sys.executable, "-m", "uvicorn", "main:app", "--port", "8001"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env
    )
    time.sleep(5) # Wait for server to start
    return proc

def verify():
    print("Starting verification...")
    
    # 1. Connect to Catalog 1 (default)
    print("\n--- Testing Catalog 1 (default) ---")
    cat1 = load_catalog(
        "cat1",
        **{
            "uri": "http://127.0.0.1:8001",
            "warehouse": "/tmp/warehouse",
            "prefix": "cat1",
        }
    )
    
    ns1 = "ns1"
    try:
        cat1.create_namespace(ns1)
        print(f"✅ Created namespace '{ns1}' in cat1")
    except Exception as e:
        print(f"⚠️ Namespace creation failed in cat1: {e}")

    try:
        cat1.create_table(f"{ns1}.table1", schema=Schema(NestedField(1, "x", IntegerType(), required=True)))
        print(f"✅ Created table '{ns1}.table1' in cat1")
    except Exception as e:
        print(f"⚠️ Table creation failed in cat1: {e}")

    # 2. Connect to Catalog 2 (cat2)
    print("\n--- Testing Catalog 2 (cat2) ---")
    cat2 = load_catalog(
        "cat2",
        **{
            "uri": "http://127.0.0.1:8001",
            "warehouse": "/tmp/warehouse",
            "prefix": "cat2",
        }
    )
    
    # Verify isolation
    try:
        namespaces = cat2.list_namespaces()
        print(f"ℹ️ Namespaces in cat2: {namespaces}")
        assert ns1 not in [n[0] for n in namespaces]
        print(f"✅ Verified isolation: '{ns1}' not in cat2")
    except Exception as e:
        print(f"❌ Isolation check failed: {e}")

    # Create distinct content in cat2
    ns2 = "ns2"
    try:
        cat2.create_namespace(ns2)
        print(f"✅ Created namespace '{ns2}' in cat2")
    except Exception as e:
        print(f"⚠️ Namespace creation failed in cat2: {e}")

    # 4. Catalog Properties (IO Config & Warehouse)
    print("\n--- Testing Catalog Properties ---")
    props_url = "http://127.0.0.1:8001/v1/cat1/config/properties"
    io_config = {
        "s3.endpoint": "http://minio:9000",
        "s3.access-key-id": "minioadmin",
        "s3.secret-access-key": "minioadmin",
        "warehouse": "s3://special-warehouse"
    }
    
    # Set properties
    resp = requests.post(props_url, json=io_config)
    if resp.status_code != 200:
        print(f"❌ Failed to set catalog properties: {resp.text}")
    else:
        print(f"✅ Set catalog properties: {resp.json()}")
        
    # Get properties
    resp = requests.get(props_url)
    if resp.status_code != 200:
        print(f"❌ Failed to get catalog properties: {resp.text}")
    else:
        fetched_props = resp.json()
        assert fetched_props["s3.endpoint"] == "http://minio:9000"
        assert fetched_props["warehouse"] == "s3://special-warehouse"
        print(f"✅ Verified catalog properties persisted")

    # 5. Custom Metadata Isolation
    print("\n--- Testing Custom Metadata Isolation ---")
    key = "meta_key"
    val1 = {"catalog": "cat1"}
    val2 = {"catalog": "cat2"}
    
    url1 = f"http://127.0.0.1:8001/v1/cat1/ext/metadata/{key}"
    url2 = f"http://127.0.0.1:8001/v1/cat2/ext/metadata/{key}"
    
    print(f"POST {url1}")
    r1 = requests.post(url1, json=val1)
    print(f"Status: {r1.status_code}, Body: {r1.text}")
    
    print(f"POST {url2}")
    r2 = requests.post(url2, json=val2)
    print(f"Status: {r2.status_code}, Body: {r2.text}")
    
    resp1 = requests.get(url1).json()
    resp2 = requests.get(url2).json()
    
    print(f"ℹ️ Cat1 Metadata: {resp1}")
    print(f"ℹ️ Cat2 Metadata: {resp2}")
    
    assert resp1["value"] == val1
    assert resp2["value"] == val2
    print("✅ Verified custom metadata isolation")

if __name__ == "__main__":
    print("Launching server...")
    server_proc = run_server()
    try:
        verify()
    finally:
        server_proc.terminate()
        print("Server stopped.")
