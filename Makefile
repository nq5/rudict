ADDON    := rudict
DIST     := $(ADDON).ankiaddon
SOURCES  := __init__.py reviewer.js manifest.json
ANKI_DIR := $(HOME)/.local/share/Anki2/addons21

.PHONY: build install dev clean

# ── package ────────────────────────────────────────────────────────────────────

build: $(DIST)

$(DIST): $(SOURCES)
	zip -j $@ $^
	@echo "built $(DIST)  ($$(du -sh $@ | cut -f1))"

# ── install ────────────────────────────────────────────────────────────────────

install: $(DIST)
	mkdir -p $(ANKI_DIR)/$(ADDON)
	unzip -o $(DIST) -d $(ANKI_DIR)/$(ADDON)
	@echo "installed → $(ANKI_DIR)/$(ADDON)"

dev:
	ln -sfn $(CURDIR) $(ANKI_DIR)/$(ADDON)
	@echo "linked $(ANKI_DIR)/$(ADDON) → $(CURDIR)"

# ── tidy ───────────────────────────────────────────────────────────────────────

clean:
	rm -f $(DIST)
