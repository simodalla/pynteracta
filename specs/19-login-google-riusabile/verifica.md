# Verifica 19 – Login Google riusabile da altri pacchetti

Data: 2026-12-09
Commit verificato: `4867447` su `m43_login_google_riusabile`, da `main` `418afc7`.

**Esito: problemi trovati, la spec non è chiusa.** Controlli, copertura e tracciabilità sono a
posto; una revisione indipendente del diff ha trovato cinque punti in cui il codice o i
documenti non fanno ciò che la spec dice (sezione "Problemi"). Nessuno espone un segreto in
log, audit log, hook o messaggi di eccezione.

## Task

T01–T15 spuntati. T14 è `manuale`, con l'esito compilato.

| Task | Commit |
|---|---|
| T01 – Caratterizzazione del login di `pynteracta` | `e3a5351` |
| T02 – Caratterizzazione di CLI e dipendenze | `23d7c6a` |
| T03 – Portachiavi con il servizio di chi chiama | `72218c1` |
| T04 – Scope come parametro dell'indirizzo di consenso | `5ebdf89` |
| T05 – Suggerimenti di chi chiama e risposta del token endpoint | `756a223` |
| T06 – Lettura dell'indirizzo di ritorno incollato | `4fc40f4` |
| T07 – Trasporto per gli endpoint di Google | `382212c` |
| T08 – Flusso generico di login | `de7a91f` |
| T09 – Sessione e client secret nel portachiavi di chi chiama | `af282cc` |
| T10 – Segreti ed email fuori da log, audit e hook | `0498bd7` |
| T11 – `google_login` si appoggia a `google_session` | `374a526` |
| T12 – Interfaccia pubblica dichiarata e fotografata | `638454f` |
| T13 – Documentazione per chi usa il login da un altro pacchetto | `f8eb410` |
| T14 – Prova sul client dell'ente (manuale) | esito in `tasks.md`, committato con T15 |
| T15 – Chiusura: PRD e `CLAUDE.md` | `4867447` |

## Criteri → test

I file sono in `tests/unit/`. Tutti i test citati sono verdi sul commit verificato. La colonna
"Esito" dice se il criterio è dimostrato; "vedi P…" rimanda ai problemi e "vedi O…" alle
osservazioni in fondo.

