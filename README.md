# Password Manager

A cross-platform desktop password manager built with Python, Kivy, and SQLite. The app delivers a polished touch-friendly interface while keeping stored secrets encrypted at rest.



## Features

- Vault password-protected account (bcrypt hashed)
- AES/Fernet encryption for every stored credential
- Add/search/view/delete credentials
- XLink encrypted secret-note storage with clipboard-safe viewing
- Spacious sidebar dashboard with quick tools and settings access
- Copy usernames or decrypted passwords straight to the clipboard
- Strong password generator with custom rules
- Encrypted JSON export/import
- Auto-lock after 5 minutes of inactivity
- Light and dark UI themes

## Project Structure

```
password manager/
├── main.py                 # Kivy application entry point and UI
├── backend/
│   ├── __init__.py
│   ├── auth.py
│   ├── crypto.py
│   ├── db.py
│   └── password_gen.py
├── assets/
├── requirements.txt
└── tests/
   ├── __init__.py
   └── test_backend.py
```

## Getting Started

1. Create a virtual environment and install dependencies (Kivy bundles its SDL2/windowing stack via the `kivy[base]` extra):

   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. Run the application:

   ```powershell
   py -3 main.py
   ```

3. On the first launch you will be prompted to define a vault password. The app will generate a key file (`vault.key`) alongside the database (`vault.db`). Keep both files safe.

## Tests

Unit tests focus on the crypto and authentication helpers. Run them with:

```powershell
pytest
```

## Security Notes

- Vault password hashes use `bcrypt` with automatic salts.
- Credentials are encrypted via `cryptography.Fernet` before being persisted in SQLite.
- The Fernet key is stored in `vault.key`. Set the `PASSWORD_MANAGER_KEY` environment variable if you prefer managing the key yourself.
- Exports keep passwords encrypted; the vault password is still required to decrypt.

## Roadmap

- Touch/Face ID bridge for supported hardware
- Cross-device sync via cloud storage
- Browser extension for auto-fill
