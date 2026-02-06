install:
	pip install -r requirements.txt

api:
	python src/api.py

test:
	pytest tests/ -v

lint:
	flake8 src/ tests/
	isort --check-only src/ tests/

format:
	black src/ tests/
	isort src/ tests/

docker:
	docker-compose -f docker/docker-compose.yml up --build

clean:
	rm -rf uploads/* outputs/* data/*.db
	touch uploads/.gitkeep outputs/.gitkeep

.PHONY: install api test lint format docker clean
