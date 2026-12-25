# SPDX-License-Identifier: GPL-3.0-or-later
SDK := sdk/UVCCamera_Linux
.PHONY: all verify-sdk install uninstall test
all: link-sdk

verify-sdk:
	@bash scripts/sdk.sh

link-sdk: bridge.cpp scripts/sdk.sha256 Makefile | verify-sdk
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) -std=c++17 -Wall -O2 -I$(SDK)/include $< $(LDFLAGS) -L$(SDK)/bin -lUVCCamera -Wl,-rpath,'$$ORIGIN/$(SDK)/bin' -o $@

install: link-sdk
	/usr/bin/python3 scripts/install.py

uninstall:
	/usr/bin/python3 scripts/install.py --uninstall

test: link-sdk
	QT_QPA_PLATFORM=offscreen /usr/bin/python3 -m unittest -v
