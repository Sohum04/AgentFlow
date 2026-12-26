#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
bin="$PWD/.runtime/redis-7.2.13/src"
dir="$PWD/.runtime/broker"
umask 077
mkdir -p "$dir"
case "${1:-}" in
install)
 curl -fsSL https://download.redis.io/releases/redis-7.2.13.tar.gz -o .runtime/redis.tar.gz
 echo "b3eeef15ea90a41c568f1f97a78d3370400baad55566869bbbf1af9f9106d85c  .runtime/redis.tar.gz" | shasum -a 256 -c -
 tar xzf .runtime/redis.tar.gz -C .runtime
 make -C "$bin" -j4 redis-server redis-cli ;;
start)
 test -x "$bin/redis-server" || { echo "Run sh scripts/redis.sh install first"; exit 1; }
 if ! "$bin/redis-cli" -s "$dir/r.sock" ping 2>/dev/null; then
 "$bin/redis-server" --port 0 --dir "$dir" --unixsocket "$dir/r.sock" --unixsocketperm 700 --appendonly yes --daemonize yes --pidfile "$dir/server.pid" --logfile "$dir/server.log"
 sleep 1
 "$bin/redis-cli" -s "$dir/r.sock" ping
 fi ;;
stop) "$bin/redis-cli" -s "$dir/r.sock" shutdown ;;
*) echo "Usage: $0 install|start|stop"; exit 2 ;;
esac
