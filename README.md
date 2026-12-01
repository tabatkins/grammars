# Tab's Tool Grammars Collection

This repository collects and centralizes the grammar definitions for the various languages I've had to invent across my tools.

Currently features:
* [Bikeshed](https://speced.github.io/bikeshed)

## Repo Organization

The canonical files live in `grammars/*.json`, as tmLanguage-formatted JSON files. They're autoformatted with `tools/fmt_json.py`.

Auto-generated PLIST versions live in `sublime-plist/*.tmLanguage`, auto-created and maintained by `tools/json_to_plist.py`. You *can* run this yourself, but CI will also auto-push changes if you just edit the JSON files.

## Local git hook

To check staged `grammars/*.json` formatting and `sublime-plist/*.tmLanguage` sync automatically before committing, enable the tracked git hooks once per clone:

```sh
git config core.hooksPath .githooks
```
