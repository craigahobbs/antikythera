# The research programs are a python-build package: tests, lint and 100% coverage with "make commit"


# Download python-build
PYTHON_BUILD_DIR ?= ../../python-build
define WGET
ifeq '$$(wildcard $(notdir $(1)))' ''
$$(info Downloading $(notdir $(1)))
$$(shell [ -f $(PYTHON_BUILD_DIR)/$(notdir $(1)) ] && cp $(PYTHON_BUILD_DIR)/$(notdir $(1)) . || $(call WGET_CMD, $(1)))
endif
endef
WGET_CMD = if command -v wget >/dev/null 2>&1; then wget -q -c $(1); else curl -f -Os $(1); fi
$(eval $(call WGET, https://craigahobbs.github.io/python-build/Makefile.base))
$(eval $(call WGET, https://craigahobbs.github.io/python-build/pylintrc))


# numpy 2.5 requires Python 3.12 or later
PYTHON_IMAGES_EXCLUDE := python:3.11


# Include python-build
include Makefile.base


# The programs are written in the notation of the gear tables and the geometry (z, m, S, RATE); functions are
# explained by comments where they need it
PYLINT_ARGS := $(PYLINT_ARGS) --disable=invalid-name --disable=missing-class-docstring --disable=missing-function-docstring \
    --disable=missing-module-docstring --extension-pkg-allow-list=manifold3d


clean:
	rm -rf Makefile.base pylintrc
