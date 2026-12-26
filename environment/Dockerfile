FROM postgres:16.8-bookworm@sha256:301bcb60b8a3ee4ab7e147932723e3abd1cef53516ce5210b39fd9fe5e3602ae

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY northwind/01-initialize-northwind.sh northwind/02-mark-initialization-complete.sql /docker-entrypoint-initdb.d/
# Normalize Windows line endings so PostgreSQL's Linux entrypoint can run them.
RUN sed -i 's/\r$//' /docker-entrypoint-initdb.d/01-initialize-northwind.sh /docker-entrypoint-initdb.d/02-mark-initialization-complete.sql \
    && chmod 755 /docker-entrypoint-initdb.d/01-initialize-northwind.sh
