from pyiceberg.io import load_file_io, FileIO
from typing import Dict

def get_file_io(properties: Dict[str, str]) -> FileIO:
    """
    Creates a PyIceberg FileIO instance based on the provided properties.
    """
    return load_file_io(properties)
