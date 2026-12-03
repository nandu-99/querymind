#!/bin/sh
set -eu

verify_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
reference_query=$(cat "$verify_dir/../reference/electronics_payments_by_city.sql")

psql -X -v ON_ERROR_STOP=1 "$@" \
    -c "CREATE TEMP VIEW actual_electronics_payments AS $reference_query" \
    -f "$verify_dir/task_1.sql"
