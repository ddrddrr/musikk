.PHONY: help setup-tools setup-ffmpeg setup-shaka check-tools check-ffmpeg check-shaka clean-tools run-local-docker run-local-docker-down run-local-docker-reset run-local-docker-seed run-local-docker-clear run-local-dev run-local-dev-down run-local-dev-seed run-local-dev-clear diagrams diagram render-diagrams screenshots charts text text-full

UNAME := $(shell uname -s)
ARCH := $(shell uname -m)

LOCAL_BINARY_DIR_PREFIX := .tools
SHAKA_VERSION := v3.4.2

DIAGRAMS_DIR := $(abspath text/diagrams)
PLANTUML ?= plantuml
RSVG_CONVERT ?= rsvg-convert

ifeq ($(UNAME),Darwin)
  FFMPEG_SCRIPT := src/backend/setup/build-ffmpeg-macos.sh
else
  FFMPEG_SCRIPT := src/backend/setup/build-ffmpeg-linux.sh
endif

ifeq ($(UNAME)-$(ARCH),Darwin-arm64)
  SHAKA_BINARY := packager-osx-arm64
else ifeq ($(UNAME)-$(ARCH),Darwin-x86_64)
  SHAKA_BINARY := packager-osx-x64
else ifeq ($(UNAME)-$(ARCH),Linux-x86_64)
  SHAKA_BINARY := packager-linux-x64
else ifeq ($(UNAME)-$(ARCH),Linux-aarch64)
  SHAKA_BINARY := packager-linux-arm64
endif

SHAKA_URL := https://github.com/shaka-project/shaka-packager/releases/download/$(SHAKA_VERSION)/$(SHAKA_BINARY)

# the same defaults as in the Django settings, so the check targets test the binaries that Django uses
FFMPEG_BIN ?= $(LOCAL_BINARY_DIR_PREFIX)/bin/ffmpeg
FFPROBE_BIN ?= $(LOCAL_BINARY_DIR_PREFIX)/bin/ffprobe
SHAKA_PACKAGER_BIN ?= $(LOCAL_BINARY_DIR_PREFIX)/bin/packager

DOCKER_COMPOSE := docker compose --env-file .env.prod -f docker-compose-prod.yml

.DEFAULT_GOAL := help

help: ## Show this list of commands
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z0-9_-]+:.*## / {printf "  %-24s %s\n", $$1, $$2}' $(MAKEFILE_LIST)
	@echo
	@echo 'The seed commands pass ARGS on to initmodels, e.g. make run-local-dev-seed ARGS="--skip-audio"'

setup-tools: setup-ffmpeg setup-shaka ## Install ffmpeg and shaka-packager into .tools

setup-ffmpeg: ## Build ffmpeg into .tools
	@if [ -x "$(LOCAL_BINARY_DIR_PREFIX)/bin/ffmpeg" ]; then \
		echo "ffmpeg already installed at $(LOCAL_BINARY_DIR_PREFIX)/bin/ffmpeg, run 'make clean-tools' to rebuild"; \
		exit 0; \
	fi; \
	if command -v ffmpeg >/dev/null 2>&1; then \
		echo "note: system ffmpeg found at $$(command -v ffmpeg);"; \
		echo "to use the system one instead, point FFMPEG_BIN/FFPROBE_BIN at it in .env."; \
	fi; \
	bash $(FFMPEG_SCRIPT)

