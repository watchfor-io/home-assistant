#!/usr/bin/env bash
# Stop and remove the local WatchFor test environment (pod + containers).
# Keeps the Home Assistant config dir (users, entities, recorder DB) unless --wipe is given;
# --wipe also deletes the throwaway credentials file (ha-test.env).
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEV_DIR="${WATCHFOR_HA_DEV_DIR:-${REPO_DIR}/.dev}"
CONFIG_DIR="${DEV_DIR}/ha-config"
ENV_FILE="${DEV_DIR}/ha-test.env"
POD="watchfor-ha-dev"

WIPE=0
for arg in "$@"; do
  case "${arg}" in
    --wipe) WIPE=1 ;;
    -h|--help) echo "usage: $0 [--wipe]"; exit 0 ;;
    *) echo "unknown argument: ${arg}" >&2; exit 2 ;;
  esac
done

for c in watchfor-z2m-sim watchfor-ha watchfor-mosquitto; do
  if podman container exists "${c}"; then
    echo "[dev-down] removing ${c}"
    podman rm -f -v -t 15 "${c}" >/dev/null
  fi
done
if podman pod exists "${POD}"; then
  echo "[dev-down] removing pod ${POD}"
  podman pod rm -f "${POD}" >/dev/null
fi

if ((WIPE)); then
  echo "[dev-down] wiping ${CONFIG_DIR} and ${ENV_FILE}"
  # Files written by the container belong to the rootless user namespace; remove them
  # through `podman unshare` so nothing is left behind.
  if [[ -d "${CONFIG_DIR}" ]]; then
    podman unshare rm -rf -- "${CONFIG_DIR}"
  fi
  rm -f -- "${ENV_FILE}"
else
  echo "[dev-down] kept ${CONFIG_DIR} (use --wipe to delete it)"
fi
