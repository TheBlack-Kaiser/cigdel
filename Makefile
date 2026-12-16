.PHONY: help install test build deploy clean

help:
	@echo "Targets: install test build deploy clean"

install:
	cd backend && python3 -m venv venv && . venv/bin/activate && pip install -r requirements.txt
	cd admin && npm install
	cd mobile && flutter pub get

test:
	cd backend && . venv/bin/activate && pytest -q || python -m pytest -q
	cd admin && npm test -- --watchAll=false
	cd mobile && flutter test

build:
	cd backend && . venv/bin/activate && python -m compileall app
	cd admin && npm run build
	cd mobile && flutter build apk --release

deploy:
	bash scripts/deploy.sh

clean:
	rm -rf backend/venv backend/__pycache__ admin/node_modules admin/dist mobile/build
