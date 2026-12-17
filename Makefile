.PHONY: test smoke e2e run web worker up down logs

test:    ## alle Unit-Tests
	python -m unittest discover -s tests -v

smoke:   ## API-Smoke-Test
	python tests/smoke_webapp.py

e2e:     ## kompletter Kern-Loop
	python tests/test_e2e.py -v

run:     ## Webapp lokal starten
	python -m notenmanager.webapp

up:      ## Docker starten
	docker compose up -d --build

down:    ## Docker stoppen
	docker compose down

logs:    ## Container-Logs
	docker logs -f notenmanager
