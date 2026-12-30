.PHONY: versions verify-approved test-oracle coverage-check verify verify-limits mutants

export APPROVED_ROOT
export GATE

PY := /opt/homebrew/bin/python3.14 -I -B
GO := go
EXPECTED_PY := Python 3.14.11
EXPECTED_GO := go version go1.27.5 darwin/arm64

versions:
	@py_ver="$$( /opt/homebrew/bin/python3.14 --version 2>&1 )"; \
	echo "$$py_ver"; \
	test "$$py_ver" = "$(EXPECTED_PY)" || { echo "Python version mismatch: expected $(EXPECTED_PY)" >&2; exit 1; }
	@go_ver="$$( $(GO) version 2>&1 )"; \
	echo "$$go_ver"; \
	test "$$go_ver" = "$(EXPECTED_GO)" || { echo "Go version mismatch: expected $(EXPECTED_GO)" >&2; exit 1; }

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
