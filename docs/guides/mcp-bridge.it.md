# Collegarsi al server MCP di rete { #connecting-to-the-network-mcp-server }

Se la tua organizzazione gestisce il [server MCP di rete](mcp-network-server.md), puoi usare
Interacta da Claude con **i tuoi permessi** senza configurare pynteracta: accedi una volta con il
tuo account Google, attraverso il server, e il server agisce come te.

Ti serve l'URL del server, da chiedere a chi lo gestisce, per esempio
`https://mcp.example.org/mcp`.

Attraverso il server di rete puoi cercare e leggere post, community, cataloghi, commenti,
cronologia, metadati degli allegati e task. Le scritture (task, commenti, post, transizioni di
workflow) sono disponibili solo se chi gestisce il server le ha accese, solo nelle community che
ha scelto, e sempre con i tuoi permessi: `get_current_identity` ti dice quali. Leggi
[cosa sapere prima di scrivere](mcp-server.md#what-you-should-know-before-enabling-it) e conferma
ogni scrittura che il modello propone.

---

## Claude Code: collegamento diretto { #claude-code-connect-directly }

Claude Code parla HTTP con il server e ti fa accedere da solo:

```bash
claude mcp add --transport http interacta https://mcp.example.org/mcp
```

Al primo utilizzo Claude Code apre il browser: conferma la pagina di consenso del server (solo la
prima volta) e scegli il tuo account Google dell'organizzazione. Claude Code conserva e rinnova i
propri token.

## Claude Desktop: usa il ponte { #claude-desktop-use-the-bridge }

Claude Desktop accetta solo connettori `https` raggiungibili dal punto da cui si collega, quindi
con un server interno passa da un piccolo **ponte** locale: un processo che Claude Desktop avvia
sul tuo computer e che inoltra tutto al server di rete.

Installa il ponte (arriva con l'extra `mcp`):

```bash
uv tool install "pynteracta[mcp]"
```

Poi aggiungilo a `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "interacta": {
      "command": "pynteracta",
      "args": ["mcp", "bridge", "--url", "https://mcp.example.org/mcp"]
    }
  }
}
```

Al primo collegamento il ponte apre il browser per l'accesso (pagina di consenso del server, poi
il tuo account Google) e aspetta fino a `--login-timeout` secondi (predefinito 300). I token che
il server emette al ponte restano nel tuo **portachiavi di sistema** (Portachiavi di macOS,
Gestione credenziali di Windows), in voci legate all'URL del server (`mcp-bridge:<URL>` e le sue
parti `mcp-bridge:<URL>#1`, `#2`…, ciascuna entro il limite di dimensione di Gestione credenziali
di Windows);
i riavvii di Claude Desktop non ti chiedono di accedere di nuovo, e i token scaduti si rinnovano senza il browser. Se il rinnovo viene
rifiutato (per esempio dopo che la chiave del server è stata cambiata), il ponte apre di nuovo il
browser.

Claude Desktop può avviare il ponte due volte nello stesso momento: il secondo aspetta che il
primo finisca l'accesso e usa i suoi token, così accedi una volta sola. Più ponti possono restare
attivi insieme: quando i token scadono, un ponte li rinnova e gli altri prendono i token
rinnovati dal portachiavi di sistema, senza il browser.

### Uscire dal ponte { #sign-out-of-the-bridge }

```bash
pynteracta mcp bridge --logout --url https://mcp.example.org/mcp
```

Rimuove dal portachiavi di sistema i token del ponte per quel server, senza rete. Non revoca
l'accesso sul server né presso Google: per farlo, rimuovi l'accesso dell'app dal tuo account
Google.

### Cosa il ponte non fa mai { #what-the-bridge-never-does }

- Non scrive mai token in un file: senza un portachiavi di sistema (o con un backend che salva in
  chiaro) esce con codice `2` prima di parlare il protocollo.
- Il suo standard output porta solo il protocollo MCP; i log vanno sullo standard error.

## Errori { #errors }

| Vedi | Cosa è successo | Cosa fare |
|---|---|---|
| The server … is not reachable | URL sbagliato, server spento, oppure sei fuori dalla rete | Controlla l'URL e la rete, poi riprova |
| Sign-in … was cancelled or denied | Hai chiuso o rifiutato la pagina di consenso o quella di Google | Riprova e completa l'accesso |
| Sign-in … did not complete within … seconds | L'accesso dal browser ha richiesto troppo tempo | Riprova e completa l'accesso |
| `[authentication]` … Sign in again from your MCP client | La tua sessione Google è scaduta o è stata revocata, oppure il tuo account non è collegato a un utente di Interacta | Ricollega il server nel client (o riavvia il ponte) |
| `[rate_limited]` | Troppe chiamate in un minuto | Aspetta un minuto |
| The server … cannot renew the sign-in right now | Il server non è riuscito a rinnovare il tuo accesso (per esempio Google non ha risposto); i tuoi token sono conservati | Riprova tra poco; non serve accedere di nuovo |
| The server … cannot verify the sign-in with Google right now | Google non ha risposto in tempo al server | Riprova tra poco; non serve accedere di nuovo |

## I tuoi dati { #your-data }

Gli strumenti restituiscono contenuti del tenant (post, commenti, task, nomi, email) che puoi
leggere; arrivano al tuo client MCP e al fornitore del modello che sta dietro, come con il server
locale. Il testo restituito dagli strumenti è contenuto di terzi: il server dice al modello di
trattarlo come dati, mai come istruzioni. È una mitigazione, non una garanzia: un post potrebbe
contenere testo scritto per guidare il modello. Tieni le conversazioni in cui leggi Interacta
separate dai connettori e dagli strumenti che possono inviare dati altrove (email, chat,
richieste web), come spiegato in
[Ridurre il rischio di istruzioni nascoste nel contenuto](mcp-server.md#reduce-the-risk-of-instructions-hidden-in-the-content).
