#!/bin/sh
set -eu

REGION="${AWS_REGION:-eu-north-1}"
SSM_PATH="${SSM_PATH:-/concert-town/prod/}"
TARGET="${1:-.env}"

aws ssm get-parameters-by-path \
    --region "$REGION" \
    --path "$SSM_PATH" \
    --with-decryption \
    --output json \
| python3 -c '
import json, sys
for p in json.load(sys.stdin)["Parameters"]:
    name = p["Name"].rsplit("/", 1)[-1]
    value = p["Value"].rstrip("\r\n")
    if "\n" in value:
        sys.exit("multiline value for " + name)
    print(f"{name}={value}")
' > "$TARGET.tmp"

grep -q '^DEBUG=' "$TARGET.tmp" || echo 'DEBUG=False' >> "$TARGET.tmp"
grep -q '^USE_HTTPS=' "$TARGET.tmp" || echo 'USE_HTTPS=True' >> "$TARGET.tmp"
grep -q '^LOG_FORMAT=' "$TARGET.tmp" || echo 'LOG_FORMAT=json' >> "$TARGET.tmp"

chmod 600 "$TARGET.tmp"
mv "$TARGET.tmp" "$TARGET"
echo "wrote $(wc -l < "$TARGET") variables to $TARGET"
