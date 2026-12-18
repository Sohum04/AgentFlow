#!/bin/sh
# Apple Silicon development only. No TCP listener or system service.
set -eu
cd "$(dirname "$0")/.."
bin="$PWD/.runtime/node_modules/@embedded-postgres/darwin-arm64/native/bin"
data="$PWD/.runtime/pgdata"
socket="$PWD/.runtime/socket"
umask 077
case "${1:-}" in
start)
  mkdir -p "$socket"
  if [ ! -f "$data/PG_VERSION" ]; then
    "$bin/initdb" -D "$data" --auth-local=peer --auth-host=reject --locale=C -E UTF8
    printf "listen_addresses = ''\nunix_socket_directories = '%s'\ntimezone = 'UTC'\n" "$socket" >> "$data/postgresql.conf"
  fi
  "$bin/pg_ctl" -D "$data" status || "$bin/pg_ctl" -D "$data" -l "$data/server.log" -w start
  ;;
stop) "$bin/pg_ctl" -D "$data" -w stop ;;
*) echo "Usage: $0 start|stop"; exit 2 ;;
esac
