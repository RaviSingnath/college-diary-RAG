.PHONY: help install test validate check-config

help:
	@echo "make install       install the project and its test tools"
	@echo "make test          run all tests"
	@echo "make validate      check the docs in corpus/ against the front matter rules"
	@echo "make check-config  check that your .env settings are complete and valid"

install:
	python3 -m pip install -e ".[dev]"

test:
	python3 -m pytest -q

validate:
	python3 -m app.ingestion.front_matter corpus/

check-config:
	python3 -m app.core.config
