# SPDX-License-Identifier: GPL-3.0-or-later
SDK := sdk/UVCCamera_Linux
HELPER := build/link-sdk
.PHONY: all link-sdk verify-sdk install uninstall test
all: link-sdk
link-sdk: $(HELPER)

verify-sdk:
	@bash scripts/sdk.sh

$(HELPER): native/bridge.cpp scripts/sdk.sha256 Makefile | verify-sdk
	@mkdir -p $(@D)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) -std=c++17 -Wall -O2 -I$(SDK)/include $< $(LDFLAGS) -L$(SDK)/bin -lUVCCamera -Wl,-rpath,'$$ORIGIN/../$(SDK)/bin' -o $@

install: link-sdk
	/usr/bin/python3 scripts/install.py

uninstall:
	/usr/bin/python3 scripts/install.py --uninstall

test: link-sdk
	QT_QPA_PLATFORM=offscreen PYTHONPATH=src /usr/bin/python3 -m unittest discover -s tests -v
