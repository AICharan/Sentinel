PYTHON ?= python
PIP ?= $(PYTHON) -m pip
BACKEND_DIR := backend
FRONTEND_DIR := frontend

.PHONY: install seed pipeline test dev demo reset mcp

install:
	$(PIP) install -e ./$(BACKEND_DIR)
	cd $(FRONTEND_DIR) && npm install

seed:
	cd $(BACKEND_DIR) && $(PYTHON) -m app.seed

pipeline:
	cd $(BACKEND_DIR) && $(PYTHON) -m app.services.pipeline_runner

test:
	cd $(BACKEND_DIR) && pytest tests

dev:
	$(PYTHON) scripts/dev.py

demo:
	$(MAKE) seed
	$(MAKE) pipeline
	$(MAKE) dev

reset:
	$(PYTHON) scripts/reset_demo.py
	$(MAKE) seed

mcp:
	$(PYTHON) mcp/etl_copilot_mcp.py
