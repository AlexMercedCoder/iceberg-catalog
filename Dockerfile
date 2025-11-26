FROM python:3.11-slim

WORKDIR /app

COPY pyproject.toml .
COPY README.md .

COPY . .

# Install dependencies and the package
RUN pip install --no-cache-dir .

# Expose port
EXPOSE 8000

# Set default warehouse location
ENV CATALOG_WAREHOUSE=/tmp/warehouse

# Run the application
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
