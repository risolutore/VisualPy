# Installare VisualPy Studio

*[English version](INSTALL.md)*

VisualPy è gratuito e open source. **Non ha una firma digitale**, perché i certificati sono a pagamento: per questo il sistema operativo mostra un avviso alla prima installazione. L'avviso significa che l'autore non è verificato, non che sia stato trovato un virus.

Scarica VisualPy **solo** dalla [pagina ufficiale delle versioni](https://github.com/risolutore/VisualPy/releases). Se lo hai ricevuto da un altro sito, non aprirlo.

## Windows 10 e 11 (64 bit)

Non serve installare Python: è già incluso. Non serve nemmeno la password di amministratore.

1. Scarica il file `VisualPy-…-windows-x64-setup.exe`. Se il browser lo blocca, apri l'elenco dei download, scegli di **conservare** il file e conferma.
2. Apri il file. Se compare la finestra blu **"PC protetto da Windows"**, fai clic su **Ulteriori informazioni** e poi su **Esegui comunque**.
3. Segui l'installazione e apri **VisualPy Studio** dal menu Start.

### Se Windows non mostra "Esegui comunque"

Su alcuni PC con Windows 11 è attivo **Controllo intelligente delle app**, che blocca i programmi senza firma e non permette eccezioni per una singola app. Puoi verificarlo in **Sicurezza di Windows → Controllo delle app e del browser → Controllo intelligente delle app**.

Per usare VisualPy dovresti disattivarlo, ma così togli una protezione a **tutto** il computer, non solo a VisualPy. Inoltre, a seconda della versione di Windows, potresti non riuscire a riattivarlo senza reinstallare il sistema. Se non sei sicuro, lascialo attivo e usa VisualPy su un altro computer. I dettagli sono nelle [domande frequenti di Microsoft](https://support.microsoft.com/windows/security/threat-malware-protection/smart-app-control-frequently-asked-questions).

Sui computer di scuola o di lavoro il blocco può dipendere dall'amministratore: chiedi a chi li gestisce.

### Controllare che il file sia integro (facoltativo)

Accanto all'installer trovi `SHA256SUMS.txt`. Apri PowerShell nella cartella dei download ed esegui:

```powershell
Get-FileHash .\VisualPy-*-setup.exe -Algorithm SHA256
```

Il codice deve essere uguale a quello scritto in `SHA256SUMS.txt`. Se è diverso, elimina il file e scaricalo di nuovo.

### Creare un eseguibile dai tuoi progetti

La prima compilazione scarica da sola un compilatore C, se il computer non ne ha uno adatto. Serve Internet e può richiedere alcuni minuti. Anche i programmi che crei non sono firmati, quindi chi li riceve vedrà gli stessi avvisi.

### Aggiornare e disinstallare

- **Aggiornare:** chiudi VisualPy e apri il nuovo installer. I tuoi progetti e le impostazioni restano. I pacchetti Python che hai aggiunto a mano dentro VisualPy vanno installati di nuovo.
- **Disinstallare:** **Impostazioni → App → App installate → VisualPy Studio → Disinstalla**. I tuoi progetti non vengono toccati.

### Se VisualPy non si apre

Apri una [segnalazione](https://github.com/risolutore/VisualPy/issues) e copia le ultime righe del file `%LOCALAPPDATA%\VisualPy\logs\studio.log`.

## macOS 13 o successivo

Scegli il file adatto al tuo Mac. Per saperlo apri **menu Apple → Informazioni su questo Mac**: se leggi "Chip Apple" serve `arm64`, se leggi "Processore Intel" serve `x86_64`.

1. Scarica `VisualPy-…-macos-….dmg`, aprilo e trascina **VisualPy** nella cartella **Applicazioni**.
2. Apri VisualPy dalla cartella Applicazioni. macOS dice che non può verificarla: scegli **Fine**, non "Sposta nel Cestino".
3. Apri **Impostazioni di Sistema → Privacy e sicurezza**, scorri fino a **Sicurezza** e fai clic su **Apri comunque**. Il pulsante resta visibile per circa un'ora dopo il tentativo.
4. Conferma con **Apri** e inserisci la password del Mac. Dalla volta successiva VisualPy si apre normalmente.

La procedura è quella descritta da [Apple](https://support.apple.com/guide/mac-help/open-a-mac-app-from-an-unidentified-developer-mh40616/mac). Sui Mac di scuola o di lavoro può essere bloccata dall'amministratore.

Per creare eseguibili servono gli strumenti gratuiti di Apple. Apri il Terminale ed esegui `xcode-select --install`.

Per disinstallare, sposta VisualPy dalle Applicazioni al Cestino. Se l'app non si apre, il file da allegare alla segnalazione è `~/Library/Logs/VisualPy/studio.log`.

## Linux (x86_64)

VisualPy è un file AppImage: non si installa, si apre e basta. Linux non mostra avvisi sulla firma, ma devi permettere al file di essere eseguito.

1. Scarica `VisualPy-…-linux-x86_64.AppImage`.
2. Fai clic destro sul file, apri **Proprietà** e attiva l'esecuzione come programma. Oppure, dal terminale:

   ```bash
   chmod +x VisualPy-*.AppImage
   ./VisualPy-*.AppImage
   ```

**Se non si apre**, avvialo dal terminale per leggere il motivo:

- Se parla di **FUSE**, usa `./VisualPy-*.AppImage --appimage-extract-and-run`.
- Se parla del plugin **xcb**, installa la libreria mancante. Su Ubuntu e Debian: `sudo apt install libxcb-cursor0`.

Per creare eseguibili non serve altro: se manca un compilatore C, la prima compilazione lo scarica da sola. Per disinstallare, elimina il file.
