#!/usr/bin/env bash

# Usage
# ./heroku-deploy.sh [remote-name]
# Remote name defaults to 'heroku', so you shouldn't need to provide it in most cases

REMOTE_NAME="${1:-heroku}"

branch=$(git rev-parse --abbrev-ref HEAD)

git push "$REMOTE_NAME" "$branch":main