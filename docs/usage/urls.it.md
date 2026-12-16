# Costruzione degli URL { #url-construction }

## URL base dell'API { #api-base-url }

Tutti gli endpoint dell'API partono da:

```
{base_url}{base_path}/api/external/v{api_version}/{endpoint}
```

Esempio: `https://interacta.example.it/portal/api/external/v2/core/auth/current-user-data`

## Regole di normalizzazione { #normalization-rules }

`build_api_base()` applica queste regole, nell'ordine:

1. Toglie gli spazi in testa e in coda da `base_url` e `base_path`.
2. Si assicura che `base_url` abbia uno schema (`https://` se manca).
3. Toglie le `/` finali da `base_url`.
4. Se `base_path` è vuoto usa `""`; altrimenti si assicura che inizi con `/` e non finisca con `/`.
5. Unisce i segmenti con una sola `/`.

Tutti e quattro questi input producono la stessa base canonica `https://host/portal/api/external/v2`:

```python
build_api_base("https://host", "/portal", 2)
build_api_base("https://host/", "portal", 2)
build_api_base("host", "/portal/", 2)
build_api_base("https://host//", "//portal//", 2)
```

## Helper per gli URL web { #web-url-helper }

`InteractaClient.web_urls` genera URL di collegamento diretto da usare in dashboard o notifiche.
Nota la barra finale nell'URL dell'utente: corrisponde al routing dell'app web di Interacta.

```python
client.web_urls.post(21269)
# "https://interacta.example.it/portal/post/21269"

client.web_urls.user(5225)
# "https://interacta.example.it/portal/admin/user/5225/"

client.web_urls.community(79)
# "https://interacta.example.it/portal/community/79"

client.web_urls.group(201)
# "https://interacta.example.it/portal/admin/group/201"
```

Questi URL sono disponibili anche dalla CLI, con l'opzione `--web-url`:

```bash
pynteracta posts get 21269 --web-url
pynteracta posts list --community 79 --all --web-url
pynteracta users get-for-edit 5225 --web-url
```
