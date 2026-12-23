# secure-devops-starter

[![ci](https://github.com/DeveshTaneja/secure-devops-starter/actions/workflows/ci.yml/badge.svg)](https://github.com/DeveshTaneja/secure-devops-starter/actions/workflows/ci.yml)

A small API shipped the way production services should be: **containerised, deployed with Helm, and gated by security checks at every step.**

The app itself (a tiny notes API in FastAPI) is deliberately boring. The value is everything around it. You can copy the pipeline, Dockerfile and chart into a real project and get sensible security defaults from day one.

```mermaid
flowchart LR
    PR[Pull request] --> T[Lint + bandit rules<br/>Unit tests<br/>pip-audit]
    PR --> S[Secret scan<br/>gitleaks]
    PR --> H[Helm lint<br/>kubeconform]
    T & S & H --> B[Build image]
    B --> G[Grype scan<br/>fail on HIGH/CRITICAL]
    G -->|main only| P[Push to GHCR<br/>+ SBOM + provenance]
    P --> K[helm upgrade --install<br/>hardened pods]
```

## What's inside

| Path | What it does |
|---|---|
| `app/` | FastAPI notes API with input validation, security headers, size limits |
| `tests/` | Unit tests, including validation and abuse cases |
| `Dockerfile` | Multi-stage build, slim runtime, fixed non-root UID, read-only app code, healthcheck |
| `helm/secure-app/` | Chart with hardened defaults plus `values-dev.yaml` / `values-prod.yaml` overrides |
| `.github/workflows/ci.yml` | GitHub Actions: test → secret scan → Helm checks → build → image scan → push |
| `azure-pipelines.yml` | The same gates for Azure DevOps |

## Security controls

| Layer | Control | Why it matters |
|---|---|---|
| Code | Ruff with flake8-bandit (`S`) rules | Catches common insecure patterns before review |
| Code | Pydantic limits on every field, UUID-only IDs | Rejects oversized or malformed input early |
| Code | Security headers, no `Server` header, docs off in prod | Less information for an attacker, safer browser defaults |
| Dependencies | Pinned versions + `pip-audit --strict` in CI | Known-vulnerable packages fail the build |
| Repo | gitleaks on full history | Stops credentials from being merged |
| Image | Multi-stage build, no build tools in runtime | Smaller attack surface |
| Image | Runs as UID 10001, app files owned by root and read-only | A compromised process can't modify the app |
| Image | Grype scan, fail on fixable HIGH/CRITICAL | Vulnerable images never reach the registry |
| Supply chain | SBOM + build provenance attached on push | You can prove what's in the image and where it was built |
| Kubernetes | `runAsNonRoot`, `readOnlyRootFilesystem`, drop ALL capabilities, no privilege escalation, `seccomp: RuntimeDefault` | Matches the Kubernetes *restricted* Pod Security Standard |
| Kubernetes | No service-account token mounted | The app never needs the K8s API, so it gets no credentials to steal |
| Kubernetes | NetworkPolicy: allow-listed ingress, egress limited to DNS | Contains lateral movement if a pod is compromised |
| Kubernetes | Resource requests/limits, PDB, optional HPA | Protects the cluster from noisy or runaway pods |
| Kubernetes | Image digest support (`image.digest`) | Deploys exactly what was scanned, not a moving tag |

## Run it

**Locally:**
```bash
make install && make lint test audit
uvicorn app.main:app --reload --port 8080     # http://127.0.0.1:8080/docs
```

**In a container, with the same hardening Kubernetes applies:**
```bash
make run        # read-only FS, tmpfs /tmp, all capabilities dropped, no-new-privileges
make scan       # Grype vulnerability scan
```

**On Kubernetes (e.g. kind or minikube):**
```bash
helm upgrade --install demo helm/secure-app -f helm/secure-app/values-dev.yaml
kubectl port-forward svc/demo-secure-app 8080:80
curl http://127.0.0.1:8080/readyz
```

## Adapting it to your project
1. Replace `app/` and `requirements.txt` with your service. Keep the `/healthz` and `/readyz` endpoints.
2. Set `image.repository` in `values.yaml` and your registry in the pipeline.
3. In production, deploy by **digest** (`--set image.digest=sha256:...`) using the digest CI pushed.
4. For extra supply-chain hardening, pin third-party GitHub Actions to commit SHAs.

## About
Built by [Devesh Taneja](https://www.upwork.com/freelancers/~01f9b3b671d412738e), who works on Docker, Kubernetes, Helm and Azure DevOps pipelines day to day and has a background in security compliance (NIS2, DORA, GDPR). Developed with AI pair-programming (Claude).

Need something like this for your own service? [Get in touch on Upwork](https://www.upwork.com/freelancers/~01f9b3b671d412738e).

## License
MIT