| Criterio | Test | Esito |
|---|---|---|
| 19-C01 | `test_google_oauth.py::TestBuildAuthUrl::test_scopes_given_by_the_caller`, `::test_default_scope_is_email_only`; `test_google_session.py::TestSignIn::test_default_scope_is_email` | verde |
| 19-C02 | `test_google_oauth.py::TestBuildAuthUrl` (scope non validi, parametrizzato); `test_google_session.py::TestSignIn::test_invalid_scopes_before_browser_socket_and_network`, `::TestManualSignIn::test_invalid_scopes` | verde |
| 19-C03 | `test_google_session.py::TestSignIn::test_returns_tokens_account_scope_and_lifetime` | verde; l'assenza di scritture su stdout vale con il logging configurato, vedi P2 |
| 19-C04 | `test_google_oauth.py::TestGrantedScopeAndLifetime` (scope e durata presenti, assenti, di tipo sbagliato); `test_google_session.py::TestSignIn::test_unknown_account_does_not_fail_the_sign_in`, `::test_scope_and_lifetime_absent_from_the_response` | verde |
| 19-C05 | `test_google_oauth.py::TestGrantedScopeAndLifetime::test_repr_has_no_token`; `test_google_session.py::TestSignIn::test_repr_has_no_token_and_no_email`, `::TestManualSignIn::test_repr_has_no_verifier_and_no_state`, `::TestSessionEntries::test_repr_has_no_token_and_no_email` | verde |
| 19-C06 | `test_google_session.py::TestSignIn::test_rejected_consent`, `::test_no_response_within_the_timeout`, `::test_response_without_refresh_token`, `::test_network_error_after_a_single_request` | verde |
| 19-C07 | `test_google_session.py::TestSessionEntries::test_session_is_seen_only_with_the_same_service_and_entry`, `::test_pynteracta_session_is_not_seen_from_another_service`; `test_keychain.py::TestServiceKeychain::test_services_do_not_see_each_other` | verde |
| 19-C08 | `test_google_session.py::TestSessionEntries::test_client_secret_belongs_to_one_service`, `::test_forgetting_the_secret_in_one_service_leaves_the_other` | verde |
| 19-C09 | `test_keychain.py::TestServiceKeychain::test_rejected_backends_for_any_service`, `::test_mixed_chainer_rejected_for_any_service`, `::test_keyring_failure_is_no_keychain` | verde; vedi O4 |
| 19-C10 | `test_google_session.py::TestSessionEntries::test_empty_entry_never_reaches_the_keychain`, `::test_status_with_empty_names_never_opens_the_keychain`; `test_keychain.py::TestServiceKeychain::test_empty_service_never_reaches_keyring`, `::test_empty_entry_never_reaches_the_backend` | **non dimostrato per intero: vedi P1** |
| 19-C11 | `test_google_session.py::TestSessionStatus` (sessione salvata, assente e account sconosciuto, voce illeggibile, `keyring` non installato, portachiavi non disponibile) | verde |
| 19-C12 | `test_google_session.py::TestRenewSession::test_one_request_with_scope_and_lifetime`, `::test_rotated_refresh_token_is_saved`, `::test_same_refresh_token_does_not_rewrite_the_entry` | verde |
| 19-C13 | `test_google_session.py::TestRenewSession::test_missing_session_or_secret`, `::test_session_of_another_service_is_missing`, `::test_rejected_by_google_keeps_the_entry`, `::test_network_error_after_a_single_request` | verde |
| 19-C14 | `test_google_session.py::TestDeleteAndRevoke` (eliminazione della sola voce, voce illeggibile, revoca poi eliminazione, revoca fallita, revoca senza sessione) | verde per i casi provati; **voce illeggibile alla revoca: vedi P3** |
| 19-C15 | `test_google_session.py::TestManualSignIn::test_pasted_address_gives_the_same_result_as_the_browser_flow`, `::test_same_fields_as_the_browser_flow` | verde; prova manuale 3 riuscita |
| 19-C16 | `test_google_oauth.py::TestReadRedirectUrl::test_returns_the_code`, `::test_rejected_address` (parametrizzato) | verde; **`state` atteso vuoto: vedi P5** |
| 19-C17 | `test_google_oauth.py::TestReadRedirectUrl::test_rejected_address` | verde; **`error` con a capo: vedi P4** |
| 19-C18 | `test_google_oauth.py::TestReadRedirectUrl::test_surrounding_whitespace_is_ignored`, `::test_whitespace_around_a_rejected_address_changes_nothing` | verde |
| 19-C19 | `test_cli_auth.py::test_auth_options_unchanged` | verde |
| 19-C20 | `test_google_oauth.py::TestCallerHints` (con e senza suggerimenti); `test_google_session.py::TestSignIn::test_rejected_client_carries_the_caller_hint`, `::TestManualSignIn::test_rejected_client_carries_the_caller_hint`, `::TestSessionStatus::test_keychain_not_available`, `::TestRenewSession::test_missing_session_or_secret`, `::test_rejected_by_google_keeps_the_entry`; `test_keychain.py::TestServiceKeychain::test_missing_keyring_with_caller_hint`, `::test_no_keychain_with_caller_hint`, `::test_messages_without_hints_name_no_command` | verde |
| 19-C21 | `test_google_login.py::TestMessagesUnchanged` (rinnovo rifiutato, login con secret rifiutato, sessione assente, `keyring` non installato, portachiavi non disponibile) | verde; vedi O2 |
| 19-C22 | `test_google_oauth.py::TestGoogleTransport::test_user_agent_of_the_caller`, `::test_default_user_agent_is_pynteracta`, `::test_no_interacta_token_is_ever_sent` | verde |
| 19-C23 | `test_google_session.py::TestNoSecretsLeak::test_sign_in_manual_sign_in_renewal_revoke_and_errors` | verde; vedi O1 e O3 |
| 19-C24 | `test_google_session.py::TestNoSecretsLeak::test_sign_in_manual_sign_in_renewal_revoke_and_errors`, `::test_account_email_is_never_in_application_logs` | verde |
| 19-C25 | `test_google_login.py::TestKeychainEntriesUnchanged::test_entries_written_by_login`, `::TestSessionSavedBeforeSpec19::test_client_renews_from_an_entry_written_by_hand`, `::test_rotated_refresh_token_keeps_name_and_fields` | verde; prova manuale 1 riuscita con una sessione salvata dalla versione precedente |
| 19-C26 | `test_google_login.py::TestPublicSignaturesUnchanged::test_function_signatures`, `::test_result_fields` | verde |
| 19-C27 | `test_public_login_api.py::test_every_public_name_is_importable_and_exported`, `::test_names_and_signatures_match_the_saved_picture`, `::test_reference_page_lists_exactly_the_public_names`, `::test_hidden_fields_stay_out_of_repr` | verde |
| 19-C28 | `test_keychain.py::TestServiceKeychain::test_open_without_keyring_in_a_clean_process` (processo vero senza `keyring`) | verde |
| 19-C29 | `test_tooling_config.py::test_dependency_names_unchanged`; `pyproject.toml` non è nel diff del branch | verde |
| 19-C30 | `test_docs_snippets.py::test_reusable_google_login_pages`, `test_public_login_api.py::test_reference_page_lists_exactly_the_public_names`; `uv run mkdocs build --strict` verde | verde; **una frase delle pagine è da precisare: vedi P2** |
| 19-C31 | nessun test con marker, come dice la spec: esecuzione dei test esistenti (verdi) e lettura di `git diff main...HEAD -- tests/` | verde; vedi O5 |

