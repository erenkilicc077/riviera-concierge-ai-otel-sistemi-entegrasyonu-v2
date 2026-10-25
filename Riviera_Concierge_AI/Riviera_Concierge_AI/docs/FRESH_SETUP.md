# Optional fresh n8n instance

Use this only when you want a separate clean n8n instance. The main Windows startup script is designed for the n8n container you already use.

From the project directory:

```bash
docker compose -f compose.yaml -f compose.fresh.yaml up -d --build
```

Open `http://localhost:5679`, create an n8n owner account, import the workflow and add an NVIDIA credential with Base URL `https://integrate.api.nvidia.com/v1`. The API is on `http://localhost:8088/health` and tools use `http://riviera-api:8000` inside the shared network.

The n8n image in the optional file uses `latest`. After your own successful import and full evaluation, record `n8n --version` from that container and pin the tested image tag for reproducibility.

```bash
docker compose -f compose.yaml -f compose.fresh.yaml exec n8n n8n --version
```

Do not run `START_DEMO.cmd` for this separate instance; its default target is the original container named `n8n` and port 5678. Choose one setup path for a demonstration.

After this fresh service is up, `OPEN_RECEPTION.cmd` can open its staff dashboard on Windows; it does not depend on an existing n8n container name. See [reception setup](../RESEPSIYON_BASLAT.md).

Restarting containers preserves their named volumes. `docker compose down -v` removes the volumes and their records, so it is not part of the ordinary startup or restart procedure.
