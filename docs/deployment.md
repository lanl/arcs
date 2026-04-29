# Deployment

## Docker (recommended)

```bash
docker build -t arcs:latest .
docker run --rm -p 8000:8000 \
    -e OPENAI_API_KEY=$OPENAI_API_KEY \
    -v $(pwd)/runtime:/app/runtime \
    arcs:latest
```

The Dockerfile is multi-stage: it builds the Vite frontend, installs
Python deps, and copies the result into a slim runtime image. The
container runs as a non-root user.

For local development you can use docker-compose:

```bash
docker compose up --build
```

`docker-compose.yml` mounts `./runtime` from your working directory so
indexed collections persist between restarts.

## Charliecloud

The original ARCsAPP container build script (`build.sh`) used
[Charliecloud](https://hpc.github.io/charliecloud/) for unprivileged HPC
deployment. The same flow works against the unified Dockerfile here:

```bash
ch-image build -t arcs -f Dockerfile .
ch-convert -o squash arcs arcs.sqfs
ch-run --bind ./runtime:/app/runtime arcs.sqfs -- arcs-server
```

## Kubernetes

A minimal Deployment + Service manifest is sufficient for a single-node
demo. For production:

* persist `runtime/Libraries`, `runtime/Outputs`, and
  `runtime/chroma_db` (or migrate to Milvus and remove the chroma
  volume),
* set `ARCS_VECTOR_BACKEND=milvus` and run a Milvus instance separately,
* terminate TLS in front of the FastAPI service,
* mount API keys as secrets, not env files.

A starter manifest is intentionally not committed because production
shape varies too much across operators.

## On-prem LLM

For air-gapped deployments use the `local` provider with a private
gateway (LiteLLM, vLLM, llama.cpp's HTTP server, …):

```ini
ARCS_LLM_PROVIDER=local
ARCS_LOCAL_BASE_URL=https://your-gateway.internal/v1
ARCS_LOCAL_API_KEY=...
ARCS_LOCAL_MODEL=meta-llama/Meta-Llama-3.1-70B-Instruct
```

If you want to load a HuggingFace checkpoint directly from disk (no
gateway), install the `onprem` extra and construct
`arcs.research.local_transformer.LLM` with the checkpoint path.
