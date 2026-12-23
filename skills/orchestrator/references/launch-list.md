# Launch list (before the first production deploy)

Walk it with the user, one item at a time, in plain words. For each, record in `.sdlc/launch.md` one line: `- [x] <item> — done: <how you know>` or `- [x] <item> — waived: <their reason>`. You can check some yourself (a backup exists, a restore ran); the rest is the user's word.

1. **Two-step sign-in on the accounts that can change or delete the product:** the code host, the hosting provider, the domain registrar, and the email account those reset to.
2. **A spending cap or a billing alert** on every paid service the product calls (hosting, database, email, AI).
3. **Backups of the data, and one restore tried.** A backup nobody has restored from is not known to work.
4. **An alert when the site is down** that reaches a person: an uptime check on the main page and on one page that reads the database.
5. **Secrets are only in the host's secret store**, not in the code or in chat; the keys used while building are replaced with production ones.
6. **Sign-up can't be abused:** a rate limit or a check on the forms anyone can post to, and on anything that sends email or costs money per call.
7. **A privacy page and terms** that say what is collected and who to contact. The plugin lists this; it doesn't judge the text.
8. **A way back:** how to return to the last working version, tried once.
