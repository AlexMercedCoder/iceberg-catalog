import os
from pyiceberg.io import load_file_io, FileIO
from typing import Dict

def get_file_io(properties: Dict[str, str]) -> FileIO:
    """
    Creates a PyIceberg FileIO instance based on the provided properties.
    Automatically injects S3 configuration from environment variables if not present.
    """
    props = properties.copy()
    
    # Map standard AWS env vars to PyIceberg properties
    if "s3.endpoint" not in props and os.getenv("S3_ENDPOINT_URL"):
        props["s3.endpoint"] = os.getenv("S3_ENDPOINT_URL")
    
    if "s3.access-key-id" not in props and os.getenv("AWS_ACCESS_KEY_ID"):
        props["s3.access-key-id"] = os.getenv("AWS_ACCESS_KEY_ID")
        
    if "s3.secret-access-key" not in props and os.getenv("AWS_SECRET_ACCESS_KEY"):
        props["s3.secret-access-key"] = os.getenv("AWS_SECRET_ACCESS_KEY")
        
    if "s3.region" not in props and os.getenv("AWS_REGION"):
        props["s3.region"] = os.getenv("AWS_REGION")

    return load_file_io(props)
