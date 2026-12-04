.PHONY: test lint verify
test:
	python -m pytest -q
lint:
	python -m ruff check .
verify: lint test
