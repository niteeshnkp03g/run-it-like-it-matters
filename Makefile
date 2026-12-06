.PHONY: up down logs ps test smoke chaos

up:      ## build and start; returns once the container reports healthy
	docker compose up -d --build --wait

down:    ## stop and remove
	docker compose down

logs:
	docker compose logs -f app

ps:
	docker compose ps

test:    ## unit tests, no Docker needed
	python3 -m unittest discover -s tests -t . -v

smoke:   ## hit the running service
	bash scripts/smoke.sh

chaos:   ## kill the container hard, prove it comes back healthy
	bash scripts/chaos.sh
