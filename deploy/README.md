# Deployment

The server already runs another project whose nginx owns ports 80 and 443. OilaOS runs beside it in
its own compose project and is proxied to by IP (`API_BIND`), so neither can stop the other.

## Update

From the repository root (`SERVER=user@host`):

```bash
git ls-files -co --exclude-standard > /tmp/oilaos-files
rsync -a --files-from=/tmp/oilaos-files ./ $SERVER:/var/www/oilaos/
ssh $SERVER 'cd /var/www/oilaos/deploy && docker compose up -d --build'
```

Settings live only in `/var/www/oilaos/deploy/.env` on the server (see `env.example`).

## Outside this repository

- Virtual host: `deploy/nginx/extra/oilaos.conf` of the other project, included by one line at the
  end of its `http.conf.template`. Updating that project from git may drop the line.
- TLS: its certbot container renews the certificate; `/etc/cron.d/oilaos-nginx-reload` loads it.
- Backups: `/etc/cron.d/oilaos-backup` runs `backup.sh`; dumps are in `/var/backups/oilaos`, on the
  same disk, so copy them elsewhere before real users arrive.

## Login codes

With `ALLOW_CONSOLE_SMS=true` no SMS is sent. Read a code with
`docker compose logs api --since 5m | grep "SMS +998"`. Turn it off once a provider is connected.

`OTP_TEST_CODE` in `.env` signs in without SMS (`grep OTP_TEST_CODE .env` shows it). Share it only
with developers, and remove it before real users arrive.
