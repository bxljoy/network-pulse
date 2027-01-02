.PHONY: versions verify-approved test-oracle coverage-check verify verify-limits mutants \
	lint test-go test-rust test build profile gate-b gate-c \
	m2-up m2-down m2-reset m2-usage m2-build m2-startup-check \
	m2-lint m2-test-unit m2-test-storage m2-test-producer m2-test-end-to-end m2-test-faults m2-test-load m2-test \
	m3-build m3-up m3-migrate m3-run m3-lint m3-test-unit m3-test-registry m3-test-setup m3-test-api m3-test-faults \
	m3-test-load m3-check-responses m3-test \
	m4-build m4-test-unit m4-dataset m4-check m4-rehearse m4-crash m4-chunks m4-lifecycle m4-report m4-down \
	m5-up m5-down m5-ingest m5-api m5-xia163 m5-test-unit m5-test-metrics m5-test-rules m5-test-dashboards m5-experiments

export APPROVED_ROOT
export GATE

PY := /opt/homebrew/bin/python3.14 -I -B
GO := go
EXPECTED_PY := Python 3.14.11
EXPECTED_GO := go version go1.27.5 darwin/arm64
EXPECTED_RUST := release: 1.101.0
EXPECTED_HOST := host: aarch64-apple-darwin

# Production builds and tests: pinned, offline and under the resource monitor.
#
# The toolchain's own bin folder comes first in PATH because the installed rustup shim is
# an Intel binary, and an Intel cargo cannot link for arm64. Caches live in build/, the
# folder whose size the monitor limits.
RUST_TOOLCHAIN := 1.101.0-aarch64-apple-darwin
OFFLINE := env RUSTUP_TOOLCHAIN=$(RUST_TOOLCHAIN) \
	PATH="$(HOME)/.rustup/toolchains/$(RUST_TOOLCHAIN)/bin:$(PATH)" \
	CARGO_TARGET_DIR="$(CURDIR)/build/cargo" CARGO_NET_OFFLINE=true \
	GOCACHE="$(CURDIR)/build/gocache" GOTOOLCHAIN=local GOPROXY=off GOFLAGS=-mod=readonly
GUARD := $(OFFLINE) $(PY) tests/harness/run.py guard --
CRATE := --manifest-path engine/Cargo.toml

versions:
	@py_ver="$$( /opt/homebrew/bin/python3.14 --version 2>&1 )"; \
	echo "$$py_ver"; \
	test "$$py_ver" = "$(EXPECTED_PY)" || { echo "Python version mismatch: expected $(EXPECTED_PY)" >&2; exit 1; }
	@go_ver="$$( $(GO) version 2>&1 )"; \
	echo "$$go_ver"; \
	test "$$go_ver" = "$(EXPECTED_GO)" || { echo "Go version mismatch: expected $(EXPECTED_GO)" >&2; exit 1; }
	@rust_ver="$$( $(OFFLINE) rustc -vV 2>&1 )"; \
	echo "$$rust_ver" | grep -E '^(rustc|host|release)'; \
	echo "$$rust_ver" | grep -qx "$(EXPECTED_RUST)" && echo "$$rust_ver" | grep -qx "$(EXPECTED_HOST)" || \
		{ echo "Rust version mismatch: expected $(EXPECTED_RUST), $(EXPECTED_HOST)" >&2; exit 1; }

verify-approved:
	@if [ -z "$${APPROVED_ROOT:-}" ]; then \
		echo "rejected:SETUP APPROVED_ROOT is required" >&2; \
		exit 4; \
	fi
	@if [ ! -f tests/approved/FINGERPRINTS.sha256 ]; then \
		echo "rejected:SETUP missing tests/approved/FINGERPRINTS.sha256" >&2; \
		exit 4; \
	fi
	@raw="$$( $(PY) tests/harness/run.py guard -- shasum -a 256 tests/approved/FINGERPRINTS.sha256 )" || exit $$?; \
	actual="$${raw%%  *}"; \
	if [ "$$actual" != "$$APPROVED_ROOT" ]; then \
		echo "rejected:APPROVAL_ROOT root digest mismatch" >&2; \
		exit 1; \
	fi
	@$(PY) tests/harness/run.py guard -- shasum -a 256 -c tests/approved/FINGERPRINTS.sha256; \
	rc=$$?; \
	if [ "$$rc" -eq 1 ]; then \
		echo "rejected:FINGERPRINT shasum verification failed" >&2; \
		exit 1; \
	elif [ "$$rc" -ne 0 ]; then \
		exit $$rc; \
	fi
	@APPROVED_ROOT="$$APPROVED_ROOT" $(PY) tests/harness/run.py preflight

