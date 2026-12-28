# SPDX-License-Identifier: MIT
PYTHON := .venv/bin/python
IMAGE := firmware/images/tlc_switch-1.1.3-ec57f81b.bin
BAUD ?= 460800

.PHONY: help setup verify test lint firmware flash rebuild
.DEFAULT_GOAL := help

help: ## list the commands
	@grep -E '^[a-z]+:.*##' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "%-10s %s\n", $$1, $$2}'

setup: ## create .venv with the exact versions rev A is verified with
	python3 -m venv .venv
	$(PYTHON) -m pip install --quiet -r pcb/requirements.txt -r firmware/requirements.txt -r requirements-dev.txt

verify: ## rebuild the fabrication files in a temporary folder, check and compare them
	$(PYTHON) pcb/verify.py

test: ## unit tests of the scripts
	$(PYTHON) -m pytest -q tests

lint: ## formatting and static checks
	SSL_CERT_FILE="$$($(PYTHON) -m certifi)" .venv/bin/pre-commit run --all-files

firmware: ## download the pinned firmware image and check its SHA-256
	$(PYTHON) firmware/fetch.py

flash: firmware ## flash a board: make flash PORT=/dev/cu.wchusbserial110
	@test -n "$(PORT)" || { echo "usage: make flash PORT=<serial port>"; exit 1; }
	$(PYTHON) -u firmware/uartswire.py "$(PORT)" $(IMAGE) $(BAUD)

rebuild: ## place and route a new board: overwrites pcb/out
	pcb/rebuild.sh
