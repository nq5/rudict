## rudict - Russian dictionary popup for Anki

- double click any word on the answer side of a card to look it up
- shows the lemma, Wiktionary definitions with example sentences, and morphological info (case, gender, number, tense, aspect, ...) 
- adapts to Anki light and dark themes

### example
![screenshot of the addon in use](example.png)

### how to use

- install from AnkiWeb [here](https://ankiweb.net/shared/info/1227408997)
- or install manually:
  - download the [latest rudict.ankiaddon](https://github.com/nq5/rudict/releases/latest) from the [releases tab](https://github.com/nq5/rudict/releases)
  - in Anki go to Tools > Add-ons > Install from file... and select the .ankiaddon
  - restart Anki

### how to build

| command | what it does |
|---|---|
| make build | zips `__init__.py`, `reviewer.js`, `manifest.json` → `rudict.ankiaddon` |
| make install | unpacks the zip into Anki's addons directory |
| make dev | symlinks the repo directory into Anki's addons directory |
| make clean | removes the .ankiaddon |
