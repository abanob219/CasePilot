CXX ?= g++
CXXFLAGS ?= -O2 -std=c++20 -Wall -Wextra -pedantic
.PHONY: all test demo serve clean
all: build/evidence_core
build/evidence_core: cpp/main.cpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@
test: all
	python3 -m unittest discover -s tests -v
demo: all
	python3 -m casepilot --question 'Compare north and south depots'
serve: all
	python3 -m casepilot --serve
clean:
	rm -rf build
