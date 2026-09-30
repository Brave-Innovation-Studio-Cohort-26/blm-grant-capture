# Connecting DBeaver to the Railway Postgres

Railway project **Autonomous Grant Capture**, environment **production**,
service **Postgres**. Public Access is off by design, so the only way in is an
SSH tunnel opened by the Railway CLI. No password is stored in this repo.

## 1. Open the tunnel

```bash
make tunnel
```

This runs `railway connect Postgres --tunnel-only --port 55432` in the
foreground. **Leave that terminal open for as long as DBeaver is connected.**
Ctrl+C closes the tunnel and drops DBeaver's connection.

The port is pinned to 55432 so the saved DBeaver connection keeps working.
If 55432 is taken, run `make tunnel TUNNEL_PORT=<other>` and change the port
in DBeaver to match.

## 2. Get the password

```bash
railway variables --service Postgres --kv | grep '^PGPASSWORD='
```

`make tunnel` also prints it inside the connection URL. Paste it into DBeaver
only. Don't put it in `.env`, the Makefile or any tracked file.

## 3. DBeaver connection settings

New Database Connection → PostgreSQL → **Main** tab:

| Field    | Value       |
|----------|-------------|
| Host     | `127.0.0.1` |
| Port     | `55432`     |
| Database | `railway`   |
| Username | `postgres`  |
| Password | from step 2 |

- **SSH tab:** leave it off. `make tunnel` is already doing the tunnelling,
  so DBeaver connects to the local end of it like a local database.
- **SSL tab:** optional. Traffic is already encrypted by the SSH tunnel. The
  server accepts both `disable` and `require`. If you turn it on, choose
  `require` and leave the certificate fields empty.
- Tables are in the **`grants`** schema, not `public`.

Leave "Save password" unticked if you want nothing stored on disk. If you tick
it, DBeaver keeps the password in its own encrypted credentials store.

## 4. Check it from the command line

With the tunnel up:

```bash
PGPASSWORD="$(railway variables --service Postgres --kv | grep '^PGPASSWORD=' | cut -d= -f2-)" \
  psql -h 127.0.0.1 -p 55432 -U postgres -d railway \
  -c "SELECT count(*) FROM information_schema.tables WHERE table_schema='grants';"
```

It should print `11`.

## Troubleshooting

- **Connection refused:** the tunnel isn't running. Run `make tunnel` again.
- **`bind: Address already in use`:** another tunnel is using 55432. Find it
  with `lsof -nP -iTCP:55432 -sTCP:LISTEN`, or pick another port.
- **Password authentication failed:** the password was rotated. Fetch it again
  with step 2 and update DBeaver.
- **Stray tunnels:** `pgrep -fl 'railway connect|ssh.*ssh.railway.com'` lists
  them. An `ssh` process whose parent is PID 1 is an orphan and can be killed.
