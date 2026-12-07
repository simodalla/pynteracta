# 0008 – Le scritture dei task contano nel tetto di scritture del server MCP

Data: 2026-12-07
Stato: accettato

## Contesto

[ADR 0003](0003-server-mcp-di-rete-e-ampliamento-degli-strumenti.md) (decisione 8) mette le
difese delle scritture sul server, ma solo per "le scritture oltre i task": allowlist di
community, tetto per sessione, modalità di prova, validazione dei campi. Il PRD lo ripete in
RF-031 e RF-031b ("tetto … sulle scritture partite dei gruppi diversi da `tasks`"), e la
[spec 15](../15-mcp-scritture-gruppi/spec.md), chiusa, lo fissa nel comportamento ("I task non
contano e non sono bloccati dal tetto") e nel criterio 15-C15.

La ragione di allora era la continuità: i task erano l'unica scrittura della spec 11, accesa
con `--enable-task-writes`, e chi li usava non doveva cambiare nulla.

Dall'analisi di sicurezza del 2026-12-07 sul server com'è oggi:

- `delete_task` è irreversibile, e le tre scritture dei task notificano assegnatari e
  osservatori;
- con il gruppo `tasks` acceso, niente sul server limita quante scritture dei task partono
  in una sessione: su stdio non c'è alcun freno, in rete solo il limite di frequenza (RF-028e,
  60 chiamate al minuto per persona), che non distingue letture e scritture;
- l'allowlist, se data, vale già per i task (RF-031b, 15-C14); con i soli task accesi è
  facoltativa;
- un agente che legge testo non fidato con strumenti di scrittura resta il rischio principale
  (ADR 0002, ADR 0003): per i task l'unica barriera è la conferma del client, cioè proprio ciò
  che ADR 0003 non vuole come unica difesa.

## Decisione

1. **Il tetto vale per tutti i gruppi.** Ogni richiesta di scrittura partita verso Interacta
   da `create_task`, `edit_task` e `delete_task` conta nel tetto (`--max-writes`, predefinito
   20), come quelle dei gruppi `comments`, `posts` e `workflow`. Raggiunto il tetto, anche gli
   strumenti dei task rispondono `write_limit_reached` senza richieste.
2. **Il contatore è uno solo.** Task, commenti, post e workflow consumano lo stesso tetto: per
   processo su stdio, per persona in rete, con le regole di azzeramento di RF-031b. Che cosa
   conta non cambia: le scritture partite, anche se finiscono in conflitto, in esito
   sconosciuto o in errore; non i rifiuti prima dell'invio né la modalità di prova.
3. **Il tetto ha effetto anche con i soli task accesi.** `--max-writes` non è più senza
   effetto in quel caso, e `get_current_identity` restituisce `writes_remaining` come numero.
4. **L'allowlist non cambia.** Resta obbligatoria per `comments`, `posts` e `workflow` e
   facoltativa con i soli task; se data, vale anche per i task.
5. **Realizzazione.** La realizza la spec 18 (difese del server MCP), insieme alla traccia
   delle scritture nei log e alla pulizia dello stato del server di rete.

## Alternative considerate

- **Contare solo `delete_task`**: scartata. È la scrittura irreversibile, ma creazione e
  modifica notificano persone e possono riempire un post di task; due regole diverse per lo
  stesso gruppo sono più difficili da spiegare nelle descrizioni degli strumenti.
- **Un tetto separato per i task, con una sua opzione**: scartata. Due contatori e due
  opzioni per la stessa difesa; il tetto unico si alza con `--max-writes` quando serve.
- **Allowlist obbligatoria anche per i soli task**: scartata dal maintainer il 2026-12-07.
  Chi avvia il server su stdio con `--enable-task-writes` dovrebbe aggiungere un'opzione, e
  il tetto limita già il danno.
- **Lasciare i task fuori dal tetto**: scartata. La conferma del client resterebbe l'unica
  barriera per una scrittura irreversibile.

## Conseguenze

- `specs/prd.md`: RF-031 e RF-031b dicono che il tetto vale per tutti i gruppi; riga nella
  storia del documento. Il resto di RF-031b (allowlist, azzeramento, prova, validazione) non
  cambia.
- ADR 0003: la decisione 8 è precisata per il solo tetto, che ora comprende i task. L'ADR
  resta `accettato`: questo ADR non lo sostituisce.
- `specs/15-mcp-scritture-gruppi/spec.md`, chiusa: una nota sotto "Tetto di scritture per
  sessione" rimanda a questo ADR, che supera la frase sui task e la parte di 15-C15 e 15-C11
  che li riguarda. I criteri non si riscrivono: i test che li citano cambiano con la spec 18.
- `CLAUDE.md`: nessuna regola non negoziabile cambia. La descrizione di `writes.py` nella
  tabella dei moduli non nomina l'esclusione dei task e resta com'è.
- Codice: il gruppo `tasks` conta nel tetto; le descrizioni di `create_task`, `edit_task` e
  `delete_task` nominano il limite; l'errore `write_limit_reached` vale anche per loro.
- Chi usa oggi i soli task: oltre 20 scritture dei task in una sessione il server risponde
  `write_limit_reached`; chi ne fa di più alza `--max-writes`. La guida e le note di rilascio
  lo dicono.
- Diventa più facile: spiegare il tetto (una regola per tutte le scritture) e ricostruire
  quante scritture ha fatto una sessione. Diventa più difficile: creare molti task in una
  sola sessione senza toccare la configurazione.
