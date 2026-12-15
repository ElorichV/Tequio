#!/usr/bin/env bash
# Empaqueta eth-account para Lambda ARM64 sin Docker. Correr antes de `cdk deploy` si se ancla en Base Sepolia.
set -euo pipefail
cd "$(dirname "$0")"
rm -rf .build/relayer-deps
python3 -m pip install --quiet --target .build/relayer-deps/python \
  --platform manylinux2014_aarch64 --implementation cp --python-version 3.12 --only-binary=:all: \
  "eth-account==0.14.0"
echo "Capa lista en infra/.build/relayer-deps"
