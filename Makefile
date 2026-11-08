PYTHON ?= python3
CAD_PYTHON ?= .venv/bin/python
.PHONY: verify test status viewer viewer-rejected setup-cad export-3d
verify:
	$(PYTHON) tools/project.py verify
test: verify
	$(PYTHON) -m unittest discover -s tests -v
status:
	$(PYTHON) tools/project.py status
viewer:
	$(PYTHON) tools/project.py viewer
viewer-rejected:
	$(PYTHON) tools/project.py viewer --rejected
setup-cad:
	$(PYTHON) -m venv .venv
	.venv/bin/python -m pip install -r requirements-cad.txt
export-3d:
	$(CAD_PYTHON) tools/project.py export-3d