30 criteri su 31 hanno almeno un test con il marker `# criterio: 19-Cmm`; 19-C31 si dimostra
per lettura, come previsto dalla spec. Nessun riferimento a criteri inesistenti.

Verifica manuale (T14, 2026-12-09, client "Desktop" dell'ente, codice del branch): le tre
prove sono riuscite; gli esiti sono nella spec e in `tasks.md`.

## Prova che i test vedono l'errore

I test di T01 e T02 sono caratterizzazioni: sono nati verdi sul codice di `main` (i commit
`e3a5351` e `23d7c6a` contengono solo test) e sono rimasti verdi.

Sul commit verificato, con una modifica temporanea al codice poi tolta (`git checkout`):

| Modifica introdotta di proposito | Test | Esito |
|---|---|---|
| email dell'account nel log del rinnovo | `TestNoSecretsLeak` | rosso |
| indirizzo incollato in un log | `TestNoSecretsLeak` | rosso |
| corpo della risposta di Google nel messaggio d'errore | `TestNoSecretsLeak` | rosso |
| corpo intero in `response_body` di `invalid_grant` | `TestNoSecretsLeak` | rosso |
| corpi delle chiamate a Google nell'audit | `TestNoSecretsLeak` | rosso |
| codice di autorizzazione e verificatore nel log dello scambio | `TestNoSecretsLeak` | rosso |
| suggerimenti di `pynteracta` tolti dal rinnovo | `test_google_login.py`, `test_cli_auth.py`, `test_client.py` | rosso |
| suggerimenti di `pynteracta` tolti dal login | gli stessi | rosso |
| suggerimenti di `pynteracta` tolti dalla revoca del logout | gli stessi | **verde: nessun test lo vede (O2)** |

## Controlli automatici

| Comando | Esito |
|---|---|
| `uv run ruff check .` | verde |
| `uv run ruff format --check .` | verde (207 file) |
| `uv run ty check` | verde |
| `uv run pytest -m "not integration and not contract"` | verde (3320 test, 116 snapshot) |
| `uv run pytest -m contract` | verde (238 test) |
| `uv run mkdocs build --strict` | verde |
| `uv run pre-commit run --all-files` | verde |

Nessun controllo a cricchetto.

## Copertura

| Ambito | Partenza | Ora | Soglia |
|---|---|---|---|
| Totale | 96,91 % (10380/10711) | 97,03 % (10575/10899) | ≥ 85 % e non sotto la partenza: rispettata |
| `keychain.py` | 96,49 % | 100 % (77/77) | ≥ 85 %: rispettata |
| `google_oauth.py` | 98,65 % | 98,96 % (285/288) | rispettata |
| `google_login.py` | 95,58 % | 97,21 % (174/179) | rispettata |
| `google_session.py` (nuovo) | – | 100 % (137/137) | rispettata |
| `client.py` | 98,17 % | 98,17 % (107/109) | rispettata |

Righe scoperte nei file toccati, nessuna scritta da questa spec: `google_oauth.py` 377-379
(risposta del token endpoint senza access token), `google_login.py` 134-136, 143, 174 (profilo
non risolvibile, utente senza nome, rilancio di un errore), `client.py` 101-102 (né indirizzo
né profilo).

## Regole non negoziabili

- **Token e segreti mai nei log**: i log dei moduli toccati portano solo il nome della voce
  (`google.token_refreshed`, `google.session_removed`) o un codice d'errore di Google
  (`google.token_error`). Le chiamate a Google passano da `request_external`, che non registra
  i corpi nemmeno con l'audit dei corpi acceso da chi chiama. 19-C23 cerca refresh token,
  access token, authorization code, verificatore PKCE, client secret e indirizzo incollato in
  log, audit, hook e messaggi, e le sei fughe introdotte di proposito sono viste. Le `repr`
  dei tipi nuovi non contengono token né email. Rispettata; resta l'osservazione O1 sulla
  catena delle eccezioni, che non è un messaggio.
- **Segreti di lunga durata solo nel portachiavi di sistema**: sessione e client secret si
  scrivono solo attraverso `Keychain`; nessuna scrittura su file o in `config.toml` nei moduli
  nuovi; `open_service_keychain` rifiuta i portachiavi assenti o su file per ogni servizio,
  senza ripiego. Rispettata per l'ingresso previsto; vedi P1 per `Keychain` costruito a mano.
- **Segreti fuori dal repository**: valori di esempio finti e riconoscibili in test e
  documenti; nessun id di client reale nel diff; l'esito di T14 non contiene token, codici,
  secret, email, id del client né indirizzo del tenant.
- **Dati personali fuori dai log**: l'email dell'account non compare nei log applicativi
  (19-C24, con la mutazione che lo prova); compare nello stato e nel risultato del login.
- **Nessuna operazione ripetuta in automatico**: una sola richiesta per scambio, rinnovo e
  revoca; rete e timeout risalgono come `TransportError` (19-C06, 19-C13).
- **Soglie che non scendono**: copertura in aumento; nessuna regola di ruff o ty allentata (i
  `noqa: PLR0913, PLR0917` aggiunti sono nei soli test con molte fixture, come già nel
  progetto).
- **Cache del token, canale stdio del server MCP, scritture via MCP, server MCP di rete**: non
  toccati; `cli/`, `mcp_server/` e `pyproject.toml` non sono nel diff.

## Coerenza

PRD aggiornato in T15: RF-026h…RF-026k, RNF-012b e RNF-001d (i "Requisiti nuovi" della spec,
con gli stessi id), RF-026f precisato, §1, §5 e storia. Nessun ADR necessario: sono
sottorequisiti di RF-026, RNF-012 e RNF-001, dentro le decisioni 6 e 7 di ADR 0002.
`CLAUDE.md`: introduzione e mappa dei moduli. `ROADMAP.md`: riga 0.20.0 ⏳, M43, già presente.
`PROGRESS.md`: la sezione M43 si scrive alla chiusura.

Scostamenti dal piano, senza effetto sui criteri:

- `ManualSignIn.auth_url` è fuori dalla `repr` (il piano lo voleva visibile): l'indirizzo
  contiene lo `state`, che 19-C05 vuole fuori. L'attributo resta leggibile.
- Gli eventi `google.token_refreshed` e `google.session_removed` partono dal logger
  `pynteracta.google_session`, non più da `pynteracta.google_login`; nome e campi invariati.
  Da scrivere in `PROGRESS.md`.
- Nell'ascolto su loopback uno `state` non ASCII è ora uno "state mismatch" immediato; prima
  mandava in errore il gestore e il login finiva in timeout. È l'unico cambiamento per chi usa
  `pynteracta`, in un caso che Google non produce.
- Messaggio nuovo `The pasted address has no authorization code.`, non fissato dal piano.
- `_Session` e `_read_session` restano in `google_login.py` come alias non usati.
- `loopback_redirect_uri(port)` non convalida una porta data da chi chiama.
- `renew_session` dice "No saved Google session" anche quando manca solo il client secret,
  come faceva il rinnovo di `pynteracta`.

## Linea di partenza

Non aggiornata: si aggiorna alla chiusura. Numeri migliorati da registrare allora: totale
96,91 % → 97,03 %, `keychain.py` 96,49 % → 100 %, `google_oauth.py` 98,65 % → 98,96 %,
`google_login.py` 95,58 % → 97,21 %, nuovo `google_session.py` (100 %); unit test 3113 → 3320,
snapshot 115 → 116, file formattati 202 → 207.

Debiti aperti della linea di partenza: nessuna violazione `P-<mm>` aperta, nessun controllo "da
preparare".

## Problemi

Trovati da una revisione indipendente del diff e confermati con sonde locali (portachiavi e
Google finti, nessuna rete). Non sono corretti da qui.

- **P1 – `Keychain` costruito a mano accetta un servizio vuoto** (`keychain.py`, costruttore).
  `Keychain` è un nome pubblico, ma il controllo sul nome del servizio sta solo in
  `open_service_keychain` e in `session_status`: `Keychain(backend, "").set("voce", "v")`
  chiama il backend con servizio vuoto. È un controesempio a 19-C10. Il costruttore non
  applica nemmeno l'elenco dei portachiavi accettati, e la pagina di riferimento non dice che
  l'ingresso è `open_service_keychain`. Proposta: controllo del servizio nel costruttore, con
  il suo test; una frase nella pagina di riferimento.
- **P2 – "Non scrive mai sullo standard output" vale solo con il logging configurato.** Con
  structlog non configurato da chi chiama, le righe di log (`google.session_removed`,
  `google.token_refreshed`, `google.token_error`) escono sullo standard output: è il
  comportamento predefinito di structlog, e la libreria non configura il logging (RNF-005). La
  spec ("Chi la usa"), `docs/api/google_session.md` e la sezione nuova di
  `docs/authentication.md` lo promettono senza condizione. Per `pynteracta` il caso non si
  presenta, perché la CLI configura i log; per un altro pacchetto sì. Proposta: precisare la
  frase nella spec e nelle due pagine (le funzioni non scrivono sullo standard output; le
  righe di log seguono la configurazione di structlog di chi chiama, che va fatta), senza
  cambiare il codice.
- **P3 – `revoke_session` lascia nel portachiavi una voce illeggibile.** Con un contenuto non
  leggibile restituisce `False` senza eliminare la voce; la spec e la docstring dicono che la
  elimina comunque. Il logout di `pynteracta` non ne risente, perché elimina a parte.
  Proposta: eliminare la voce anche in quel caso, con il suo test.
- **P4 – Il parametro `error` dell'indirizzo incollato accetta un a capo finale.**
  `error=access_denied%0A` dà il messaggio `Google sign-in failed: access_denied\n.`: il filtro
  usa `$`, che accetta un a capo in fondo. Il difetto c'era già nell'ascolto su loopback (spec
  10); ora riguarda anche un testo incollato da una persona. Proposta: confronto sull'intera
  stringa, con il suo test.
- **P5 – `read_redirect_url` con `state` atteso vuoto accetta un indirizzo senza `state`.** È
  un errore di chi chiama, ma il controllo dello `state` in quel caso non protegge. Proposta:
  uno `state` atteso vuoto non corrisponde mai, con il suo test.

## Osservazioni

Non bloccano la chiusura; le prime due meritano una decisione.

- **O1 – La catena di un `TransportError` porta la richiesta.** Su un errore di rete durante
  lo scambio o il rinnovo, `exc.__cause__` è l'eccezione di httpx, che tiene la richiesta con
  il suo corpo (codice, verificatore, client secret, refresh token). Messaggio e `repr` sono
  puliti e un traceback stampato non li mostra; sono raggiungibili solo da codice che ispeziona
  l'oggetto. Il comportamento è di `transport.py`, non toccato da questa spec, e vale per ogni
  chiamata, comprese quelle a Interacta. RNF-001d nomina la catena delle eccezioni per
  l'indirizzo incollato, che in quanto tale non vi compare; il codice estratto sì. Proposta:
  una correzione a parte del trasporto (sollevare fuori dal blocco `except`), con la sua spec o
  un branch `bugfix_`.
- **O2 – 19-C21, revoca al logout.** Nessun test protegge i suggerimenti di `pynteracta` nella
  revoca del logout: tolti, i test restano verdi. Il codice li passa. Proposta: un test.
- **O3 – 19-C23, catena e rete.** Il test guarda la `repr` della causa, non la richiesta che
  porta, e non ha un caso di errore di rete. Il testo del criterio (log, audit, hook,
  messaggi) è dimostrato.
- **O4 – 19-C09, "nessun file è scritto".** È controllato sulla sola cartella corrente con un
  backend finto che non scrive: la proprietà regge per costruzione, perché nulla nel modulo
  apre un file.
- **O5 – 19-C31, fake condivisi.** Nessuna asserzione dei test `10-C*`, `12-C*`, `13-C*` è
  stata tolta o allentata; oltre a `hints=` nelle due chiamate previste sono cambiati tre aiuti
  dei test. Uno conta: `MemoryKeychain.entries` restituisce ora le sole voci del servizio
  dell'istanza, quindi un'asserzione `entries == {}` non vedrebbe una voce scritta per errore
  in un altro servizio. `TestKeychainEntriesUnchanged` guarda l'intero archivio.
- **O6 – Nome della voce nei log.** La guida lo dice; le docstring di `renew_session` e
  `delete_session`, che sono quelle che registrano, no.
- **O7 – Portachiavi, catena.** `raise … from None` in `Keychain` lascia l'eccezione del
  backend in `__context__`; preesistente, ora dietro un nome pubblico.
