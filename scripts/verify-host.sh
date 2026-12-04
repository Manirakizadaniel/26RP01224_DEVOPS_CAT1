#!/usr/bin/env bash
set -euo pipefail
APP_URL="${APP_URL:-http://127.0.0.1:8080}"

printf '%s\n' '== Identity and host =='
id
hostname
uname -a

printf '%s\n' '== Interfaces =='
ip -brief address

printf '%s\n' '== Listening TCP ports =='
ss -ltn

printf '%s\n' '== Loopback connectivity =='
ping -c 1 127.0.0.1

printf '%s\n' '== Application readiness =='
curl --fail --silent --show-error "$APP_URL/healthz"
printf '\n'
