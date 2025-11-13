#!/usr/bin/env bash

# Prerequisites
# 1. Create an app through your heroku dashboard
# 2. Login to heroku CLI using heroku login

# Usage
# ./heroku-setup.sh <heroku-app-name> [remote-name]
# Remote name defaults to 'heroku', so you shouldn't need to provide it in most cases

APP_NAME="$1"
REMOTE_NAME="${2:-heroku}"

if [ -z "$APP_NAME" ]; then
  echo "Usage: $0 <heroku-app-name> [remote-name]"
  exit 1
fi

heroku git:remote -a "$APP_NAME" -r "$REMOTE_NAME"

heroku addons:create heroku-postgresql:essential-0 --app "$APP_NAME"

heroku buildpacks:clear --app "$APP_NAME"
heroku buildpacks:add --app "$APP_NAME" heroku/nodejs
heroku buildpacks:add --app "$APP_NAME" heroku/python

HEROKU_URL=$(heroku apps:info --app "$APP_NAME" | grep "Web URL" | awk '{print $3}')
# Remove trailing slash if present
HEROKU_URL="${HEROKU_URL%/}"
heroku config:set BASE_URL="$HEROKU_URL" --app "$APP_NAME"

echo "Heroku setup complete for app '$APP_NAME' using remote '$REMOTE_NAME'. BASE_URL set to $HEROKU_URL"