# Everyday commands. Run `make help` for the list.

FW      := firmware/plant-waterer.yaml
# USB serial port, for flashing over a cable
DEVICE  ?= /dev/cu.usbserial-0001
# IP or hostname, for updates and logs over WiFi
ESP     ?= plant-waterer.local
UV      ?= uv

.PHONY: help config compile flash ota logs test lint format check dev deploy

help:
	@grep -E '^[a-z]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-9s %s\n", $$1, $$2}'

config: ## Validate the firmware config
	esphome config $(FW) > /dev/null && echo "Firmware config is valid"

compile: ## Build the firmware
	esphome compile $(FW)

flash: ## Flash over USB (DEVICE=/dev/cu.usbserial-...)
	esphome upload $(FW) --device $(DEVICE)

ota: ## Build and update over WiFi (ESP=<ip>)
	esphome run $(FW) --device $(ESP) --no-logs

logs: ## Show live device logs (ESP=<ip>)
	esphome logs $(FW) --device $(ESP)

test: ## Run server tests
	cd server && $(UV) run pytest -q

lint: ## Check server code style
	cd server && $(UV) run ruff check . && $(UV) run ruff format --check .

format: ## Format server code
	cd server && $(UV) run ruff format . && $(UV) run ruff check --fix .

check: config lint test ## Everything above that needs no hardware

dev: ## Run the web app locally on :8080 (needs server/.env)
	cd server && $(UV) run plants

deploy: ## Copy the app to the home server and restart it
	deploy/deploy.sh
