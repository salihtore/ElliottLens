.PHONY: test lint verify
test:
	python -m pytest -q -n auto --dist loadfile
lint:
	python -m ruff check .
verify: lint test
