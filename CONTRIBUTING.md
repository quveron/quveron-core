# Contributing to Quveron

Thank you for your interest. Quveron is at an early prototype stage: test coins only, not production ready.

## Set up

You need Python 3.12 or newer and Git.

```
git clone https://github.com/quveron/quveron-core.git
cd quveron-core
python -m pip install -r requirements.txt
```

## Run the tests

```
python tests.py
```

All tests must pass before you submit a change.

## Submit a change

1. Fork the repository on GitHub and clone your fork.
2. Create a branch: `git checkout -b my-change`
3. Make your change and add tests for new behaviour.
4. Run `python tests.py`.
5. Commit: `git commit -m "Describe your change"`
6. Push: `git push origin my-change`
7. Open a Pull Request and explain what changed and why.

Keep each Pull Request small. Write code, comments and messages in English.

Changes to consensus rules (supply, issuance, validation) should be discussed in an Issue first.

## Never commit secrets

Do not commit wallet files, private keys, recovery phrases or passwords.

## Security issues

Please do not report vulnerabilities in a public Issue. Use "Report a vulnerability" in the Security tab.

## License

By contributing, you agree that your work is released under the MIT License.