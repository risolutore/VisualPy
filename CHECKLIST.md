# VisualPy: checklist e memoria condivisa

> **Regola:** questo file si aggiorna **a ogni modifica del progetto**, nella stessa sessione in cui avviene.
> Si spunta la voce, si aggiunge una riga al [registro](#registro-delle-modifiche) e si annotano le decisioni prese.
> Le voci aperte sono proposte: si inizia a scrivere codice solo dopo l'approvazione di Vincenzo.

**Ultimo aggiornamento:** 30 dicembre 2026
**Stato:** 87 test su 87 superati e `ruff check` pulito su Windows 11, Python 3.13, PySide6 6.12.1. App impacchettata e compilazione Nuitka provate su Windows. Linux e macOS non sono ancora stati provati.

Legenda: `[x]` fatto · `[ ]` da fare · **P0** blocca il resto · **P1** importante · **P2** miglioria

---

## 1. Decisioni che servono da Vincenzo

- [x] **D1. Editor di codice.** Deciso il 30/12/2026: si procede con Monaco dentro lo Studio PySide6. Dettagli nella [sezione 3](#3-valutazione-delleditor).
- [x] **D2. Git.** Il repository è [risolutore/VisualPy](https://github.com/risolutore/VisualPy) (pubblico). La cartella locale ora è collegata.
- [x] **D5. Pubblicazione.** Approvata il 30/12/2026: i rami `fix/codebase-audit` e `feat/monaco-editor` vanno su GitHub, ciascuno con la propria pull request.
- [x] **D7. Pubblicazione a fine lavoro.** Approvata il 30/12/2026: ogni lavoro completato va su GitHub con la propria pull request, senza chiedere ogni volta. L'unione resta a Vincenzo.
- [x] **D8. Installer.** Approvato il 30/12/2026, in quest'ordine: prima l'installer per Windows, poi i test automatici e i pacchetti per Linux e macOS. Dettagli in [4.5](#45-fase-4-distribuzione).
- [x] **D9. Firma digitale.** Deciso il 30/12/2026: niente firma, perché è a pagamento. Al suo posto, una guida spiega come installare l'app non firmata su ogni sistema.
- [ ] **D3. Rinomina dei controlli.** Quando un controllo cambia nome, l'IDE deve aggiornare da solo il codice Python? Raccomandazione: sì, mostrando prima un'anteprima.
- [ ] **D4. Plugin nelle app generate.** I controlli forniti dai plugin devono funzionare anche nell'eseguibile finale, o solo nell'IDE? Raccomandazione: anche nell'eseguibile.

- [x] **D6. Proprietà della finestra e primi nuovi controlli.** Approvati il 30/12/2026: icona, dimensioni minime, ridimensionabile, posizione iniziale; area di testo, immagine e data. Gli altri componenti chiesti sono in [4.4](#44-fase-3-rad-completo) e restano da approvare.

## 2. Correzioni completate (30 dicembre 2026)

I comportamenti principali sono coperti da `tests/test_regressions.py`; non ogni singola voce ha un test dedicato.

### Perdita di dati
- [x] Chiudere, aprire o creare un progetto chiede se salvare le modifiche; prima andavano perse senza avviso.
- [x] Il titolo mostra `*` anche quando cambia solo il codice, non solo il form.
- [x] "Nuovo progetto" e il primo salvataggio non sovrascrivono più una cartella che contiene già un progetto.
- [x] I file vengono scritti in modo atomico: un'interruzione non lascia file a metà.
- [x] `visualpy.toml` conserva commenti e chiavi aggiuntive se i valori non cambiano, e gestisce virgolette e backslash. Se un valore cambia, il file viene ancora riscritto (vedi 4.2).
- [x] L'inserimento di un evento non cancella più la cronologia di annullamento dell'editor.

### Generazione del codice
- [x] Il doppio clic su un controllo non altera più un file con errori di sintassi: indica la riga da correggere.
- [x] L'import di `on_event` viene aggiunto correttamente anche con import multilinea, commentati, con alias o con `*`.
- [x] L'indentazione della classe viene rispettata e il risultato è sempre ricontrollato.

### Runtime
- [x] Gli eventi dei controlli aggiunti da codice con `add()` vengono collegati, anche se annidati.
- [x] Handler orfani, eventi inesistenti e nomi riservati producono un avviso.
- [x] La cartella dei dati nelle app compilate segue la documentazione Nuitka. *Verificato con test simulati, non con un eseguibile reale.*
- [x] `Spacer` conserva la propria dimensione.

### Designer e inspector
- [x] Il collegamento di un evento si può annullare.
- [x] I campi numerici confermano il valore a fine digitazione e non a ogni tasto.
- [x] Le righe delle tabelle si modificano come `a, b; c, d` e restano una lista.
- [x] Un controllo trascinato accanto a una scheda finisce dentro la scheda invece di sparire.
- [x] Tab e Shift+Tab indentano e deindentano la selezione; prima Tab la cancellava.
- [x] I colori del form sul canvas non dipendono più dal tema dello Studio: con lo Studio scuro le etichette erano illeggibili e l'anteprima scura non aveva effetto sui controlli.
- [x] I campi dell'Ispettore si restringono con il pannello invece di essere tagliati (segnalato da Vincenzo). Il valore completo dei menu a tendina è nel suggerimento al passaggio del mouse.
- [x] I campi numerici dell'Ispettore mostrano le frecce su e giù, con tema scuro e chiaro (segnalato da Vincenzo).

### Esecuzione, compilazione, plugin, AI
- [x] Accenti e simboli sono corretti nella console anche su Windows.
- [x] Se il processo non parte, la console lo segnala e i pulsanti tornano attivi.
- [x] Se il salvataggio fallisce, l'app non viene avviata con il codice vecchio.
- [x] Chiudere la finestra di compilazione durante una build chiede conferma e ferma il processo. *Senza test dedicato.*
- [x] Un progetto non valido all'avvio mostra l'errore e non blocca l'IDE.
- [x] I controlli dei plugin si vedono nel canvas; disattivando un plugin spariscono pannelli e comandi.
- [x] I widget distrutti non ricevono più il cambio di lingua (causava eccezioni).
- [x] Il modello Anthropic predefinito, ritirato, è stato sostituito; una richiesta lenta non può più causare un crash in chiusura. *Nessuna chiamata reale ai provider: servono le tue chiavi.*

## 3. Valutazione dell'editor

**Raccomandazione: restare su PySide6 e integrare Monaco, l'editor di VS Code, al posto dell'editor scritto a mano.** Non riscrivere in Rust/Tauri adesso.

Il valore di VisualPy è il designer visuale, e il canvas mostra controlli Qt **veri**: ciò che si disegna è ciò che l'app mostrerà. Con Tauri l'interfaccia è una pagina web, quindi il canvas andrebbe riscritto come imitazione dei controlli Qt e Python diventerebbe un processo separato da gestire. È la parte più costosa del progetto, e non migliorerebbe le app generate.

| Opzione | Vantaggi | Limiti | Giudizio |
|---|---|---|---|
| **Monaco in QtWebEngine** | Esperienza VS Code, multi-cursore, minimappa; QtWebEngine è già installato con PySide6 | Aggiunge Chromium al peso dell'IDE (non alle app generate); serve un ponte JavaScript | **Consigliata** |
| [pyside6-scintilla](https://pypi.org/project/pyside6-scintilla) | Nativo e leggero, licenza MIT | Progetto giovane; aspetto meno moderno; Linux solo x86_64 | Riserva |
| [QScintilla](https://riverbankcomputing.com/software/qscintilla/intro) | Maturo | GPL o commerciale e solo PyQt: incompatibile con le scelte attuali | Scartata |
| [Eclipse Theia](https://theia-ide.org/docs/faq) | IDE completo e aperto | Applicazione TypeScript: il designer andrebbe rifatto | Scartata per ora |
| [Estensione VS Code](https://code.visualstudio.com/api/extension-guides/custom-editors) | Raggiunge chi usa già VS Code | Gli editor personalizzati sono pagine web, niente widget Qt vivi | Possibile in futuro |
| Rust + [Tauri](https://v2.tauri.app/develop/sidecar) | Guscio leggero e moderno | Riscrittura quasi totale; Python come processo esterno; nessuna soluzione trovata per ospitare widget Qt | Sconsigliata ora |

L'intelligenza del linguaggio (completamento, errori, vai a definizione) verrebbe da strumenti esistenti tramite LSP: [basedpyright](https://github.com/DetachHead/basedpyright) e il [server di Ruff](https://docs.astral.sh/ruff/editors).

### Risultati del prototipo (30 dicembre 2026, Windows 11)

| Misura | Editor classico | Monaco |
|---|---|---|
| Apertura dello Studio | 0,84 s | 0,84 s |
| Prima apertura del codice | 0,03 s | 0,86 s |
| Memoria con il codice aperto | 77 MB | circa 340 MB (Studio 256 + Chromium 88) |
| Modifica in un file da 10.000 righe | non misurata | 28 ms |

- Versione 0.58.0, licenza MIT, 5 MB inclusi nel progetto; funziona senza rete.
- Chromium parte solo quando si apre il codice: chi usa solo il designer non ne paga il costo.
- Se Monaco si blocca o non si carica, lo Studio torna da solo all'editor classico senza perdere il codice.
- L'editor classico resta disponibile con `visualpy-studio --editor classic`.

*Ancora da provare:* Linux e macOS, tastiere con accenti composti, lettori di schermo, eventuale sfarfallio della finestra alla prima apertura del codice. Il pacchetto [monaco-qt](https://pypi.org/project/monaco-qt) espone poche funzioni e la sua licenza non è stata trovata: meglio un ponte proprio.

## 4. Roadmap

### 4.1 Fase 0: fondamenta
- [x] **P0** Repository git collegato a GitHub. Il lavoro precedente alle correzioni è in un commit separato.
- [ ] **P0** CI su Windows, Linux e macOS con test e Ruff.
- [ ] **P0** Compilazione Nuitka reale dell'esempio su ognuno dei tre sistemi. Windows fatto il 30/12/2026: 114 secondi compreso il download del compilatore, 78 MB, senza Visual Studio. Mancano Linux e macOS. Non esiste compilazione incrociata: ogni sistema produce il proprio eseguibile.
- [ ] **P1** Formattazione uniforme (`ruff format`): 7 file da allineare, in un commit separato.
- [ ] **P1** Controllo dei tipi in CI.

### 4.2 Fase 1: affidabilità
- [ ] **P0** Rinominare un controllo o la classe aggiorna anche il codice Python (dipende da D3). Oggi gli eventi restano scollegati e il runtime avvisa soltanto.
- [ ] **P1** Rilevare i file modificati da un altro programma prima di sovrascriverli.
- [ ] **P1** Conservare i commenti di `visualpy.toml` anche quando un valore cambia.
- [ ] **P1** Chiavi AI nel portachiavi del sistema; oggi sono in chiaro su disco.
- [ ] **P1** Chiedere conferma prima di eseguire plugin trovati nella cartella corrente: oggi partono da soli. Lo Studio installato non li carica più; resta da decidere per l'avvio dal codice sorgente.
- [x] **P1** Immagini e icona indicate in un form, e cartella `assets_dir`, devono stare dentro il progetto: aprire un progetto altrui non può più leggere file esterni o contattare percorsi di rete. Dal codice Python si può usare qualsiasi file.
- [ ] **P1** Stesso controllo per `entry_script` e `main_form` in `visualpy.toml`.
- [x] **P1** Avvio e compilazione quando lo Studio stesso è un eseguibile (Windows): usano il Python incluso.
- [ ] **P2** Verificare i modelli predefiniti di Gemini e OpenAI.

### 4.3 Fase 2: editor moderno (dipende da D1)
- [x] **P1** Interfaccia comune dell'editor (`editor/base.py`), così il componente è sostituibile.
- [x] **P1** Prototipo Monaco con misure di avvio e memoria.
- [ ] **P1** Prova d'uso di Vincenzo e conferma di Monaco come editor predefinito.
- [ ] **P1** Completamento ed errori tramite LSP. Da provare: il file `.pyi` accanto a `main.py` potrebbe non aiutare dentro `main.py` stesso; alternativa, una classe base generata.
- [ ] **P2** Menu di Monaco in italiano; oggi sono in inglese.
- [ ] **P2** Decidere se tenere l'editor classico come riserva. Colora male `#` nelle stringhe e le triple virgolette.

### 4.4 Fase 3: RAD completo
- [ ] **P1** Più finestre per progetto, finestre di dialogo e menu.
- [ ] **P1** Debugger con punti di interruzione.
- [ ] **P1** Controlli dei plugin anche nelle app generate (dipende da D4).
- [x] **P1** Proprietà della finestra: icona, dimensioni minime, ridimensionabile, posizione iniziale (sistema, centro, X/Y). Da codice: `self.icon`, `self.resizable`.
- [x] **P1** Nuovi controlli `TextArea` (area di testo), `Image` (immagine) e `DatePicker` (data).
- [x] **P2** Nomi delle proprietà dei controlli tradotti nell'Ispettore; prima erano solo in inglese.
- [ ] **P2** Altre proprietà della finestra: avvio a schermo intero o massimizzata, sempre in primo piano, pulsanti riduci e ingrandisci, dimensioni massime.

**Componenti richiesti da Vincenzo (30/12/2026), da aggiungere un po' alla volta**

| Componente | Oggi | Manca |
|---|---|---|
| Pannelli e contenitori | `Panel`, `Column`, `Row`, `Card`, `Tabs` | [ ] Area scorrevole, divisore ridimensionabile, sezione richiudibile |
| Messaggi | Da codice: `self.alert`, `self.confirm`, `self.ask_text` | [ ] Avviso ed errore con icona propria, pulsanti personalizzati |
| Scelta di file | Da codice: `self.pick_open_file`, `self.pick_save_file`, `self.pick_folder` | [ ] Controllo da trascinare con campo e pulsante "Sfoglia"; scelta di più file |
| Scelta del colore | Niente | [ ] Finestra `self.pick_color` e controllo da trascinare |
| Immagini | `Image` | [ ] Galleria, GIF animate, ritaglio e rotazione |
| Database | Niente | [ ] Connessione (si può partire da SQLite, già incluso in Python), tabella collegata ai dati, navigazione dei record. Serve prima una proposta di progetto |
| Altro | Niente | [ ] Albero, menu, barra degli strumenti, barra di stato, ora, scelta esclusiva, grafici |

- [ ] **P2** Copia, incolla e selezione multipla nel designer.
- [ ] **P2** Editor dedicato per liste e tabelle: oggi un valore non può contenere virgole.

### 4.5 Fase 4: distribuzione
- [x] **P0** Installer dell'IDE per Windows (`installer/windows/`), costruito e provato da GitHub Actions a ogni pull request.
- [ ] **P0** Pacchetti dell'IDE per Linux e macOS, con le rispettive istruzioni in `docs/`.
- [ ] **P0** Prima versione pubblica nella pagina Releases di GitHub. Finché manca, il collegamento nelle guide porta a una pagina vuota.
- [ ] **P1** Installer anche per le app generate.
- [ ] **P1** Aggiungere pacchetti Python ai progetti dallo Studio installato. Oggi serve `visualpy-runtime\python.exe -m pip install …` e un aggiornamento li cancella.

**Come è fatto l'installer per Windows.** Lo Studio non viene compilato: l'installer contiene un Python completo con Qt, Nuitka e lo Studio, e `VisualPy.exe` è un piccolo avviatore in C. Così F5 e la compilazione usano lo stesso Python, senza codice speciale. Si installa per il singolo utente, senza password di amministratore. Il compilatore C (Zig, circa 100 MB) non è incluso: Nuitka lo scarica alla prima compilazione se non trova Visual Studio.

**Limiti noti:** su Windows 11 con Controllo intelligente delle app attivo, i programmi senza firma sono bloccati senza eccezioni, comprese le app generate. Nuitka è distribuito con licenza AGPL v3 e un'eccezione per i programmi compilati: chi usa VisualPy può scegliere qualsiasi licenza per le proprie app.
- [ ] **P2** Icona dell'app su macOS.
- [ ] **P2** Documentazione, guida per chi contribuisce, pubblicazione su PyPI.

### 4.6 Rifiniture
- [ ] **P2** `--theme light` non seleziona la voce corrispondente nel menu.
- [ ] **P2** L'inspector viene ricostruito a ogni modifica: aggiornare solo i campi cambiati.
- [ ] **P2** `ListBox` emette `select` anche quando si sostituiscono gli elementi da codice.

## 5. Metodo di lavoro

**Rami:** `main` sempre funzionante; un ramo breve per ogni voce (`fix/…`, `feat/…`), unito solo con CI verde.

**Test:** ogni difetto corretto riceve prima un test che fallisce. Runtime e modello con test unitari, IDE con `pytest-qt` senza schermo, eseguibili con una build reale per sistema prima di ogni rilascio.

```bash
uv run pytest
uv run ruff check .
```

**Colli di bottiglia**
1. Compilazione Nuitka: lenta, serve un compilatore C, e va fatta su ogni sistema operativo.
2. Sincronia tra designer e codice Python: è il punto più delicato di un RAD.
3. Peso di Qt negli eseguibili, da misurare con le prime build.
4. Senza firma e notarizzazione (D9) gli utenti vedono avvisi di sicurezza, soprattutto su macOS.

## Registro delle modifiche

| Data | Modifica | Verifica |
|---|---|---|
| 30/12/2026 | Analisi del codice, correzioni della sezione 2, 28 nuovi casi di test, valutazione dell'editor, creazione di questo documento | 42 test superati, Ruff pulito, Studio ed esempio avviati senza schermo su Windows |
| 30/12/2026 | Colori del form sul canvas indipendenti dal tema dello Studio | 44 test superati, schermate confrontate con Studio chiaro e scuro |
| 30/12/2026 | Collegamento a GitHub, prototipo di Monaco con ritorno automatico all'editor classico, opzione `--editor` | 50 test superati, Ruff pulito, misure e schermata prese dallo Studio reale su Windows |
| 30/12/2026 | Campi dell'Ispettore adattabili alla larghezza; Monaco portato su `main` (la PR 2 era stata unita al ramo delle correzioni) | 54 test superati; il nuovo test fallisce senza la correzione |
| 30/12/2026 | Proprietà della finestra (icona, dimensioni minime, ridimensionabile, posizione iniziale); controlli `TextArea`, `Image`, `DatePicker`; etichette delle proprietà tradotte; il campo in modifica viene applicato anche con F5 e Ctrl+S; roadmap dei componenti richiesti | 73 test superati, Ruff pulito, schermate dello Studio, finestra reale provata su Windows (centratura e blocco del ridimensionamento). Non provati: Linux, macOS, eseguibile compilato |
| 30/12/2026 | Percorsi di immagini, icona e `assets_dir` limitati alla cartella del progetto, dopo una revisione di sicurezza automatica | 81 test superati, Ruff pulito |
| 30/12/2026 | Frecce visibili nei campi numerici dell'Ispettore | 83 test superati; il nuovo test fallisce senza la correzione |
| 30/12/2026 | Installer per Windows, icona dell'app, guide per installare l'app non firmata, avviso del download del compilatore | 87 test superati, Ruff pulito; app impacchettata aperta, esempio eseguito e compilato su Windows senza uv, Python o compilatore nel percorso |
