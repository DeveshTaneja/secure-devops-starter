IMAGE ?= secure-devops-starter:local

.PHONY: install lint test audit build run scan helm-lint

install:      ## Create a virtualenv with dev dependencies
	python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt

lint:         ## Ruff lint incl. bandit security rules
	ruff check app tests

test:         ## Unit tests
	pytest -q

audit:        ## Dependency vulnerability audit
	pip-audit -r requirements.txt --strict

build:        ## Build the container image
	docker build -t $(IMAGE) .

run: build    ## Run with the same hardening Kubernetes applies
	docker run --rm -p 8080:8080 --read-only --tmpfs /tmp --cap-drop ALL \
	  --security-opt no-new-privileges $(IMAGE)

scan: build   ## Scan the image with Grype
	docker run --rm -v /var/run/docker.sock:/var/run/docker.sock anchore/grype $(IMAGE) --only-fixed --fail-on high

helm-lint:    ## Lint the chart for every environment
	for v in values.yaml values-dev.yaml values-prod.yaml; do helm lint helm/secure-app -f helm/secure-app/$$v --strict; done
