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

## Linux e macOS

I pacchetti non sono ancora disponibili. Per ora si può [avviare VisualPy dal codice sorgente](../README.md#quick-start-development).
