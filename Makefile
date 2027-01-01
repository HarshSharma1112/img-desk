.PHONY: setup up down migrate logs health test check mcp-smoke
setup:
	python3 scripts/setup.py
up:
	docker compose up -d --build
down:
	docker compose down
migrate:
	docker compose exec -T backend python manage.py migrate
logs:
	docker compose logs --tail=100
health:
	curl --retry 8 --retry-all-errors --retry-delay 1 -fsS http://127.0.0.1:8000/api/health/
test:
	docker compose exec -T backend pytest
	docker compose exec -T frontend npm test
check: test
	docker compose exec -T backend ruff check .
	docker compose exec -T backend ruff format --check .
	docker compose exec -T backend python manage.py check
	docker compose exec -T backend python manage.py makemigrations --check --dry-run
	docker compose exec -T frontend npm run lint
	docker compose exec -T frontend npm run format:check
	docker compose exec -T frontend npm run build
mcp-smoke:
	docker compose exec -T backend sh /experiments/smoke.sh
