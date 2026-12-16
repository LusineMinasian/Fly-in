MAP ?= maps/easy/01_linear_path.txt

install:
	pip install -r requirements.txt

run:
	python3 -m fly_in $(MAP) --visual

debug:
	python3 -m pdb -m fly_in $(MAP)

clean:
	rm -rf __pycache__ fly_in/__pycache__ tests/__pycache__ \
		.mypy_cache .pytest_cache

lint:
	flake8 .
	mypy . --warn-return-any --warn-unused-ignores \
		--ignore-missing-imports --disallow-untyped-defs \
		--check-untyped-defs

lint-strict:
	flake8 .
	mypy . --strict

test:
	python3 -m pytest -q

.PHONY: install run debug clean lint lint-strict test
