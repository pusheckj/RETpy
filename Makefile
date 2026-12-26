# RETpy developer commands. Cross-platform equivalent: python tools/dev.py <target>
# Windows without Make: use the python form directly (see docs/TEST_SELECTION.md).
PY ?= python3

.PHONY: check test-education test-ui test-engine test-tax test-integration test-full affected
check:
	$(PY) tools/dev.py check
test-education:
	$(PY) tools/dev.py test-education
test-ui:
	$(PY) tools/dev.py test-ui
test-engine:
	$(PY) tools/dev.py test-engine
test-tax:
	$(PY) tools/dev.py test-tax
test-integration:
	$(PY) tools/dev.py test-integration
test-full:
	$(PY) tools/dev.py test-full
affected:
	$(PY) tools/dev.py affected
