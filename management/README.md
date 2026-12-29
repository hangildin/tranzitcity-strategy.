# Encrypted management view

This directory is separate from the public customer-facing site. Do not copy private source records, passwords or decrypted snapshots into this repository.

`index.html`, `app.js`, and `style.css` are the public application shell. `keyring.json` contains an RSA public key and a password-encrypted PKCS8 private key. `snapshot.json` contains only an AES-256-GCM encrypted gzip-JSON snapshot, with the random AES key wrapped using RSA-OAEP-SHA256. The private key is encrypted using PBKDF2-HMAC-SHA256 (600000 iterations) plus AES-256-GCM. The owner access code is generated randomly and provided separately; it must not be committed.

Updates require only the public key: run `publish_snapshot.py --input PRIVATE.json --keyring keyring.json --output snapshot.json` in an authorized private environment, then update only the encrypted snapshot using its current GitHub blob SHA. Preserve the existing keyring. Never regenerate the owner's key as part of a daily update.

The site is a read-only synchronized management view, not an online editing backend. Original records remain in their authorized source. Exports do not replace full source-document backups. Git history retains previous encrypted versions. Access is by possession of the personal code, not server-side user authentication. Anyone with that code can decrypt current and archived versions. Protect the GitHub account and code delivery path; this encryption does not defend against an attacker allowed to modify the application's code. A compromised code must be rotated together with the RSA key pair; old versions remain decryptable using the old code.

No third-party scripts, analytics or plaintext browser storage are used. The application clears the view on lock/pagehide and after ten minutes of inactivity. Physical-device testing and an independent security audit are separate acceptance steps.
