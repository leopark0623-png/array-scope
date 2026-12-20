CXX ?= c++
CXXFLAGS ?= -std=c++17 -O2 -Wall -Wextra -Wpedantic
PYTHON ?= python3
.PHONY: all test demo check clean viewer
all: build/arrayscope
build/arrayscope: src/main.cpp src/model.hpp src/stream.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) src/main.cpp -o $@
test: all
	$(PYTHON) -B -m unittest discover -s tests -v
demo: all
	$(PYTHON) -B examples/generate.py
viewer:
	node tests/inspector.cjs
	node tests/bus.cjs
	node tests/service.cjs
check: test viewer
	$(PYTHON) -B examples/generate.py --check
clean:
	rm -f build/arrayscope
