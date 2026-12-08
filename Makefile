# The published site (make gh-pages): the papers at the root, the 3D application at /app/, the
# package's API documentation at /doc/, the research scripts and data at /research/, and the
# printable parts at /downloads/
GHPAGES_SRC := build/site/


# The application's tests run it in a simulated page
USE_JSDOM := 1


# Download javascript-build
JAVASCRIPT_BUILD_DIR ?= ../javascript-build
define WGET
ifeq '$$(wildcard $(notdir $(1)))' ''
$$(info Downloading $(notdir $(1)))
$$(shell [ -f $(JAVASCRIPT_BUILD_DIR)/$(notdir $(1)) ] && cp $(JAVASCRIPT_BUILD_DIR)/$(notdir $(1)) . || $(call WGET_CMD, $(1)))
endif
endef
WGET_CMD = if command -v wget >/dev/null 2>&1; then wget -q -c $(1); else curl -f -Os $(1); fi
$(eval $(call WGET, https://craigahobbs.github.io/javascript-build/Makefile.base))
$(eval $(call WGET, https://craigahobbs.github.io/javascript-build/jsdoc.json))
$(eval $(call WGET, https://craigahobbs.github.io/javascript-build/eslint.config.js))


# Include javascript-build
include Makefile.base


clean:
	rm -rf Makefile.base jsdoc.json eslint.config.js


help:
	@echo '            [parts|run|site]'


# The design checks: the gear trains against their published periods (the simulator), then every printable part built
# into build/parts/ and tested (the parts generator). It fails if a check fails, and "make commit" runs it.
# PARTS_ARGS adds arguments, for example PARTS_ARGS='--zip ../downloads/antikythera-parts-v0.3.zip'.
build/venv.build: research/requirements.txt
	python3 -m venv build/venv
	build/venv/bin/pip install -q -r research/requirements.txt
	touch $@

.PHONY: parts
commit: parts
parts: build/venv.build
	cd research && ../build/venv/bin/python antikythera_sim.py --module 0.92 > ../build/sim.txt || (cat ../build/sim.txt; false)
	cd research && ../build/venv/bin/python antikythera_parts.py$(if $(PARTS_ARGS), $(PARTS_ARGS))


# The site: the papers, the application with the package and its two runtime dependencies beside
# it, the API documentation, the research files and the printable parts
.PHONY: site
commit: site
_gh-pages: site
site: doc
	rm -rf build/site
	mkdir -p build/site/doc build/site/three/build build/site/three/examples/jsm/controls build/site/picovox
	cp -R paper/* app lib research downloads build/site/
	rm -rf build/site/research/__pycache__
	cp -R build/doc/* build/site/doc/
	cp node_modules/three/build/three.module.js node_modules/three/build/three.core.js build/site/three/build/
	cp node_modules/three/examples/jsm/controls/OrbitControls.js build/site/three/examples/jsm/controls/
	cp -R node_modules/picovox/lib build/site/picovox/

# Serve the site locally
.PHONY: run
run: site
	python3 -m http.server --directory build/site
