# holds
`python3 server.py PORT` starts the API on 127.0.0.1. `HOLDS_DB` names the SQLite file (default `holds.db`).
`PUT /stock/<sku>` `{"units": n}` · `GET /stock/<sku>` · `POST /holds` `{"sku","units"}` · `POST /holds/<id>/confirm` · `POST /holds/<id>/release`