setup-shaka: ## Download shaka-packager into .tools
	@set -e; \
	if [ -x "$(LOCAL_BINARY_DIR_PREFIX)/bin/packager" ]; then \
		echo "shaka-packager already installed at $(LOCAL_BINARY_DIR_PREFIX)/bin/packager, run 'make clean-tools' to rebuild"; \
		exit 0; \
	fi; \
	if [ -z "$(SHAKA_BINARY)" ]; then \
		echo "shaka-packager has no binary for $(UNAME) $(ARCH)"; \
		exit 1; \
	fi; \
	if command -v packager >/dev/null 2>&1; then \
		echo "note: system packager found at $$(command -v packager); "; \
		echo "to use the system one instead, point SHAKA_PACKAGER_BIN at it in .env."; \
	fi; \
	mkdir -p $(LOCAL_BINARY_DIR_PREFIX)/bin; \
	download=$$(mktemp "$(LOCAL_BINARY_DIR_PREFIX)/bin/packager.XXXXXX"); \
	curl -fsSL "$(SHAKA_URL)" -o "$$download" || { rm -f "$$download"; exit 1; }; \
	chmod +x "$$download"; \
	mv "$$download" $(LOCAL_BINARY_DIR_PREFIX)/bin/packager; \
	echo "shaka-packager $(SHAKA_VERSION) installed to $(LOCAL_BINARY_DIR_PREFIX)/bin/packager"

check-tools: check-ffmpeg check-shaka ## Print the ffmpeg and shaka-packager versions

check-ffmpeg: ## Print the ffmpeg and ffprobe versions
	@"$(FFMPEG_BIN)" -version | head -1
	@"$(FFPROBE_BIN)" -version | head -1

check-shaka: ## Print the shaka-packager version
	@"$(SHAKA_PACKAGER_BIN)" --version

clean-tools: ## Delete the ffmpeg and shaka-packager binaries in .tools
	rm -rf $(LOCAL_BINARY_DIR_PREFIX)

run-local-docker: ## Build and start the whole app in Docker
	$(DOCKER_COMPOSE) up --build

run-local-docker-down: ## Stop the whole app in Docker
	$(DOCKER_COMPOSE) down

run-local-docker-reset: ## Stop the whole app in Docker and delete its database and files
	$(DOCKER_COMPOSE) down -v

run-local-docker-seed: ## Fill the Docker database with sample data
	$(DOCKER_COMPOSE) exec server python manage.py initmodels $(ARGS)

run-local-docker-clear: ## Delete the sample data from the Docker database
	$(DOCKER_COMPOSE) exec server python manage.py clearmodels

# needs the variables from .env in the shell, for example through direnv.
# Celery tasks run inside the backend process in dev mode, so no worker is started.
# The servers run in the background of one shell, where they may ignore Ctrl+C,
# so the trap stops the whole process group
run-local-dev: ## Start Postgres and Redis in Docker, install the packages, run the backend and frontend locally
	docker compose -f docker-compose-local.yml up -d
	uv sync --directory src/backend/musikk
	npm --prefix src/frontend/musikk install
	@tries=0; \
	until docker compose -f docker-compose-local.yml exec -T database sh -c 'pg_isready -q -h localhost -U "$$POSTGRES_USER"'; do \
		tries=$$((tries + 1)); \
		if [ $$tries -ge 30 ]; then \
			echo "Postgres did not start within 30 seconds"; \
			exit 1; \
		fi; \
		echo "Waiting for postgres..."; \
		sleep 1; \
	done
	uv run --directory src/backend/musikk python manage.py migrate
	@trap 'trap - INT TERM; kill 0' INT TERM; \
	uv run --directory src/backend/musikk python manage.py runserver $${DJANGO_PORT:-8005} & \
	npm --prefix src/frontend/musikk run dev & \
	wait

run-local-dev-down: ## Stop Postgres and Redis of the dev mode
	docker compose -f docker-compose-local.yml down

run-local-dev-seed: ## Fill the local database with sample data
	uv run --directory src/backend/musikk python manage.py initmodels $(ARGS)

run-local-dev-clear: ## Delete the sample data from the local database
	uv run --directory src/backend/musikk python manage.py clearmodels

