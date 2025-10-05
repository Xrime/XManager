# XManager

It is a desktop password manager and secret note application built with Python and Kivy. It works locally, so data is not stored online — meaning it cannot be seen or hacked unless the hacker has your password. This makes it safer than online password managers. Everything you save in the app is encrypted, so nobody can unlock it, not even me.


##Installation
Download the app from the release section — only the .exe file is available for now. I’ll create the APK version soon.


## Features

- Vault password-protected account (bcrypt hashed)
- AES/Fernet encryption for every stored credential
- XLink encrypted secret-note storage with clipboard-safe viewing
- Auto-lock after 5 minutes of inactivity

## Security Notes

- Vault password hashes use `bcrypt` with automatic salts.
- Credentials are encrypted via `cryptography.Fernet` before being persisted in SQLite.
- The Fernet key is stored in `vault.key`. Set the `PASSWORD_MANAGER_KEY` environment variable if you prefer managing the key yourself.
- Exports keep passwords encrypted; the vault password is still required to decrypt.

## Roadmap

- launch on andriod 
- Touch/Face ID bridge for supported hardware
- Cross-device sync via cloud storage
- Browser extension for auto-fill
