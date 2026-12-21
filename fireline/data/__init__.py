"""Dataset discovery, auditing, adapters, preprocessing, and partitioning."""

from fireline.core.config import configure_proj_env

# Fix PROJ_DATA/PROJ_LIB mismatch on Windows before rasterio/pyproj usage.
configure_proj_env()
