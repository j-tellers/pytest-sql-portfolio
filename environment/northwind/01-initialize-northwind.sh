#!/bin/sh
set -eu

source_url='https://raw.githubusercontent.com/pthom/northwind_psql/cd0ef28d66369fbe177778e604e4be0f153c9e5c/northwind.sql'
source_sha256='0ee30c01ba282f7194f38bf7f99cd6be0470b7ee5f67d0f7ca41fb058d735e0c'
workdir=$(mktemp -d)
source_file="$workdir/northwind.sql"
adapted_file="$workdir/northwind-adapted.sql"
trap 'rm -f "$source_file" "$adapted_file"; rmdir "$workdir"' EXIT

echo 'Downloading the pinned Northwind source.'
curl --fail --location --silent --show-error --connect-timeout 15 --max-time 120 \
    "$source_url" --output "$source_file"
printf '%s  %s\n' "$source_sha256" "$source_file" | sha256sum --check

setting_count=$(awk '$0 == "SET default_with_oids = false;" { count++ } END { print count+0 }' "$source_file")
if [ "$setting_count" -ne 1 ]; then
    echo 'Expected exactly one legacy default_with_oids setting in Northwind source.' >&2
    exit 1
fi
sed '/^SET default_with_oids = false;$/d' "$source_file" > "$adapted_file"

echo 'Loading the verified Northwind source.'
psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
    --set ON_ERROR_STOP=1 --single-transaction --file "$adapted_file"
echo 'Northwind source loaded successfully.'
