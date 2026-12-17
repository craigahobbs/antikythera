# The published site (make gh-pages): the papers (static/paper/) at the root, the 3D application
# (static/app/) at /app/, the package's API documentation at /doc/, the research programs and data
# at /research/, and the printable parts (static/downloads/) at /downloads/
GHPAGES_SRC := build/site/


# The application's tests run it in a simulated page
USE_JSDOM := 1


# The site's icon (static/paper/, at the site's root) and its PNGs (make icons)
USE_ICONS := 1
ICONS_SVG := static/paper/icon.svg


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


# Include javascript-build
include Makefile.base


# The maintainer's own packages are exempt from the minimum release age
RELEASE_AGE_EXCLUDE := picovox


clean:
	rm -rf Makefile.base jsdoc.json
	$(MAKE) -C research clean


help:
	@echo '       make parts     build the printable parts into build/parts/ with the design checks (PARTS_ARGS adds arguments)'
	@echo '       make research  test, lint and cover the Python programs in research/'
	@echo '       make run       build the site and serve it at http://localhost:8000/'
	@echo '       make site      build the deployable site into build/site/'


# The Python programs in research/ are a python-build package of their own. Its "make commit" runs its tests, lint and
# 100% coverage; the tests build every printable part and run the design checks, and fail if a check fails.
.PHONY: research
commit: research
research:
	$(MAKE) -C research commit

superclean:
	$(MAKE) -C research superclean


# Build the printable parts into build/parts/ with the design checks. PARTS_ARGS adds arguments, for example
# PARTS_ARGS='--zip ../static/downloads/antikythera-parts-v0.5.zip' to pack a release.
.PHONY: parts
parts:
	$(MAKE) -C research build/venv/system.build
	cd research && build/venv/system/bin/python3 -m antikythera.parts$(if $(PARTS_ARGS), $(PARTS_ARGS))


# The site: the papers, the application with the package and its two runtime dependencies beside
# it, the API documentation, the research programs and data, and the printable parts
.PHONY: site
commit: site
_gh-pages: site
site: doc
	rm -rf build/site
	mkdir -p build/site/doc build/site/research build/site/three/build build/site/three/examples/jsm/controls build/site/picovox
	cp -R static/paper/* static/app static/downloads lib build/site/
	cp -R research/Makefile research/pyproject.toml research/*.csv research/*.json research/*.md research/src build/site/research/
	find build/site/research \( -name __pycache__ -o -name '*.egg-info' \) -prune -exec rm -rf {} +
	cp -R build/doc/* build/site/doc/
	cp node_modules/three/build/three.module.js node_modules/three/build/three.core.js build/site/three/build/
	cp node_modules/three/examples/jsm/controls/OrbitControls.js build/site/three/examples/jsm/controls/
	cp -R node_modules/picovox/lib build/site/picovox/

# Serve the site locally
.PHONY: run
run: site
	python3 -m http.server --directory build/site
