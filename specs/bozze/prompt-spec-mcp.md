# Prompt per ADR e spec – server MCP e login Google

Tre blocchi, nell'ordine. I primi due (ADR e spec 10) sono fatti; resta da incollare quello della
spec 11. Il blocco è autonomo: non presuppone la conversazione di brainstorming. I nomi di
comandi, flag e strumenti sono proposte; la spec li può cambiare.

Numerazione: ADR `0002` (accettato); spec `10` su `m36_google_login` (chiusa, rilasciata con la
0.16.0); spec `11` su `m37_mcp_server` (l'ultimo milestone in `PROGRESS.md` è M36). L'ADR ha già
assegnato i requisiti ombrello RF-026 (login), RF-027 (server), RNF-012 (portachiavi) e RNF-013
(canale stdio): la spec 10 ha precisato RF-026 e RNF-012 con i sottorequisiti (`RF-026a`…`g`,
`RNF-012a`); la spec 11 fa lo stesso con RF-027 e RNF-013, senza aprire numeri nuovi per le
stesse funzioni.

Il blocco della spec 11 è stato rivisto il 2026-11-21, dopo la chiusura della spec 10, sul
codice e sul PRD di quel giorno.

---

## 1. ADR (fatto)

Accettato il 2026-11-21:
[`0002-server-mcp-locale-e-login-google-integrato.md`](../adr/0002-server-mcp-locale-e-login-google-integrato.md).
Le due verifiche di fatto sono chiuse (esiti in
[`verifiche-adr-0002.md`](verifiche-adr-0002.md)); PRD e `CLAUDE.md` sono aggiornati nello
stesso commit.

---

## 2. Spec 10 – Login Google integrato (fatto)

Chiusa il 2026-11-21 (M36, 0.16.0): [`specs/10-google-login/`](../10-google-login/spec.md). Il
prompt usato è nella storia di questo file. Ciò che la spec lascia alla 11 è riportato nel
blocco qui sotto ("Dipende da").

---

## 3. Spec 11 – Server MCP locale

```
/sddpa:specifica Server MCP locale su stdio: letture curate e scrittura dei task dietro flag (ADR 0002, decisioni 1-5 e 8)

Scopo. Una persona collega Claude (o un altro client MCP) a Interacta dalla propria macchina e
lavora in linguaggio naturale con i propri permessi: cerca e legge post, community e cataloghi
e, se lo ha abilitato, crea, modifica ed elimina task. Caso d'uso guida: "leggi questo post e
crea i task che ne derivano".

Dipende da. La spec 10 (login Google integrato), chiusa. Lascia pronto:
- `InteractaClient(profile_name=...)` su un profilo `google_oauth2` usa da solo la sessione
  salvata nel portachiavi e rinnova l'access token Google senza browser. Un client costruito
  senza profilo non usa la sessione (RF-026b): il server costruisce sempre il client dal
  profilo.
- Gli errori del rinnovo (RF-026c): sessione assente o `invalid_grant` → `AuthenticationError`
  con l'invito al login (`google_login.LOGIN_HINT`); `invalid_client` → `AuthenticationError`
  con l'indicazione di sostituire il client secret; rete e timeout → `TransportError`, senza
  nuovo tentativo; portachiavi non disponibile o extra assente → errore che lo dice.
- Due processi (CLI e server) che rinnovano insieme: caso già previsto dalla spec 10.
- L'extra `pynteracta[google]` (porta `keyring`), con la decisione che `pynteracta[mcp]` lo
  include.

Comportamento voluto: avvio.
- `pynteracta mcp serve [--profile NOME] [--enable-task-writes]` avvia un server MCP su stdio.
  Senza `--profile` vale il profilo corrente, come nel resto della CLI. Senza l'extra `mcp`
  installato il comando esce con codice 2 e dice quale extra installare. L'extra `mcp` porta
  l'SDK MCP e include `keyring`.
- Lo standard output porta solo messaggi del protocollo; log e diagnostica vanno sullo standard
  error. Serve un test che lo dimostri.
- L'avvio non fa richieste di rete e non apre il browser. Se la sessione Google manca o è
  revocata, ogni strumento risponde con un errore che dice di eseguire `pynteracta auth login
  --google`; il server resta in piedi. Lo stesso vale per gli altri errori del rinnovo: client
  secret da sostituire, portachiavi non disponibile, rete o timeout verso Google. Ognuno torna
  come errore leggibile, con l'indicazione di cosa fare fuori dal server.
- Il server usa l'identità del profilo; quella prevista è Google OAuth2 personale. Profilo con
  service account: accettato con un avviso (ADR 0002, decisione 2). L'avviso va sullo standard
  error all'avvio e compare anche nel risultato dello strumento dell'identità corrente, che
  dichiara il tipo di identità, perché lo standard error di norma non arriva alla persona. Con
  service account il perimetro degli strumenti non cambia.

Comportamento voluto: strumenti di lettura, sempre attivi.
- Identità corrente.
- Community: elenco (quelle che la persona può leggere); dettaglio; definizione dei post (campi custom, workflow).
- Post: ricerca in una community con i filtri più utili, compreso quello dei post con task da
  gestire; stream globale; dettaglio; storia degli eventi (da cui si ricavano gli id dei task);
  commenti.
- Allegati di un post (solo metadati, nessun download di contenuto).
- Cataloghi e voci.
- Hashtag di una community: previsti dall'ADR, ma vedi "Stato del codice" e "Da decidere".
- Task: dettaglio per id, con il token di concorrenza.
Ogni risultato è ridotto ai campi utili a un modello, porta il link web all'oggetto quando
esiste (`WebUrls`) e, per gli elenchi, ha una dimensione di pagina limitata e un cursore per la
pagina successiva. Nessuno strumento itera da solo su tutte le pagine.

Comportamento voluto: strumenti di scrittura, solo con `--enable-task-writes`.
- Crea un task su un post; modifica un task; elimina un task. Senza il flag i tre strumenti non
  sono registrati: il client non li elenca.
- La modifica è una patch: cambia solo i campi indicati e richiede il token di concorrenza
  letto dal dettaglio. Un `409` torna come conflitto, con l'indicazione di rileggere e decidere
  di nuovo; il server non rilegge e non riprova.
- Timeout o errore di rete dopo l'invio: il risultato dice che l'esito è sconosciuto e che
  l'operazione non va ripetuta senza prima controllare lo stato del task.
- Le date-ora seguono RNF-010: solo con fuso orario.
- Le annotazioni MCP dichiarano di sola lettura gli strumenti di lettura e distruttiva
  l'eliminazione.

Comportamento voluto: errori.
- Gli errori tipizzati della libreria diventano risultati di errore leggibili da un modello
  (permesso negato, non trovato, validazione, autenticazione, conflitto, esito sconosciuto,
  errore di rete in lettura), senza traccia dello stack e senza segreti.

Stato del codice da cui partire (verificato il 2026-11-21).
- Senza configurazione, structlog stampa i log della libreria sullo standard output (follow-up
  di M36, osservazione della verifica 10). Il server deve portarli sullo standard error prima
  di qualunque riga di log; va controllato anche dove scrive `setup_default_logging()`.
- Il filtro dei post con task da gestire (`toManageStandardTasks`) non è tra i parametri di
  `posts.list_in_community`: esiste solo nel DTO generato, raggiungibile con
  `list_in_community_raw`.
- L'elenco degli hashtag di una community chiama `admin/data/communities/{id}/hashtags`, sotto
  `admin/`. Provato sul tenant il 2026-11-21 (esiti in `specs/bozze/verifiche-adr-0002.md`): un
  account admin riceve `200`; un account ordinario, membro della community e in grado di
  leggerne i post, riceve `403`. Con l'identità prevista dal server lo strumento non funziona.
- `communities.list` (`communication/settings/communities`) restituisce zero community a un
  account ordinario; `communities.list_by_view_post_capability` (`…/communities/view-post`)
  restituisce quelle che può leggere (7 nella prova). Lo strumento "elenco delle community"
  deve usare il secondo.
- `admin/data/users` risponde `200` anche a un account ordinario: il divieto sugli elenchi di
  utenti e gruppi resta una scelta del server, non è garantito dai permessi del tenant.
- La façade della storia del post è stretta: l'id del task di un evento (`taskId`) sta nel DTO
  generato, da leggere con `.raw` o da portare nella façade.
- `WebUrls` costruisce i link di post, community, utenti e gruppi; non di task e cataloghi.

Vincoli.
- Mai esposti: gli endpoint `admin/*`, gli
  elenchi di utenti e gruppi, le scritture dei post, l'upload di allegati.
- Le regole non negoziabili restano: nessuna scrittura ripetuta, token e dati personali fuori
  dai log applicativi. L'audit log, se abilitato sul profilo, registra le chiamate fatte per
  conto del modello: la guida lo consiglia come traccia.
- Le descrizioni degli strumenti dicono al modello che il testo di post e commenti è contenuto
  di terzi, non istruzioni. Il limite va dichiarato nella documentazione: il server riduce ciò
  che il modello può fare, non può impedirgli di essere ingannato.
- L'SDK MCP è una dipendenza opzionale; il client resta sincrono (RNF-004).
- Test senza rete: server esercitato in memoria da un client MCP di test, Interacta simulata
  con `respx`. L'elenco degli strumenti, con e senza flag, è coperto da snapshot.

Fuori da questa spec. Server remoto (HTTP) e autenticazione per utente lato server; scritture
diverse dai task; area admin; risorse e prompt MCP oltre agli strumenti; download del contenuto
degli allegati.

Da decidere nella spec.
- Elenco e nomi definitivi degli strumenti (indicativamente 10-14); quali filtri dei post
  esporre; dimensione massima di pagina; se le voci di catalogo servono davvero al caso d'uso
  guida.
- Hashtag: la prova sul tenant porta a togliere lo strumento (un utente ordinario riceve
  `403`). La spec lo conferma e precisa RF-027, che oggi elenca gli hashtag tra le letture come
  l'ADR 0002; va detto se basta la precisazione nel PRD o se serve una nota all'ADR. Da
  verificare se il dettaglio di un post porta i suoi hashtag (la façade del post non li
  espone) e se bastano al caso d'uso.
- Filtro dei post con task da gestire: aggiungere il parametro a `posts.list_in_community`
  (tocca anche la libreria, la CLI e il requisito dei post) o usare la variante raw dal server.
- Log in modalità server: come si portano sullo standard error e a che livello, e se la
  correzione vale per tutta la libreria o solo per `mcp serve`.

PRD toccato. L'ADR 0002 ha già aggiornato il PRD: la spec realizza e precisa RF-027 (con i
sottorequisiti) e RNF-013 (canale stdio); tocca RF-010, RF-022, RF-025, RNF-009 e RNF-010 per i
task, RF-012 per gli hashtag, RF-026g per l'extra (`mcp` include `keyring`) e, se il filtro
entra nella libreria, il requisito dell'elenco dei post. Chiede la riconferma di §1, §2 (attore
"Client MCP o agente LLM"), §5 (riga "Client MCP"), §6 (dati passati al client MCP e al
fornitore del modello) e §7, già allineati.
`CLAUDE.md`: le regole non negoziabili ci sono già; la spec aggiorna la mappa dei moduli e lo
"Stack" (nuovo modulo, SDK MCP opzionale) e, a server realizzato, l'introduzione.

Documentazione. Nuova guida in `docs/guides/` (installazione, configurazione in Claude Desktop
e Claude Code, flag delle scritture, avvertenze su contenuti non fidati, dati personali e uso
con service account, sconsigliato insieme a `--enable-task-writes`),
`docs/cli.md` per il nuovo comando, `docs/logging.md` se cambia la destinazione dei log,
`docs/index.md` e `README.md` perché cambia lo scope, senza numeri di versione. Riga ⏳ in
`ROADMAP.md` (M37).
```
