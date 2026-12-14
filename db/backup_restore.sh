#!/usr/bin/env bash
# Phase 9 (Database Migration & Recovery): PostgreSQL backup, checksum, and restore demo
set -euo pipefail

NAMESPACE="bank-private"
BACKUP_DIR="./backups"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
BACKUP_FILE="${BACKUP_DIR}/bank_db_${TIMESTAMP}.sql"

mkdir -p "${BACKUP_DIR}"

POD_NAME=$(kubectl get pods -n "${NAMESPACE}" -l app=postgres -o jsonpath="{.items[0].metadata.name}")
echo "[1/4] Found PostgreSQL pod: ${POD_NAME}"

echo "[2/4] Dumping bank_db to ${BACKUP_FILE}..."
kubectl exec -n "${NAMESPACE}" "${POD_NAME}" -- pg_dump -U bank_user -d bank_db > "${BACKUP_FILE}"

echo "[3/4] Generating SHA-256 checksum for data integrity verification..."
sha256sum "${BACKUP_FILE}" > "${BACKUP_FILE}.sha256"
cat "${BACKUP_FILE}.sha256"

echo "[4/4] Backup complete. To verify and restore into a target database:"
echo "  sha256sum -c ${BACKUP_FILE}.sha256"
echo "  kubectl exec -i -n ${NAMESPACE} ${POD_NAME} -- psql -U bank_user -d bank_db < ${BACKUP_FILE}"
