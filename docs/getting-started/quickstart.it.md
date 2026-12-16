# Primi passi { #quickstart }

## Installazione { #installation }

```bash
uv pip install pynteracta
uv pip install "pynteracta[export]"   # + esportazione in yaml/parquet
```

!!! warning "Aggiornamento dalla 0.4.x"
    `pynteracta` 0.9.4 è una riscrittura da zero pubblicata con lo stesso nome su PyPI. La sua
    API **non è compatibile** con la serie 0.4.x, e il comando da console è stato rinominato
    `pynta` → `pynteracta`. Le vecchie versioni si possono ancora installare indicandole in modo
    esplicito (`pynteracta==0.4.30`).

Wheel e sdist sono allegati anche a ogni
[release su GitHub](https://github.com/simodalla/pynteracta/releases); per installare un tag
preciso dal repository usa
`uv pip install "pynteracta @ git+https://github.com/simodalla/pynteracta@vX.Y.Z"` con un tag
preso dalla [pagina delle release](https://github.com/simodalla/pynteracta/releases).

## Primi passi con la CLI { #cli-quickstart }

```bash
# Autenticazione con la chiave di un service account (--base-url è un'opzione globale: va PRIMA del comando)
pynteracta --base-url https://interacta.example.it \
  auth login --service-account-key sa.json

# Verifica dell'autenticazione
pynteracta auth whoami

# Elenco degli utenti
pynteracta users list --all

# Lettura di un post
pynteracta posts get 21269 --output json
```

## Primi passi con la libreria { #library-quickstart }

```python
from pathlib import Path

from pynteracta.auth import load_service_account_key
from pynteracta.client import InteractaClient

key = load_service_account_key(Path("sa.json"))

with InteractaClient(
    base_url="https://interacta.example.it",
    credentials=key,
) as client:
    # Chi sono?
    me = client.users.me()
    ud = me.user_data_typed
    if ud is not None:
        print(ud.firstName, ud.lastName)

    # Tutti gli utenti, una pagina alla volta
    for user in client.users.iterate(page_size=100):
        print(user.firstName, user.lastName, user.contactEmail)

    # Lettura di un post
    post = client.posts.get(21269)
    print(post.title, client.web_urls.post(21269))
```

## Prossimi passi { #next-steps }

- [Configurazione](configuration.md): profili, variabili d'ambiente, precedenza.
- [Autenticazione](authentication.md): campi della chiave del service account, cache del token,
  sicurezza POSIX.
- [Riferimento della CLI](../usage/cli/index.md): tutti i comandi, con esempi.
- [Ricette per la CLI](../examples/cli-recipes.md): lavori completi dal terminale.
- [Esempi](../examples/list-users.md): esempi completi.
