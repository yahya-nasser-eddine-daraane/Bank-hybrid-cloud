# Optimization of a Bank's IT Infrastructure with Virtualization and Hybrid Cloud

Academic IT infrastructure prototype demonstrating virtualization (VirtualBox), hybrid-cloud workload separation, Kubernetes orchestration (K3s), security controls, PostgreSQL database migration/backup, and centralized monitoring (Elastic Stack).

> **Disclaimer:** All users, accounts, and transactions are **100% fictional**. This academic prototype demonstrates security and compliance principles and is **not** production-certified (e.g., PCI-DSS / ISO 27001).

---

## Architecture Overview

```text
  [ Windows Host / Team PCs ]
        │
        ├──► VirtualBox VM 1: Private Cloud (Ubuntu Server + K3s)
        │      ├── Namespace: bank-private (tier=private-cloud)
        │      │     ├── Banking API (FastAPI + Uvicorn, 2 replicas, NodePort 30080)
        │      │     ├── PostgreSQL 16 (ClusterIP 5432 + 2Gi PersistentVolumeClaim)
        │      │     └── Security: Secrets, RBAC ServiceAccount, NetworkPolicy (DB isolation)
        │      └── Namespace: bank-public (tier=public-cloud, simulated)
        │            └── Public Portal (nginx:alpine, 2 replicas, NodePort 30081, no DB access)
        │
        └──► Monitoring (Ubuntu VM 1 or VM 2 / Teammate PC)
               └── Filebeat ──► Elasticsearch (9200) ──► Kibana (5601)
```

### Simulated vs. Real Production Hybrid Cloud

| Aspect | Academic Prototype (This Project) | Real Production Bank |
| :--- | :--- | :--- |
| **Private Cloud** | VirtualBox Ubuntu VM + K3s (`bank-private`) | On-premises data center / dedicated private cloud |
| **Public Cloud** | Simulated via isolated `bank-public` namespace or 2nd VM | AWS / Azure / GCP managed regions |
| **Interconnection** | VirtualBox Host-Only / LAN + NetworkPolicies | Encrypted IPsec VPN / AWS Direct Connect / ExpressRoute |
| **Secrets & Keys** | Kubernetes `Secret` manifests | Hardware Security Modules (HSM) & HashiCorp Vault |
| **Compliance** | Demonstrates RBAC, least privilege, hashing, audit logs | Full PCI-DSS, SOC 2, GDPR audits & penetration testing |

---

## Project Structure

- `app/` — FastAPI + Uvicorn banking API (`auth.py`, `database.py`, `models.py`, `seed.py`, `logging_config.py`, `main.py`)
- `db/` — Pure PostgreSQL schema (`schema.sql`) and backup/restore script (`backup_restore.sh`)
- `k8s/` — K3s manifests for namespaces, Secrets, PostgreSQL PVC/Deployment, Banking API, RBAC, NetworkPolicy, and Public Portal
- `monitoring/` — Lightweight Elastic Stack (`docker-compose.elastic.yml`) and `filebeat.yml`
- `Dockerfile` — Non-root `python:3.12-slim` container build

---

## Quick Local Test (Windows)

```powershell
python -m uvicorn app.main:app --reload --port 8000
# Open http://127.0.0.1:8000/docs
# Demo users: alice / alice123, bob / bob123, charlie / charlie123
```

---

## Ubuntu VM Deployment Guide

### 1. Install K3s on Private Cloud VM
```bash
curl -sfL https://get.k3s.io | sh -
sudo chmod 644 /etc/rancher/k3s/k3s.yaml
export KUBECONFIG=/etc/rancher/k3s/k3s.yaml
```

### 2. Build & Import Container Image into K3s (`containerd`)
```bash
docker build -t banking-api:1.0.0 .
docker save banking-api:1.0.0 -o banking-api.tar
sudo k3s ctr images import banking-api.tar
```

### 3. Deploy Kubernetes & Security Manifests
```bash
kubectl apply -f k8s/
kubectl get pods -A
```

### 4. Test Scaling & Failure Recovery
```bash
# Scale Banking API to 3 replicas
kubectl scale deployment banking-api -n bank-private --replicas=3

# Simulate pod crash and watch K3s auto-recover
kubectl delete pod -n bank-private -l app=banking-api --wait=false
kubectl get pods -n bank-private -w
```

### 5. Run PostgreSQL Backup & Integrity Check
```bash
chmod +x db/backup_restore.sh
./db/backup_restore.sh
```

### 6. Start Elastic Stack Monitoring
```bash
docker compose -f monitoring/docker-compose.elastic.yml up -d
# Kibana UI: http://<VM-IP>:5601
```