test-oracle:
	$(PY) -m unittest discover -s tests/reference
	$(PY) -m unittest discover -s tests/harness

coverage-check:
	@if [ -z "$${GATE:-}" ]; then \
		echo "rejected:SETUP GATE is required" >&2; \
		exit 4; \
	fi
	$(PY) tests/harness/run.py coverage --gate "$(GATE)"

verify: verify-approved
	@if [ -z "$${GATE:-}" ]; then \
		echo "rejected:SETUP GATE is required" >&2; \
		exit 4; \
	fi
	@APPROVED_ROOT="$$APPROVED_ROOT" $(PY) tests/harness/run.py verify --gate "$(GATE)"

verify-limits: verify-approved
	@if [ -z "$${GATE:-}" ]; then \
		echo "rejected:SETUP GATE is required" >&2; \
		exit 4; \
	fi
	@APPROVED_ROOT="$$APPROVED_ROOT" $(PY) tests/harness/run.py verify-limits --gate "$(GATE)"

mutants: verify-approved
	@if [ -z "$${GATE:-}" ]; then \
		echo "rejected:SETUP GATE is required" >&2; \
		exit 4; \
	fi
	@APPROVED_ROOT="$$APPROVED_ROOT" $(PY) tests/harness/mutants.py --gate "$(GATE)"

# Runs the frozen harness and all tests, then judges only what is due at GATE.
gate-b: verify-approved
	@APPROVED_ROOT="$$APPROVED_ROOT" $(PY) tests/harness/gate_report.py --gate B

gate-c: verify-approved
	@APPROVED_ROOT="$$APPROVED_ROOT" $(PY) tests/harness/gate_report.py --gate C

lint:
	@out="$$(gofmt -l simulator)"; test -z "$$out" || { echo "gofmt: $$out" >&2; exit 1; }
	@$(GUARD) go -C simulator vet ./...
	@$(GUARD) cargo fmt $(CRATE) --check
	@$(GUARD) cargo clippy --all-targets --locked --offline $(CRATE) -- -D warnings

test-go:
	@$(GUARD) go -C simulator test -count=1 ./...

test-rust:
	@$(GUARD) cargo test --locked --offline $(CRATE)

test: test-oracle test-go test-rust

build:
	@$(GUARD) go -C simulator build -o ../build/np-gen ./cmd/np-gen
	@$(GUARD) cargo build --release --locked --offline $(CRATE)
	@cp build/cargo/release/np-eval build/np-eval
	@file build/np-gen build/np-eval

# One case at a time: write the file, measure the reader alone, delete the file.
# Each entry is reader:scenario:expected output. A run without that output, or without a
# memory peak within the 4 GiB limit, is a failure.
profile:
	@$(GUARD) $(PY) tests/harness/host_check.py
	@$(GUARD) cargo build --release --example parse_profile --locked --offline $(CRATE)
	@set -e; for c in manifest:distinct-keys:outcome=Invalid manifest:repeated-keys:outcome=Invalid \
			'manifest:largest-legal:outcome=accepted logical=100000 attempts=100000' \
			'manifest:padded:outcome=accepted logical=0 attempts=0' \
			'input:one-line:records=1 oversized=1'; do \
		kind="$${c%%:*}"; want="$${c#*:}"; name="$${want%%:*}"; want="$${want#*:}"; \
		file="build/profile-$$name"; rm -f "$$file"; \
		echo "== $$name"; \
		$(GUARD) build/cargo/release/examples/parse_profile generate "$$name" "$$file"; \
		out="$$($(GUARD) /usr/bin/time -l build/cargo/release/examples/parse_profile "$$kind" "$$file" 2>&1)" \
			|| { printf '%s\n' "$$out" >&2; exit 1; }; \
		{ printf '%s\n' "$$out" | grep -qE "(^| )$$want\$$" && \
			printf '%s\n' "$$out" | awk '/^ *[0-9]+ +maximum resident set size$$/ \
				{ ok = $$1 > 0 && $$1 <= 4294967296 } END { exit !ok }'; } \
			|| { printf '%s\n' "$$out" "expected '$$want' and a memory peak within 4 GiB" >&2; exit 1; }; \
		printf '%s\n' "$$out" | grep -E 'outcome|records|real|maximum resident'; \
		rm -f "$$file"; \
	done

