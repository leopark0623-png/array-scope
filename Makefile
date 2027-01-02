CXX ?= c++
CXXFLAGS ?= -std=c++17 -O2 -Wall -Wextra -Wpedantic
PYTHON ?= python3
.PHONY: all test demo check clean viewer parity read-delay replay-size rolling lend elastic capacity return-credits credit-sink burst-search grant-search
all: build/arrayscope build/flight build/late build/probe build/replay
build/phase-filter: tests/phase_filter.cpp tests/phase_fixture.hpp src/live_phase.hpp src/phase_filter.hpp src/issue_window.hpp src/model.hpp src/stream.hpp src/store_reference.hpp src/return_monitor.hpp src/flight_range.hpp src/sink.hpp src/address_watch.hpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@
build/watch: tests/watch.cpp src/model.hpp src/stream.hpp src/store_reference.hpp src/return_monitor.hpp src/flight_range.hpp src/sink.hpp src/address_watch.hpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@
build/live: tests/live.cpp tests/phase_fixture.hpp src/live_phase.hpp src/phase_filter.hpp src/issue_window.hpp src/model.hpp src/stream.hpp src/store_reference.hpp src/return_monitor.hpp src/flight_range.hpp src/sink.hpp src/address_watch.hpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@
build/epoch: tests/epoch.cpp src/phase_epoch.hpp tests/phase_fixture.hpp src/live_phase.hpp src/phase_filter.hpp src/issue_window.hpp src/model.hpp src/stream.hpp src/store_reference.hpp src/return_monitor.hpp src/flight_range.hpp src/sink.hpp src/address_watch.hpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@
build/history: tests/history.cpp src/history_gate.hpp src/model.hpp src/stream.hpp src/store_reference.hpp src/return_monitor.hpp src/flight_range.hpp src/sink.hpp src/address_watch.hpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@
build/pause: tests/pause.cpp src/issue_window.hpp src/model.hpp src/stream.hpp src/store_reference.hpp src/return_monitor.hpp src/flight_range.hpp src/sink.hpp src/address_watch.hpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@
build/preview: tests/preview.cpp src/deployment.hpp src/issue_window.hpp src/policy_port.hpp src/policy_rom.hpp src/model.hpp src/stream.hpp src/store_reference.hpp src/return_monitor.hpp src/flight_range.hpp src/sink.hpp src/address_watch.hpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@
build/late: src/late.cpp src/model.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) src/late.cpp -o $@
build/replay: src/replay.cpp src/compact.hpp src/sum_moments.hpp src/mac_events.hpp src/model.hpp src/mesh_phase.hpp src/mesh_taps.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) src/replay.cpp -o $@
build/probe: src/probe.cpp src/model.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) src/probe.cpp -o $@
build/arrayscope: src/main.cpp src/model.hpp src/stream.hpp src/store_reference.hpp src/return_monitor.hpp src/flight_range.hpp src/sink.hpp src/address_watch.hpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) src/main.cpp -o $@
build/flight: src/phase_learner.hpp src/launch_gate.hpp src/launch_dag.hpp src/launch_rom.hpp src/launch.hpp src/input_watch.hpp src/advance_watch.hpp src/flight.hpp src/compact.hpp src/main.cpp src/model.hpp src/stream.hpp src/store_reference.hpp src/return_monitor.hpp src/flight_range.hpp src/sink.hpp src/address_watch.hpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DARRAYSCOPE_FLIGHT src/main.cpp -o $@
build/probe22: src/probe.cpp src/model.hpp src/residue22.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DARRAYSCOPE_RESIDUE22 src/probe.cpp -o $@
build/arrayscope22: src/main.cpp src/model.hpp src/stream.hpp src/store_reference.hpp src/return_monitor.hpp src/flight_range.hpp src/sink.hpp src/address_watch.hpp src/wire.hpp src/residue22.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DARRAYSCOPE_RESIDUE22 src/main.cpp -o $@
build/residue-test: tests/residue.cpp src/model.hpp src/residue22.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DARRAYSCOPE_RESIDUE22 $< -o $@
build/sink-test: tests/sink.cpp src/sink.hpp src/address_watch.hpp src/model.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) tests/sink.cpp -o $@
build/envelope: src/envelope.cpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) src/envelope.cpp -o $@
build/holes: tests/holes.cpp src/model.hpp src/stream.hpp src/store_reference.hpp src/return_monitor.hpp src/flight_range.hpp src/sink.hpp src/address_watch.hpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) tests/holes.cpp -o $@
build/blind: tests/blind.cpp src/model.hpp src/stream.hpp src/store_reference.hpp src/return_monitor.hpp src/flight_range.hpp src/sink.hpp src/address_watch.hpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) tests/blind.cpp -o $@
build/enumerate: tests/enumerate.cpp src/model.hpp src/stream.hpp src/store_reference.hpp src/return_monitor.hpp src/flight_range.hpp src/sink.hpp src/address_watch.hpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) tests/enumerate.cpp -o $@
build/waits: tests/waits.cpp src/model.hpp src/stream.hpp src/store_reference.hpp src/return_monitor.hpp src/flight_range.hpp src/sink.hpp src/address_watch.hpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) tests/waits.cpp -o $@
build/wire-test: tests/wire.cpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) tests/wire.cpp -o $@
build/lend-test: tests/lend.cpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@
build/share: tests/share.cpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@
build/replay-size: src/replay_size.cpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@
build/guarantee: tests/guarantee.cpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@
build/pair-test: tests/pair.cpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@
build/guard-test: tests/guard.cpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) tests/guard.cpp -o $@
build/echo-test: tests/echo.cpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) tests/echo.cpp -o $@
build/reserve-test: tests/reserve.cpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) tests/reserve.cpp -o $@
build/flight-range: tests/flight_range.cpp src/flight_range.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) tests/flight_range.cpp -o $@
test: all build/phase-wait build/retry-sample build/retry-swaps build/retry-integrity build/tile-origin build/local-write build/advance build/sink-probe build/jitter-search build/long-trace build/phase-admission build/recovery-grid build/buffered-read build/read-state build/spill-source build/origins build/cell-trace build/sink-trigger build/hinted build/coupled build/split-k build/receiver build/capture build/trace-reader build/probe22 build/arrayscope22 build/residue-test build/lend-test build/replay-size build/share build/guarantee build/pair-test build/phase-filter build/live build/epoch build/watch build/history build/pause build/preview build/flight-range build/reserve-test build/echo-test build/guard-test build/wire-test build/sink-test build/enumerate build/waits build/blind build/holes build/envelope
	./build/residue-test
	./build/flight-range
	./build/lend-test
	./build/reserve-test
	./build/echo-test
	./build/pair-test
	./build/guard-test
	./build/wire-test
	./build/sink-test
	$(PYTHON) -B -m unittest discover -s tests -v
demo: all build/share build/guarantee build/phase-filter build/live build/epoch build/watch build/history build/pause build/preview build/waits build/holes
	$(PYTHON) -B examples/generate.py
viewer: build/late build/watch
	node tests/inspector.cjs
	node tests/bus.cjs
	node tests/service.cjs
	node tests/divergence.cjs
	node tests/boundary.cjs
	node tests/recovery.cjs
	node tests/phase.cjs
	node tests/uncertainty.cjs
	node tests/waits.cjs
	node tests/orders.cjs
	node tests/storage.cjs
	node tests/cache.cjs
	node tests/reduction.cjs
	node tests/packed.cjs
	node tests/restart.cjs
	node tests/bank.cjs
	node tests/retention.cjs
	node tests/partition.cjs
	node tests/blind.cjs
	node tests/alignment.cjs
	node tests/feedback.cjs
	node tests/disturbance.cjs
	node tests/windows.cjs
	node tests/pressure.cjs
	node tests/lookup.cjs
	node tests/ports.cjs
	node tests/arbitration.cjs
	node tests/scaling.cjs
	node tests/gaps.cjs
	node tests/recycle.cjs
	node tests/lanes.cjs
	node tests/words.cjs
	node tests/responses.cjs
	node tests/bank_reset.cjs
	node tests/late.cjs
	node tests/return_path.cjs
	node tests/reorder.cjs
	node tests/credits.cjs
	node tests/series.cjs
	node tests/wire.cjs
	node tests/guard.cjs
	node tests/echo.cjs
	node tests/burst.cjs
	node tests/reserve.cjs
	node tests/pace.cjs
	node tests/issue.cjs
	node tests/rotation.cjs
	node tests/launch.cjs
	node tests/predict.cjs
	node tests/offer.cjs
	node tests/range.cjs
	node tests/regret.cjs
	node tests/refresh.cjs
	node tests/preview.cjs
	node tests/rom.cjs
	node tests/directory.cjs
	node tests/port.cjs
	node tests/issue_window.cjs
	node tests/deployment.cjs
	node tests/pause.cjs
	node tests/history.cjs
	node tests/filter.cjs
	node tests/live.cjs
	node tests/allocation.cjs
	node tests/pool_guard.cjs
	node tests/pair.cjs
	node tests/share.cjs
	node tests/collection.cjs
	node tests/oldest.cjs
	node tests/operands.cjs
	node tests/holds.cjs
	node tests/source.cjs
	node tests/read.cjs
	node tests/rolling.cjs
	node tests/lend.cjs
parity: build/watch
	$(PYTHON) -B examples/parity_study.py --check --sweep
replay-size: build/watch build/replay-size
	$(PYTHON) -B examples/replay_size.py --check --sweep
