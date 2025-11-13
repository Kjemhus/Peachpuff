#!/usr/bin/env bash

REMOTE_NAME="${1:-heroku}"

branch=$(git rev-parse --abbrev-ref HEAD)

git push "$REMOTE_NAME" "$branch":main