# --- M2: Kafka and ClickHouse, local containers only ---
#
# -E -s ignores Python settings from the environment; unlike -I, it still lets a script
# import the files next to it.
M2_PY := /opt/homebrew/bin/python3.14 -E -s -B
INGEST := --manifest-path ingest/Cargo.toml --locked --offline

# Starts the containers, waits until they are healthy, and creates what is missing.
m2-up:
	@$(M2_PY) infra/np.py up
	@$(M2_PY) infra/np.py setup

# Stops the containers, PostgreSQL included, and keeps their data.
m2-down:
	@$(M2_PY) infra/np.py down

# Deletes the group, the topic and the tables, and creates them again.
m2-reset:
	@$(M2_PY) infra/np.py reset

m2-usage:
	@$(M2_PY) infra/np.py usage

# The new file gets its own place on the disk. Writing over the file of a running consumer makes
# macOS kill every later start of it.
m2-build:
	@$(OFFLINE) go -C simulator build -o ../build/np-produce ./cmd/np-produce
	@$(OFFLINE) cargo build --release $(INGEST)
	@cp build/cargo/release/np-ingest build/np-ingest.new
	@mv build/np-ingest.new build/np-ingest

# Ten new consumers must each get their partitions within 30 seconds.
m2-startup-check:
	@$(OFFLINE) cargo run --release --example startup_check $(INGEST)

m2-test-storage:
	@$(M2_PY) tests/m2/test_storage.py

m2-test-producer: m2-build
	@$(M2_PY) tests/m2/test_producer.py

m2-lint:
	@$(OFFLINE) cargo fmt --manifest-path ingest/Cargo.toml --check
	@$(OFFLINE) cargo clippy --all-targets --all-features $(INGEST) -- -D warnings

m2-test-unit:
	@$(OFFLINE) cargo test $(INGEST)

# The second binary can stop at a named point, so that the test can kill it there.
m2-test-end-to-end: m2-build
	@$(OFFLINE) cargo build --release --features crash-points --target-dir build/cargo-crash $(INGEST)
	@cp build/cargo-crash/release/np-ingest build/np-ingest-crash
	@$(M2_PY) tests/m2/test_end_to_end.py

# Stops and restarts the two containers several times. np-gen and np-eval come from M1.
m2-test-faults: build m2-build
	@$(M2_PY) tests/m2/test_faults.py

m2-test-load: build m2-build
	@$(M2_PY) tests/m2/test_load.py

# Everything for M2. It resets the local topic and tables.
m2-test: m2-lint m2-test-unit m2-up m2-test-storage m2-test-producer m2-test-end-to-end m2-test-faults m2-test-load

# --- M3: PostgreSQL registry and Go API ---
#
# The secrets go from .env to one command only, through its environment. They are
# hexadecimal text, so the shell can read the file.
WITH_SECRETS := set -a; . ./.env; set +a;

# Go's usual cache and not build/gocache: M1's commands refuse to run when build/ is larger
# than 2 GiB, and builds with the race detector are large.
M3_GO := $(OFFLINE) env -u GOCACHE go

m3-build:
	@$(M3_GO) -C api build -o ../build/ ./cmd/np-registry ./cmd/np-api

# Starts all three containers and creates what is missing in each.
m3-up: m3-build
	@$(M2_PY) infra/np.py up-m3
	@$(M2_PY) infra/np.py setup
	@$(MAKE) -s m3-migrate

m3-migrate:
	@$(WITH_SECRETS) build/np-registry migrate

m3-lint:
	@out="$$(gofmt -l api)"; test -z "$$out" || { echo "gofmt: $$out" >&2; exit 1; }
	@$(M3_GO) -C api vet -tags integration ./...

m3-test-unit:
	@$(M3_GO) -C api test -race -count=1 ./...

# Real PostgreSQL. Each test uses a database of its own.
m3-test-registry:
	@$(WITH_SECRETS) $(M3_GO) -C api test -tags integration -count=1 ./internal/registry

# Stops and starts the containers, and resets the M2 topic and tables.
m3-test-setup: m3-build
	@$(M2_PY) tests/m3/test_setup.py

# The API on 127.0.0.1:8080, until Ctrl-C. Its token is NP_API_TOKEN in .env.
m3-run: m3-build
	@$(WITH_SECRETS) exec build/np-api

