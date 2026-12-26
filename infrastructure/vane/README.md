# Vane research service

- `upstream/` contains the licensed Vane source and its dependency lockfile.
- `evidence-route.ts` is the Academy integration installed during the container build.
- `Dockerfile` builds the service from this checkout.

Start the research stack from the Academy root with `docker compose --profile research up -d --build`. Compose connects Vane to SearXNG and stores Vane's active data in the `vane_data` volume.

If present, `local-state/` contains the archived standalone Vane settings and database. It is ignored by Git and excluded from the container build. Compose does not load this archive automatically.
