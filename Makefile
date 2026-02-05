.PHONY: up down build logs test shell db-shell

up:
	docker compose up -d --build

down:
	docker compose down

build:
	docker compose build

logs:
	docker compose logs -f

test:
	docker compose exec app pytest tests/ -v

shell:
	docker compose exec app bash

db-shell:
	docker compose exec db psql -U tile_user -d tile_orders

restart:
	docker compose restart app

clean:
	docker compose down -v
