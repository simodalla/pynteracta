# Installazione del server MCP di rete con Ansible

Il playbook `site.yml` installa e configura su un server Linux il server MCP di rete di
pynteracta (spec 14), come descritto nella guida
[Network MCP server](../../docs/guides/mcp-network-server.md) e nella sezione 0 della
[scheda delle prove](../../specs/bozze/verifiche-spec-14.md). TLS è terminato nel server, senza
reverse proxy, sulla porta `8443`: un utente senza privilegi non apre la `443`.

## Cosa fa

1. Controlla i dati dell'inventario, il certificato (catena completa) e la chiave TLS sulla
   postazione.
2. Costruisce la wheel di pynteracta con `uv build` dal checkout di questo repository (il branch
   su cui si trova, comprese le modifiche non committate), oppure usa quella indicata in
   `pynteracta_mcp_wheel_src`.
3. Sul server: installa i pacchetti di sistema, controlla che Python sia ≥ 3.12, crea l'utente di
   servizio `pynteracta` senza login, crea il venv in `/opt/pynteracta/venv` (di root) e ci
   installa la wheel con l'extra `mcp`.
4. Crea `/etc/pynteracta` (`700`) con `client_secret` (`600`), `server.key` (`600`, 32 byte
   casuali generati con `openssl rand` **solo se manca**), `tls-fullchain.pem` (`644`) e
   `tls-key.pem` (`600`); controlla che il certificato valga per il nome del server, che non
   scada entro un giorno e che corrisponda alla chiave.
5. Scrive `config.toml` dell'utente di servizio
   (`/var/lib/pynteracta/.config/pynteracta/config.toml`) con il profilo del tenant
   (`auth_method = "google_oauth2"`) e la tabella `[mcp_server]`; lo stato va in
   `/var/lib/pynteracta/mcp-server` (`700`).
6. Installa e avvia l'unità systemd `pynteracta-mcp`, che esegue
   `pynteracta mcp serve --transport http` con riavvio in caso di errore (non se la
   configurazione è rifiutata all'avvio, uscita `2`).
7. Apre la porta in firewalld o ufw, se uno dei due è attivo.
8. Dalla postazione, chiama `GET https://<nome>:8443/health` e si aspetta `{"status":"ok"}`.

Il playbook non scrive mai `audit_log_bodies` né `audit_log_raw` e non passa mai
`--enable-task-writes`. Nessun segreto passa da argomenti di riga di comando o variabili
d'ambiente del servizio; i task che toccano i segreti hanno `no_log`.

Si può rilanciare quante volte si vuole: rilanciarlo dopo un cambio di branch reinstalla
pynteracta e riavvia il servizio. La chiave del server non viene mai rigenerata se c'è.

## Prerequisiti

Sulla postazione che lancia il playbook:

- `ansible-core` ≥ 2.15 e le collezioni: `ansible-galaxy collection install -r requirements.yml`;
- `uv` e il checkout di questo repository sul branch da installare (`m38_mcp_rete` o uno che lo
  contiene).

Sul server:

- Linux con systemd, accesso SSH con un utente che può usare `sudo`;
- Python ≥ 3.12 (per esempio Ubuntu 24.04, Debian 13, RHEL 9 con `python3.12`: in quel caso
  `pynteracta_mcp_python: /usr/bin/python3.12`);
- accesso a PyPI (anche tramite proxy) per le dipendenze.

Fuori dal playbook, una volta:

- il nome DNS del server, risolto dal DNS interno, e un certificato per quel nome con la catena
  completa (certificato del server seguito dagli intermedi) e la sua chiave;
- il client OAuth di tipo **Applicazione web** nella console Google (app **Interno**), con
  redirect URI autorizzato `https://<nome>:8443/auth/callback`.

## I dati dell'ente: inventario locale

L'inventario vero non va nel repository: `inventory/` è ignorato da git, tranne l'esempio.

```bash
cd deploy/ansible
cp -R inventory/example inventory/local
```

Poi in `inventory/local/`:

- `hosts.yml`: indirizzo del server (`ansible_host`) e utente SSH (`ansible_user`);
- `group_vars/pynteracta_mcp/vars.yml`: nome DNS, tenant, ID del client "Web", percorsi del
  certificato e della chiave TLS sulla postazione. Le altre impostazioni e i loro valori
  predefiniti sono in `roles/pynteracta_mcp/defaults/main.yml`.

`ansible.cfg` usa `inventory/local` come inventario predefinito.

## I segreti

| Segreto | Da dove arriva | Sul server |
|---|---|---|
| Client secret del client "Web" | file cifrato con ansible-vault | `/etc/pynteracta/client_secret` |
| Chiave del server | generata sul server se manca | `/etc/pynteracta/server.key` |
| Certificato con la catena | file sulla postazione | `/etc/pynteracta/tls-fullchain.pem` |
| Chiave TLS | file sulla postazione, `600` | `/etc/pynteracta/tls-key.pem` |

Il client secret va in un file cifrato nella cartella delle variabili dell'inventario locale:

```bash
ansible-vault create inventory/local/group_vars/pynteracta_mcp/vault.yml
```

con dentro una sola riga:

```yaml
pynteracta_mcp_web_client_secret: "<client secret copiato dalla console>"
```

La password del vault va nel gestore di password, non nel repository. Il certificato e la
chiave TLS restano fuori dal repository (per esempio in `~/pynteracta-tls/`), la chiave con
`chmod 600`.

**La chiave del server** si genera sul server alla prima esecuzione e non lascia mai il server.
Rigenerarla rende illeggibile lo stato e obbliga tutti a rifare il login: per farlo apposta,
cancellare `/etc/pynteracta/server.key` sul server e rilanciare il playbook.

## Lancio

```bash
cd deploy/ansible
ansible-playbook site.yml --ask-vault-pass
```

Con `--ask-become-pass` se `sudo` chiede la password. Al posto di `--ask-vault-pass` si può usare
`--vault-password-file <file>`, con un file `600` fuori dal repository. Alla fine il playbook
stampa l'indirizzo da dare ai client (`https://<nome>:8443/mcp`).

Un secondo lancio senza modifiche deve chiudersi con `changed=0`: il servizio non viene
riavviato.

Se la postazione non riconosce la CA del certificato, il controllo finale fallisce: indicare la
CA in `pynteracta_mcp_health_ca_path`.

## Dopo

- Log: `journalctl -u pynteracta-mcp -f`; ogni richiesta è una riga `mcp.http.request`.
- Se il servizio non parte e il log mostra un errore di configurazione, il server è uscito con
  codice `2` e systemd non lo riavvia: correggere l'inventario e rilanciare il playbook.
- Le prove sul campo continuano dalla sezione 1 della
  [scheda](../../specs/bozze/verifiche-spec-14.md).

## Controlli del playbook

```bash
cd deploy/ansible
ansible-playbook -i inventory/example site.yml --syntax-check
ansible-lint --profile production site.yml roles/ inventory/example
```