# Each specification/<path>.puml renders to text/diagrams/<path>.png and .pdf.
# The thesis embeds the PDFs. PlantUML cannot write PDF without extra libraries,
# so it writes SVGs to a temporary folder and rsvg-convert turns them into PDFs.
# The PNGs are for previews.
diagrams: ## Render the PlantUML diagrams into text/diagrams as PNG and PDF
	@for dir in $$(find specification -name '*.puml' ! -name _style.puml -exec dirname {} \; | sort -u); do \
		$(MAKE) --no-print-directory render-diagrams SOURCES="$$dir/*.puml" OUT="$(DIAGRAMS_DIR)/$${dir#specification/}" || exit 1; \
	done

diagram: ## Render one diagram, e.g. make diagram SRC=specification/behavior/playback_sync.puml
	@case "$(SRC)" in specification/*.puml) ;; *) echo "usage: make diagram SRC=specification/<path>.puml"; exit 1;; esac
	@$(MAKE) --no-print-directory render-diagrams SOURCES="$(SRC)" OUT="$(DIAGRAMS_DIR)/$(patsubst specification/%,%,$(patsubst %/,%,$(dir $(SRC))))"

render-diagrams:
	@command -v $(RSVG_CONVERT) >/dev/null 2>&1 || { echo "rsvg-convert not found, install it with 'brew install librsvg'"; exit 1; }
	mkdir -p "$(OUT)"
	$(PLANTUML) -tpng --output-dir "$(OUT)" $(SOURCES)
	tmp=$$(mktemp -d "$${TMPDIR:-/tmp}/diagrams.XXXXXX") || exit 1; trap 'rm -rf "$$tmp"' EXIT; \
	$(PLANTUML) -tsvg --output-dir "$$tmp" $(SOURCES) && \
	for svg in "$$tmp"/*.svg; do \
		$(RSVG_CONVERT) -f pdf -o "$(OUT)/$$(basename "$$svg" .svg).pdf" "$$svg" || exit 1; \
	done

# APP_DIR picks the checkout whose app is shown, e.g. the main checkout with changes that are not committed yet
APP_DIR ?= $(CURDIR)

screenshots: ## Take the chapter 6 screenshots of the app into text/diagrams/design (set APP_DIR for another checkout)
	APP_DIR="$(APP_DIR)" bash text/screenshots/run.sh

# On macOS, biber from TeX Live starts by unpacking its own Apple Silicon copy with "lipo -extract_family".
# Newer Command Line Tools do not have that option, so biber fails before it reads any file.
# In that case the recipe unpacks the copy with "lipo -thin" into text/out, and latexmk uses it.
# The copy is made again when TeX Live updates biber.
text: ## Build the thesis PDF into text/out
	mkdir -p text/out
	@BIBER=biber; \
	if [ "$(UNAME)" = "Darwin" ] && ! biber --version >/dev/null 2>&1; then \
		BIBER="$(CURDIR)/text/out/biber-thin"; \
		SOURCE="$$(command -v biber)"; \
		[ "$$BIBER" -nt "$$SOURCE" ] || lipo -thin $(ARCH) -output "$$BIBER" "$$SOURCE" || exit 1; \
		echo "biber does not start, so the build uses $$BIBER"; \
	fi; \
	cd text && uv run --no-project --python 3.13 -- latexmk -pdf -outdir=out -e "\$$biber='$$BIBER %O %S'" thesis.tex

# graphs.py reads the survey answers from text/music_consumption_survey_results.csv.
# The Agg backend draws without a window, so matplotlib does not start the macOS GUI
charts: ## Draw the survey charts into text/charts
	cd text && MPLBACKEND=Agg uv run --no-project --python 3.13 --with pandas --with matplotlib -- python graphs.py

# The steps run one after another, not as prerequisites, because "make -j" could run prerequisites at the same time
text-full: ## Take the screenshots, render the diagrams and charts, then build the thesis PDF
	$(MAKE) --no-print-directory screenshots
	$(MAKE) --no-print-directory diagrams
	$(MAKE) --no-print-directory charts
	$(MAKE) --no-print-directory text
