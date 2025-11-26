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
    
    # 1. Connect to Catalog 1 (default)
    print("\n--- Testing Catalog 1 (default) ---")
    cat1 = load_catalog(
        "cat1",
        **{
            "uri": "http://127.0.0.1:8000",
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
            "uri": "http://127.0.0.1:8000",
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

    # 3. Custom Metadata Isolation
    print("\n--- Testing Custom Metadata Isolation ---")
    key = "meta_key"
    val1 = {"catalog": "cat1"}
    val2 = {"catalog": "cat2"}
    
    url1 = f"http://127.0.0.1:8000/v1/cat1/ext/metadata/{key}"
    url2 = f"http://127.0.0.1:8000/v1/cat2/ext/metadata/{key}"
    
    requests.post(url1, json=val1)
    requests.post(url2, json=val2)
    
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
