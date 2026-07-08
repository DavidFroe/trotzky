#!/bin/sh
# Trotzky container entrypoint: seed config from env, then hand over.
# Env (all optional):
#   TROTZKY_BACKEND  QuiteQue base URL, e.g. http://host.docker.internal:7077
#   TROTZKY_USER     QuiteQue user (X-OwlTrail-User)
#   TROTZKY_TOKEN    QuiteQue bearer token
#   TROTZKY_MODEL    model string incl. suffixes, e.g. 120:forge:cc
set -e

if [ -n "$TROTZKY_BACKEND" ]; then
    trotzky config \
        --backend "$TROTZKY_BACKEND" \
        ${TROTZKY_USER:+--user "$TROTZKY_USER"} \
        ${TROTZKY_TOKEN:+--token "$TROTZKY_TOKEN"} \
        --model "${TROTZKY_MODEL:-auto}" >/dev/null
fi

exec trotzky "$@"