read-delay: build/watch
	$(PYTHON) -B examples/read_delay.py --check --sweep
rolling: build/watch
	$(PYTHON) -B examples/rolling.py --check --sweep
lend: build/watch build/lend-test
	./build/lend-test
	$(PYTHON) -B examples/lend.py --check --sweep
	$(PYTHON) -B examples/lend_locks.py
	node tests/lend.cjs
build/grant-oracle: tests/grant_oracle.cpp $(wildcard src/*.hpp)
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@
grant-search: build/watch
	$(PYTHON) -B examples/grant_search.py --check
	node tests/grant_search.cjs
	node tests/grant_lab.cjs
.PHONY: grant-exhaustive
grant-exhaustive: build/grant-oracle grant-search
	node tests/grant_search.cjs --exhaustive
burst-search: build/watch
	$(PYTHON) -B examples/reduce_bursts.py --check
credit-sink: build/watch
	$(PYTHON) -B examples/credit_sink.py --check
	$(PYTHON) -B examples/sink_view.py --check
	node tests/credit_sink.cjs
return-credits: build/watch
	$(PYTHON) -B examples/return_credits.py --check
	$(PYTHON) -B examples/return_view.py --check
	node tests/elastic.cjs
capacity: build/watch
	$(PYTHON) -B examples/capacity.py --check
	$(PYTHON) -B examples/capacity_view.py --check
	node tests/elastic.cjs
elastic: build/watch
	$(PYTHON) -B examples/elastic.py --check
	$(PYTHON) -B examples/elastic_view.py --check
	node tests/elastic.cjs
.PHONY: wave-check
wave-check: build/arrayscope build/probe
	@set -e; folder=$$(mktemp -d build/wave.XXXXXXXX); \
	trap 'rm -rf "$$folder"' EXIT; \
	$(PYTHON) -B examples/pin_study.py "$$folder/replay"; \
	$(PYTHON) -B -m examples.wave_study "$$folder/replay" --check
	node tests/wave.cjs
.PHONY: accumulator-check
accumulator-check: build/arrayscope build/arrayscope22 build/probe build/probe22 build/residue-test
	./build/residue-test
	$(PYTHON) -B examples/accumulator.py --check
	node tests/accumulator.cjs
build/receiver: src/receiver.cpp src/tagged_fetch.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

build/sink-probe: override CXXFLAGS += -DARRAYSCOPE_SINK_PROBE
build/sink-probe build/long-trace build/coupled build/buffered-read build/hinted build/cell-trace build/origins: src/coupled.hpp src/trace_port.hpp src/two_clients.hpp src/split_k.cpp src/tagged_fetch.hpp src/posted.hpp src/spill_port.hpp src/panel_queue.hpp src/model.hpp src/residue22.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $(if $(filter build/long-trace,$@),-DARRAYSCOPE_LONG_TRACE_MASK) $(if $(filter build/buffered-read,$@),-DARRAYSCOPE_BUFFERED_READ) $(if $(filter build/hinted,$@),-DARRAYSCOPE_RETRY_HINTS) $(if $(filter build/cell-trace build/origins,$@),-DARRAYSCOPE_CELL_TRACE) $(if $(filter build/origins,$@),-DARRAYSCOPE_ORIGINS) -DARRAYSCOPE_RESIDUE22 -DARRAYSCOPE_COUPLED src/split_k.cpp -o $@

build/split-k build/spill-source build/read-state: src/split_k.cpp src/tagged_fetch.hpp src/posted.hpp src/spill_port.hpp src/panel_queue.hpp src/model.hpp src/residue22.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $(if $(filter build/spill-source build/read-state,$@),-DARRAYSCOPE_SPILL_SOURCE) $(if $(filter build/read-state,$@),-DARRAYSCOPE_READ_STATE) -DARRAYSCOPE_RESIDUE22 $< -o $@
.PHONY: split-check
split-check: build/split-k
	$(PYTHON) -B examples/split_k.py --check
	node tests/split_k.cjs
.PHONY: refill-check
refill-check: build/split-k
	$(PYTHON) -B examples/refill_study.py --check
	node tests/refill.cjs
.PHONY: queue-check
queue-check: build/split-k
	$(PYTHON) -B examples/queue_design.py --check
	node tests/queue.cjs
.PHONY: spill-check
spill-check: build/split-k
	$(PYTHON) -B examples/spill_study.py --check
	node tests/spill.cjs
.PHONY: posted-check
posted-check: build/split-k
	$(PYTHON) -B examples/posted_study.py --check
	node tests/posted.cjs
.PHONY: lane-check
lane-check: build/split-k
	$(PYTHON) -B examples/return_lane.py --check
	$(PYTHON) -B examples/lane_mutation.py
	node tests/return_lane.cjs
.PHONY: reset-check
reset-check: build/split-k
	$(PYTHON) -B examples/reset_train.py
	$(PYTHON) -B -m unittest discover -s tests -p test_reset_train.py
.PHONY: switch-check
switch-check: build/split-k
	$(PYTHON) -B examples/job_switch.py
	$(PYTHON) -B -m unittest discover -s tests -p test_job_switch.py
.PHONY: reshape-check
reshape-check: build/split-k
	$(PYTHON) -B examples/reshape.py
	$(PYTHON) -B -m unittest discover -s tests -p test_reshape.py
	node tests/reshape.cjs
.PHONY: deadline-check deadline-sweep
deadline-check: build/split-k
	$(PYTHON) -B examples/deadline.py
	$(PYTHON) -B -m unittest discover -s tests -p test_deadline.py
deadline-sweep: build/split-k
	$(PYTHON) -B examples/deadline.py --sweep

.PHONY: descriptor-check
descriptor-check: build/split-k
	$(PYTHON) -B examples/descriptor.py
	$(PYTHON) -B -m unittest discover -s tests -p test_descriptor.py
	node tests/descriptor.cjs

.PHONY: fetch-check
fetch-check: build/split-k
	$(PYTHON) -B examples/fetch.py --check
	$(PYTHON) -B -m unittest discover -s tests -p test_fetch.py

.PHONY: tagged-check
tagged-check: build/split-k
	$(PYTHON) -B examples/tagged.py
	$(PYTHON) -B -m unittest discover -s tests -p test_tagged.py
	node tests/tagged.cjs

.PHONY: defer-check
defer-check: build/split-k
	$(PYTHON) -B examples/defer.py
	$(PYTHON) -B -m unittest discover -s tests -p test_defer.py
	node tests/defer.cjs

.PHONY: forecast-check
forecast-check: build/split-k
	$(PYTHON) -B examples/forecast.py
	$(PYTHON) -B -m unittest discover -s tests -p test_forecast.py
	node tests/forecast.cjs

.PHONY: adversary-check
adversary-check: build/split-k
	$(PYTHON) -B examples/adversary.py --check
	$(PYTHON) -B -m unittest discover -s tests -p test_adversary.py
	node tests/adversary.cjs

.PHONY: duplex-check
duplex-check: build/split-k
	$(PYTHON) -B examples/duplex.py
	$(PYTHON) -B examples/duplex_demo.py
	$(PYTHON) -B -m unittest discover -s tests -p test_duplex.py
	node tests/duplex.cjs

.PHONY: setup-port-check
setup-port-check: build/split-k
	$(PYTHON) -B examples/setup_port.py --check
	$(PYTHON) -B -m unittest discover -s tests -p test_setup_port.py
	node tests/setup_port.cjs

.PHONY: issue-guard-check issue-guard-sweep
issue-guard-check: build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_issue_guard.py
	node tests/issue_guard.cjs

issue-guard-sweep: issue-guard-check
	$(PYTHON) -B examples/issue_guard.py --check

.PHONY: reset-graph-check reset-graph-audit
reset-graph-check: build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_reset_graph.py
	$(PYTHON) -B examples/reset_graph.py --check
	node tests/reset_graph.cjs

reset-graph-audit: build/split-k
	$(PYTHON) -B examples/reset_graph.py --check --full

.PHONY: commit-window-check commit-window-audit
commit-window-check: build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_commit_window.py
	$(PYTHON) -B examples/commit_window.py --check
	node tests/commit_window.cjs

commit-window-audit: build/split-k
	$(PYTHON) -B examples/commit_window.py --check --full

.PHONY: bank-check bank-sweep
bank-check: build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_spill_banks.py
	$(PYTHON) -B examples/spill_banks.py --check
	$(PYTHON) -B examples/spill_banks.py --mutate
	node tests/spill_banks.cjs

bank-sweep: build/split-k
	$(PYTHON) -B examples/spill_banks.py --sweep

.PHONY: latency-check latency-sweep
latency-check: build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_job_latency.py
	$(PYTHON) -B examples/job_latency.py --demo --check
	node tests/job_latency.cjs

latency-sweep: build/split-k
	$(PYTHON) -B examples/job_latency.py --check

.PHONY: pair-check pair-sweep
pair-check: build/split-k
	node tests/pair_replay.cjs
	$(PYTHON) -B -m unittest discover -s tests -p test_pair_replay.py
	$(PYTHON) -B examples/pair_replay.py --keep
	$(PYTHON) -B examples/pair_replay.py --slots 3

pair-sweep: build/split-k
	$(PYTHON) -B examples/pair_replay.py --check

.PHONY: boundary-check boundary-sweep
boundary-check: build/split-k
	$(PYTHON) -B examples/read_boundary.py --quick
	node tests/boundary_view.cjs

boundary-sweep: build/split-k
	$(PYTHON) -B examples/read_boundary.py --check

.PHONY: release-check release-sweep
release-check: build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_lane_reset.py
	$(PYTHON) -B examples/lane_reset.py
	node tests/lane_reset.cjs

release-sweep: build/split-k
	$(PYTHON) -B examples/lane_reset.py --sweep

.PHONY: turns-check turns-sweep
turns-check: build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_turns.py
	node tests/turns.cjs

turns-sweep: turns-check
	$(PYTHON) -B examples/turns.py
	$(PYTHON) -B examples/reshape_stress.py --descriptor --tags 2 3 11 --all-turns

.PHONY: clean-pair-check clean-pair-sweep
clean-pair-check: build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_clean_pair.py
	$(PYTHON) -B examples/clean_pair.py
	node tests/clean_pair.cjs

clean-pair-sweep: clean-pair-check
	$(PYTHON) -B examples/clean_pair.py --sweep
	$(PYTHON) -B examples/reshape_stress.py --descriptor --tags 2 3 11 --reuse

.PHONY: tail-order-check tail-order-sweep
tail-order-check: build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_tail_order.py
	$(PYTHON) -B examples/tail_order.py
	node tests/tail_order.cjs

tail-order-sweep: tail-order-check
	$(PYTHON) -B examples/tail_order.py --sweep
	$(PYTHON) -B examples/reshape_stress.py --descriptor --tags 2 3 11 --reuse --logical

.PHONY: wide-check wide-sweep
wide-check: build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_wide.py
	$(PYTHON) -B examples/wide.py
	$(PYTHON) -B examples/wide_mutation.py
	node tests/wide.cjs

wide-sweep: wide-check
	$(PYTHON) -B examples/wide.py --sweep
	$(PYTHON) -B examples/reshape_stress.py --descriptor --tags 2 3 11 --wide
	$(PYTHON) -B examples/reshape_stress.py --descriptor --tags 2 3 11 --wide --logical

.PHONY: diagnose-check diagnose-sweep
diagnose-check: build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_diagnose.py
	$(PYTHON) -B examples/diagnose.py
	node tests/diagnose.cjs

diagnose-sweep: build/split-k
	$(PYTHON) -B examples/diagnose.py --sweep

.PHONY: handoff-check handoff-sweep
handoff-check: build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_handoff.py
	$(PYTHON) -B examples/handoff.py
	node tests/handoff.cjs

handoff-sweep: handoff-check
	$(PYTHON) -B examples/reshape_stress.py --handoff
	$(PYTHON) -B examples/reshape_stress.py --handoff --logical

.PHONY: shadow-check shadow-sweep
shadow-check: build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_shadow.py
	$(PYTHON) -B examples/shadow.py
	node tests/shadow.cjs

shadow-sweep: shadow-check
	$(PYTHON) -B examples/reshape_stress.py --handoff --descriptor
	$(PYTHON) -B examples/reshape_stress.py --handoff --descriptor --fetch 5
	$(PYTHON) -B examples/reshape_stress.py --handoff --descriptor --tags 2 3 11 --logical

.PHONY: receiver-check receiver-sweep
receiver-check: build/split-k build/receiver
	$(PYTHON) -B -m unittest discover -s tests -p test_receiver.py
	$(PYTHON) -B examples/receiver.py
	node tests/receiver.cjs

receiver-sweep: receiver-check
	$(PYTHON) -B examples/reshape_stress.py --receiver --descriptor --tags 2 3 11 --logical
	$(PYTHON) -B examples/reshape_stress.py --receiver --descriptor --tags 1 11 3 --seed 134

.PHONY: payload-check payload-sweep
payload-check: build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_payload.py
	$(PYTHON) -B examples/payload.py
	node tests/payload.cjs

payload-sweep: payload-check build/receiver
	$(PYTHON) -B examples/reshape_stress.py --payload --descriptor --tags 2 3 11 --logical
	$(PYTHON) -B examples/reshape_stress.py --payload --descriptor --tags 1 11 3 --seed 135

.PHONY: lost-row-check
lost-row-check: build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_dropout.py
	$(PYTHON) -B examples/lost_row.py
	node tests/lost_row.cjs

build/capture: src/capture.cpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

.PHONY: capture-check
capture-check: build/capture build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_capture.py
	$(PYTHON) -B -m unittest discover -s tests -p test_trace_depth.py
	$(PYTHON) -B examples/capture_fifo.py
	node tests/capture.cjs

build/trace-reader: src/trace_reader.cpp src/trace_port.hpp src/two_clients.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

.PHONY: trace-reader-check
trace-reader-check: build/trace-reader build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_trace_reader.py
	$(PYTHON) -B examples/trace_reader.py
	node tests/trace_reader.cjs

.PHONY: ring-check
ring-check: build/trace-reader build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_ring.py
	$(PYTHON) -B examples/ring.py
	node tests/ring.cjs

build/recovery-grid: tests/recovery_grid.cpp src/trace_port.hpp src/two_clients.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

build/jitter-search: tests/jitter_search.cpp src/trace_port.hpp src/two_clients.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

build/phase-admission: tests/phase_admission.cpp src/phase_admission.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -Isrc $< -o $@

build/deferred_mesh.hpp: examples/inject_write.py examples/mutations.py src/model.hpp
	mkdir -p build
	$(PYTHON) -B examples/inject_write.py

build/local-write: tests/local_write.cpp tests/byte_signature.hpp build/deferred_mesh.hpp
	$(CXX) $(CXXFLAGS) -Ibuild $< -o $@

build/tile-origin: tests/tile_origin.cpp tests/byte_signature.hpp build/deferred_mesh.hpp
	$(CXX) $(CXXFLAGS) -Ibuild $< -o $@

build/store-watch: tests/store_watch.cpp src/model.hpp src/stream.hpp src/store_reference.hpp src/return_monitor.hpp src/flight_range.hpp src/sink.hpp src/address_watch.hpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -Isrc $< -o $@

build/shared-phase: tests/shared_phase.cpp src/address_watch.hpp src/model.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -Isrc $< -o $@

build/phase-shapes: tests/phase_shapes.cpp src/mesh_phase.hpp src/model.hpp src/mesh_taps.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) tests/phase_shapes.cpp -o $@

.PHONY: mesh-phase-check
mesh-phase-check: build/phase-shapes build/arrayscope build/probe build/replay
	build/phase-shapes
	$(PYTHON) -B -m unittest discover -s tests -p test_mesh_phase.py
	$(PYTHON) -B examples/mesh_phase_study.py
	node tests/masked.cjs

.PHONY: phase-evidence-check
phase-evidence-check: mesh-phase-check
	$(PYTHON) -B -m unittest discover -s tests -p test_phase_evidence.py
	$(PYTHON) -B examples/phase_evidence.py
	node tests/masked.cjs

.PHONY: tap-plan-check
tap-plan-check: phase-evidence-check
	$(PYTHON) -B -m unittest discover -s tests -p test_mesh_taps.py
	$(PYTHON) -B examples/tap_plan.py
	node tests/tap_plan.cjs

.PHONY: mac-loss-check
mac-loss-check: tap-plan-check
	$(PYTHON) -B -m unittest discover -s tests -p test_mac_events.py
	$(PYTHON) -B -m unittest discover -s tests -p test_sum_moments.py
	$(PYTHON) -B examples/mac_loss.py
	node tests/mac_loss.cjs

.PHONY: pair-faults-check
pair-faults-check: mac-loss-check
	$(PYTHON) -B -m unittest discover -s tests -p test_pair_faults.py
	$(PYTHON) -B examples/pair_faults.py
	node tests/pair_faults.cjs

.PHONY: compact-check
compact-check: pair-faults-check
	$(PYTHON) -B -m unittest discover -s tests -p test_compact.py
	$(PYTHON) -B examples/compact.py
	node tests/compact.cjs

.PHONY: flight-check
flight-check: compact-check build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_flight.py
	$(PYTHON) -B examples/flight.py
	node tests/flight.cjs

build/guard-sweep: tests/guard_sweep.cpp src/flight.hpp src/compact.hpp src/model.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -Isrc $< -o $@

.PHONY: guard-check
guard-check: flight-check build/guard-sweep
	$(PYTHON) -B -m unittest discover -s tests -p test_sum_guard.py
	$(PYTHON) -B examples/sum_guard.py
	node tests/sum_guard.cjs

build/advance-watch: tests/advance_watch.cpp src/advance_watch.hpp src/model.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DARRAYSCOPE_FLIGHT -Isrc $< -o $@

.PHONY: cadence-check
cadence-check: guard-check build/advance-watch
	build/advance-watch
	$(PYTHON) -B -m unittest discover -s tests -p test_cadence.py
	$(PYTHON) -B examples/cadence.py
	node tests/cadence.cjs

.PHONY: cache-boundary-check
cache-boundary-check: build/flight build/advance-watch
	build/advance-watch
	$(PYTHON) -B -m unittest discover -s tests -p test_cache_boundary.py
	$(PYTHON) -B examples/cache_boundary.py
	node tests/cache_boundary.cjs

.PHONY: staging-watch-check
staging-watch-check: build/flight build/advance-watch
	build/advance-watch
	$(PYTHON) -B -m unittest discover -s tests -p test_staging_watch.py
	$(PYTHON) -B examples/staging_watch.py
	node tests/cache_boundary.cjs

.PHONY: bank-watch-check
bank-watch-check: build/flight build/advance-watch
	build/advance-watch
	$(PYTHON) -B -m unittest discover -s tests -p test_bank_watch.py
	$(PYTHON) -B examples/bank_watch.py
	node tests/bank_watch.cjs

.PHONY: link-watch-check
link-watch-check: build/flight build/advance-watch
	build/advance-watch
	$(PYTHON) -B -m unittest discover -s tests -p test_link_watch.py
	$(PYTHON) -B examples/link_watch.py
	node tests/link_watch.cjs

.PHONY: input-watch-check
input-watch-check: build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_input_watch.py
	$(PYTHON) -B examples/input_watch.py
	node tests/input_watch.cjs

build/lane-watch: tests/lane_watch.cpp src/input_watch.hpp src/model.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DARRAYSCOPE_FLIGHT -Isrc $< -o $@

.PHONY: lane-watch-check
lane-watch-check: build/flight build/lane-watch
	build/lane-watch
	$(PYTHON) -B -m unittest discover -s tests -p test_lane_watch.py
	$(PYTHON) -B examples/lane_watch.py
	node tests/lane_watch.cjs

.PHONY: corner-check
corner-check: build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_swap.py
	$(PYTHON) -B examples/corner.py
	node tests/lane_watch.cjs

.PHONY: corner-plan-check
corner-plan-check: build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_corner_plan.py
	$(PYTHON) -B examples/plan_check.py
	node tests/lane_watch.cjs

.PHONY: ready-plan-check
ready-plan-check: build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_ready_plan.py
	$(PYTHON) -B examples/ready_check.py
	node tests/ready.cjs

.PHONY: selector-check
selector-check: build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_selector.py
	$(PYTHON) -B examples/registered_check.py
	node tests/selector.cjs

build/dag-probe: tests/dag_probe.cpp src/launch_dag.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

build/launch-gate: tests/launch_gate.cpp src/launch_gate.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

build/retry-swaps: tests/retry_swaps.cpp tests/retry_pair.hpp tests/retry_fixture.hpp tests/retry_integrity.hpp $(wildcard src/*.hpp)
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DARRAYSCOPE_FLIGHT $< -o $@

build/phase-wait: tests/phase_wait.cpp tests/retry_pair.hpp tests/retry_fixture.hpp $(wildcard src/*.hpp)
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DARRAYSCOPE_FLIGHT $< -o $@

build/compile-feedback: examples/compile_feedback.cpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

build/pause-feedback: examples/pause_feedback.cpp src/pause_feedback.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

.PHONY: pause-feedback-check
pause-feedback-check: build/flight build/compile-feedback build/pause-feedback build/finite-oracle
	$(PYTHON) -B -m unittest discover -s tests -p test_pause_feedback.py
	$(PYTHON) -B examples/pause_feedback.py
	PYTHON="$(PYTHON)" node tests/pause_feedback.cjs

build/paired-pause: examples/paired_pause.cpp src/paired_pause.hpp src/paired_plans.inc
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

.PHONY: paired-pause-check
paired-pause-check: build/flight build/compile-feedback build/paired-pause build/finite-oracle
	$(PYTHON) -B -m unittest discover -s tests -p test_paired_pause.py
	$(PYTHON) -B examples/paired_pause.py
	PYTHON="$(PYTHON)" node tests/paired_pause.cjs

.PHONY: pause-transfer-check
pause-transfer-check: build/flight build/compile-feedback build/paired-pause build/finite-oracle
	$(PYTHON) -B -m unittest discover -s tests -p test_pause_transfer.py
	$(PYTHON) -B examples/pause_transfer.py --audit
	node tests/pause_transfer.cjs

build/pause-frontier: examples/pause_frontier.cpp src/pause_revision.hpp src/pause_history.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

build/test-pause-history: tests/pause_history.cpp src/pause_history.hpp src/pause_revision.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

build/late-feedback: examples/late_feedback.cpp src/registered_timer.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

build/timer-fifo: examples/timer_fifo.cpp src/timer_fifo.hpp src/registered_timer.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

.PHONY: registered-timer-check
registered-timer-check: build/timer-fifo build/late-feedback build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_registered_timer.py
	node tests/registered_timer.cjs

.PHONY: timer-fifo-check
timer-fifo-check: build/timer-fifo build/late-feedback build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_timer_fifo.py
	node tests/timer_fifo.cjs

.PHONY: read-channel-check
read-channel-check: build/flight build/late-feedback
	$(PYTHON) -B -m unittest discover -s tests -p test_read_cost.py
	node tests/read_channel.cjs

.PHONY: late-feedback-check
late-feedback-check: build/flight build/late-feedback read-channel-check timer-fifo-check registered-timer-check
	$(PYTHON) -B -m unittest discover -s tests -p test_late_feedback.py
	$(PYTHON) -B -m unittest discover -s tests -p test_causal_feedback.py
	$(PYTHON) -B -m unittest discover -s tests -p test_fallback.py
	$(PYTHON) -B -m unittest discover -s tests -p test_fallback_map.py
	node tests/fallback_map.cjs
	node tests/late_feedback.cjs
	$(PYTHON) -B -m unittest discover -s tests -p test_window_pair.py
	node tests/window_pair.cjs
	$(PYTHON) -B -m unittest discover -s tests -p test_timestamp_margin.py
	node tests/timestamp_margin.cjs
	$(PYTHON) -B -m unittest discover -s tests -p test_late_read.py

.PHONY: sample-time-check
sample-time-check: build/flight build/pause-frontier build/test-pause-history
	$(PYTHON) -B -m unittest discover -s tests -p test_sample_time.py
	node tests/sample_time.cjs

.PHONY: pause-history-check
pause-history-check: build/flight build/pause-frontier build/test-pause-history
	$(PYTHON) -B -m unittest discover -s tests -p test_pause_history.py
	node tests/pause_history.cjs

.PHONY: pause-frontier-check
pause-frontier-check: build/flight build/pause-frontier
	$(PYTHON) -B -m unittest discover -s tests -p test_pause_frontier.py
	$(PYTHON) -B examples/pause_frontier.py --audit
	node tests/pause_frontier.cjs

build/pause-revision: examples/pause_revision.cpp src/pause_revision.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

build/test-revision: tests/pause_revision.cpp src/pause_revision.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

.PHONY: pause-revision-check
pause-revision-check: build/flight build/pause-revision build/test-revision
	build/test-revision
	$(PYTHON) -B -m unittest discover -s tests -p test_pause_revision.py
	$(PYTHON) -B examples/pause_revision.py --audit
	node tests/pause_revision.cjs

.PHONY: launch-window-check
launch-window-check: build/flight build/pause-revision
	$(PYTHON) -B -m unittest discover -s tests -p test_launch_window.py
	$(PYTHON) -B examples/launch_window.py --audit
	node tests/launch_window.cjs

build/calendar-switch: examples/calendar_switch.cpp src/paired_pause.hpp src/paired_plans.inc
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

.PHONY: calendar-switch-check
calendar-switch-check: build/flight build/paired-pause build/calendar-switch
	$(PYTHON) -B -m unittest discover -s tests -p test_calendar_switch.py
	$(PYTHON) -B examples/calendar_switch.py --audit
	node tests/calendar_switch.cjs

build/finite-oracle: tests/finite_oracle.cpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

.PHONY: finite-check
finite-check: build/flight build/finite-oracle
	$(PYTHON) -B -m unittest discover -s tests -p test_finite_schedule.py
	$(PYTHON) -B examples/finite_schedule.py examples/split-pauses.json --direct
	PYTHON="$(PYTHON)" node tests/finite_schedule.cjs

.PHONY: phase-gaps-check
phase-gaps-check: build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_phase_gaps.py
	$(PYTHON) -B examples/phase_gaps.py --audit-page
	PYTHON="$(PYTHON)" node tests/phase_gaps.cjs

.PHONY: phase-chain-check
phase-chain-check: build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_phase_chain.py
	$(PYTHON) -B examples/phase_chain.py --audit-page
	PYTHON="$(PYTHON)" node tests/phase_chain.cjs

.PHONY: phase-setup-check
phase-setup-check: build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_phase_setup.py
	$(PYTHON) -B examples/phase_setup.py --audit-page
	node tests/phase_setup.cjs

.PHONY: phase-progress-check
phase-progress-check: build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_phase_progress.py
	$(PYTHON) -B examples/phase_progress.py --audit-page
	node tests/phase_progress.cjs

.PHONY: phase-hint-check
phase-hint-check: build/phase-wait build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_phase_hint.py
	$(PYTHON) -B examples/phase_hint.py --traces --audit-page
	$(PYTHON) -B examples/phase_shapes.py
	PYTHON="$(PYTHON)" node tests/phase_drift.cjs --hint

.PHONY: phase-policy-check
phase-policy-check: build/phase-wait build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_phase_policy.py
	$(PYTHON) -B examples/phase_policy.py --traces
	PYTHON="$(PYTHON)" node tests/phase_drift.cjs --policy

.PHONY: phase-probe-check
phase-probe-check: build/phase-wait build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_phase_probe.py
	$(PYTHON) -B examples/phase_probe.py --traces
	PYTHON="$(PYTHON)" node tests/phase_drift.cjs --probe

.PHONY: phase-drift-check
phase-drift-check: build/phase-wait build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_phase_drift.py
	$(PYTHON) -B examples/phase_drift.py --traces
	PYTHON="$(PYTHON)" node tests/phase_drift.cjs

.PHONY: learn-phase-check
learn-phase-check: build/phase-wait build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_phase_learning.py
	$(PYTHON) -B examples/learn_phase.py --traces
	node tests/retry_modes.cjs --learn accept 0
	node tests/retry_modes.cjs --learn valid 0
	node tests/retry_modes.cjs --learn accept 1
	node tests/retry_modes.cjs --learn valid 1
	node tests/retry_modes.cjs --learn naive 0

.PHONY: phase-wait-check
phase-wait-check: build/phase-wait build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_phase_wait.py
	$(PYTHON) -B examples/phase_wait.py --traces
	node tests/retry_modes.cjs --wait

.PHONY: retry-modes-check
retry-modes-check: build/retry-sample build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_retry_modes.py
	$(PYTHON) -B examples/retry_modes.py --reference
	node tests/retry_modes.cjs

.PHONY: retry-swaps-check
retry-swaps-check: build/retry-swaps build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_retry_swaps.py
	$(PYTHON) -B examples/retry_swaps.py --reference
	node tests/retry_swaps.cjs

build/retry-integrity: tests/retry_integrity.cpp tests/retry_pair.hpp tests/retry_fixture.hpp tests/retry_integrity.hpp $(wildcard src/*.hpp)
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DARRAYSCOPE_FLIGHT $< -o $@

.PHONY: retry-integrity-check
retry-integrity-check: build/retry-integrity
	$(PYTHON) -B -m unittest discover -s tests -p test_retry_integrity.py
	$(PYTHON) -B examples/retry_integrity_scan.py
	node tests/latency_order.cjs

build/retry-sample: tests/retry_sample.cpp tests/retry_pair.hpp tests/retry_fixture.hpp $(wildcard src/*.hpp)
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DARRAYSCOPE_FLIGHT $< -o $@

build/free-slot: tests/free_slot.cpp tests/retry_fixture.hpp $(wildcard src/*.hpp)
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DARRAYSCOPE_FLIGHT $< -o $@

.PHONY: retry-capture-check
retry-capture-check: build/flight build/retry-sample
	$(PYTHON) -B -m unittest discover -s tests -p test_retry_capture.py
	$(PYTHON) -B examples/retry_capture_scan.py
	node tests/latency_order.cjs

.PHONY: latency-order-check
latency-order-check: build/flight build/free-slot
	$(PYTHON) -B -m unittest discover -s tests -p test_latency_order.py
	$(PYTHON) -B examples/fixed_bank.py
	$(PYTHON) -B examples/order_replay.py --sweep
	node tests/latency_order.cjs

.PHONY: free-slot-check
free-slot-check: build/flight build/free-slot
	$(PYTHON) -B -m unittest discover -s tests -p test_free_slot.py
	$(PYTHON) -B examples/free_slot.py

.PHONY: double-reset-check
double-reset-check: build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_double_reset.py
	$(PYTHON) -B examples/double_reset.py --sweep
	$(PYTHON) -B examples/double_reset.py --check-demo
	node tests/double_reset.cjs

.PHONY: retirement-check
retirement-check: build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_retirement.py
	$(PYTHON) -B examples/retirement.py --check-demo
	node tests/retirement.cjs

.PHONY: response-restart-check
response-restart-check: build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_response_restart.py
	$(PYTHON) -B examples/response_restart.py --check-demo
	node tests/response_restart.cjs

.PHONY: panel-restart-check
panel-restart-check: build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_panel_restart.py
	$(PYTHON) -B examples/panel_restart.py --check-demo
	node tests/panel_restart.cjs

.PHONY: launch-restart-check
launch-restart-check: build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_launch_restart.py
	$(PYTHON) -B examples/launch_restart.py --extended --check-demo
	node tests/launch_restart.cjs

.PHONY: launch-gate-check
launch-gate-check: build/launch-gate build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_launch_gate.py
	$(PYTHON) -B examples/launch_gate.py
	node tests/launch_gate.cjs

.PHONY: read-phase-check
read-phase-check: build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_registered_read.py
	$(PYTHON) -B -m unittest discover -s tests -p test_read_phase.py
	$(PYTHON) -B examples/read_phase_check.py
	node tests/launch_risk.cjs

.PHONY: launch-risk-check
launch-risk-check: build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_launch_risk.py
	$(PYTHON) -B examples/launch_risk_check.py
	node tests/launch_risk.cjs

.PHONY: fixed-launch-check
fixed-launch-check: build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_fixed_launch.py
	$(PYTHON) -B examples/fixed_launch.py
	node tests/fixed_launch.cjs

.PHONY: latency-pair-check
latency-pair-check: build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_latency_pair.py
	$(PYTHON) -B examples/latency_pair.py
	node tests/latency_pair.cjs

.PHONY: latency-step-check
latency-step-check: build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_latency_step.py
	$(PYTHON) -B examples/latency_step.py
	node tests/latency_step.cjs

.PHONY: selector-phase-check
selector-phase-check: build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_selector_phase.py
	$(PYTHON) -B examples/selector_phase.py
	node tests/selector_phase.cjs

.PHONY: selector-jitter-check
selector-jitter-check: build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_selector_jitter.py
	$(PYTHON) -B examples/selector_jitter.py
	node tests/selector_jitter.cjs

.PHONY: selector-lookup-check
selector-lookup-check: build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_selector_lookup.py
	$(PYTHON) -B examples/selector_lookup.py
	node tests/selector_lookup.cjs

.PHONY: dag-check
dag-check: build/flight build/dag-probe
	$(PYTHON) -B -m unittest discover -s tests -p test_dag.py
	$(PYTHON) -B examples/dag_probe.py
	$(PYTHON) -B examples/dag_check.py
	node tests/selector_dag.cjs

.PHONY: rom-check
rom-check: build/flight
	$(PYTHON) -B -m unittest discover -s tests -p test_rom.py
	$(PYTHON) -B examples/rom_check.py
	node tests/selector_rom.cjs

.PHONY: masked-check
masked-check: late-feedback-check sample-time-check pause-history-check pause-frontier-check launch-window-check pause-revision-check calendar-switch-check pause-transfer-check paired-pause-check pause-feedback-check finite-check phase-gaps-check phase-chain-check phase-setup-check phase-progress-check phase-hint-check phase-policy-check phase-probe-check phase-drift-check learn-phase-check phase-wait-check retry-modes-check retry-swaps-check retry-integrity-check retry-capture-check latency-order-check free-slot-check double-reset-check retirement-check response-restart-check panel-restart-check launch-restart-check launch-gate-check read-phase-check launch-risk-check fixed-launch-check latency-pair-check latency-step-check selector-phase-check selector-jitter-check selector-lookup-check dag-check rom-check selector-check ready-plan-check corner-plan-check corner-check lane-watch-check input-watch-check cadence-check cache-boundary-check staging-watch-check bank-watch-check link-watch-check
	$(PYTHON) -B -m unittest discover -s tests -p test_edges.py
	$(PYTHON) -B -m unittest discover -s tests -p "test_masked*.py"
	$(PYTHON) -B examples/masked.py
	node tests/masked.cjs

.PHONY: port-capture-check
port-capture-check: build/arrayscope build/store-watch build/shared-phase
	$(PYTHON) -B -m unittest discover -s tests -p test_port_capture.py
	$(PYTHON) -B examples/port_capture.py
	$(PYTHON) -B examples/store_watch.py
	$(PYTHON) -B -m unittest discover -s tests -p test_store_reference.py
	$(PYTHON) -B examples/store_reference.py
	$(PYTHON) -B -m unittest discover -s tests -p test_snapshot_check.py
	$(PYTHON) -B examples/snapshot_check.py
	$(PYTHON) -B -m unittest discover -s tests -p test_address_watch.py
	$(PYTHON) -B examples/address_watch.py
	$(PYTHON) -B -m unittest discover -s tests -p test_lane_rotation.py
	$(PYTHON) -B examples/lane_rotation.py
	./build/shared-phase
	$(PYTHON) -B -m unittest discover -s tests -p test_shared_phase.py
	$(PYTHON) -B examples/shared_phase.py
	node tests/port_capture.cjs

.PHONY: tile-origin-check
tile-origin-check: build/tile-origin build/probe
	$(PYTHON) -B -m unittest discover -s tests -p test_tile_origin.py
	$(PYTHON) -B examples/tile_origin.py
	node tests/tile_origin.cjs

.PHONY: write-capture-check
write-capture-check: build/local-write build/probe
	$(PYTHON) -B -m unittest discover -s tests -p test_write_capture.py
	$(PYTHON) -B examples/write_capture.py
	node tests/write_capture.cjs

.PHONY: local-write-check
local-write-check: build/local-write build/probe
	$(PYTHON) -B -m unittest discover -s tests -p test_local_write.py
	$(PYTHON) -B examples/local_write.py
	node tests/local_write.cjs

build/advance: tests/advance.cpp src/model.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -Isrc $< -o $@

.PHONY: advance-check
advance-check: build/advance build/probe build/replay
	$(PYTHON) -B -m unittest discover -s tests -p test_advance.py
	$(PYTHON) -B examples/advance.py
	node tests/advance.cjs

.PHONY: burst-capture-check
burst-capture-check: build/sink-probe build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_burst_capture.py
	$(PYTHON) -B examples/burst_capture.py
	node tests/burst_capture.cjs

.PHONY: sample-gap-check
sample-gap-check: build/sink-probe build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_sample_gap.py
	$(PYTHON) -B examples/sample_gap.py
	node tests/sample_gap.cjs

.PHONY: sample38-check
sample38-check: build/jitter-search build/phase-admission build/coupled build/long-trace build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_sample38.py
	$(PYTHON) -B examples/sample38.py
	node tests/sample38.cjs

.PHONY: unknown-slip-check unknown-slip-sweep
unknown-slip-check: build/jitter-search build/phase-admission build/coupled build/long-trace build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_unknown_slip.py
	$(PYTHON) -B examples/unknown_slip.py
	node tests/unknown_slip.cjs

unknown-slip-sweep: build/jitter-search
	$(PYTHON) -B examples/unknown_slip.py --sweep

.PHONY: phase-slip-check
phase-slip-check: build/jitter-search build/phase-admission build/coupled build/long-trace build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_phase_slip.py
	$(PYTHON) -B examples/phase_slip.py
	$(PYTHON) -B examples/phase_slip.py --sweep
	node tests/phase_slip.cjs

.PHONY: phase-admission-check
phase-admission-check: build/phase-admission build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_phase_admission.py
	$(PYTHON) -B examples/phase_admission.py
	node tests/phase_admission.cjs

.PHONY: split-stall-check
split-stall-check: build/jitter-search build/recovery-grid build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_split_stall.py
	$(PYTHON) -B examples/split_stall.py --workers 7
	node tests/split_stall.cjs

.PHONY: output-buffer-check
output-buffer-check: build/jitter-search build/recovery-grid build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_output_buffer.py
	$(PYTHON) -B examples/output_buffer.py
	node tests/output_buffer.cjs

.PHONY: sink-stall-check
sink-stall-check: build/jitter-search build/recovery-grid build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_sink_stall.py
	$(PYTHON) -B examples/sink_stall.py
	node tests/sink_stall.cjs

.PHONY: latency-jitter-check
latency-jitter-check: build/jitter-search build/recovery-grid build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_latency_jitter.py
	$(PYTHON) -B examples/latency_jitter.py
	node tests/latency_jitter.cjs

.PHONY: dual-deadline-check
dual-deadline-check: build/recovery-grid build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_dual_deadline.py
	$(PYTHON) -B examples/dual_deadline.py
	node tests/dual_deadline.cjs

.PHONY: shared-deadline-check
shared-deadline-check: build/recovery-grid build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_shared_deadline.py
	$(PYTHON) -B examples/shared_deadline.py
	node tests/shared_deadline.cjs

.PHONY: service-search-check
service-search-check: build/recovery-grid build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_service_search.py
	$(PYTHON) -B examples/service_search.py
	node tests/service_search.cjs

.PHONY: recovery-grid-check
recovery-grid-check: build/recovery-grid build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_recovery_grid.py
	$(PYTHON) -B examples/recovery_grid.py
	node tests/recovery_grid.cjs

.PHONY: reset-depth-check
reset-depth-check: build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_reset_depth.py
	$(PYTHON) -B examples/reset_depth.py
	node tests/reset_depth.cjs

.PHONY: ring-size-check
ring-size-check: build/coupled build/split-k build/buffered-read
	$(PYTHON) -B -m unittest discover -s tests -p test_ring_size.py
	$(PYTHON) -B examples/ring_size.py
	node tests/ring_size.cjs

.PHONY: buffered-read-check
buffered-read-check: build/buffered-read build/coupled
	$(PYTHON) -B -m unittest discover -s tests -p test_buffered_read.py
	$(PYTHON) -B examples/buffered_read.py
	node tests/buffered_read.cjs

.PHONY: read-state-check
read-state-check: build/read-state build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_read_state.py
	$(PYTHON) -B examples/read_state.py
	node tests/read_state.cjs

.PHONY: reload-wait-check
reload-wait-check: build/spill-source build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_reload_wait.py
	$(PYTHON) -B examples/reload_wait.py
	node tests/reload_wait.cjs

.PHONY: spare-check
spare-check: build/spill-source build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_spare.py
	$(PYTHON) -B examples/spare.py
	node tests/spare.cjs

.PHONY: spill-source-check
spill-source-check: build/spill-source build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_spill_source.py
	$(PYTHON) -B examples/spill_source.py
	node tests/spill_source.cjs

.PHONY: generation-check
generation-check: build/origins build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_generations.py
	$(PYTHON) -B examples/generations.py
	node tests/generations.cjs

.PHONY: cell-check
cell-check: build/cell-trace build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_cell_trace.py
	$(PYTHON) -B examples/cell_trace.py
	node tests/cell_trace.cjs

.PHONY: coupled-check
coupled-check: build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_coupled.py
	$(PYTHON) -B examples/coupled.py
	node tests/coupled.cjs

build/slot-prefix: tests/slot_prefix.cpp src/trace_port.hpp src/two_clients.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

build/sink-trigger: src/sink_trigger.cpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@
.PHONY: hint-check
hint-check: build/hinted build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_retry_hints.py
	$(PYTHON) -B examples/retry_hints.py
	node tests/retry_hints.cjs

.PHONY: visibility-check
visibility-check: build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_visibility.py
	$(PYTHON) -B examples/visibility.py
	node tests/visibility.cjs
.PHONY: reset-origin-check
reset-origin-check: build/coupled build/split-k build/sink-trigger
	$(PYTHON) -B -m unittest discover -s tests -p test_reset_origin.py
	$(PYTHON) -B -m unittest discover -s tests -p test_reset_prefix.py
	$(PYTHON) -B examples/reset_origin.py
	$(PYTHON) -B examples/reset_prefix.py
	node tests/reset_origin.cjs
.PHONY: sink-trigger-check
sink-trigger-check: build/coupled build/split-k build/sink-trigger
	$(PYTHON) -B -m unittest discover -s tests -p test_sink_trigger.py
	$(PYTHON) -B examples/sink_trigger.py
	node tests/sink_trigger.cjs
.PHONY: sink-probes-check
sink-probes-check: build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_sink_probes.py
	$(PYTHON) -B examples/sink_probes.py
	node tests/sink_probes.cjs

.PHONY: peer-audit-check
peer-audit-check: build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_peer_audit.py
	$(PYTHON) -B -m unittest discover -s tests -p test_storage_audit.py
	$(PYTHON) -B -m unittest discover -s tests -p test_issue_plan.py
	$(PYTHON) -B examples/peer_audit.py
	$(PYTHON) -B examples/reset_visibility.py
	node tests/peer_audit.cjs

.PHONY: peer-order-check
peer-order-check: build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_peer_order.py
	$(PYTHON) -B examples/peer_order.py
	node tests/peer_order.cjs

.PHONY: peer-window-check
peer-window-check: build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_peer_window.py
	$(PYTHON) -B examples/peer_window.py
	node tests/peer_window.cjs

.PHONY: two-clients-check
two-clients-check: build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_two_clients.py
	$(PYTHON) -B examples/two_clients.py
	node tests/two_clients.cjs

.PHONY: port-phase-check
port-phase-check: build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_port_phase.py
	$(PYTHON) -B examples/port_phase.py
	node tests/port_phase.cjs

.PHONY: keep-slots-check
keep-slots-check: build/coupled build/split-k build/slot-prefix
	./build/slot-prefix
	$(PYTHON) -B -m unittest discover -s tests -p test_keep_slots.py
	$(PYTHON) -B examples/keep_slots.py
	node tests/keep_slots.cjs

.PHONY: keep-head-check
keep-head-check: build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_keep_head.py
	$(PYTHON) -B examples/keep_head.py
	node tests/keep_head.cjs

.PHONY: trace-link-check
trace-link-check: build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_trace_link.py
	$(PYTHON) -B examples/trace_link.py
	node tests/trace_link.cjs

.PHONY: cooldown-check
cooldown-check: build/coupled
	$(PYTHON) -B -m unittest discover -s tests -p test_cooldown.py
	$(PYTHON) -B examples/cooldown.py
	node tests/cooldown.cjs

.PHONY: retry-path-check
retry-path-check: build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_retry_path.py
	$(PYTHON) -B examples/reset_subset.py demo --path
	node tests/retry_path.cjs

.PHONY: reset-subset-check
reset-subset-check: build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_reset_subset.py
	$(PYTHON) -B examples/reset_subset.py demo
	node tests/reset_subset.cjs

.PHONY: retry-guard-check
retry-guard-check: build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_retry_guard.py
	$(PYTHON) -B examples/retry_guard.py
	node tests/retry_guard.cjs

.PHONY: trace-budget-check
trace-budget-check: build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_trace_budget.py
	$(PYTHON) -B examples/trace_budget.py
	node tests/trace_budget.cjs

.PHONY: reply-burst-check
reply-burst-check: build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_reply_burst.py
	$(PYTHON) -B examples/reply_burst.py
	node tests/reply_burst.cjs

.PHONY: descriptor-lane-check
descriptor-lane-check: build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_descriptor_lane.py
	$(PYTHON) -B examples/descriptor_lane.py
	node tests/descriptor_lane.cjs

.PHONY: bounded-reply-check
bounded-reply-check: build/coupled
	$(PYTHON) -B -m unittest discover -s tests -p test_bounded_reply.py
	$(PYTHON) -B examples/bounded_reply.py
	node tests/bounded_reply.cjs

.PHONY: split-reply-check
split-reply-check: build/coupled
	$(PYTHON) -B -m unittest discover -s tests -p test_split_reply.py
	$(PYTHON) -B examples/split_reply.py
	node tests/split_reply.cjs

.PHONY: spill-credits-check
spill-credits-check: build/coupled
	$(PYTHON) -B -m unittest discover -s tests -p test_spill_credits.py
	$(PYTHON) -B examples/spill_credits.py
	node tests/spill_credits.cjs

.PHONY: spill-arrivals-check
spill-arrivals-check: build/coupled build/split-k
	$(PYTHON) -B -m unittest discover -s tests -p test_spill_arrivals.py
	$(PYTHON) -B examples/spill_arrivals.py
	node tests/spill_arrivals.cjs

check: test masked-check port-capture-check tile-origin-check write-capture-check local-write-check advance-check burst-capture-check sample-gap-check sample38-check unknown-slip-check phase-slip-check phase-admission-check split-stall-check output-buffer-check sink-stall-check latency-jitter-check dual-deadline-check shared-deadline-check service-search-check recovery-grid-check reset-depth-check ring-size-check buffered-read-check read-state-check reload-wait-check spare-check spill-source-check generation-check cell-check hint-check visibility-check reset-origin-check sink-trigger-check sink-probes-check peer-audit-check peer-order-check peer-window-check two-clients-check port-phase-check keep-slots-check keep-head-check trace-link-check cooldown-check retry-path-check reset-subset-check retry-guard-check trace-budget-check reply-burst-check descriptor-lane-check bounded-reply-check split-reply-check spill-credits-check spill-arrivals-check coupled-check ring-check trace-reader-check capture-check lost-row-check payload-check receiver-check shadow-check handoff-check diagnose-check wide-check tail-order-check clean-pair-check turns-check release-check boundary-check pair-check latency-check bank-check commit-window-check reset-graph-check issue-guard-sweep setup-port-check duplex-check adversary-check forecast-check defer-check tagged-check fetch-check descriptor-check deadline-check reshape-check switch-check reset-check lane-check posted-check spill-check queue-check refill-check split-check accumulator-check wave-check viewer parity read-delay replay-size rolling lend elastic capacity return-credits credit-sink burst-search grant-search
	$(PYTHON) -B examples/source_study.py --check --sweep
	$(PYTHON) -B examples/ingress_study.py --check
	$(PYTHON) -B examples/ingress_sweep.py
	$(PYTHON) -B examples/hold_study.py --check
	$(PYTHON) -B examples/hold_sweep.py
	$(PYTHON) -B examples/reused_reply.py --check
	$(PYTHON) -B examples/reduce_reply.py --check
	$(PYTHON) -B examples/origin_sweep.py
	$(PYTHON) -B examples/signed_sweep.py
	$(PYTHON) -B tests/tie_fault.py
	$(PYTHON) -B tests/late_fault.py
	$(PYTHON) -B tests/series_fault.py
	$(PYTHON) -B tests/reset_faults.py
	node tests/waits.cjs --compiled
	$(PYTHON) -B examples/generate.py --check
clean:
	rm -f build/reader-lifetime build/stream-pins build/tile-carry build/operand-isolation build/lane-watch build/advance-watch build/guard-sweep build/flight build/phase-shapes build/store-watch build/tile-origin build/local-write build/deferred_mesh.hpp build/advance build/sink-probe build/split-k build/probe22 build/arrayscope22 build/residue-test build/grant-oracle build/lend-test build/replay-size build/share build/guarantee build/pair-test build/phase-filter build/live build/epoch build/watch build/history build/pause build/preview build/flight-range build/reserve-test build/echo-test build/guard-test build/wire-test build/arrayscope build/late build/probe build/replay build/sink-test build/enumerate build/waits build/blind build/holes build/envelope

.PHONY: isolation-check
build/operand-isolation: examples/operand_isolation.cpp src/operand_isolation.hpp src/model.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

isolation-check: build/operand-isolation
	$(PYTHON) -B -m unittest discover -s tests -p test_operand_isolation.py
	node tests/operand_isolation.cjs

check: isolation-check

.PHONY: tile-carry-check
build/tile-carry: examples/tile_carry.cpp src/operand_isolation.hpp src/model.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

tile-carry-check: build/tile-carry build/arrayscope
	$(PYTHON) -B -m unittest discover -s tests -p test_tile_carry.py
	node tests/tile_carry.cjs

check: tile-carry-check

.PHONY: stream-pins-check
build/stream-pins: src/main.cpp src/model.hpp src/stream.hpp src/stream_pins.hpp src/operand_isolation.hpp src/store_reference.hpp src/return_monitor.hpp src/flight_range.hpp src/sink.hpp src/address_watch.hpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DARRAYSCOPE_ISOLATION -DARRAYSCOPE_STREAM_PINS src/main.cpp -o $@

stream-pins-check: build/stream-pins build/arrayscope
	$(PYTHON) -B -m unittest discover -s tests -p test_stream_pins.py
	CXX="$(CXX)" $(PYTHON) -B tests/stream_reset_fault.py --check
	node tests/stream_pins.cjs

check: stream-pins-check

.PHONY: pin-bus-check
pin-bus-check: build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_pin_bus.py
	$(PYTHON) -B examples/pin_bus.py

check: pin-bus-check

.PHONY: byte-replay-check
byte-replay-check: build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_replace_pins.py
	CXX="$(CXX)" $(PYTHON) -B tests/replace_fault.py
	node tests/byte_replay.cjs
	$(PYTHON) -B examples/source_window.py --check
	$(PYTHON) -B examples/replace_pins.py

check: byte-replay-check

.PHONY: offer-check
offer-check: build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_offer_sources.py
	CXX="$(CXX)" $(PYTHON) -B tests/offer_fault.py
	node tests/offer_sources.cjs

check: offer-check

.PHONY: packing-check
packing-check: build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_routes.py
	$(PYTHON) -B tests/packing_data.py
	node tests/packing.cjs
	$(PYTHON) -B examples/packing_chart.py --check
	CXX="$(CXX)" $(PYTHON) -B tests/route_fault.py

check: packing-check

.PHONY: pack-ports-check
pack-ports-check: build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_pack_ports.py
	$(PYTHON) -B tests/port_sweep.py
	node tests/port_replay.cjs
	$(PYTHON) -B examples/two_ports.py

check: pack-ports-check

.PHONY: output-banks-check
output-banks-check: build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_output_banks.py
	$(PYTHON) -B tests/bank_sweep.py
	node tests/output_banks.cjs
	CXX="$(CXX)" $(PYTHON) -B tests/output_bank_fault.py
	$(PYTHON) -B examples/output_banks.py

check: output-banks-check

.PHONY: bank-timing-check
bank-timing-check: build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_bank_timing.py
	$(PYTHON) -B tests/timing_sweep.py
	node tests/bank_timing.cjs
	CXX="$(CXX)" $(PYTHON) -B tests/return_fault.py
	$(PYTHON) -B examples/bank_timing.py

check: bank-timing-check

.PHONY: pack-ahead-check
pack-ahead-check: build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_pack_ahead.py
	$(PYTHON) -B tests/ahead_sweep.py
	CXX="$(CXX)" $(PYTHON) -B tests/held_fault.py
	node tests/pack_ahead.cjs
	$(PYTHON) -B examples/pack_ahead.py

check: pack-ahead-check

.PHONY: guarded-check
guarded-check: build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_guarded.py
	$(PYTHON) -B tests/guard_sweep.py
	node tests/guarded.cjs
	$(PYTHON) -B examples/guarded.py

check: guarded-check

.PHONY: fair-check
build/fair-states: tests/fair_states.cpp src/stream_pins.hpp src/model.hpp src/operand_isolation.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DARRAYSCOPE_ISOLATION -DARRAYSCOPE_STREAM_PINS $< -o $@

fair-check: build/stream-pins build/fair-states
	build/fair-states
	$(PYTHON) -B -m unittest discover -s tests -p test_fair_bus.py
	$(PYTHON) -B tests/fair_sweep.py
	$(PYTHON) -B tests/fair_replay.py
	node tests/fair_bus.cjs
	$(PYTHON) -B examples/fair_bus.py

check: fair-check

.PHONY: wait-check
build/wait-states: tests/wait_states.cpp src/stream_pins.hpp src/model.hpp src/operand_isolation.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DARRAYSCOPE_ISOLATION -DARRAYSCOPE_STREAM_PINS $< -o $@

wait-check: build/stream-pins build/wait-states
	$(PYTHON) -B -m unittest discover -s tests -p test_wait_bounds.py
	node tests/wait_bounds.cjs
	$(PYTHON) -B examples/wait_bounds.py --matrix

check: wait-check

.PHONY: phase-risk-check
phase-risk-check: build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_phase_risk.py
	$(PYTHON) -B tests/phase_risk_data.py
	node tests/phase_risk.cjs
	$(PYTHON) -B examples/phase_risk.py
	$(PYTHON) -B examples/phase_risk.py --cap 5

check: phase-risk-check

.PHONY: commit-risk-check
commit-risk-check: build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_commit_risk.py
	$(PYTHON) -B tests/commit_capture.py
	node tests/commit_risk.cjs
	$(PYTHON) -B examples/commit_risk.py

check: commit-risk-check

.PHONY: observed-check
build/commit-gate: tests/commit_gate.cpp src/stream_pins.hpp src/model.hpp src/sink.hpp src/address_watch.hpp src/operand_isolation.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DARRAYSCOPE_ISOLATION -DARRAYSCOPE_STREAM_PINS $< -o $@

observed-check: build/stream-pins build/commit-gate
	build/commit-gate
	$(PYTHON) -B -m unittest discover -s tests -p test_observed.py
	$(PYTHON) -B tests/observed_fault.py
	node tests/observed.cjs
	$(PYTHON) -B examples/commit_risk.py --commit-mode observed

check: observed-check

.PHONY: retained-pins-check
retained-pins-check: build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_retained_pins.py
	$(PYTHON) -B tests/retained_fault.py
	node tests/retained.cjs
	$(PYTHON) -B examples/retained_pins.py

check: retained-pins-check

.PHONY: bank-reader-check
build/reader-lifetime: tests/reader_lifetime.cpp src/sink.hpp src/model.hpp src/address_watch.hpp src/operand_isolation.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DARRAYSCOPE_ISOLATION -DARRAYSCOPE_STREAM_PINS $< -o $@

bank-reader-check: build/stream-pins build/reader-lifetime
	build/reader-lifetime
	$(PYTHON) -B -m unittest discover -s tests -p test_bank_reader.py
	$(PYTHON) -B tests/reader_fault.py
	node tests/bank_reader.cjs
	$(PYTHON) -B examples/bank_reader.py

check: bank-reader-check

.PHONY: producer-banks-check
producer-banks-check: build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_producer_banks.py
	$(PYTHON) -B tests/producer_demo.py
	node tests/producer_banks.cjs
	$(PYTHON) -B examples/producer_banks.py
check: producer-banks-check

.PHONY: output-port-check
output-port-check: build/stream-pins
	CXX="$(CXX)" $(PYTHON) -B tests/output_port_fault.py
	$(PYTHON) -B -m unittest discover -s tests -p test_output_port.py
	$(PYTHON) -B tests/output_port_demo.py
	node tests/output_port.cjs
	$(PYTHON) -B examples/output_port.py
check: output-port-check

.PHONY: store-bound-check
build/composed-states: tests/composed_states.cpp src/stream_pins.hpp src/sink.hpp src/model.hpp src/operand_isolation.hpp src/address_watch.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DARRAYSCOPE_ISOLATION -DARRAYSCOPE_STREAM_PINS $< -o $@

store-bound-check: build/stream-pins build/composed-states
	CXX="$(CXX)" $(PYTHON) -B tests/store_bound_fault.py
	build/composed-states
	$(PYTHON) -B -m unittest discover -s tests -p test_store_bound.py
	$(PYTHON) -B -m unittest discover -s tests -p test_store_forecast.py
	$(PYTHON) -B examples/store_forecast.py
	$(PYTHON) -B tests/store_bound_demo.py
	node tests/store_bound.cjs
	$(PYTHON) -B examples/store_bound.py
.PHONY: commit-schedule-check
commit-schedule-check: build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_commit_schedule.py
	$(PYTHON) -B examples/commit_schedule.py

check: store-bound-check commit-schedule-check

.PHONY: commit-sweep-check
build/commit-batch: tests/commit_batch.cpp src/model.hpp src/stream.hpp src/stream_pins.hpp src/operand_isolation.hpp src/store_reference.hpp src/return_monitor.hpp src/flight_range.hpp src/sink.hpp src/address_watch.hpp src/wire.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DARRAYSCOPE_ISOLATION -DARRAYSCOPE_STREAM_PINS $< -o $@
commit-sweep-check: build/stream-pins build/commit-batch
	$(PYTHON) -B -m unittest discover -s tests -p test_commit_sweep.py -v
	$(PYTHON) -B tests/commit_dashboard.py
	node tests/commit_sweep.cjs

check: commit-sweep-check

.PHONY: phase-guard-check
phase-guard-check: build/stream-pins build/commit-batch
	$(PYTHON) -B -m unittest discover -s tests -p test_phase_guard.py -v
	node tests/phase_guard.cjs

check: phase-guard-check

.PHONY: slot-rom-check
build/slot-rom: tests/commit_batch.cpp src/model.hpp src/stream.hpp src/stream_pins.hpp src/operand_isolation.hpp src/store_reference.hpp src/return_monitor.hpp src/flight_range.hpp src/sink.hpp src/address_watch.hpp src/wire.hpp src/slot_rom.hpp src/tail_gate.hpp src/grant_index.hpp src/grant_stage.hpp src/pulse_phase.hpp src/clocked_grants.hpp src/pulse_port.hpp src/arm_history.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) -DARRAYSCOPE_ISOLATION -DARRAYSCOPE_STREAM_PINS -DARRAYSCOPE_SLOT_ROM $< -o $@
slot-rom-check: build/slot-rom build/commit-batch build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_slot_rom.py -v
	node tests/slot_rom.cjs

check: slot-rom-check

.PHONY: tail-check
tail-check: build/slot-rom build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_tail_policy.py -v
	node tests/tail.cjs

check: tail-check

.PHONY: batch-recovery-check
batch-recovery-check: build/slot-rom build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_batch_pair.py -v
	node tests/batch_recovery.cjs

check: batch-recovery-check

.PHONY: shape-recovery-check
shape-recovery-check: build/slot-rom build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_shape_sweep.py -v
	node tests/batch_recovery.cjs

check: shape-recovery-check

.PHONY: drain-check
drain-check: build/slot-rom build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_drain_sweep.py -v
	node tests/batch_recovery.cjs

check: drain-check

.PHONY: lookahead-check
lookahead-check: build/slot-rom build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_lookahead.py -v
	node tests/lookahead.cjs

check: lookahead-check

.PHONY: tile-forecast-check
tile-forecast-check: build/slot-rom build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_tile_forecast.py -v
	node tests/tile_forecast.cjs

check: tile-forecast-check

.PHONY: decision-work-check
build/grant-index: tests/grant_index.cpp src/grant_index.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@
decision-work-check: build/grant-index build/slot-rom build/stream-pins
	./build/grant-index
	$(PYTHON) -B -m unittest discover -s tests -p test_decision_work.py -v
	node tests/decision_work.cjs

check: decision-work-check

.PHONY: grant-reuse-check
build/grant-cache: tests/grant_cache.cpp src/grant_index.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@
grant-reuse-check: build/grant-cache build/slot-rom build/stream-pins
	./build/grant-cache
	$(PYTHON) -B -m unittest discover -s tests -p test_grant_reuse.py -v
	node tests/grant_reuse.cjs

check: grant-reuse-check

.PHONY: lazy-grant-check
lazy-grant-check: build/slot-rom build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_lazy_grant.py -v
	node tests/lazy_grant.cjs

check: lazy-grant-check

.PHONY: staged-grant-check
build/grant-stage: tests/grant_stage.cpp src/grant_stage.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@
staged-grant-check: build/grant-stage build/slot-rom build/stream-pins
	./build/grant-stage
	$(PYTHON) -B -m unittest discover -s tests -p test_staged_grant.py -v
	node tests/staged_grant.cjs

check: staged-grant-check

.PHONY: grant-pool-check
grant-pool-check: build/slot-rom build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_grant_pool.py -v
	node tests/grant_pool.cjs

check: grant-pool-check

.PHONY: late-grant-check
late-grant-check: build/slot-rom build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_late_grant.py -v
	node tests/late_grant.cjs

check: late-grant-check

.PHONY: hybrid-grant-check
hybrid-grant-check: build/slot-rom build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_hybrid_grant.py -v
	node tests/hybrid_grant.cjs

check: hybrid-grant-check

build/pulse-phase: tests/pulse_phase.cpp src/pulse_phase.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

.PHONY: pulse-phase-check
pulse-phase-check: build/slot-rom build/stream-pins build/pulse-phase
	./build/pulse-phase
	$(PYTHON) -B -m unittest discover -s tests -p test_pulse_phase.py -v
	node tests/pulse_phase.cjs

check: pulse-phase-check

build/pulse-port: tests/pulse_port.cpp src/pulse_port.hpp src/pulse_phase.hpp
	mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

.PHONY: pulse-port-check
pulse-port-check: build/pulse-port
	$(PYTHON) -B -m unittest discover -s tests -p test_pulse_port.py -v
	node tests/pulse_port.cjs

check: pulse-port-check

.PHONY: clocked-pair-check
clocked-pair-check: build/slot-rom build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_clocked_pair.py -v
	node tests/clocked_pair.cjs

check: clocked-pair-check

.PHONY: forecast-window-check
forecast-window-check: build/slot-rom build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_forecast_window.py -v
	node tests/forecast_window.cjs

check: forecast-window-check

.PHONY: arm-history-check
arm-history-check: build/slot-rom build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_arm_history.py -v
	node tests/arm_history.cjs

check: arm-history-check

.PHONY: bounded-search-check
bounded-search-check: build/slot-rom build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_bounded_search.py -v
	node tests/bounded_search.cjs

check: bounded-search-check

build/retry-probe: tests/retry_probe.cpp build/slot-rom
	$(CXX) $(CXXFLAGS) -DARRAYSCOPE_ISOLATION -DARRAYSCOPE_STREAM_PINS -DARRAYSCOPE_SLOT_ROM $< -o $@

.PHONY: retry-check
retry-check: build/retry-probe build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_retry.py -v
	node tests/retry.cjs

check: retry-check

.PHONY: pair-trace-check
pair-trace-check: build/retry-probe build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_pair_trace.py -v
	node tests/pair_trace.cjs

check: pair-trace-check

.PHONY: reader-tail-check
reader-tail-check: build/retry-probe build/stream-pins
	$(PYTHON) -B -m unittest discover -s tests -p test_reader_tail.py -v
	node tests/reader_tail.cjs

check: reader-tail-check