# The real np-api against the real stores. They reset the topic and the tables, and the
# answers are then compared with the OpenAPI contract.
m3-test-api: m3-build m2-build
	@$(M2_PY) tests/m3/test_queries.py
	@$(M2_PY) tests/m3/test_api.py
	@$(MAKE) -s m3-check-responses

# Stops and pauses the three containers several times.
m3-test-faults: m3-build m2-build
	@$(M2_PY) tests/m3/test_outages.py
	@$(MAKE) -s m3-check-responses

m3-test-load: build m2-build m3-build
	@$(M2_PY) tests/m3/test_volume.py
	@$(MAKE) -s m3-check-responses

# Every answer that the Python tests have written down must fit the contract.
m3-check-responses:
	@for file in build/m3-responses-*.jsonl; do \
		test -f "$$file" || { echo "no answers were recorded" >&2; exit 1; }; \
		out="$$(M3_RESPONSES="$(CURDIR)/$$file" $(M3_GO) -C api test -count=1 -v -run TestRecordedResponses ./internal/server 2>&1)" \
			|| { printf '%s\n' "$$out" >&2; exit 1; }; \
		printf '%s\n' "$$out" | grep 'recorded answers' || exit 1; \
	done

# Everything for M3. It resets the local topic, tables and devices.
m3-test: m3-lint m3-test-unit m3-up m3-test-registry m3-test-api m3-test-faults m3-test-load

# --- M4: storage benchmarks (docs/runbooks/m4-benchmarks.md) ---
#
# A Compose project of its own, networkpulse-bench. It never touches the containers and
# volumes of M2 and M3, but those must be stopped first: make m2-down.

m4-build:
	@$(M3_GO) -C benchmarks build -o ../build/np-bench .

m4-test-unit:
	@out="$$(gofmt -l benchmarks)"; test -z "$$out" || { echo "gofmt: $$out" >&2; exit 1; }
	@$(M3_GO) -C benchmarks vet ./...
	@$(M3_GO) -C benchmarks test -count=1 ./...

# Needs build/np-gen and build/np-eval (make build). "again" proves that the files repeat.
m4-dataset: m4-build
	@build/np-bench dataset again

m4-check m4-rehearse m4-crash m4-chunks m4-lifecycle m4-report m4-down: m4-%: m4-build
	@build/np-bench $*

# --- M5: metrics, dashboards and experiments (docs/runbooks/m5-operations.md) ---
#
# Prometheus and Grafana are a Compose project of their own, networkpulse-obs.
OBS := docker compose -f infra/observability/compose.yaml
PROMTOOL := docker run --rm --network none -v "$(CURDIR)/infra/observability:/etc/prometheus:ro" \
	-w /etc/prometheus --entrypoint promtool $$(grep -o 'prom/prometheus:[^ ]*' infra/observability/compose.yaml)

# All containers of M3, and Prometheus (9090) and Grafana (3300). Both programs below are
# started by hand, each in a terminal of its own, until Ctrl-C.
m5-up: m2-build m3-up
	@$(OBS) up --detach --wait

m5-down:
	@$(OBS) down
	@$(M2_PY) infra/np.py down

m5-ingest:
	@$(WITH_SECRETS) exec build/np-ingest run --metrics-listen 127.0.0.1:9464

m5-api:
	@$(WITH_SECRETS) exec build/np-api --metrics-listen 127.0.0.1:9465

m5-test-unit: m2-lint m2-test-unit m3-lint m3-test-unit
	@$(M2_PY) tests/m5/test_np.py

# All of these except m5-test-rules reset the topic, the tables and the devices.
m5-xia163: build m2-build
	@$(M2_PY) tests/m5/xia163.py killed 30 "run-$$(date +%Y%m%d-%H%M%S)"
	@$(M2_PY) tests/m5/test_permanent.py

m5-test-metrics: build m2-build m3-up
	@$(M2_PY) tests/m5/test_metrics.py

m5-test-rules:
	@$(PROMTOOL) check config prometheus.yml
	@$(PROMTOOL) test rules rules_test.yml

m5-test-dashboards: m2-build m3-up
	@$(M2_PY) tests/m5/test_dashboards.py

# About 75 minutes. One of them: $(M2_PY) tests/m5/experiments.py E3
m5-experiments: build m2-build m3-up
	@$(M2_PY) tests/m5/experiments.py E0 E1 E2a E2b E3 E4 E5 E6 E7 E8 E9 E10 cost
