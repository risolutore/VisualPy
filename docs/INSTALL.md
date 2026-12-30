# Install VisualPy Studio

*[Versione italiana](INSTALLAZIONE.md)*

VisualPy is free and open source. **It has no digital signature**, because certificates cost money, so your operating system shows a warning the first time you install it. The warning means that the publisher is not verified. It does not mean that a virus was found.

Download VisualPy **only** from the [official releases page](https://github.com/risolutore/VisualPy/releases). If you got it from another site, do not open it.

## Windows 10 and 11 (64-bit)

You do not need to install Python, because it is included. You do not need an administrator password either.

1. Download the `VisualPy-…-windows-x64-setup.exe` file. If the browser blocks it, open the list of downloads, choose to **keep** the file, and confirm.
2. Open the file. If the blue **"Windows protected your PC"** window appears, select **More info**, then **Run anyway**.
3. Follow the installer, then open **VisualPy Studio** from the Start menu.

### If Windows does not show "Run anyway"

Some Windows 11 PCs have **Smart App Control** turned on. It blocks unsigned programs and allows no exception for a single app. To check, open **Windows Security → App & browser control → Smart App Control**.

To use VisualPy you would have to turn it off, which removes a protection from the **whole** computer, not only for VisualPy. Depending on your Windows version, you may not be able to turn it on again without reinstalling the system. If you are not sure, leave it on and use VisualPy on another computer. See [Microsoft's FAQ](https://support.microsoft.com/windows/security/threat-malware-protection/smart-app-control-frequently-asked-questions).

On a school or work computer, the block may come from the administrator. Ask the people who manage it.

### Check that the file is intact (optional)

`SHA256SUMS.txt` is next to the installer. Open PowerShell in your downloads folder and run:

```powershell
Get-FileHash .\VisualPy-*-setup.exe -Algorithm SHA256
```

The code must match the one in `SHA256SUMS.txt`. If it does not, delete the file and download it again.

### Build an executable from your projects

The first build downloads a C compiler by itself if the computer has no suitable one. It needs Internet access and can take a few minutes. The programs you create are not signed either, so the people who receive them will see the same warnings.

### Update and uninstall

- **Update:** close VisualPy and open the new installer. Your projects and settings are kept. Python packages that you added to VisualPy by hand must be installed again.
- **Uninstall:** **Settings → Apps → Installed apps → VisualPy Studio → Uninstall**. Your projects are not touched.

### If VisualPy does not open

Open an [issue](https://github.com/risolutore/VisualPy/issues) and copy the last lines of `%LOCALAPPDATA%\VisualPy\logs\studio.log`.

## macOS 13 or later

Choose the file for your Mac. To find out, open **Apple menu → About This Mac**: "Chip Apple" needs `arm64`, and "Processor Intel" needs `x86_64`.

1. Download `VisualPy-…-macos-….dmg`, open it, and drag **VisualPy** to the **Applications** folder.
2. Open VisualPy from the Applications folder. macOS says that it cannot verify it. Choose **Done**, not "Move to Trash".
3. Open **System Settings → Privacy & Security**, scroll to **Security**, and select **Open Anyway**. The button stays for about an hour after your attempt.
4. Confirm with **Open** and enter your Mac password. From the next time, VisualPy opens normally.

These are the steps that [Apple](https://support.apple.com/guide/mac-help/open-a-mac-app-from-an-unidentified-developer-mh40616/mac) describes. On a school or work Mac, the administrator may block them.

To build executables you need Apple's free tools. Open Terminal and run `xcode-select --install`.

To uninstall, move VisualPy from Applications to the Trash. If the app does not open, attach `~/Library/Logs/VisualPy/studio.log` to your issue.

## Linux (x86_64)

VisualPy is an AppImage file: you do not install it, you just open it. Linux shows no signature warning, but you must allow the file to run.

1. Download `VisualPy-…-linux-x86_64.AppImage`.
2. Right-click the file, open **Properties**, and allow it to run as a program. Or, in a terminal:

   ```bash
   chmod +x VisualPy-*.AppImage
   ./VisualPy-*.AppImage
   ```

**If it does not open**, start it from a terminal to see why:

- If it mentions **FUSE**, use `./VisualPy-*.AppImage --appimage-extract-and-run`.
- If it mentions the **xcb** plugin, install the missing library. On Ubuntu and Debian: `sudo apt install libxcb-cursor0`.

To build executables you need nothing else: if there is no C compiler, the first build downloads one by itself. To uninstall, delete the file.
