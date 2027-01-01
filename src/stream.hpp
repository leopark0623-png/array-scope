#pragma once
#include <algorithm>
#include <limits>
#include "sink.hpp"
#ifdef ARRAYSCOPE_STREAM_PINS
#include "stream_pins.hpp"
#ifdef ARRAYSCOPE_SLOT_ROM
#include "slot_rom.hpp"
#include "tail_gate.hpp"
#endif
#endif
#ifdef ARRAYSCOPE_FLIGHT
#include "flight.hpp"
#include "launch_gate.hpp"
#include "input_watch.hpp"
#include "advance_watch.hpp"
#include "phase_learner.hpp"
#endif
#include "store_reference.hpp"
#include "flight_range.hpp"
#include "wire.hpp"
#include "return_monitor.hpp"
#include <ostream>
#include <numeric>
#include <limits>

namespace arrayscope {

// Ordered callbacks for a tagged port. No absolute issue identity or
// generation is carried on the response. References expire on return.
enum class LinkTiming { direct, serial, overlap };
enum class IssueBlock { Credit, Address, Quarantine, Queue };

struct WireObserver {
    virtual ~WireObserver() = default;
    virtual void balance(int,int,int,int) {}
    // Edge, reset, READY and a borrowed payload (nullptr when VALID is low).
    // Sample before the receiver can reject a packet or assign an event name.
    virtual void ingress(int, bool, bool, const Reply*) {}
    virtual void admit(const Reply&) {}  // memory hands off one completed original
    virtual void reply(const Reply&, bool ready, bool dropped) = 0;
    virtual void duplicate(const Reply&, bool ready) = 0;
    virtual void grant(int, int, int) {}  // registered decision for the next edge
    virtual void selection(int, int, int) {}  // first beat of an oldest-ready packet
    virtual void beat(int, int) {}  // payload bytes and occupied entries before service
    virtual void blocked(IssueBlock reason) = 0;
    virtual void collect(int tag, int slot, int sequence) = 0;
    virtual void latency(int, int) {}  // logical read and source delay
    virtual void issue(int tag, int slot, int sequence) = 0;
    virtual void tick(int clock, bool reset, bool tail) = 0;
};

// A single logical transfer spans arbitrarily many handshakes. The current
// beat is immutable until acceptance, including at the mesh/store boundary.
struct Beat {
    char panel = '-';
    int tile = -1, offset = 0;
    bool early = false;
    std::vector<int> bytes;
    int generation = 0;
    bool valid() const { return panel != '-'; }
};

// Compare the C channel at consecutive edges, including the edge that
// accepts a previously refused beat. No matrix or port log is consulted.
class StoreWatch {
    bool indexed;
    bool waiting = false;
    int tile = 0, generation = 0, offset = 0, length = 0, tag = 0;

    // The high bits give the XOR of active bit positions. The low bit
    // counts active bits modulo two. Every odd-weight change toggles it.
    static int signature(const Beat& b) {
        int value = 0;
        for (int lane = 0; lane < int(b.bytes.size()); ++lane)
            for (int bit = 0; bit < 8; ++bit)
                if (b.bytes[lane] & (1 << bit)) value ^= 2*(8*lane + bit) + 1;
        return value;
    }
    std::vector<std::uint8_t> saved;

    void fault(int clock, const char* field, int expected, int actual, int lane = -1) {
        if (first.clock < 0) first = {clock, field, expected, actual, lane};
    }
public:
    explicit StoreWatch(bool use_index = false) : indexed(use_index) {}

    int payload_bits() const {
        if (!indexed || !peak) return 8*peak;
        int bits = 1;
        for (int x = 8*peak - 1; x; x >>= 1) ++bits;
        return bits;
    }

    struct Failure {
        int clock = -1;
        const char* field = "";
        int expected = 0, actual = 0, lane = -1;
    } first;
    int comparisons = 0, cancelled = 0, peak = 0;

    void sample(int clock, bool reset, const Beat& b, bool accepted) {
        if (reset) {
            cancelled += waiting;
            waiting = false;
            return;
        }
        const bool valid = b.panel == 'C';
        if (waiting) {
            ++comparisons;
            if (!valid) fault(clock, "valid", 1, 0);
            else if (b.generation != generation) fault(clock, "generation", generation, b.generation);
            else if (b.tile != tile) fault(clock, "tile", tile, b.tile);
            else if (b.offset != offset) fault(clock, "offset", offset, b.offset);
            else if (int(b.bytes.size()) != length)
                fault(clock, "length", length, int(b.bytes.size()));
            else if (indexed) {
                const int current = signature(b);
                if (tag != current) fault(clock, "signature", tag, current);
            } else {
                for (std::size_t i = 0; i < saved.size(); ++i) {
                    if (saved[i] != b.bytes[i]) {
                        fault(clock, "data", saved[i], b.bytes[i], int(i));
                        break;
                    }
                }
            }
        }
        if (valid && !accepted && !waiting) {
            tile = b.tile;
            generation = b.generation;
            offset = b.offset;
            length = int(b.bytes.size());
            if (indexed) tag = signature(b);
            else saved.assign(b.bytes.begin(), b.bytes.end());
            peak = std::max(peak, length);
        }
        waiting = valid && !accepted;
    }

    void report(std::ostream& out) const {
        out << "{\"comparisons\":" << comparisons << ",\"cancelled\":" << cancelled
            << ",\"mode\":" << (indexed ? 2 : 1)
            << ",\"payload_bits\":" << payload_bits()
            << ",\"peak_beat_bytes\":" << peak << ",\"pending\":" << (waiting ? "true" : "false")
            << ",\"first\":";
        if (first.clock < 0) out << "null";
        else out << "{\"clock\":" << first.clock << ",\"field\":\"" << first.field
                 << "\",\"lane\":" << first.lane << ",\"expected\":" << first.expected
                 << ",\"actual\":" << first.actual << '}';
        out << '}';
    }
};

struct Sample {
    const char* phase;
    int tile, step, fill;
    bool ready;
    Beat beat;
    int generation, pending, visible;
    Beat concurrent{};
    bool read_ready = false, owed = false;
#ifdef ARRAYSCOPE_STREAM_PINS
    bool commit_armed = false;
#endif
#ifdef ARRAYSCOPE_FLIGHT
    int sampled_ready = -1, sampled_read = -1;
#endif
};

struct StreamStats {
    int store_waits = 0;  // Blocked output beats, including retries.
    int cycles = 0, blocked = 0, read_bytes = 0, write_bytes = 0;
    int prefetched = 0, peak = 0, drain = 0, resets = 0, resumed = 0;
};

// The two active slots live in Panels through their last use. Other slots
// stay in LRU order. A and B use disjoint tags, even at the same origin.
class ResidentCache {
    using Bytes = std::vector<std::int8_t>;
    struct Line { int tag; Bytes bytes; };
    std::vector<Line> idle;
    int slots;

    void take(int tag, bool predicted, Bytes& dest) {
        auto it = std::find_if(idle.begin(),idle.end(),
                               [tag](const Line& x){ return x.tag==tag; });
        if ((it!=idle.end()) != predicted)
            throw std::logic_error("resident cache disagrees with route");
        if (!predicted) return;
        if (!dest.empty()) throw std::logic_error("prefetch for a resident panel");
        dest = std::move(it->bytes);
        idle.erase(it);
    }

public:
    explicit ResidentCache(int capacity) : slots(capacity) {
        if (slots<2) throw std::invalid_argument("two panel slots required");
    }
    void reserve(const Tile& t, Panels& inputs) {
        // Extract both hits before selecting any victims.
        take(t.i,t.a_hit,inputs.a);
        take(-1-t.j,t.b_hit,inputs.b);
        while (int(idle.size())>slots-2) idle.erase(idle.begin());
    }
    int occupied(const Panels& inputs) const {
        int n = inputs.size();
        for (const auto& line : idle) n += int(line.bytes.size());
        return n;
    }
    void release(const Tile& t, Panels&& inputs) {
        if (!inputs.a.empty()) idle.push_back({t.i,std::move(inputs.a)});
        if (!inputs.b.empty()) idle.push_back({-1-t.j,std::move(inputs.b)});
    }
};

// Optional verification port for the final generation of a tagged dot product.
// The controller never receives a packet due time or the latency table.
class IssuePolicy {
public:
    virtual ~IssuePolicy() = default;
    virtual bool wait(int slot, const std::string& ready, bool eligible) = 0;
};

enum class Allocation { cyclic, whole, pool };

#ifdef ARRAYSCOPE_FLIGHT
// Passive observation of accepted live bank packets after two cancellations.
// Never pass the memory phase, deadline, payload or a reference to the stream.
struct RetryObserver {
    virtual ~RetryObserver() = default;
    virtual void accepted(int clock) = 0;
    virtual void issued(int) {}
    virtual void deferred(int) {}
    virtual void learned(int) {}
    virtual void conflict(int) {}
    virtual void probed(int) {}
    virtual void offered_at(int) {}
};
#endif

class Stream {
    struct Restart {};
    Problem p;
    OutputSink sink;
    AddressWatch address_watch;
    StoreWatch store_watch;
    StoreReference store_reference;
    int discarded = 0, generation = 0;
#ifdef ARRAYSCOPE_FLIGHT
    RetryObserver* retry_observer = nullptr;
    std::vector<int> deferred_issues, phase_history, phase_conflicts;
    PhaseLearner learner;
    ProbePolicy probe_policy;
    int decision_clock = -1, probe_clock = -1;
    int decision_prior = -1, decision_bucket = -1;

    // Called only for a real issue opportunity, after retiring the old reply.
    bool defer_issue() {
        if (generation!=3 || cfg.avoid_phase<0) return false;
        if (cfg.learn_phase.empty() ? cfg.avoid_phase!=s.cycles%64 :
            !learner.block(s.cycles,cfg.avoid_phase,cfg.learn_delay)) return false;
        // Count actual blocked edges, including adjacent waits. The probe
        // spends one of them on the original request, without an extra read.
        bool override_wait = cfg.probe_wait && probe_clock<0 &&
                             int(deferred_issues.size())+1==cfg.probe_wait;
        if (cfg.adaptive_probe && decision_clock<0) {
            decision_clock = s.cycles; // A refusal also spends the decision.
            decision_prior = probe_policy.completed();
            decision_bucket = probe_policy.bucket();
            // select rejects a hidden first reply before consulting
            // confirmation, including on very short replacement jobs.
            override_wait = probe_policy.select(s.cycles,cfg.avoid_phase,cfg.register_free,cfg.learn_delay)
                            && (!cfg.guarded_probe || learner.confirmed());
        }
        if (override_wait) {
            probe_clock = s.cycles;
            if (retry_observer) retry_observer->probed(probe_clock);
            return false;
        }
        deferred_issues.push_back(s.cycles);
        if (retry_observer) retry_observer->deferred(s.cycles);
        return true;
    }
    struct PanelLoss { int clock, generation, a, b; };
    std::vector<PanelLoss> panel_losses;
    int accepted_a = 0, accepted_b = 0, lost_input = 0;
#endif
    Matrix previous;
    struct Usage { int cache, visible, reserved, live, held; };
    std::vector<Usage> usage;
    int cache_bytes = 0, slot_bytes = 0, bank_a = 0, bank_b = 0, bank_c = 0, peak_live = 0;
    using Split = std::pair<int,int>;
    int reset_clock, retry_delay, history = 0, decision = -1;
    int repeated = 0;
    // Read both words during the first full clock after sampling. Only the
    // final mux select depends on the reset edge. Keep actual values, not aliases.
    struct Candidate {
        Config::Retry action{};
        std::vector<int> caps;
    };
    Candidate pair[2];
    int pair_base = -1, pair_ready = -1;
    const Config::Retry& selected_action() const {
        return cfg.prepare_pair ? pair[decision%2].action : cfg.retry_table.at(decision);
    }
    const std::vector<int>& selected_caps() const {
        return cfg.prepare_pair ? pair[decision%2].caps : limits(decision);
    }
    const std::vector<int>& limits(int row) const {
        return cfg.retry_caps.at(cfg.retry_caps.size()==1 ? 0 : row);
    }
    Split split(int gen) const {
        if (gen==2 && decision>=0) {
            const auto& entry = selected_action();
            return {entry.slots,entry.stage};
        }
        if (gen==0 || cfg.later_splits.empty()) return {cfg.cache,cfg.stage};
        return cfg.later_splits.at(gen-1);
    }
    int reserved = 0;
    int capacity() const {
        int pool = cfg.cache*slot_bytes + cfg.stage;
        for (auto [slots,stage] : cfg.later_splits)
            pool = std::max(pool,slots*slot_bytes + stage);
        // Admission includes every table entry, even if the trace never uses it.
        for (const auto& entry : cfg.retry_table)
            pool = std::max(pool,entry.slots*slot_bytes + entry.stage);
        return bank_a + bank_b + bank_c + pool;
    }

#ifdef ARRAYSCOPE_STREAM_PINS
    Matrix middle;
#endif
    void retain_previous() const {
#ifdef ARRAYSCOPE_STREAM_PINS
        if (cfg.producer_banks && generation==2) {
            if (sink.visible()!=1 || sink.snapshot()!=middle)
                throw std::logic_error("second matrix changed before commit");
            return;
        }
#endif
        if (cfg.retain && generation>0 && (sink.visible()!=0 || sink.snapshot()!=previous))
            throw std::logic_error("published matrix changed before commit");
    }

    const Config& cfg;
#ifdef ARRAYSCOPE_STREAM_PINS
    StreamPins pin_trace{cfg};
    int publication_boundary = -1;
    CommitGate commit_gate;
#ifdef ARRAYSCOPE_SLOT_ROM
    SlotRom* slot_rom = nullptr;
    TailGate* tail_gate = nullptr;
    int change_at = 1;
    int tail_origin = 0;
    bool allow_advance = true;
    std::string later_reads;
    const std::string& slot_reads() const {
        return generation>=change_at && !later_reads.empty() ? later_reads : cfg.read_ready;
    }
#endif
    struct SnapshotRun { int start, generation; Matrix value; };
    std::vector<SnapshotRun> snapshot_runs;
    int sampled_words = 0;

    // Read through the consumer interface even when the generation tag
    // is unchanged. Compress only after comparing every signed word.
    void sample_output() {
        sampled_words += sink.visible_bytes()/4;
        if (sampled_words > 4000000)
            throw std::invalid_argument("retained pin trace exceeds 4000000 word samples");
        auto current = sink.snapshot();
        if (snapshot_runs.empty() || snapshot_runs.back().generation != sink.visible()
            || snapshot_runs.back().value != current)
            snapshot_runs.push_back({s.cycles,sink.visible(),std::move(current)});
    }
    // A C offer exists before the sink has accepted any of its bytes.
    struct OutputOffer {
        int generation, first, tile, offset;
        std::vector<int> bytes;
    };
    struct OfferSample { int now, generation, first, tile, offset; };
    std::vector<OfferSample> offers;
#endif
    std::vector<Tile> tiles;
    StreamStats s;
    std::vector<Sample> log;
    std::vector<OutputSink::Store> stores;
    int payload = 0;
    Beat port;
    Panels staged;

    // A two-slot snake transition retains exactly one operand. Invalidate
    // the other after its final boundary token. Already injected values
    // travel in PE registers, independent of this input storage.
    int freed = 0, releases = 0, borrowed_peak = 0, live_peak = 0;
    int slot() const { return cfg.size * p.k; }
    void recycle_slot(int id, int step, Panels& inputs) {
        if (id+1 == int(tiles.size())) return;
        const auto& next = tiles[id+1];
        if (next.a_hit == next.b_hit) throw std::logic_error("expected one snake hit");
        auto& victim = next.a_hit ? inputs.b : inputs.a;
        int lanes = next.a_hit ? tiles[id].w : tiles[id].h;
        if (step != p.k + lanes - 1) return;
        if (int(victim.size()) != lanes*p.k) throw std::logic_error("invalid victim");
        victim.clear();
        freed = slot();
        ++releases;
    }
    void account(int current, int ahead) {
        if (current > 2*slot()-freed || ahead > cfg.stage+freed)
            throw std::logic_error("input allocation exceeds payload budget");
        live_peak = std::max(live_peak,current+ahead);
        borrowed_peak = std::max(borrowed_peak,ahead-cfg.stage);
    }
    // With a fixed-address slot, staged tracks the length of the accepted
    // stream. Its leading holes become valid only as the copy engine runs.
    std::vector<std::int8_t> prefix;
    int cursor = 0, copied = 0, copy_clocks = 0, exposed = 0, direct = 0;
    struct Move { int clock, offset; std::vector<std::int8_t> bytes; };
    std::vector<Move> moves;

    // A and B have disjoint single-ported banks. The panel vectors use
    // logical offsets. Rotating each word permutes only its bank indices.
    struct Grant { int clock, lane, bank, offset, value; };
    std::vector<Grant> grants;
    int bank_waits = 0, bank_reads = 0, max_rounds = 0;
    unsigned busy[2] = {};
    int rotate_bit = -1;

    int bank_index(int side, int offset) const {
        int skew = side ? cfg.skew_b : cfg.skew_a;
        int bank = (offset + (offset/cfg.banks)*skew) % cfg.banks;
        if (!side && rotate_bit>=0)
            bank = (bank+((offset>>rotate_bit)&1))%4;
        return bank;
    }

#ifdef ARRAYSCOPE_FLIGHT
    // One lane per (side, bank) per grant. Each nonempty queue drains
    // in parallel so the longest queue determines the diagonal cost.
    int planned_grants() const {
        long long total = 0;
        for (const auto& t : tiles) {
            for (int step=0; step<p.k+std::max(t.h,t.w)-1; ++step) {
                int depth[2][16] = {};
                int longest = 0;
                for (int side=0; side<2; ++side) {
                    for (int i=0; i<(side ? t.w : t.h); ++i) {
                        const int q = step-i;
                        if (q<0 || q>=p.k) continue;
                        const int offset = side ? q*t.w+i : i*p.k+q;
                        longest = std::max(longest,++depth[side][bank_index(side,offset)]);
                    }
                }
                total += longest;
            }
        }
        if (total<=0 || total>std::numeric_limits<int>::max())
            throw std::logic_error("invalid grant plan");
        return int(total);
    }
#endif

    int claim(int side, int offset) {
        int bank = bank_index(side,offset);
        unsigned bit = 1u << bank;
        if (busy[side] & bit) return -1;
        busy[side] |= bit;
        return bank;
    }

    void claim_write(int side, int begin, int end) {
        for (int pos=begin; pos<end; ++pos)
            if (claim(side,pos)<0) throw std::logic_error("bank write conflict");
    }

    // Arbitration consumes physical ports now. Only the response edge
    // makes registered data visible to the lane collector.
    struct Packet {
        int issued = -1, step = -1;
        bool last = true;
        std::vector<std::pair<int,Token>> data;
        int tag = 0, slot = -1, sequence = 0;
        int begin_link = -1, end_link = -1;
        unsigned parity = 0; // indexed by physical lane
        int fixed_delay = 0; // survives cancellation and subsequent job changes
        bool valid() const { return !data.empty(); }
    };
    Packet pending, stale;
    int stale_offer = -1, dropped_at = -1, peak_packets = 0;

    int due(const Packet& p) const {
        if (p.end_link>=0) return p.end_link;
        if (oldest_ready) return std::numeric_limits<int>::max();
        return source_due(p);
    }
    int slow_read = -1, read_delay = 1, next_read = 0;
    int source_due(const Packet& p) const {
        if (p.fixed_delay) return p.issued + p.fixed_delay;
        if (cfg.latency.empty()) return p.issued + 1;
        // A step affects grants on its edge, never a packet already in flight.
        auto slot = std::size_t(p.issued);
#ifdef ARRAYSCOPE_FLIGHT
        if (cfg.latency_cut>=0 && p.issued>=cfg.latency_cut) slot += cfg.latency_shift;
        if (cfg.latency_cut2>=0 && p.issued>=cfg.latency_cut2) slot += cfg.latency_shift2;
#endif
        return p.issued + cfg.latency[slot%cfg.latency.size()];
    }
    int cancelled_issue = -1, cancelled_suffix = 0, cancelled_prefix = 0;
    struct Return { int clock; bool ready; Packet packet; bool obsolete = false; };
    std::vector<Return> returns;
    int packets = 0, blocked_returns = 0, overlaps = 0;

    bool can_issue_bank() const {
#ifdef ARRAYSCOPE_FLIGHT
        if (cfg.register_free && generation==3 && (eligible<0 || s.cycles<eligible))
            return false;
        if (waiting.valid()) return false;
        if (generation==3 && cfg.refill_after=="all" && stale.valid()) return false;
#endif
        return !stale.valid() || cfg.return_path=="tagged";
    }

    // Keep each cancelled payload independent of
    // the slots which can already have been overwritten by the new tile.
    // The earlier due packet keeps the port through a hold. Ties go to
    // the older issue. edge() may be called repeatedly before record().
    void serve_stale(int now) {
        if (!stale.valid() || stale_offer==now || due(stale)>now) return;
        if (pending.valid() && due(pending)<due(stale)) return;
        stale_offer = now;
        const auto& mask = cfg.response_ready;
        bool ready = mask[now%mask.size()]=='1';
        if (cfg.trace) returns.push_back({now,ready,stale,true});
        if (ready) {
            dropped_at = now;
#ifdef ARRAYSCOPE_FLIGHT
            if (!cfg.refill_after.empty()) {
                drops.push_back({stale.issued,now});
                // Latch only the transition to enough space. A later discard
                // cannot revoke an earlier permission to use the other slot.
                if (cfg.register_free && generation==3 && eligible<0 &&
                    (cfg.refill_after=="first" || !waiting.valid()))
                    eligible = now+1;
                stale = std::move(waiting);
                waiting = Packet{};
                return;
            }
#endif
            stale = Packet{};
        }
    }

#ifdef ARRAYSCOPE_FLIGHT
    // Two logical slots. The second contains either a live grant (pending)
    // or a second cancellation (waiting). Only the head drives the port.
    Packet waiting;
    int eligible = -1; // first post-reset clock with visible slot permission
    void cancel_grant() {
        if (!pending.valid() || waiting.valid())
            throw std::logic_error("invalid cancellation occupancy");
        aborted.push_back(pending.issued);
        if (!stale.valid()) stale = std::move(pending);
        else {
            waiting = std::move(pending);
            if (due(waiting)<due(stale)) std::swap(waiting,stale);
        }
        // A slot already free at the second reset needs no new discard.
        if (cfg.register_free && generation==2 && !waiting.valid() && cfg.refill_after=="first")
            eligible = s.cycles+1;
    }

    // The transaction trace and its counters end at publication. Only the
    // cancelled packet can still be active, with no new work admitted.
    struct TailEdge { int clock, visible, offer; bool ready; };
    std::vector<TailEdge> retirement;
    int issue_at_commit = -1, drop_at_commit = -1;

    void retire_reply(const Matrix& published) {
        if (pending.valid() || waiting.valid() || sink.visible()!=generation)
            throw std::logic_error("invalid commit boundary");
        issue_at_commit = stale.issued;
        drop_at_commit = dropped_at;
        if (!stale.valid()) return;
        const auto& mask = cfg.response_ready;
        const int limit = std::max(s.cycles,due(stale)) + int(mask.size());
        for (int now=s.cycles; stale.valid(); ++now) {
            if (now>=limit) throw std::logic_error("missed return service window");
            serve_stale(now);
            if (sink.visible()!=generation || sink.snapshot()!=published)
                throw std::logic_error("retirement changed published result");
            int offer = stale_offer==now ? int(returns.size())-1 : -1;
            retirement.push_back({now,sink.visible(),offer,mask[now%mask.size()]=='1'});
        }
    }

    void report_retirement(std::ostream& o) const {
        o << R"(,"retirement":{"quiet_cycle":)" << s.cycles-1+int(retirement.size())
          << R"(,"edges":[)";
        for (const auto& e : retirement) {
            if (&e!=&retirement.front()) o << ',';
            o << R"({"cycle":)" << e.clock << R"(,"visible":)" << e.visible
              << R"(,"ready":)" << e.ready;
            if (e.offer>=0) {
                const auto& packet = returns.at(e.offer).packet;
                o << R"(,"issued":)" << packet.issued << R"(,"lanes":[)";
                for (const auto& item : packet.data) {
                    if (&item!=&packet.data.front()) o << ',';
                    o << '[' << item.first << ',' << item.second.value << ']';
                }
                o << ']';
            }
            o << '}';
        }
        o << "]}";
    }
#endif

    // A credit stays allocated until collection, including while a younger
    // response sits behind an older request. A reset invalidates filled slots
    // immediately. Only memory-owned packets still need the shared port.
    // First visible age stays with the credit until acceptance or reset.
    // -1 means unseen, 0 suppresses a potentially queued observation.
    struct Credit { Packet packet; bool filled = false; int sample = -1; };
    FlightRange ranges;
    struct Training { int clock, issued, sample, high = 0; };
    std::vector<Training> training;
    ReturnMonitor* monitor = nullptr;
    int previous_take = -2;
    std::vector<Credit> active;
    std::vector<Packet> obsolete;
    std::vector<int> aborted, flushed;
    std::vector<std::pair<int,int>> drops, collections;
    int serviced = -1, active_offer = -1, overtakes = 0;
    int issue_step = 0;
    unsigned reserved_lanes = 0;

    struct Cancellation { int issued, prefix, suffix; };
    std::vector<Cancellation> cancellations;
    int tag_wait = 0;
    struct Attempt {
        int clock, generation, tile, diagonal, used;
        const char* decision;
    };
    std::vector<Attempt> attempts;
    // Only completed live transfers train this issue policy. Zero means cold.
    struct Predictor {
        int delay[2] = {}, upper[2] = {}, candidates = 0;
        int launch[2] = {};
        int pending_phase = -1, extra_waits = 0;
        bool force_grant = false;

        void train(int issued, int low, int high, bool refresh = false) {
            if (low>0) {
                if (refresh) {
                    const int p = issued%2;
                    // Keep a detected rise across same-phase replies until
                    // the next opportunity. A reply on the other phase cancels it.
                    if (pending_phase!=p) pending_phase = -1;
                    if (upper[p] && upper[1-p] && issued>launch[p] && issued>launch[1-p]
                        && std::min(7,low)>=upper[p]+2)
                        pending_phase = p;
                }
                launch[issued%2] = issued;
                delay[issued%2] = std::min(7,low);
                upper[issued%2] = std::min(7,high);
            }
        }

        bool wait(int now, int interval, int max_age, int budget) {
            const bool explore = pending_phase==now%2;
            pending_phase = -1;
            if (force_grant) {
                force_grant = false;
                return false;
            }
            // A long hold can age a sample out before it even transfers.
            if (max_age && now-std::min(launch[0],launch[1])>max_age)
                return false;
            int next = upper[1-now%2];
            if (!next || delay[now%2]<=next+1) {
                if (!explore || extra_waits>=budget) return false;
                ++extra_waits;
            }
            if (interval && ++candidates==interval) {
                candidates = 0;
                return false;
            }
            force_grant = true;
            return true;
        }
    } predictor;
    IssuePolicy* policy = nullptr;
    int ready_lead = 0, offer_edge = -1, offer_slot = -1;
    std::vector<int> predicted;
    std::size_t deferred = 0;
    std::vector<int> live_at_commit;
    std::vector<std::pair<int,int>> tail_drops;

    // Each tag owns exactly two packet slots. Loading a replacement can
    // overlap the old reads, but issue waits for every alias to disappear.
    ReplySlots receiver;
    Allocation allocation;
    int bound_tag = -1, grant_tag = -1;
    std::vector<Packet> memory;
    Packet parked;
    bool elastic = false, combined_limit = false;
    // Negative selects fixed tag priority. Otherwise prefer the other
    // tag after each accepted issue, even if the job is later cancelled.
    int preferred_tag = -1;
    int queue_depth=0, link_bytes=0;
    bool oldest_ready=false;
    LinkTiming timing=LinkTiming::direct;

    // Memory survives a consumer reset. A completed request keeps its
    // entry until its original reply transfers, even if it was cancelled.
    int return_delay=-1, available_credits=0, returning=0, arrived=0;
    // The sink samples an accumulated count on enabled edges. New
    // releases cannot spend bandwidth until the following clock.
    int debt_limit=1, refund_width=1;
    std::string refund_enable="1";
    std::vector<int> burst_edges;
    int charged_entries() const {
        return int(memory.size()) + int(combined_limit && parked.valid());
    }
    bool queue_full() const {
        if (return_delay>=0) return available_credits==0;
        return queue_depth && charged_entries()>=queue_depth;
    }
    void release_credit() {
        if (return_delay<0) return;
        if (return_delay) {
            if (returning>=debt_limit) throw std::logic_error("credit return overflow");
            ++returning;
        } else {
            ++available_credits;
            ++arrived;
        }
    }
    void report_balance() const {
        if (return_delay<0) return;
        const int used=charged_entries();
        if (available_credits<0 || arrived>refund_width || used+available_credits+returning!=queue_depth)
            throw std::logic_error("issue credit imbalance");
        if (observer) observer->balance(used,available_credits,returning,arrived);
    }

    // Sideband adds one wire per byte of link width. Packed mode sends
    // one byte of lane parity per nonempty packet on the same serializer.
    bool parity_enabled=false, packed_parity=false;
    std::array<unsigned,2> copy_parity{};
    int link_size(const Packet& p) const {
        return int(p.data.size()) + int(packed_parity);
    }
    static unsigned parity_bit(int lane, int value) {
        if (lane<0 || lane>=4 || value< -128 || value>127)
            throw std::logic_error("invalid protected lane");
        unsigned x=unsigned(value)&255u;
        x^=x>>4;
        x^=x>>2;
        x^=x>>1;
        return (x&1u)<<lane;
    }
    void verify_parity(const Reply& reply, unsigned stored, int now) const {
        for (const auto& item : reply.lanes) {
            const int lane=item.first;
            const unsigned bit=parity_bit(lane,item.second);
            if ((stored & (1u<<lane))!=bit)
                throw std::logic_error("response parity "+std::to_string(now)+" "+
                                       std::to_string(lane));
        }
    }

    void advance_link(int now) {
        if (!queue_depth) return;
        // A consumer reset cannot cancel an in-flight memory credit.
        // A sparse experiment allows peak width only on selected open edges.
        const bool peak=burst_edges.empty() ||
                        std::binary_search(burst_edges.begin(),burst_edges.end(),now);
        arrived=returning && refund_enable[now%refund_enable.size()]=='1'
                ? std::min(returning,peak ? refund_width : 1) : 0;
        available_credits+=arrived;
        returning-=arrived;
        // Overlap can book tomorrow's link on the final beat of today's
        // packet. Serial waits for a completely idle edge before granting.
        const int available=now+(timing==LinkTiming::overlap);
        if (oldest_ready && std::none_of(memory.begin(),memory.end(),
                [available](const Packet& p){ return p.end_link>=available; })) {
            for (auto& p:memory) {
                if (p.end_link>=0 || source_due(p)>now) continue;
                p.begin_link=now+(timing!=LinkTiming::direct);
                p.end_link=p.begin_link+(link_size(p)-1)/link_bytes;
                if (observer && timing!=LinkTiming::direct)
                    observer->grant(p.tag,p.slot,p.sequence);
                break;  // memory stays in issue order across resets
            }
        }
        if (!observer) return;
        for (const auto& p:memory) {
            if (now<p.begin_link || now>p.end_link) continue;
            if (oldest_ready && now==p.begin_link)
                observer->selection(p.tag,p.slot,p.sequence);
            const int left=link_size(p)-(now-p.begin_link)*link_bytes;
            observer->beat(std::min(link_bytes,left),int(memory.size()));
            return;
        }
    }
    struct BusEvent { int clock; const char* kind; Reply reply; };
    WireObserver* observer = nullptr;
    std::vector<BusEvent> bus;

    // The memory-side injector saves one transferred packet. No echo bit
    // crosses the wire. Echoes and original packets share one service port.
    PairReplay pair_replay;
    // Offline experiment only. Cap issue counts in the two interrupted jobs.
    std::array<int,2> issue_caps{{-1,-1}};
    Reply replay{};
    int transfers=0, saved_at=-1, offered_at=-1, discarded_at=-1;
    int copy_start=-1, max_wait=0;
    bool last_copy=false, original_held=false;
    int service_gap=1, resets_seen=0;
    std::vector<std::pair<int,int>> windows;
    bool replay_pending() const {
        return pair_replay.pending() ||
               (saved_at>=0 && int(windows.size())<cfg.echo_count);
    }

    void reserve_wire(Packet& p) {
        std::uint32_t mask=0;
        for (const auto& item : p.data) mask |= std::uint32_t(1)<<item.first;
        p.slot=receiver.reserve(p.tag,mask,s.cycles,allocation==Allocation::pool);
        if (preferred_tag>=0) preferred_tag=1-p.tag;
        p.sequence=receiver.sequence(p.tag,p.slot);
        if (cfg.sample_at=="range") ranges.issue(p.tag,p.slot,s.cycles);
        if (queue_full()) throw std::logic_error("memory queue overflow");
        if (return_delay>=0) --available_credits;
        // Only accepted reservations advance the job's logical read index.
        if (slow_read>=0) {
            p.fixed_delay=next_read==slow_read ? read_delay : 1;
            if (observer) observer->latency(next_read,p.fixed_delay);
            ++next_read;
        }
        if (queue_depth && !oldest_ready) {
            // Sources become available at source_due(p). A later source may
            // have to wait for the head. Packets never share a beat.
            const int prior=memory.empty() ? -1 : memory.back().end_link;
            p.begin_link=std::max(source_due(p),prior+1);
            p.end_link=p.begin_link+(link_size(p)-1)/link_bytes;
        }
        if (parity_enabled) {
            p.parity=0;
            for (const auto& item : p.data)
                p.parity |= parity_bit(item.first,item.second.value);
        }
        memory.push_back(p);
        // Keep only the lane destinations and reduction coordinates locally.
        for (auto& item : p.data) item.second.value=0;
        if (observer) observer->issue(p.tag,p.slot,p.sequence);
        if (cfg.trace) bus.push_back({s.cycles,"issue",{p.tag,p.slot,{},p.sequence}});
    }

    bool receive_wire(const Reply& reply, bool ready, int now) {
        offer_edge = now;
        offer_slot = reply.slot;
        const bool old=receiver.offer(reply,ready,now);
        if (observer) observer->reply(reply,ready,old);
        if (cfg.trace) bus.push_back({now,old ? (ready?"drop":"hold-old") :
                                     (ready?"take":"hold"),reply});
        const bool bounded = cfg.sample_at=="range";
        FlightRange::Bounds bounds{};
        if (bounded) bounds=ranges.offer(reply.tag,reply.slot,now,ready);
        const bool busy = previous_take==now-1;
        if (ready) previous_take=now;  // A stale drop also occupies the port.
        if (old) return true;
        active_offer=now;
        for (auto& credit : active) {
            auto& p=credit.packet;
            if (p.tag!=reply.tag || p.slot!=reply.slot) continue;
            const bool learn = cfg.predict_from>=0 && p.issued>=cfg.predict_from;
            if (learn && !bounded && cfg.sample_at!="accept" && credit.sample<0) {
                const int age = now-p.issued;
                // Positive flight makes an age of one unambiguous.
                const bool uncertain = busy && age>1;
                credit.sample = cfg.sample_at=="clear" && uncertain ? 0 : std::min(7,age);
            }
            if (!ready) { ++blocked_returns; return false; }
            if (&credit!=&active.front() && !active.front().filled) ++overtakes;
            for (std::size_t i=0;i<p.data.size();++i)
                p.data[i].second.value=reply.lanes.at(i).second;
            if (learn) {
                const int age = credit.sample<0 ? std::min(7,now-p.issued) : credit.sample;
                if (bounded) {
                    predictor.train(p.issued,bounds.low,bounds.high,cfg.refresh_budget>0);
                    training.push_back({now,p.issued,bounds.low,bounds.high});
                } else {
                    predictor.train(p.issued,age,age);
                    if (cfg.sample_at!="accept") training.push_back({now,p.issued,age});
                }
            }
            credit.filled=true;
            return false;
        }
        throw std::logic_error("missing reply destination");
    }

    void service_wire(int now, bool draining) {
        // The memory side owns absolute IDs for arbitration and debug only.
        auto it=std::min_element(memory.begin(),memory.end(),[&](const Packet& a,const Packet& b){
            return std::make_pair(due(a),a.issued)<std::make_pair(due(b),b.issued);
        });
        const bool available=it!=memory.end() && due(*it)<=now;
        const bool full=parked.valid();
        // A full stage drives the port for the entire edge. A replacement
        // can enter on the drain edge but cannot also reach the receiver.
        // Reserve space before offering a packet that could release a
        // credit. A held offer cannot lose its space to another original.
        // An uncapped parked packet paid on entry and can drain freely.
        const bool room=returning<debt_limit;
        const Packet* offer=full ? &parked : (available ? &*it : nullptr);
        if (!room && (!full || combined_limit)) offer=nullptr;
        const bool consumed=arbitrate_wire(now,draining,offer);
        // A charged stage keeps its credit until the receiver takes
        // the original. A simultaneous refill already owns its credit.
        if (combined_limit && consumed) release_credit();
        if (full && !consumed) return;
        if (full) parked=Packet{};
        if (!available || (!elastic && !consumed)) return;
        // A capped stage can accept privately even while its output is gated.
        if (!room && !combined_limit) return;
        if (elastic) {
            if (observer) {
                Reply handoff{it->tag,it->slot,{},it->sequence};
                for (const auto& item:it->data)
                    handoff.lanes.push_back({item.first,item.second.value});
                observer->admit(handoff);
            }
            if (full || !consumed) parked=std::move(*it);
        }
        memory.erase(it);
        if (!combined_limit) release_credit();
    }

    // Only a receiver transfer releases the original ID and arms replay.
    bool arbitrate_wire(int now, bool draining, const Packet* it) {
        // Two independent originals feed a separate injector.
        // Bounded sharing modes arbitrate before reading current READY.
        auto& pair=pair_replay;
        const bool original=it!=nullptr;
        bool candidate=original;
        if (pair.pending() && original && pair.sharing==Sharing::credit && !original_held) {
            // Both signals are sampled before service. A held read keeps
            // the port even if the credit vanishes during reset.
            const bool live=std::any_of(active.begin(),active.end(),[&](const auto& c){
                return c.packet.tag==it->tag && c.packet.slot==it->slot;
            });
            candidate=live && (receiver.can_issue(0,now,true) || receiver.can_issue(1,now,true));
        }
        const bool borrow=pair.pending() && pair.bounded() &&
                          pair.grant_original(now,cfg.lifetime,candidate,original_held);
        if (pair.pending() && !borrow) {
            int w=pair.bounded() ? pair.offer(now) : -1;
            const bool ready=cfg.response_ready[now%cfg.response_ready.size()]=='1';
            if (!pair.bounded()) w=pair.step(now,ready);
            if (w>=0) {
                if (pair.bounded()) pair.sample(w,ready);
                const auto& copy=pair.packet[w];
                if (observer) observer->ingress(now,false,ready,&copy);
                if (parity_enabled) verify_parity(copy,copy_parity[w],now);
                if (!receiver.discard_duplicate(copy,ready,now))
                    throw std::logic_error("paired duplicate escaped receiver");
                if (observer) observer->duplicate(copy,ready);
                return false;
            }
            if (pair.bounded() || !ready) {
                if (observer) observer->ingress(now,false,ready,nullptr);
                return false;
            }
        }
        const int target=saved_at+cfg.echo_delay;
        // The gap policy permits one yield per copy. The reservation
        // policy can spend multiple safe turns after the first copy.
        const int remaining=cfg.echo_count-int(windows.size());
        const bool slack=now-saved_at+remaining*service_gap<=cfg.lifetime;
        // On a full-rate port, place the last two safe original grants
        // near the middle of the copies if both reads are already due.
        // A reset stops refill, so return to greedy service on interruption.
        const int spare=saved_at+cfg.lifetime-now-remaining+1-cfg.reset_budget;
        const bool pace=cfg.echo_policy=="paced" && !resets_seen && spare==2 &&
                        remaining>cfg.echo_count/2 && cfg.response_ready.find('0')==std::string::npos &&
                        std::count_if(memory.begin(),memory.end(),
                                      [&](const Packet& p){ return due(p)<=now; })>=2;
        const bool yield_turn=(cfg.echo_policy=="reserve" || cfg.echo_policy=="paced")
            ? !pace && original && !windows.empty() && remaining>0 && copy_start<0 &&
              !original_held && spare_turn(cfg.response_ready,now,saved_at+cfg.lifetime,
                                           remaining,cfg.reset_budget-resets_seen)
            : last_copy && (cfg.echo_policy=="alternate" ||
                            (cfg.echo_policy=="slack" && slack));
        // Lock either winner through backpressure, even when slack expires.
        const bool extra=copy_start>=0 || (!original_held && saved_at>=0 && replay_pending() && now>=target &&
                         (!original || (!yield_turn && target<=due(*it))));
        if (!extra && !original) {
            if (observer) observer->ingress(now,false,
                cfg.response_ready[now%cfg.response_ready.size()]=='1',nullptr);
            if (cfg.sample_at=="range") ranges.idle(now);
            return false;
        }
        const auto& mask=cfg.response_ready;
        const bool ready=mask[now%mask.size()]=='1';
        Reply reply{};
        if (extra) {
            if (copy_start<0) {
                copy_start=now;
                if (offered_at<0) offered_at=now;
                // The testbench enforces the environment assumption. The
                // receiver cannot diagnose a late first offer after reuse.
                if (now-saved_at>cfg.lifetime)
                    throw std::invalid_argument("echo first offer exceeds lifetime");
            }
            reply=replay;
        } else {
            reply={it->tag,it->slot,{},it->sequence};
            for (const auto& item : it->data) reply.lanes.push_back({item.first,item.second.value});
        }
        if (observer) observer->ingress(now,false,ready,&reply);
        // Protection requires a bounded pair link, which excludes single echoes.
        if (parity_enabled) verify_parity(reply,it->parity,now);
        if ((cfg.echo || pair.delay[0]) && receiver.discard_duplicate(reply,ready,now)) {
            if (!extra) throw std::logic_error("discarded original reply");
            if (observer) observer->duplicate(reply,ready);
            if (cfg.trace) bus.push_back({now,ready?"discard":"hold-copy",reply});
            if (ready) {
                windows.emplace_back(copy_start,now);
                discarded_at=now;
                copy_start=-1;
                last_copy=true;
            }
            return false;
        }
        if (extra) throw std::logic_error("duplicate escaped receiver");
        if (borrow) pair.sample_original(ready);
        original_held=!ready;
        const bool old=receive_wire(reply,ready,now);
        if (cfg.trace && !draining) returns.push_back({now,ready,*it,old});
        if (ready) {
            if (old) (draining ? tail_drops : drops).push_back({it->issued,now});
            last_copy=false;
            max_wait=std::max(max_wait,now-due(*it));
            if (pair.delay[0] && pair.count<2) {
                if (parity_enabled) copy_parity[pair.count]=it->parity;
                pair.packet[pair.count]=reply;
                pair.accepted[pair.count]=now;
                // Rolling service exposes each slot as soon as its
                // original transfers. Do not rearm an already sent A.
                if (++pair.count==2 && !arms_on_transfer(pair.sharing)) {
                    if (pair.bounded()) pair.reserve_order(cfg.lifetime);
                    else pair.admit(cfg.lifetime,cfg.response_ready,cfg.resets);
                }
            }
            if (cfg.echo && ++transfers==cfg.echo) {
                replay=reply;
                saved_at=now;
            }
            return true;
        }
        return false;
    }

    // Classify one lost grant after collection. Only test quarantine
    // when a legal physical slot would exist without its reuse timer.
    IssueBlock blocked_by() {
        if (active.size()==2) return IssueBlock::Credit;
        if (queue_full()) return IssueBlock::Queue;
        for (int tag=0;tag<cfg.tags;++tag) {
            if (allocation==Allocation::cyclic && tag!=generation%cfg.tags) continue;
            if (allocation!=Allocation::pool && receiver.draining(tag)) continue;
            if (receiver.has_free_slot(tag)) return IssueBlock::Quarantine;
        }
        return IssueBlock::Address;
    }

    bool may_issue() {
        if (cfg.wire) {
            if (queue_full()) return false;
            grant_tag=generation%cfg.tags;
            if (allocation==Allocation::cyclic) {
                if (!receiver.draining(grant_tag))
                    return receiver.can_issue(grant_tag,s.cycles);
            } else {
                // Look only at the receiver after service and collection.
                // Whole binds on the first grant. Pool arbitrates each read.
                const bool share=allocation==Allocation::pool;
                for (int i=0;i<cfg.tags;++i) {
                    const int tag=preferred_tag==1 ? 1-i : i;
                    if (bound_tag>=0 && tag!=bound_tag) continue;
                    if (receiver.can_issue(tag,s.cycles,share)) {
                        grant_tag=tag;
                        return true;
                    }
                }
            }
            ++tag_wait;
            return false;
        }
        if (!cfg.tags) return obsolete.empty() || cfg.return_path=="tagged";
        for (const auto& packet : obsolete)
            if (packet.tag==generation%cfg.tags) {
                ++tag_wait;
                return false;
            }
        return true;
    }

    void service_pair(int now, bool draining=false) {
        if (serviced==now) return;
        serviced = now;
        advance_link(now);
        if (cfg.wire) return service_wire(now,draining);
        const Packet* first = nullptr;
        int old = -1, current = -1;
        auto earlier = [&](const Packet& x) {
            return !first || std::make_pair(due(x),x.issued)<std::make_pair(due(*first),first->issued);
        };
        for (int i=0;i<int(obsolete.size());++i)
            if (earlier(obsolete[i])) { old=i; first=&obsolete[i]; }
        for (int i=0;i<int(active.size());++i)
            if (!active[i].filled && earlier(active[i].packet)) {
                current=i;
                first=&active[i].packet;
            }
        if (!first || due(*first)>now) return;
        const auto& mask = cfg.response_ready;
        const bool ready = mask[now%mask.size()]=='1';
        if (cfg.trace && !draining) returns.push_back({now,ready,*first,current<0});
        if (current>=0) {
            active_offer = now;
            if (!ready) ++blocked_returns;
            else {
                active[current].filled = true;
                if (current>0 && !active.front().filled) ++overtakes;
            }
        } else if (ready) {
            (draining ? tail_drops : drops).push_back({first->issued,now});
            obsolete.erase(obsolete.begin()+old);
        }
    }

    void cancel_pair() {
        next_read=0;
        pair_replay.interrupt();
        predictor = Predictor{};
        if (cfg.wire) receiver.cancel();
        bound_tag=-1;
        if ((cfg.echo_policy=="reserve" || cfg.echo_policy=="paced") && replay_pending() &&
            (copy_start<0 || int(windows.size())+1<cfg.echo_count))
            ++resets_seen;
        if (!active.empty()) cancelled_issue = active.front().packet.issued;
        for (auto& entry : active) {
            if (entry.filled) flushed.push_back(entry.packet.issued);
            else {
                aborted.push_back(entry.packet.issued);
                if (!cfg.wire) obsolete.push_back(std::move(entry.packet));
            }
        }
        active.clear();
        reserved_lanes = 0;
        issue_step = 0;
    }

    void pair_step(Mesh& mesh, const Panels& inputs, int id, int step, int resident) {
        const auto& t = tiles[id];
        const int last = p.k+std::max(t.h,t.w)-2;
        if (!step) { issue_step=0; reserved_lanes=0; }
        std::vector<Token> lanes(2*cfg.size);
        int rounds=0;
        bool advance=step>last;
        do {
            edge();
            if (!active.empty() && active.front().filled) {
                const auto& head=active.front().packet;
                if (head.step!=step) throw std::logic_error("wrong diagonal");
                for (const auto& item : head.data) lanes[item.first]=item.second;
                if (cfg.wire) {
                    receiver.collect(head.tag,head.slot);
                    if (observer) observer->collect(head.tag,head.slot,head.sequence);
                    if (cfg.trace) bus.push_back({s.cycles,"collect",{head.tag,head.slot,{},head.sequence}});
                }
                if (cfg.trace) collections.push_back({s.cycles,head.issued});
                ++rounds;
                advance=head.last;
                active.erase(active.begin());
            }
            if (advance) mesh.tick_pins(t,step,lanes);

            // Never speculate across an explicit hold or a tile boundary.
            // Only the issue cursor reserves lanes. Panel release follows
            // the slower mesh cursor, so copied bytes cannot alias live reads.
            const bool barrier=cfg.stalls && issue_step>step && issue_step%5==2;
            const bool capped=generation<2 && issue_caps[generation]>=0 &&
                              issue_step>=issue_caps[generation];
            const bool eligible=!capped && issue_step<=last && active.size()<2 && !barrier && may_issue();
            if (observer && cfg.lifetime && !capped && issue_step<=last && !barrier && !eligible)
                observer->blocked(blocked_by());
            // The replay may suppress a legal reservation only. Service and
            // in-order collection on this edge have already happened.
            bool skip=eligible && deferred<cfg.defer_issue.size() && cfg.defer_issue[deferred]==s.cycles;
            if (skip) ++deferred;
            if (eligible && cfg.predict_from>=0 && s.cycles>=cfg.predict_from &&
                predictor.wait(s.cycles,cfg.probe_every,cfg.max_age,cfg.refresh_budget)) {
                if (predicted.size()>=512) throw std::invalid_argument("prediction exceeds replay limit");
                predicted.push_back(s.cycles);
                skip=true;
            }
            if (policy && generation==int(cfg.resets.size()) && issue_step<=last) {
                std::string visible;
                for (int i=0;i<=ready_lead;++i)
                    visible += cfg.response_ready[(s.cycles+i)%cfg.response_ready.size()];
                skip = policy->wait(offer_edge==s.cycles ? offer_slot : -1,visible,eligible);
                if (skip) {
                    if (!eligible || predicted.size()>=512)
                        throw std::invalid_argument("illegal policy wait");
                    predicted.push_back(s.cycles);
                }
            }
            const bool grant=eligible && !skip;
            if (cfg.audit_issue && issue_step<=last) {
                // Observe after collection, before the new credit is occupied.
                const char* reason=skip ? "defer" : grant ? "issue" : active.size()==2 ? "credit" :
                    barrier ? "barrier" : receiver.draining(generation%cfg.tags) ? "tag" : "reuse";
                attempts.push_back({s.cycles,generation,id,issue_step,int(active.size()),reason});
            }
            if (grant) {
                auto packet=issue(t,inputs,issue_step,reserved_lanes);
                if (cfg.tags) packet.tag=cfg.wire ? grant_tag : generation%cfg.tags;
                if (allocation==Allocation::whole) bound_tag=packet.tag;
                if (!packet.valid()) throw std::logic_error("empty bank round");
                for (const auto& item : packet.data) reserved_lanes |= 1u<<item.first;
                if (packet.last) { ++issue_step; reserved_lanes=0; }
                if (cfg.wire) reserve_wire(packet);
                active.push_back({std::move(packet),false});
                if (cfg.tags && active.size()+obsolete.size()>std::size_t(2*cfg.tags))
                    throw std::logic_error("tag capacity exceeded");
                ++packets;
                peak_packets=std::max(peak_packets,cfg.wire ? receiver.used() : int(active.size()+obsolete.size()));
                overlaps+=int(active_offer==s.cycles);
            }
            lookahead(id);
            observe(mesh,t,id,resident,advance);
            read(staged,advance ? "mac" : "stall",id,step);
            if (cfg.recycle) account(resident,staged.size());
        } while (!advance);
        max_rounds=std::max(max_rounds,std::max(1,rounds));
    }

    Packet issue(const Tile& t, const Panels& inputs, int step, const std::vector<Token>& lanes) {
        unsigned mask=0;
        for (int lane=0;lane<int(lanes.size());++lane)
            if (lanes[lane].q>=0) mask |= 1u<<lane;
        return issue(t,inputs,step,mask);
    }

    Packet issue(const Tile& t, const Panels& inputs, int step, unsigned mask) {
        Packet packet{s.cycles,step,true,{}};
        for (int lane=0; lane<2*cfg.size; ++lane) {
            int side = lane/cfg.size, index = lane%cfg.size;
            int q = step-index;
            if (index >= (side ? t.w : t.h) || q<0 || q>=p.k || (mask & (1u<<lane)))
                continue;
            int off = side ? q*t.w+index : index*p.k+q;
            int bank = claim(side,off);
            if (bank<0) {
                packet.last = false;
                continue;
            }
            int value = (side ? inputs.b : inputs.a).at(off);
            packet.data.push_back({lane,{q,value}});
#ifdef ARRAYSCOPE_FLIGHT
            // edge() has already given a simultaneous reset priority.
            // After the first grant, a response could survive a restart.
            if (cfg.panel_resets && !cfg.response_reset && reset_clock>s.cycles)
                throw std::invalid_argument("panel reset after first bank grant");
            if (cfg.check_inputs) packet.data.back().second.issued=s.cycles;
            if (cfg.check_inputs==3) packet.data.back().second.original_lane=lane;
            if (cfg.check_inputs>=2) input_watch.grant(s.cycles,lane);
#endif
            ++bank_reads;
            if (cfg.trace) grants.push_back({s.cycles,lane,bank,off,value});
        }
        if (!packet.last) ++bank_waits;
        return packet;
    }

    void bank_step(Mesh& mesh, const Panels& inputs, int id, int step, int resident) {
        const auto& t = tiles[id];
        const bool registered = !cfg.response.empty();
        const int last_input = p.k+std::max(t.h,t.w)-2;
        std::vector<Token> lanes(2*cfg.size);
        int rounds = 0;
        bool advance = step>last_input;
        do {
            edge();
            bool valid = pending.valid();
            if (valid && (pending.step!=step || pending.issued>=s.cycles))
                throw std::logic_error("misaligned bank response");
            if (!registered && !advance) pending = issue(t,inputs,step,lanes);
            const bool offered = pending.valid() && (!registered ||
                (due(pending)<=s.cycles && stale_offer!=s.cycles));
            const auto& mask = cfg.response_ready;
            const bool ready = !registered || mask[s.cycles%mask.size()]=='1';
#ifdef ARRAYSCOPE_FLIGHT
            if (generation==3 && pending.valid() && !cfg.learn_phase.empty()) {
                if (offered && retry_observer) retry_observer->offered_at(s.cycles);
                bool conflict = false;
                int learned = learner.sample(s.cycles,pending.issued,cfg.avoid_phase,
                                             cfg.learn_phase,ready,offered,
                                             cfg.phase_recovery=="restart",conflict);
                if (conflict && !cfg.phase_recovery.empty()) {
                    phase_conflicts.push_back(s.cycles);
                    if (retry_observer) retry_observer->conflict(s.cycles);
                }
                if (learned>=0) {
                    if (cfg.adaptive_probe) probe_policy.accepted(pending.issued,s.cycles);
                    phase_history.push_back(learned);
                    if (retry_observer) retry_observer->learned(learned);
                }
            }
#endif
            if (offered) {
                if (registered && cfg.trace) returns.push_back({s.cycles,ready,pending});
                if (ready) {
#ifdef ARRAYSCOPE_FLIGHT
                    // edge() handles a simultaneous reset before acceptance.
                    if (cfg.response_reset && reset_clock>s.cycles)
                        throw std::invalid_argument("response reset after first acceptance");
                    if (retry_observer && generation==3) retry_observer->accepted(s.cycles);
                    if (cfg.check_inputs>=2)
                        for (const auto& item : pending.data)
                            input_watch.accept(s.cycles,pending.issued,item.first);
#endif
                    for (const auto& item : pending.data)
                        lanes[item.first] = item.second;
                    ++rounds;
                    advance = pending.last;
                    pending = Packet{};
                } else ++blocked_returns;
            }
            if (advance) mesh.tick_pins(t,step,lanes);
            // Elastic refill may immediately reuse the same physical lane.
#ifdef ARRAYSCOPE_FLIGHT
            if (cfg.check_inputs && advance) input_watch.sample(s.cycles,mesh.boundary());
#endif
            // An explicit hold before that diagonal disables speculative issue.
            if (registered && !pending.valid() && step<=last_input &&
                can_issue_bank() &&
                (!valid || cfg.response=="elastic") &&
                (!advance || (step<last_input && !(cfg.stalls && (step+1)%5==2)))
#ifdef ARRAYSCOPE_FLIGHT
                && !defer_issue()
#endif
                ) {
                if (!advance) pending = issue(t,inputs,step,lanes);
                else {
                    std::fill(lanes.begin(),lanes.end(),Token{});
                    pending = issue(t,inputs,step+1,lanes);
                }
                if (pending.valid()) {
#ifdef ARRAYSCOPE_FLIGHT
                    if (retry_observer && generation==3) retry_observer->issued(s.cycles);
#endif
                    ++packets;
                    peak_packets = std::max(peak_packets,1+int(stale.valid()));
                    overlaps += int(valid);
                }
            }
            lookahead(id);
            observe(mesh,t,id,resident,advance);
            read(staged,advance ? "mac" : "stall",id,step);
            if (cfg.recycle) account(resident,staged.size());
        } while (!advance);
        max_rounds = std::max(max_rounds,std::max(1,rounds));
    }

    bool pending_copy() const { return cursor < int(prefix.size()); }

    void copy_step() {
        if (!pending_copy()) return;
        if (port.valid() && port.panel != 'C') throw std::logic_error("two slot writers");
        auto& bank = staged.a.empty() ? staged.b : staged.a;
        if (!cfg.copy_width || bank.size()<prefix.size() || int(bank.size())>slot())
            throw std::logic_error("bad prefix destination");
        int end = std::min(cursor+cfg.copy_width,int(prefix.size()));
        if (cfg.split_words) end = std::min(end,cursor+cfg.banks-cursor%cfg.banks);
        if (cfg.banks) claim_write(staged.a.empty(),cursor,end);
        if (cfg.trace) moves.push_back({s.cycles,cursor,{prefix.begin()+cursor,prefix.begin()+end}});
        std::copy(prefix.begin()+cursor,prefix.begin()+end,bank.begin()+cursor);
        copied += end-cursor;
        ++copy_clocks;
        cursor = end;
    }

    // The bus accepts a whole beat. A single word write can consume only
    // its first fragment. Reserve the rest in the slot but keep its actual
    // bytes here until the next clock, ahead of any new offer or copy.
    Beat tail;
    struct Fragment { int clock; Beat beat; };
    std::vector<Fragment> fragments;
    int split_count = 0, split_bytes = 0, tail_peak = 0, split_loads = 0;

    int tail_capacity() const {
        if (cfg.align_reads) return 0;
        return cfg.bandwidth - std::gcd(cfg.bandwidth,cfg.banks);
    }

    void finish_tail(Panels& dest) {
        auto& v = tail.panel=='A' ? dest.a : dest.b;
        if (port.valid() && port.panel!='C') throw std::logic_error("read during fragment");
        if (tail.offset+int(tail.bytes.size())!=int(v.size()))
            throw std::logic_error("fragment destination");
        claim_write(tail.panel=='B',tail.offset,int(v.size()));
        std::copy(tail.bytes.begin(),tail.bytes.end(),v.begin()+tail.offset);
        if (cfg.trace) fragments.push_back({s.cycles,tail});
        tail = Beat{};
    }

    void lookahead(int id) {
        if (tail.valid()) {
            finish_tail(staged);
            return;
        }
        // Once issued, even a blocked read owns the destination until
        // acceptance. A release can redirect that beat to its final offset.
        if (freed && pending_copy() && !port.valid() && cfg.copy_order=="first") {
            copy_step();
            return;
        }
        request(id+1,staged,true);
        if (freed && pending_copy() && !port.valid() && cfg.copy_order=="idle")
            copy_step();
    }

    struct Capture {
        int clock, generation, tile, row, col, resident;
        bool a_hit, b_hit;
        std::vector<PE> cells;
        std::vector<Token> inputs;
    };
    std::vector<Capture> captures;
#ifdef ARRAYSCOPE_FLIGHT
    InputWatch input_watch;
    Flight flight{cfg.sum_guard};
    AdvanceWatch advance_watch{p,cfg};
#endif

    void observe(const Mesh& mesh, const Tile& t, int id, int resident, bool advance) {
#ifdef ARRAYSCOPE_STREAM_PINS
        pin_trace.observe(advance);
#endif
#ifdef ARRAYSCOPE_FLIGHT
        if (cfg.check_advance) advance_watch.observe(advance,id);
        flight.sample(mesh,p,t,cfg.size,s.cycles,generation,id,advance);
#endif
        if (!cfg.inspect) return;
        if ((captures.size()+1)*mesh.cells().size()>200000)
            throw std::invalid_argument("inspection exceeds 200000 PE samples");
        captures.push_back({s.cycles,generation,id,t.i,t.j,resident,
                            t.a_hit,t.b_hit,mesh.cells(),{}});
        if (cfg.tap) {
            // A hold has no reads at the mesh boundary, even if links remain valid.
            if (advance) captures.back().inputs = mesh.boundary();
            else captures.back().inputs.resize(2*cfg.size);
        }
    }

    void inspection(std::ostream& o) const {
        if (cfg.tap) {
            o << R"(,"boundary":[)";
            for (const auto& f : captures) {
                if (&f!=&captures.front()) o << ',';
                o << R"({"cycle":)" << f.clock << R"(,"lanes":[)";
                for (const auto& x : f.inputs) {
                    if (&x!=&f.inputs.front()) o << ',';
                    o << '[' << x.q << ',' << x.value << ']';
                }
                o << ']';
#ifdef ARRAYSCOPE_FLIGHT
                if (cfg.check_inputs) {
                    o << R"(,"issued":[)";
                    for (const auto& x : f.inputs) {
                        if (&x!=&f.inputs.front()) o << ',';
                        o << x.issued;
                    }
                    o << ']';
                    if (cfg.check_inputs==3) {
                        o << R"(,"source_lanes":[)";
                        for (const auto& x : f.inputs) {
                            if (&x!=&f.inputs.front()) o << ',';
                            o << x.original_lane;
                        }
                        o << ']';
                    }
                }
#endif
                o << '}';
            }
            o << ']';
        }
        o << R"(,"inspection":[)";
        for (const auto& f : captures) {
            if (&f!=&captures.front()) o << ',';
            o << R"({"cycle":)" << f.clock << R"(,"generation":)" << f.generation
              << R"(,"tile":)" << f.tile << R"(,"origin":[)" << f.row << ',' << f.col
              << R"(],"hits":[)" << f.a_hit << ',' << f.b_hit
              << R"(],"resident":)" << f.resident << R"(,"cells":[)";
            for (const auto& pe : f.cells) {
                if (&pe!=&f.cells.front()) o << ',';
                o << '[' << int(pe.east.q>=0) << ',' << pe.east.value << ','
                  << int(pe.south.q>=0) << ',' << pe.south.value << ',' << pe.sum << ']';
            }
            o << "]}";
        }
        o << ']';
    }

    // Ordinals advance only on acceptance. A pending early beat keeps its
    // delay counter when the mesh stops and the port starts draining.
    std::size_t read_index = 0, write_index = 0;
    int held = 0;
    bool denied = false;

    bool handshake() {
        if (!port.valid()) return false;
        if (cfg.scripted) {
            bool write = port.panel == 'C';
            auto& index = write ? write_index : read_index;
            const auto& waits = write ? cfg.write_waits : cfg.read_waits;
            if (held < waits.at(index)) {
                ++held;
                return false;
            }
            held = 0;
            ++index;
            return true;
        }
#ifdef ARRAYSCOPE_SLOT_ROM
        if (slot_rom || tail_gate) {
            if (port.panel=='K') {
                if (tail_gate) return tail_gate->slot(tail_origin+s.cycles,
                    allow_advance && generation==2 && commit_gate.armed);
                return slot_rom->slot(s.cycles,commit_gate.armed);
            }
            if (port.panel=='A' || port.panel=='B') {
                const auto& bits=slot_reads();
                return (!slot_rom || slot_rom->allow_input()) && bits[s.cycles%bits.size()]=='1';
            }
        }
#endif
        const auto& pattern = port.panel == 'K' ? cfg.commit_ready :
                              port.panel == 'C' ? cfg.write_ready : cfg.read_ready;
        if (pattern[s.cycles % pattern.size()]!='1') return false;
        if (s.cycles==cfg.deny_read_at && (port.panel=='A' || port.panel=='B')) {
            denied = true;
            return false;
        }
        return true;
    }

    void record(const char* phase, int id, int step, bool accepted,
                const Beat* concurrent = nullptr, bool read_ready = false, bool owed = false) {
#ifdef ARRAYSCOPE_FLIGHT
        if (cfg.check_advance) {
            AdvanceWatch::Pins pins;
            if (cfg.check_advance>=4) {
                for (auto it=grants.rbegin(); it!=grants.rend() && it->clock==s.cycles; ++it)
                    pins.grant |= 1u<<it->lane;
                if (!returns.empty() && returns.back().clock==s.cycles) {
                    const auto& r = returns.back();
                    pins.ready = r.ready;
                    pins.stale = r.obsolete;
                    pins.source = r.packet.issued;
                    for (const auto& item : r.packet.data) pins.reply |= 1u<<item.first;
                }
            }
            advance_watch.tick(s.cycles,port.panel,port.offset,int(port.bytes.size()),
                               accepted,port.tile,port.early,pins);
        }
#endif
        if (cfg.watch_store) store_watch.sample(s.cycles, s.cycles==reset_clock, port, accepted);
        if (cfg.trace) {
            payload += int(port.bytes.size());
            if (concurrent) payload += int(concurrent->bytes.size());
            if (s.cycles >= 100000 || payload > 2000000)
                throw std::invalid_argument("stream trace limit exceeded");
            if (cfg.retain) {
                int held = 0;
#ifdef ARRAYSCOPE_STREAM_PINS
                if (cfg.reader_start>=0) sink.read_edge(s.cycles,cfg,accepted && port.panel=='C');
                // Legacy traces report displaced storage in reader.beats only.
                if (cfg.producer_banks) held = sink.held_bytes();
#endif
                int live = cache_bytes+staged.size()+sink.visible_bytes()+sink.buffered()+held;
                if (cache_bytes>slot_bytes*split(generation).first || sink.buffered()>sink.reserved_bytes() ||
                    sink.visible_bytes()+sink.reserved_bytes()+held>bank_a+bank_b+bank_c || live>reserved)
                    throw std::logic_error("payload exceeds reserved capacity");
                peak_live = std::max(peak_live,live);
                usage.push_back({cache_bytes,sink.visible_bytes(),sink.reserved_bytes(),live,held});
            }
            log.push_back({phase,id,step,staged.size(),accepted,port,generation,
                           sink.buffered(),sink.visible()});
#ifdef ARRAYSCOPE_STREAM_PINS
            log.back().commit_armed = commit_gate.armed;
#endif
            if (concurrent) {
                log.back().concurrent = *concurrent;
                log.back().read_ready = read_ready;
                log.back().owed = owed;
            }
        }
        if (s.cycles<cfg.read_bits) {
            const bool read = accepted && (port.panel=='A' || port.panel=='B');
            history = (history<<1) | int(read);
        } else if (cfg.repeat_after && s.cycles>=cfg.repeat_after &&
                   s.cycles<cfg.repeat_after+cfg.read_bits) {
            const bool read = accepted && (port.panel=='A' || port.panel=='B');
            repeated = (repeated<<1) | int(read);
        }
        if (cfg.prepare_pair && s.cycles==cfg.read_bits+cfg.repeat_after) {
            pair_base = 2*(history | repeated);
            for (int i=0; i<2; ++i) {
                pair[i].action = cfg.retry_table.at(pair_base+i);
                if (!cfg.retry_caps.empty()) pair[i].caps = limits(pair_base+i);
            }
            pair_ready = s.cycles+1;
        }
        // record() commits a clock once, even when edge() was called
        // repeatedly during setup. Exclude asynchronous post-commit drain.
        if (monitor) {
            ReturnBeat beat = ReturnBeat::idle;
            if (offer_edge==s.cycles)
                beat = previous_take!=s.cycles ? ReturnBeat::held :
                       offer_slot==0 ? ReturnBeat::take0 : ReturnBeat::take1;
            monitor->edge(s.cycles, s.cycles==reset_clock, beat);
        }
        report_balance();
        if (observer) observer->tick(s.cycles,s.cycles==reset_clock,false);
#ifdef ARRAYSCOPE_STREAM_PINS
#ifdef ARRAYSCOPE_SLOT_ROM
        // The gate continues recovering even without a publication request.
        // K clocks were already sampled in handshake().
        if (tail_gate && port.panel!='K') tail_gate->slot(tail_origin+s.cycles,false);
        if (slot_rom) {
            const auto& bits=slot_reads();
            const bool reserved = bits[s.cycles%bits.size()]=='1' ||
                                  cfg.write_ready[s.cycles%cfg.write_ready.size()]=='1';
            slot_rom->tick(s.cycles,reserved);
        }
#endif
        pin_trace.sample(s.cycles,generation);
        if (cfg.retain) sample_output();
#endif
        ++s.cycles;
        if (port.valid() && !accepted) ++s.blocked;
        if (concurrent && concurrent->valid() && !read_ready) ++s.blocked;
        if (accepted) port = Beat{};
    }

    // Sample reset before any other action at this edge.
    void edge() {
        if (cfg.banks) busy[0] = busy[1] = 0;
        if (s.cycles != reset_clock) {
            if (cfg.credits==2) service_pair(s.cycles);
            else serve_stale(s.cycles);
            return;
        }
        if (!cfg.retry_table.empty()) {
            if (s.cycles<cfg.read_bits+cfg.repeat_after) throw std::invalid_argument("incomplete read history");
            const int modulus = int(cfg.retry_table.size()) >> cfg.read_bits;
            if (cfg.prepare_pair) {
                if (pair_ready<0 || pair_ready>s.cycles)
                    throw std::invalid_argument("reset before pair ready");
                decision = pair_base + s.cycles%2;
            } else {
                decision = (history | repeated)*modulus + s.cycles%modulus;
            }
            retry_delay = selected_action().wait;
        }
        port = Beat{};
        staged = Panels{};
        advance_link(s.cycles);
        if (observer) observer->ingress(s.cycles,true,
            cfg.response_ready[s.cycles%cfg.response_ready.size()]=='1',nullptr);
        // Reset wins over a returning packet, a split write and a prefix move.
        // The stack unwind also drops partial lanes, the mesh and resident slots.
#ifdef ARRAYSCOPE_FLIGHT
        if (cfg.panel_resets && generation>0) {
            if (cfg.response_reset && !pending.valid())
                throw std::invalid_argument("response reset needs an outstanding grant");
            panel_losses.push_back({s.cycles,generation,accepted_a,accepted_b});
            lost_input += accepted_a + accepted_b;
            if (lost_input!=s.read_bytes)
                throw std::logic_error("inconsistent panel byte count");
            accepted_a = accepted_b = 0;
        }
        if (!cfg.launch_resets.empty()) input_watch.restart_launch(s.cycles);
        else if (cfg.check_inputs>=2) input_watch.cancel();
#endif
        cancelled_issue = pending.issued;
        if (cfg.credits==2) cancel_pair();
#ifdef ARRAYSCOPE_FLIGHT
        if (!cfg.refill_after.empty() && generation>0) cancel_grant();
        else
#endif
        if (!cfg.return_path.empty()) stale = std::move(pending);
        cancelled_suffix = int(tail.bytes.size());
        cancelled_prefix = int(prefix.size()) - cursor;
        if (cfg.tags) cancellations.push_back({cancelled_issue,cancelled_prefix,cancelled_suffix});
        pending = Packet{};
        tail = Beat{};
        prefix.clear();
        cursor = freed = 0;
        if (cfg.retain && generation==0)
            throw std::invalid_argument("reset must follow the initial commit");
        cache_bytes = 0;
        discarded += sink.abort(generation);
        retain_previous();
#ifdef ARRAYSCOPE_STREAM_PINS
        pin_trace.mesh.clear();
#endif
        record("reset",-1,-1,false);
#ifdef ARRAYSCOPE_STREAM_PINS
        commit_gate.cancel();
#endif
        ++generation;
        ++s.resets;
        throw Restart{};
    }

    // Strict A then B issue. Only a complete next beat has to fit, even
    // when its panel cannot finish during this tile. No ready lookahead.
    void request(int id, const Panels& partial, bool early) {
        if (port.valid() || id == int(tiles.size())) return;
        const auto& t = tiles[id];
        int a = t.a_hit ? 0 : t.h*p.k;
        int b = t.b_hit ? 0 : t.w*p.k;
        bool left = int(partial.a.size()) < a;
        int start = int(left ? partial.a.size() : partial.b.size());
        int count = std::min(cfg.bandwidth, (left ? a : b)-start);
        // Shape offers before issue, including those held across slot release.
        if (cfg.align_reads) count = std::min(count,cfg.banks-start%cfg.banks);
        if (count <= 0) return;
        if (early) {
            // Gate only new prefetch offers. A blocked beat still owns the port.
            int cap = generation==2 && !cfg.retry_caps.empty()
                ? selected_caps().at(id-1) : split(generation).second;
            if (count + partial.size() > cap + freed) return;
        }
        port = {left ? 'A' : 'B', id, start, early, {}, generation};
        for (int x = start; x < start + count; ++x)
            port.bytes.push_back(left ? p.a[t.i+x/p.k][x%p.k] : p.b[x/t.w][t.j+x%t.w]);
    }

    bool transfer(Panels& dest, int id) {
        bool fire = handshake();
        if (fire) {
#ifdef ARRAYSCOPE_FLIGHT
            if (!cfg.panel_resets && !cfg.launch_resets.empty() && reset_clock>s.cycles)
                throw std::invalid_argument("launch reset after first accepted read");
#endif
            auto& v = port.panel == 'A' ? dest.a : dest.b;
            if (port.tile != id + int(port.early) || port.offset != int(v.size()))
                throw std::logic_error("read discontinuity");
            if (cfg.copy_width && port.early && !freed) {
                if (cursor || prefix.size()!=v.size()) throw std::logic_error("prefix gap");
                for (int x : port.bytes) prefix.push_back(std::int8_t(x));
                v.resize(prefix.size()); // invalid positions, never read by the mesh
            } else {
                int n = int(port.bytes.size());
                int first = cfg.split_words ? std::min(n,cfg.banks-port.offset%cfg.banks) : n;
                if (cfg.banks) claim_write(port.panel=='B',port.offset,port.offset+first);
                if (cfg.copy_width && port.early) direct += n;
                for (int i=0; i<first; ++i) v.push_back(std::int8_t(port.bytes[i]));
                if (first<n) {
                    if (tail.valid() || n-first>tail_capacity()) throw std::logic_error("tail overflow");
                    tail = {port.panel,port.tile,port.offset+first,port.early,
                            {port.bytes.begin()+first,port.bytes.end()},generation};
                    v.resize(port.offset+n);  // reserved, invalid until finish_tail
                    ++split_count;
                    split_bytes += n-first;
                    tail_peak = std::max(tail_peak,n-first);
                }
            }
            if (cfg.retain && !port.early) cache_bytes += int(port.bytes.size());
            s.read_bytes += int(port.bytes.size());
#ifdef ARRAYSCOPE_FLIGHT
            // Snapshot valid panel lengths only after the handshake. A
            // blocked offer contributes nothing, even if held for many edges.
            if (cfg.panel_resets && reset_clock>s.cycles) {
                accepted_a = int(dest.a.size());
                accepted_b = int(dest.b.size());
            }
#endif
            if (port.early) {
                s.prefetched += int(port.bytes.size());
                s.peak = std::max(s.peak,dest.size());
                if (dest.size() > split(generation).second + freed) throw std::logic_error("stage overflow");
            }
        }
        return fire;
    }

    void read(Panels& dest, const char* phase, int id, int step) {
        const bool fire = transfer(dest,id);
        record(phase,id,step,fire);
    }

    bool separate_channels() const {
#ifdef ARRAYSCOPE_STREAM_PINS
        if (cfg.pin_bus) return true;
#endif
        return generation==2 && cfg.retry_ports==2;
    }

    // Retire only bytes accepted by the sink. A beat may split an INT32.
#ifdef ARRAYSCOPE_STREAM_PINS
    using OutputWord = StreamPins::Word;
#else
    using OutputWord = int;
#endif
    using OutputMatrix = std::vector<std::vector<OutputWord>>;
    void write(int id, const OutputMatrix& sums) {
        const auto& t = tiles[id];
        const int length = 4*t.h*t.w;
        const bool dual = separate_channels();
        // A reset unwinds this invocation. An input still held after the
        // final store drains on a dedicated path with no arbitration.
#ifdef ARRAYSCOPE_STREAM_PINS
        FairBus arbiter;
#endif
        Beat input;
        // Preserve a read held across the final multiply. C now has its
        // own channel and cannot withdraw or displace this input offer.
        if (dual) std::swap(input,port);
#ifdef ARRAYSCOPE_STREAM_PINS
        StreamPins::WordWindow window;
        int cursor = 0;  // first byte not yet latched into an offer
        bool complete = false;
        const bool limited = cfg.pack_ports!=Config::PackPorts::Unlimited;
        OutputOffer selected{};  // unwound on reset, retained across stalls
#endif
        auto read_word = [&](int x) -> const OutputWord& {
#ifdef ARRAYSCOPE_STREAM_PINS
            if (!cfg.pack_banks.empty()) return pin_trace.banks.read(x/4,s.cycles);
#endif
            const auto& word = sums[t.i+(x/4)/t.w][t.j+(x/4)%t.w];
            return word;
        };
        int sent = 0;
        while (sent < length) {
            edge();
            bool gathering = false;
            bool owed = false;
#ifdef ARRAYSCOPE_STREAM_PINS
            const int begin = cfg.pack_ahead ? cursor : sent;
            // Only a previously blocked input can inhibit a new batch.
            // Never suppress a due response or interrupt its pipeline.
            const bool defer = cfg.guard_ahead && cfg.write_priority && input.valid()
                               && port.valid() && !window.outstanding();
            if (!defer && limited && begin<length && !complete && (cfg.pack_ahead || !port.valid())) {
                StreamPins::Collection sample{s.cycles,generation,id,begin,0};
                complete = window.collect(begin,std::min(begin+cfg.bandwidth,length),sample,read_word,
                                          cfg.pack_banks.empty() ? nullptr : &pin_trace.banks,cfg.bank_timing);
                pin_trace.collections.push_back(sample);
            }
            // A valid older offer can fire even during a speculative read.
            gathering = limited && !port.valid() && !complete;
#endif
            if (!port.valid() && !gathering) {
                int start = sent;
                port = {'C',id,start,false,{},generation};
                for (int x=start; x<std::min(start+cfg.bandwidth,length); ++x) {
#ifdef ARRAYSCOPE_STREAM_PINS
                    const auto& word = limited ? window.at(start,x) : read_word(x);
                    port.bytes.push_back(pin_trace.pack(word,x%4,s.cycles,x,cfg.replace));
#else
                    port.bytes.push_back((std::uint32_t(read_word(x)) >> (8*(x%4))) & 255u);
#endif
                }
#ifdef ARRAYSCOPE_STREAM_PINS
                if (cfg.pack_ahead) {
                    if (cursor!=start) throw std::logic_error("output cursor mismatch");
                    cursor += int(port.bytes.size());
                    window.release(cursor,cfg.pack_ports==Config::PackPorts::Reuse);
                }
                complete = false;
                if (cfg.replace)
                    selected = {generation,s.cycles,id,start,std::move(port.bytes)};
#endif
            }
            bool fire = handshake();
#ifdef ARRAYSCOPE_STREAM_PINS
            // An owed input remains valid until accepted. Raw readiness
            // qualifies each channel before a single transfer is granted.
#ifdef ARRAYSCOPE_SLOT_ROM
            const auto& read_slots = slot_reads();
#else
            const auto& read_slots = cfg.read_ready;
#endif
            const bool slot = cfg.fair_bus && read_slots[s.cycles%read_slots.size()]=='1';
            owed = arbiter.owed;
            if (cfg.fair_bus) fire = arbiter.grant_write(slot,fire);
            if (fire) fire = sink.grant_store(s.cycles,cfg);
            if (cfg.replace && !gathering) {
                port.bytes = selected.bytes;
                offers.push_back({s.cycles,selected.generation,selected.first,
                                  selected.tile,selected.offset});
            }
#endif
            if (!fire && !gathering) ++s.store_waits;
            if (fire) {
                sink.accept(port.generation,port.tile,port.offset,port.bytes,
                            cfg.audit_output ? &stores : nullptr,s.cycles,
                            cfg.watch_address ? &address_watch : nullptr);
                if (cfg.check_store)
                    store_reference.accept(p,cfg,s.cycles,port.generation,port.tile,port.offset,port.bytes);
                if (generation==1 && cfg.reset_after) {
                    if (sink.buffered()>cfg.reset_after)
                        throw std::invalid_argument("reset byte count splits a beat");
                    if (sink.buffered()==cfg.reset_after) reset_clock = s.cycles+1;
                }
                sent += int(port.bytes.size());
#ifdef ARRAYSCOPE_STREAM_PINS
                if (limited && !cfg.pack_ahead)
                    window.release(sent,cfg.pack_ports==Config::PackPorts::Reuse);
#endif
                s.write_bytes += int(port.bytes.size());
            }
#ifdef ARRAYSCOPE_STREAM_PINS
            if (cfg.pack_ahead) {
                const int held = port.valid() && !fire ? int(selected.bytes.size()) : 0;
                if (cursor!=sent+held) throw std::logic_error("unaccounted output bytes");
                pin_trace.occupancy.push_back({s.cycles,generation,id,held,cursor,
                                              window.buffered(),window.outstanding(),complete});
            }
#endif
            bool loaded = false;
            if (dual) {
                std::swap(input,port);
                request(id+1,staged,true);
                // One data path can serve either pending offer. A held
                // write consumes no slot. Denials target granted reads only.
                if (!cfg.write_priority || !fire)
                    loaded = transfer(staged,id);
                std::swap(input,port);
            }
            // C uses a separate source. A held store also leaves the
            // internal stage-to-slot path available for one whole cycle.
            if (tail.valid()) finish_tail(staged);
            else if (cfg.copy_width) copy_step();
            record(gathering ? "gather" : "store",id,-1,fire,input.valid() ? &input : nullptr,loaded,owed);
#ifdef ARRAYSCOPE_STREAM_PINS
            if (cfg.fair_bus) arbiter.advance(slot && input.valid(), fire);
#endif
            if (loaded) input = Beat{};
        }
        // A short store can finish before a blocked input. Stop issuing
        // fresh offers, but retire this beat before remapping the stage.
        if (input.valid()) {
            std::swap(port,input);
            drain(id);
        }
    }

    void drain(int id) {
        while (port.valid()) {
            edge();
            ++s.drain;
            read(staged,"drain",id,-1);
        }
    }

    // In replacement mode even a completed final beat is provisional.
    void publish() {
        if (!cfg.replace) {
            sink.commit(generation);
#ifdef ARRAYSCOPE_STREAM_PINS
            publication_boundary = s.cycles;
#endif
            return;
        }
        port = {'K',-1,0,false,{},generation};
        do {
            edge();
#ifdef ARRAYSCOPE_STREAM_PINS
            const bool fire = commit_gate.fire(handshake(), cfg.observe_commit);
#else
            const bool fire = handshake();
#endif
            if (fire) {
                retain_previous();
                sink.commit(port.generation);
#ifdef ARRAYSCOPE_STREAM_PINS
                publication_boundary = s.cycles+1;
#endif
                cache_bytes = 0;
            }
            record("commit",-1,-1,fire);
#ifdef ARRAYSCOPE_STREAM_PINS
            commit_gate.sample(fire, cfg.observe_commit);
#endif
        } while (port.valid());
    }

    void select_job(const Problem& job) {
        p = job;
        Config cold = cfg;
        cold.cache = split(generation).first;
        cold.stage = 0;
        cold.trace = false;
        tiles = schedule(p,cold).tiles;
    }

#ifdef ARRAYSCOPE_FLIGHT
    void launch() {
        using Phase = LaunchGate::Phase;
        const LaunchGate gate(cfg.start_mask,cfg.decision_delay,cfg.wait_after(1),
                              cfg.wait_after(2),cfg.read_bypass,cfg.register_read);
        auto state = gate.initial();
        while (state.phase!=Phase::load) {
            edge();  // Reset dominates both observations.
            const bool read = cfg.read_bypass && cfg.read_ready[s.cycles%2]=='1';
            const bool response = cfg.response_ready[s.cycles%cfg.response_ready.size()]=='1';
            const auto out = gate.step(state,false,read,response);
            const char* name = out.phase==Phase::read ? "read_sample" :
                               out.phase==Phase::sample ? "sample" :
                               out.phase==Phase::lookup ? "lookup" : "decide";
            record(name,-1,-1,false);
            if (out.read_sample) log.back().sampled_read = int(read);
            if (out.phase==Phase::sample) log.back().sampled_ready = int(response);
            state = out.next;
        }
    }
#endif

    Matrix attempt() {
#ifdef ARRAYSCOPE_STREAM_PINS
        sink.begin(generation,p.m,p.n,tiles,cfg.producer_banks==3);
#else
        sink.begin(generation,p.m,p.n,tiles);
#endif
        if (cfg.watch_address) address_watch.begin(generation,p.m,p.n);
        if (cfg.check_store) store_reference.begin();
#ifdef ARRAYSCOPE_FLIGHT
        // Open the output transaction first so a reset during observation
        // unwinds through the same abort path as a held memory request.
        // A serial setup port owns the final launch gate. The response
        // path stays live, including stale offers and registered releases.
        if (generation==3) {
            for (int clock=0; clock<cfg.phase_setup; ++clock) {
                edge();
                record("phase_setup",-1,-1,false);
            }
        }
        if (generation && cfg.start_mask>=0) launch();
#endif
        // The new layout takes effect at entry. Setup blocks transfers, but
        // masks keep advancing and a reset can still abort this generation.
        if (generation && split(generation)!=split(generation-1)) {
            for (int i=0; i<cfg.switch_cost; ++i) {
                edge();
                record("switch",-1,-1,false);
            }
        }
        // An explicit delay after setup, paid only on an actual retry.
        if (cfg.retain && generation==2) {
            for (int i=0; i<retry_delay; ++i) {
                edge();
                record("wait",-1,-1,false);
            }
        }
        OutputMatrix sums;
#ifdef ARRAYSCOPE_STREAM_PINS
        if (cfg.pack_banks.empty())
#endif
            sums.assign(p.m, std::vector<OutputWord>(p.n));
#ifdef ARRAYSCOPE_STREAM_PINS
        Mesh& mesh = pin_trace.mesh;
#else
        bool capture=cfg.tap;
#ifdef ARRAYSCOPE_FLIGHT
        capture=capture || cfg.check_inputs;
#endif
        Mesh mesh(cfg.size,capture);
#endif
        ResidentCache cache(split(generation).first); // Unwinding on reset destroys every line.
        for (int id=0;id<int(tiles.size());++id) {
            edge();  // Reset precedes promotion and resume accounting.
            Tile t = tiles[id];
            freed = 0;
            Panels inputs = std::move(staged);
            staged = Panels{};
            // A remapped prefix now occupies the demand cache slot.
            t.early_a = t.early_b = true;
            s.resumed += int(!inputs.a.empty() && int(inputs.a.size()) < t.h*p.k)
                       + int(!inputs.b.empty() && int(inputs.b.size()) < t.w*p.k);
            cache.reserve(t,inputs);
            if (cfg.retain) cache_bytes = cache.occupied(inputs);
            while (true) {
                request(id,inputs,false);
                if (!port.valid()) break;
                edge();
                read(inputs,"load",id,-1);
                if (tail.valid()) {
                    edge();
                    finish_tail(inputs);
                    ++split_loads;
                    record("fragment",id,-1,false);
                }
            }
            inputs.ready(p,t);
            if (cfg.recycle) account(inputs.size(),0);
            int resident = cfg.inspect ? cache.occupied(inputs) : 0;
#ifdef ARRAYSCOPE_STREAM_PINS
            mesh.begin_tile(cfg.tile_pins==TilePins::Carry);
#else
            mesh.clear();
#endif
            for (int step=0;step<p.k+t.h+t.w-2;++step) {
                if (cfg.recycle) {
                    edge(); // Do not count a slot release on a cancelled edge.
                    recycle_slot(id,step,inputs);
                    resident = inputs.size();
                }
                if (cfg.stalls && step%5 == 2) {
                    edge();
                    lookahead(id);
                    observe(mesh,t,id,resident,false);
                    read(staged,"stall",id,step);
                    if (cfg.recycle) account(resident,staged.size());
                }
                if (cfg.banks) {
                    if (cfg.credits==2) pair_step(mesh,inputs,id,step,resident);
                    else bank_step(mesh,inputs,id,step,resident);
                    continue;
                }
                edge();
                // Never cancel an existing offer. The optional policy avoids
                // launching a fresh read on the last advance, without peeking
                // at readiness. The ordinary transfer path still runs below.
#ifdef ARRAYSCOPE_FLIGHT
                if (!cfg.skip_final_prefetch || step+1<p.k+t.h+t.w-2 || port.valid())
#endif
                    lookahead(id);
                mesh.tick_cached(p.k,t,step,inputs);
                observe(mesh,t,id,resident,true);
                read(staged,"mac",id,step);
                if (cfg.recycle) account(resident,staged.size());
            }
            if (pending.valid() || !active.empty()) throw std::logic_error("unconsumed bank response");
#ifdef ARRAYSCOPE_STREAM_PINS
            if (!cfg.pack_banks.empty())
                pin_trace.banks.begin(cfg.size,t.w,cfg.pack_banks);
            mesh.retire_to(t,p.k,[&](int i,int j,const PE& pe) {
                const auto word = pin_trace.retire(pe,generation,id);
                if (cfg.pack_banks.empty()) sums[i][j] = word;
                else pin_trace.banks.put(i-t.i,j-t.j,word);
            });
#else
            mesh.retire(t,sums,p.k);
#endif
            if (cfg.copy_width && id+1<int(tiles.size())) {
                auto& victim = tiles[id+1].a_hit ? inputs.b : inputs.a;
                victim.clear();
            }
            cache.release(t,std::move(inputs));
            if (!separate_channels()) drain(id);
            if (cfg.recycle) account(resident,staged.size());
            write(id,sums);
            if (cfg.copy_width) {
                while (pending_copy()) {
                    edge();
                    copy_step();
                    ++exposed;
                    record("copy",id,-1,false);
                }
                prefix.clear();
                cursor = 0;
            }
        }
        publish();
        Matrix visible = sink.snapshot();
#ifdef ARRAYSCOPE_FLIGHT
        if (cfg.trace_retirement) retire_reply(visible);
#endif
        if (cfg.snapshot_extra >= 0)
            store_reference.inspect_snapshot(p,cfg,s.cycles-1,sink.visible(),visible);
        return visible;
    }

public:
    Stream(const Problem& problem, const Config& config, const Plan& plan,
           Allocation mode=Allocation::cyclic, unsigned extra=0)
        : p(problem), address_watch(config), store_watch(config.watch_store==2), reset_clock(config.reset_at), retry_delay(config.retry_wait),
          cfg(config), tiles(plan.tiles), receiver(config.tags,config.lifetime,config.sequence_bits,config.rotate_slots,extra),
          allocation(mode) {
#ifdef ARRAYSCOPE_FLIGHT
        if (cfg.trace_retirement && (!cfg.response_reset || !cfg.trace))
            throw std::invalid_argument("retirement needs a traced response reset");
        if (cfg.learn_phase.empty() ? cfg.learn_delay :
            (cfg.avoid_phase<0 || (cfg.learn_phase!="accept" && cfg.learn_phase!="valid" &&
             cfg.learn_phase!="naive")))
            throw std::invalid_argument("invalid phase learner");
        if (cfg.progress_probe && (!cfg.guarded_probe || cfg.banks<1 || cfg.banks>16))
            throw std::invalid_argument("progress probe requires banked guarded issue");
        if (cfg.phase_setup<0 || cfg.phase_setup>256 ||
            (cfg.phase_setup && (cfg.phase_recovery!="restart" || cfg.learn_phase!="accept" ||
                                 cfg.start_mask<0 || cfg.refill_after!="all")))
            throw std::invalid_argument("phase setup requires final launch, all, accept and restart");
        if (cfg.guarded_probe && !cfg.adaptive_probe)
            throw std::invalid_argument("guarded probe requires the adaptive rule");
        if (cfg.adaptive_probe && (cfg.probe_wait || cfg.learn_phase!="accept" ||
                                   cfg.phase_recovery!="restart"))
            throw std::invalid_argument("adaptive probe requires accept and restart");
        if (cfg.probe_wait<0 || cfg.probe_wait>2 || (cfg.probe_wait && cfg.phase_recovery!="restart"))
            throw std::invalid_argument("probe wait requires phase recovery restart and ordinal 1 or 2");
        const bool moving = !cfg.phase_recovery.empty();
        if (moving && ((cfg.phase_recovery!="disable" && cfg.phase_recovery!="restart") ||
                       (cfg.learn_phase!="accept" && cfg.learn_phase!="valid") ||
                       cfg.launch_resets.size()!=2 || cfg.latency_cut<=cfg.launch_resets.back() ||
                       cfg.latency_cut2>=0 || (cfg.latency_shift!=1 && cfg.latency_shift!=63) ||
                       cfg.latency.size()!=64 || std::count(cfg.latency.begin(),cfg.latency.end(),24)!=63 ||
                       *std::max_element(cfg.latency.begin(),cfg.latency.end())<=24))
            throw std::invalid_argument("phase recovery needs a learner and one adjacent step after both resets with one slow phase");
        if (cfg.avoid_phase < -1 || cfg.avoid_phase>63 ||
            (cfg.avoid_phase>=0 && (cfg.refill_after!="all" || cfg.response!="elastic" ||
             cfg.latency.size()!=64 || (!moving && cfg.latency_cut>=0) || cfg.stalls)))
            throw std::invalid_argument("phase avoidance needs all discards, elastic service, fixed period 64 and no scripted stalls");
        if (cfg.register_free && cfg.refill_after.empty())
            throw std::invalid_argument("registered slot requires two response resets");
        if (!cfg.refill_after.empty() && (!cfg.response_reset || !cfg.trace_retirement ||
            cfg.return_path!="tagged" || (cfg.refill_after!="first" && cfg.refill_after!="all") ||
            cfg.launch_resets.size()!=2 || cfg.launch_resets[1]<=cfg.launch_resets[0]))
            throw std::invalid_argument("invalid double cancellation");
        if (cfg.response_reset && (!cfg.panel_resets ||
            cfg.launch_resets.size()!=(cfg.refill_after.empty()?1u:2u) ||
            cfg.launch_resets.front()<1 || cfg.start_mask<0 || cfg.check_inputs!=3 ||
            cfg.credits!=1 || cfg.return_path.empty() || cfg.response.empty()))
            throw std::invalid_argument("expected monitored response reset");
        if (cfg.start_mask>=0 && (!cfg.replace || cfg.reset_at!=0 || cfg.tags ||
                                  cfg.retain || !cfg.check_inputs))
            throw std::invalid_argument("start mask requires monitored replacement at clock zero");
        if (cfg.register_read && !cfg.read_bypass)
            throw std::invalid_argument("registered observation requires read bypass");
        if (cfg.read_bypass && (cfg.start_mask<0 || cfg.decision_delay<1 || cfg.reset_at!=0 ||
                                (cfg.read_ready!="10" && cfg.read_ready!="01")))
            throw std::invalid_argument("invalid read bypass timing");
        if (cfg.decision_delay<0 || cfg.decision_delay>64)
            throw std::invalid_argument("bad decision delay");
        if ((cfg.start_mask>=0 || cfg.sample_ready) && (!cfg.trace || cfg.response_ready.empty() ||
                                 cfg.sample_ready<0 || cfg.sample_ready>64))
            throw std::invalid_argument("READY sampling requires a traced port and a valid budget");
#endif
        if (extra && mode!=Allocation::pool)
            throw std::invalid_argument("extensions require pooled capture");
        // Recorded JSON and legacy auditors assume generation modulo tags.
        // New policies use the live wire observer only.
        if (mode!=Allocation::cyclic &&
            ((mode!=Allocation::whole && mode!=Allocation::pool) ||
             !cfg.wire || cfg.tags!=2 || cfg.credits!=2 || cfg.rotate_slots ||
             (mode==Allocation::whole && cfg.lifetime) ||
             (cfg.echo && !single_copy()) ||
             cfg.trace || cfg.audit_issue || cfg.predict_from>=0 || !cfg.defer_issue.empty()))
            throw std::invalid_argument("incompatible allocation mode");
        if (config.echo_policy=="slack") {
            // Two periods include the zero run across the wrap boundary.
            int zeros=0;
            for (char bit : config.response_ready+config.response_ready) {
                zeros=bit=='0' ? zeros+1 : 0;
                service_gap=std::max(service_gap,zeros+1);
            }
        }
    }

#ifdef ARRAYSCOPE_FLIGHT
    // The caller owns the observer for the duration of run().
    void observe_retry(RetryObserver& observer) {
        if (cfg.refill_after.empty() || s.cycles!=0 || retry_observer)
            throw std::logic_error("attach once before a double-reset run");
        retry_observer = &observer;
    }

    // Compact observations for large sweeps. Read the actual trace instead
    // of reconstructing a grant or service time from configuration values.
    struct RetryTiming {
        int eligible, grant, accepted, commit, quiet, peak;
        std::vector<std::pair<int,int>> discarded;
    };
    RetryTiming retry_timing() const {
        if (cfg.refill_after.empty() || !cfg.trace_retirement || sink.visible()!=3 ||
            aborted.size()!=2 || drops.size()!=2)
            throw std::logic_error("expected a completed double reset");
        int issue = -1, take = -1;
        for (const auto& g : grants)
            if (g.clock>cfg.launch_resets.back()) { issue=g.clock; break; }
        for (const auto& r : returns)
            if (!r.obsolete && r.ready) { take=r.clock; break; }
        if (issue<0 || take<=issue)
            throw std::logic_error("missing retry transfer");
        return {eligible,issue,take,s.cycles-1,s.cycles-1+int(retirement.size()),peak_packets,drops};
    }
#endif

    // Tested capture protocol replays the first accepted packet once.
    bool single_copy() const {
        return cfg.echo==1 && cfg.echo_count==1 && cfg.echo_policy=="batch" &&
               cfg.echo_delay>=1 && cfg.echo_delay<=cfg.lifetime;
    }

    void cap_interrupted_jobs(int a,int b) {
        if (s.cycles || !pair_replay.bounded() || !pair_replay.delay[0] ||
            cfg.resets.size()!=2 || cfg.size!=1 || p.m!=1 || p.n!=1 || p.k!=4 ||
            a<0 || a>4 || b<0 || b>4)
            throw std::invalid_argument("invalid replay caps");
        issue_caps={a,b};
    }

    // Two-source replay for the pooled live capture only.
    void replay_pair(int a,int b,int stalls=-1,int resets=0,bool earliest=false,
                     Sharing sharing=Sharing::reserve) {
        if (s.cycles || pair_replay.delay[0] || allocation!=Allocation::pool ||
            cfg.echo || cfg.response_ready.empty() || cfg.response_ready.size()>64 ||
            cfg.response_ready.find('1')==std::string::npos ||
            cfg.response_ready.find_first_not_of("01")!=std::string::npos || a<1 || b<1 ||
            a>cfg.lifetime || b>cfg.lifetime)
            throw std::invalid_argument("incompatible replay pair");
        if (stalls < -1 || stalls>64 || resets<0 || resets>64 || (stalls<0 && (resets || earliest)))
            throw std::invalid_argument("invalid service budget");
        if (sharing!=Sharing::reserve && (!earliest || stalls<0))
            throw std::invalid_argument("sharing requires early order and a service budget");
        if (arms_on_transfer(sharing) && !rolling_fits(cfg.lifetime,a,b,stalls,resets))
            throw std::invalid_argument("insufficient rolling replay lifetime");
        pair_replay.sharing=sharing;
        pair_replay.stall_limit=stalls;
        pair_replay.reset_limit=resets;
        pair_replay.earliest=earliest;
        pair_replay.delay={a,b};
    }

    // Optional memory-side queue for the bounded, two-copy mesh probe.
    void limit_link(int depth,int bytes,bool ready_first=false,
                    LinkTiming mode=LinkTiming::direct) {
        if (s.cycles || queue_depth || !pair_replay.delay[0] || !pair_replay.bounded() ||
            (!ready_first && mode!=LinkTiming::direct) ||
            cfg.size!=2 || depth<1 || depth>4 || bytes<1 || bytes>4)
            throw std::invalid_argument("invalid memory link");
        queue_depth=depth;
        link_bytes=bytes;
        oldest_ready=ready_first;
        timing=mode;
    }

    void feedback(int latency, int capacity=1, int width=1, const std::string& enable="1",
                  const std::vector<int>& bursts={}) {
        if (s.cycles || return_delay>=0 || !queue_depth || latency<0 || latency>1 ||
            capacity<1 || capacity>queue_depth || width<1 || width>capacity ||
            enable.size()>64 || enable.find_first_not_of("01")!=std::string::npos ||
            enable.find('1')==std::string::npos ||
            (!latency && (capacity!=1 || enable!="1")) ||
            !arms_on_transfer(pair_replay.sharing))
            throw std::invalid_argument("invalid issue credit feedback");
        int previous=-1;
        for (int edge : bursts) {
            if (width<2 || bursts.size()>256 || edge<=previous || edge>=65536 ||
                enable[edge%enable.size()]!='1')
                throw std::invalid_argument("invalid burst schedule");
            previous=edge;
        }
        burst_edges=bursts;
        debt_limit=capacity;
        refund_width=width;
        refund_enable=enable;
        return_delay=latency;
        available_credits=queue_depth;
    }

    void alternate_tags() {
        if (s.cycles || preferred_tag>=0 || !queue_depth || cfg.tags!=2 ||
            allocation!=Allocation::pool || !arms_on_transfer(pair_replay.sharing))
            throw std::invalid_argument("invalid tag rotation");
        preferred_tag=0;
    }

    void buffer_reply(bool charge_stage=false) {
        if (s.cycles || elastic || !queue_depth || !arms_on_transfer(pair_replay.sharing))
            throw std::invalid_argument("invalid response buffer");
        elastic=true;
        combined_limit=charge_stage;
    }

    // Replace the clock calendar with a single slow source read per job.
    // The serializer, replay logic and receiver still advance in real cycles.
    void delay_read(int index, int clocks) {
        if (s.cycles || !queue_depth || slow_read>=0 || index<0 || index>=65536 ||
            clocks<2 || clocks>64)
            throw std::invalid_argument("invalid logical read delay");
        slow_read=index;
        read_delay=clocks;
    }

    // Opt in after limit_link() and before the first edge. The checker
    // raises a diagnostic on the first bad offer, even under backpressure.
    void protect_link(bool packed) {
        if (s.cycles || !queue_depth || parity_enabled || cfg.echo)
            throw std::invalid_argument("invalid parity configuration");
        parity_enabled=true;
        packed_parity=packed;
    }

    // Two active A lanes are K-1 bytes apart. If their low two
    // bits match, a differing higher bit can rotate one entire word.
    void separate_rows() {
        if (s.cycles || !queue_depth || cfg.size!=2 || cfg.banks!=4 ||
            cfg.skew_a || cfg.skew_b || p.k<2 || !cfg.wire || cfg.trace)
            throw std::invalid_argument("invalid row rotation");
        int distance=p.k-1;
        if (distance%4==0) {
            rotate_bit=0;
            while (!(distance&1)) {
                ++rotate_bit;
                distance >>= 1;
            }
        }
    }

    // Attach before series(). The caller owns the observer through drain.
    void observe_wire(WireObserver& sink_port) {
        if (observer || s.cycles || !cfg.wire || cfg.credits!=2 ||
            !cfg.tags || (cfg.echo && !single_copy()) || cfg.response_ready.empty())
            throw std::invalid_argument("incompatible wire observer");
        observer=&sink_port;
    }

    // Non-owning. The listener must outlive the run. One tag makes
    // transferred slot numbers unambiguous. Duplicates are unsupported.
    void listen(ReturnMonitor& listener) {
        if (monitor || s.cycles || !cfg.wire || cfg.credits!=2 ||
            cfg.tags!=1 || cfg.echo || cfg.response_ready.empty())
            throw std::invalid_argument("incompatible return monitor");
        monitor = &listener;
    }

    void attach(IssuePolicy& controller, int lead) {
        if (s.cycles || policy || lead<0 || lead>64 || !cfg.wire || !cfg.audit_issue ||
            !cfg.tags || !cfg.lifetime || cfg.echo || cfg.predict_from>=0 ||
            !cfg.defer_issue.empty() || cfg.response_ready.empty() || p.m!=1 || p.n!=1)
            throw std::invalid_argument("incompatible issue policy");
        policy = &controller;
        ready_lead = lead;
    }

    // Read-only projection for offline observers, including post-issue replies.
    // Hide payloads, due clocks, generations and internal memory state.
    template<class Visitor>
    void visit_wire(Visitor visit) const {
        if (!cfg.trace || !cfg.wire) throw std::logic_error("wire trace required");
        for (const auto& event : bus)
            visit(event.clock, event.kind, event.reply.slot);
    }

    const std::vector<Sample>& samples() const { return log; }
    const StreamStats& stats() const { return s; }

#ifdef ARRAYSCOPE_STREAM_PINS
#ifdef ARRAYSCOPE_SLOT_ROM
private:
    void configure_phase(const std::string& later) {
        if (s.cycles || slot_rom || tail_gate || !cfg.observe_commit || cfg.scripted || cfg.reset_at>=0)
            throw std::logic_error("expected a fresh observed stream");
        if (later.empty() || later.size()>64 || later.find('1')==std::string::npos ||
                later.find_first_not_of("01")!=std::string::npos || cfg.deny_read_at>=0 ||
                !cfg.fair_bus || !cfg.replace || cfg.producer_banks!=3)
            throw std::invalid_argument("expected three-bank fair probe");
        later_reads=later;
    }
public:
    void attach_schedule(SlotRom& rom, const std::string& later) {
        configure_phase(later);
        slot_rom=&rom;
    }
    void attach_tail(TailGate& gate, const std::string& later, int boundary,
                     bool advance=true) {
        if ((boundary!=1 && boundary!=2) || cfg.commit_ready!="00100000")
            throw std::invalid_argument("expected baseline and boundary 1 or 2");
        configure_phase(later);
        change_at=boundary;
        tail_origin=gate.ticks();
        allow_advance=advance;
        tail_gate=&gate;
    }
#endif
    void finish_reader() { sink.drain_reader(s.cycles,cfg); }
    const auto& reader_samples() const { return sink.reader_samples(); }
    const auto& snapshots() const { return snapshot_runs; }
#endif
    const Matrix& initial() const { return previous; }

    Matrix series(const std::vector<Problem>& retries) {
        if (!cfg.tags || retries.size()!=cfg.resets.size())
            throw std::invalid_argument("need one replacement per reset");
        for (const auto& job : retries)
            if (p.m!=job.m || p.k!=job.k || p.n!=job.n)
                throw std::invalid_argument("all replacement dimensions must match");
        for (;;) {
            try {
                Matrix result=attempt();
                if (generation!=int(retries.size()))
                    throw std::invalid_argument("reset scheduled after publication");
                // Finish only the asynchronous memory port. Keep the trace,
                // sink and published cycle count frozen at commit.
                const auto& remaining=cfg.wire ? memory : obsolete;
                for (const auto& packet : remaining) live_at_commit.push_back(packet.issued);
                if (parked.valid()) live_at_commit.push_back(parked.issued);
                for (int now=s.cycles;!remaining.empty() || parked.valid() || replay_pending() || returning;++now) {
                    service_pair(now,true);
                    report_balance();
                    if (observer) observer->tick(now,false,true);
                }
                if (pair_replay.delay[0] && pair_replay.count<2)
                    throw std::invalid_argument("need two original transfers");
                if (cfg.echo && saved_at<0)
                    throw std::invalid_argument("echo index exceeds original transfers");
                if (deferred!=cfg.defer_issue.size())
                    throw std::invalid_argument("not an eligible issue edge: "+std::to_string(cfg.defer_issue[deferred]));
                if (receiver.used()) throw std::logic_error("reply slots still occupied");
                return result;
            } catch (const Restart&) {
                select_job(retries.at(generation-1));
                reset_clock=generation<int(retries.size()) ? cfg.resets[generation] : -1;
            }
        }
    }

    Matrix run(const Problem* replacement, const Problem* update = nullptr) {
        if (cfg.retain != (update != nullptr) || (update && !replacement))
            throw std::logic_error("missing or unexpected update");
        if (cfg.replace != (replacement != nullptr))
            throw std::logic_error("missing or unexpected replacement");
        if (cfg.banks && replacement &&
            (p.m!=replacement->m || p.k!=replacement->k || p.n!=replacement->n))
            throw std::invalid_argument("banked replacement requires matching dimensions");
        if (cfg.scripted) {
            if (replacement || cfg.reset_at >= 0)
                throw std::invalid_argument("delay replay requires a single uninterrupted job");
            Matrix result = attempt();
            if (read_index != cfg.read_waits.size() || write_index != cfg.write_waits.size())
                throw std::logic_error("unused beat delays");
            return result;
        }
        if (update) {
            // Bank A holds the first publication until B commits. Aborted and
            // replacement jobs share B. Cache slots fit any panel in the sequence.
            if (cfg.reset_after>4*update->m*update->n)
                throw std::invalid_argument("reset byte count exceeds update size");
            bank_a = 4*p.m*p.n;
            bank_b = 4*std::max(update->m*update->n,replacement->m*replacement->n);
#ifdef ARRAYSCOPE_STREAM_PINS
            if (cfg.producer_banks) {
                // With no abort B stays visible throughout job 2.
                bank_b = 4*update->m*update->n;
                int last = 4*replacement->m*replacement->n;
                if (cfg.producer_banks==3) bank_c = last;
                else bank_a = std::max(bank_a,last);
            }
#endif
            const Problem* jobs[] = {&p,update,replacement};
            for (const Problem* job : jobs)
                slot_bytes = std::max(slot_bytes,job->k*std::min(cfg.size,std::max(job->m,job->n)));
            if (!cfg.retry_caps.empty()) {
                const auto& job = *replacement;
                const int d = cfg.size;
                const int transitions = ((job.m+d-1)/d)*((job.n+d-1)/d)-1;
                for (int row=0;row<int(cfg.retry_table.size());++row) {
                    const auto& v = limits(row);
                    if (int(v.size())!=transitions ||
                        *std::max_element(v.begin(),v.end())>cfg.retry_table[row].stage)
                        throw std::invalid_argument("need one in-stage limit per retry tile transition");
                }
            }
            reserved = capacity();
            if (cfg.capacity>=0 && cfg.capacity<reserved)
                throw std::invalid_argument("retention requires "+std::to_string(reserved)+" bytes");
            previous = attempt();
            ++generation;
            select_job(*update);
#ifdef ARRAYSCOPE_STREAM_PINS
            if (cfg.producer_banks) {
                middle = attempt();
                ++generation;
                select_job(*replacement);
                // Allocation sees the previous edge's release. During a
                // wait only the reader progresses on the absolute clock.
                while (cfg.producer_banks==2 && sink.held_bytes()) {
                    edge();
                    record("bank_wait",-1,-1,false);
                }
                return attempt();
            }
#endif
        }
#ifdef ARRAYSCOPE_FLIGHT
        if (cfg.check_inputs) input_watch.begin(cfg,p,replacement);
#endif
        try { return attempt(); }
        catch (const Restart&) {
#ifdef ARRAYSCOPE_FLIGHT
            // VALID stays low until launch. With gated visibility the
            // controller can count elapsed clocks but cannot read READY.
            if (cfg.start_mask>=0) {
                // Each retry keeps the replacement operands. Outstanding
                // replies retain their original grant clocks across cuts.
                select_job(*replacement);
                if (cfg.progress_probe) probe_policy.plan(planned_grants());
                for (int clock : cfg.launch_resets) {
                    reset_clock = clock;
                    try { return attempt(); }
                    catch (const Restart&) { continue; }
                }
                reset_clock = cfg.reset_at;
                auto result = attempt();
                if (cfg.progress_probe && probe_policy.completed()!=probe_policy.planned())
                    throw std::logic_error("live reply count disagrees with grant plan");
                return result;
            }
            for (int i=0; i<cfg.sample_ready; ++i) {
                if (i) {
                    for (int j=0; j<cfg.wait_after(i); ++j) {
                        edge();
                        record("lookup",-1,-1,false);
                    }
                }
                edge();
                record(cfg.valid_only ? "blind" : "sample",-1,-1,false);
                if (!cfg.valid_only)
                    log.back().sampled_ready = cfg.response_ready[(s.cycles-1)%cfg.response_ready.size()]=='1';
            }
            for (int i=0; i<cfg.decision_delay; ++i) {
                edge();
                record("decide",-1,-1,false);
            }
#endif
            if (replacement) select_job(*replacement);
            Matrix result = attempt();
            if (cfg.deny_read_at>=0 && !denied)
                throw std::invalid_argument("target clock had no eligible read");
            return result;
        }
    }

    void report(std::ostream& o) const {
        o << std::boolalpha
          << R"({"policy":"resume","stage":)" << cfg.stage
          << R"(,"bandwidth":)" << cfg.bandwidth;
#ifdef ARRAYSCOPE_FLIGHT
        if (cfg.trace_retirement) report_retirement(o);
        if (cfg.start_mask>=0) o << R"(,"start_mask":)" << cfg.start_mask;
        if (cfg.panel_resets) {
            if (!cfg.refill_after.empty()) {
                o << R"(,"response_resets":[)" << cfg.launch_resets[0] << ',' << cfg.launch_resets[1]
                  << R"(],"aborted_issues":[)" << aborted.at(0) << ',' << aborted.at(1)
                  << R"(],"refill_after":")" << cfg.refill_after << '"';
                if (!cfg.learn_phase.empty()) {
                    o << R"(,"learning":{"sensor":")" << cfg.learn_phase
                      << R"(","delay":)" << int(cfg.learn_delay) << R"(,"masks":[)";
                    for (std::size_t i=0;i<phase_history.size();++i) {
                        if (i) o << ',';
                        o << phase_history[i];
                    }
                    o << "]}";
                }
                if (cfg.phase_setup) o << R"(,"phase_setup":)" << cfg.phase_setup;
                if (cfg.adaptive_probe) {
                    o << R"(,"probe_wait":{"policy":")"
                      << (cfg.progress_probe ? "progress" : cfg.guarded_probe ? "guarded" : "adaptive")
                      << R"(","decision":)" << decision_clock
                      << R"(,"clock":)" << probe_clock;
                    if (cfg.progress_probe)
                        o << R"(,"planned":)" << probe_policy.planned()
                          << R"(,"prior":)" << decision_prior << R"(,"bucket":)" << decision_bucket;
                    o << '}';
                }
                if (cfg.probe_wait)
                    o << R"(,"probe_wait":{"ordinal":)" << cfg.probe_wait
                      << R"(,"clock":)" << probe_clock << '}';
                if (!cfg.phase_recovery.empty()) {
                    o << R"(,"phase_recovery":")" << cfg.phase_recovery << R"(","conflicts":[)";
                    for (std::size_t i=0;i<phase_conflicts.size();++i) {
                        if (i) o << ',';
                        o << phase_conflicts[i];
                    }
                    o << ']';
                }
                if (cfg.avoid_phase>=0) {
                    o << R"(,"avoid_phase":)" << cfg.avoid_phase << R"(,"deferred_issues":[)";
                    for (std::size_t i=0;i<deferred_issues.size();++i) {
                        if (i) o << ',';
                        o << deferred_issues[i];
                    }
                    o << ']';
                }
                if (cfg.register_free)
                    o << R"(,"registered_free":{"eligible":)" << eligible << '}';
            } else if (cfg.response_reset)
                o << R"(,"response_reset":)" << cfg.launch_resets.front()
                  << R"(,"aborted_issue":)" << cancelled_issue;
            o << R"(,"discarded_input_bytes":)" << lost_input << R"(,"panel_resets":[)";
            for (const auto& loss : panel_losses) {
                if (&loss!=&panel_losses.front()) o << ',';
                o << R"({"cycle":)" << loss.clock << R"(,"generation":)" << loss.generation
                  << R"(,"a_bytes":)" << loss.a << R"(,"b_bytes":)" << loss.b << '}';
            }
            o << ']';
        } else if (!cfg.launch_resets.empty()) {
            o << R"(,"launch_resets":[)";
            for (std::size_t i=0;i<cfg.launch_resets.size();++i)
                o << (i ? "," : "") << cfg.launch_resets[i];
            o << ']';
        }
        if (cfg.latency_cut>=0)
            o << R"(,"latency_step":{"clock":)" << cfg.latency_cut
              << R"(,"shift":)" << cfg.latency_shift << '}';
        if (cfg.latency_cut2>=0)
            o << R"(,"latency_step2":{"clock":)" << cfg.latency_cut2
              << R"(,"shift":)" << cfg.latency_shift2 << '}';
#endif
        if (!cfg.return_path.empty()) {
            o << R"(,"return_path":{"policy":")" << cfg.return_path << R"(","latency":[)";
            for (std::size_t j=0; j<cfg.latency.size(); ++j) {
                if (j) o << ',';
                o << cfg.latency[j];
            }
            if (cfg.credits==2) {
                auto ids=[&](const std::vector<int>& list) {
                    o << '[';
                    for (std::size_t i=0;i<list.size();++i) o << (i?",":"") << list[i];
                    o << ']';
                };
                o << R"(],"credits":2,"aborted":)";
                ids(aborted);
                o << R"(,"flushed":)";
                ids(flushed);
                o << R"(,"drops":[)";
                for (std::size_t i=0;i<drops.size();++i)
                    o << (i?",":"") << '[' << drops[i].first << ',' << drops[i].second << ']';
                std::vector<int> live;
                for (const auto& x : obsolete) live.push_back(x.issued);
                o << R"(],"outstanding":)";
                ids(cfg.tags ? live_at_commit : live);
                if (cfg.tags) {
                    o << R"(,"tags":)" << cfg.tags << R"(,"tag_wait":)" << tag_wait
                      << R"(,"tail_drops":[)";
                    for (std::size_t i=0;i<tail_drops.size();++i)
                        o << (i?",":"") << '[' << tail_drops[i].first << ',' << tail_drops[i].second << ']';
                    o << R"(],"quiet_cycle":)" << std::max(discarded_at,tail_drops.empty()?s.cycles-1:tail_drops.back().second);
                    o << R"(,"resets":)";
                    ids(cfg.resets);
                }
                o << R"(,"overtakes":)" << overtakes;
            } else {
                int outstanding = stale.issued, drop = dropped_at;
#ifdef ARRAYSCOPE_FLIGHT
                if (cfg.trace_retirement) {
                    outstanding = issue_at_commit;
                    drop = drop_at_commit;
                }
#endif
                o << R"(],"drop":)" << drop
                  << R"(,"outstanding":)" << outstanding;
#ifdef ARRAYSCOPE_FLIGHT
                if (!cfg.refill_after.empty()) {
                    o << R"(,"drops":[)";
                    bool comma = false;
                    for (const auto& item : drops) {
                        if (item.second>=s.cycles) break;
                        if (comma) o << ',';
                        o << '[' << item.first << ',' << item.second << ']';
                        comma = true;
                    }
                    o << ']';
                }
#endif
            }
            o << R"(,"peak":)" << peak_packets << R"(,"payload_bytes":)"
              << cfg.credits*(cfg.tags ? 2*cfg.tags : (cfg.return_path=="tagged" ? 4 : 2))*std::min(cfg.size,cfg.banks) << '}';
        }
        if (cfg.tags) {
            o << R"(,"cancellations":[)";
            for (const auto& x : cancellations) {
                if (&x!=&cancellations.front()) o << ',';
                o << R"({"issued":)" << x.issued << R"(,"prefix":)" << x.prefix
                  << R"(,"suffix":)" << x.suffix << '}';
            }
            o << ']';
        } else if (!cfg.response.empty() && s.resets)
            o << R"(,"cancelled":{"issued":)" << cancelled_issue
              << R"(,"suffix":)" << cancelled_suffix
              << R"(,"prefix":)" << cancelled_prefix << '}';
        if (!cfg.response.empty())
            o << R"(,"responses":{"mode":")" << cfg.response
              << R"(","mask":")" << cfg.response_ready
              << R"(","packets":)" << packets << R"(,"blocked":)" << blocked_returns
              << R"(,"overlap":)" << overlaps
              << R"(,"bytes":)" << 2*std::min(cfg.size,cfg.banks) << '}';
        if (cfg.split_words)
            o << R"(,"split":{"aligned":)" << cfg.align_reads
              << R"(,"capacity":)" << tail_capacity() << R"(,"peak":)" << tail_peak
              << R"(,"beats":)" << split_count << R"(,"bytes":)" << split_bytes
              << R"(,"loads":)" << split_loads << '}';
        if (cfg.banks)
            o << R"(,"banking":{"count":)" << cfg.banks
              << R"(,"skew_a":)" << cfg.skew_a << R"(,"skew_b":)" << cfg.skew_b
              << R"(,"reads":)" << bank_reads << R"(,"waits":)" << bank_waits
              << R"(,"rounds_max":)" << max_rounds
              << R"(,"slot_bytes":)" << ((slot()+cfg.banks-1)/cfg.banks)*cfg.banks
              << R"(,"lane_bytes":)" << 2*cfg.size << '}';
        if (cfg.copy_width)
            o << R"(,"copy":{"width":)" << cfg.copy_width
              << R"(,"order":")" << cfg.copy_order
              << R"(","bytes":)" << copied << R"(,"clocks":)" << copy_clocks
              << R"(,"exposed":)" << exposed << R"(,"direct":)" << direct << '}';
        if (cfg.recycle)
            o << R"(,"recycle":{"releases":)" << releases
              << R"(,"input_budget":)" << 2*slot()+cfg.stage
              << R"(,"borrowed_peak":)" << borrowed_peak
              << R"(,"live_peak":)" << live_peak << '}';
        if (cfg.scripted) {
            auto emit = [&](const std::vector<int>& waits) {
                o << '[';
                for (std::size_t i=0; i<waits.size(); ++i) o << (i ? "," : "") << waits[i];
                o << ']';
            };
            o << R"(,"read_waits":)";
            emit(cfg.read_waits);
            o << R"(,"write_waits":)";
            emit(cfg.write_waits);
        } else {
            o << R"(,"read_ready":")" << cfg.read_ready
              << R"(","write_ready":")" << cfg.write_ready << '"';
        }
        o << R"(,"reset_at":)" << (cfg.tags ? cfg.reset_at : reset_clock)
          << R"(,"size":)" << cfg.size << R"(,"cache":)" << cfg.cache
          << R"(,"stalls":)" << cfg.stalls << R"(,"order":")" << cfg.order
          << R"(","m":)" << p.m << R"(,"k":)" << p.k << R"(,"n":)" << p.n
          << R"(,"stats":{"cycles":)" << s.cycles << R"(,"blocked":)" << s.blocked
          << R"(,"drain":)" << s.drain << R"(,"prefetched":)" << s.prefetched
          << R"(,"peak_bytes":)" << s.peak << R"(,"resumed":)" << s.resumed
          << R"(,"read_bytes":)" << s.read_bytes << R"(,"write_bytes":)" << s.write_bytes
          << R"(,"resets":)" << s.resets << R"(},"origins":[)";
        for (const auto& t : tiles) {
            if (&t != &tiles.front()) o << ',';
            o << '[' << t.i << ',' << t.j << ']';
        }
        o << ']';
        if (cfg.replace)
            o << R"(,"transaction":{"generation":)" << sink.visible()
              << R"(,"commit_ready":")" << cfg.commit_ready
              << R"(","commit_cycle":)" << s.cycles-1
              << R"(,"discarded_bytes":)" << discarded
              << R"(,"committed_bytes":)" << 4*p.m*p.n << '}';
        if (cfg.retain) {
            o << R"(,"footprint":{"bank_a":)" << bank_a << R"(,"bank_b":)" << bank_b;
#ifdef ARRAYSCOPE_STREAM_PINS
            if (cfg.producer_banks) o << R"(,"bank_c":)" << bank_c;
#endif
            o << R"(,"slot":)" << slot_bytes << R"(,"capacity":)" << reserved
              << R"(,"peak_live":)" << peak_live << '}';
        }
        if (cfg.retry_ports==2) o << R"(,"retry_ports":2)";
#ifdef ARRAYSCOPE_STREAM_PINS
        if (cfg.fair_bus) o << R"(,"fair_bus":true)";
        else
#endif
        if (cfg.write_priority) o << R"(,"write_priority":true)";
        if (denied) o << R"(,"denied_read_at":)" << cfg.deny_read_at;
        if (cfg.reset_after) o << R"(,"reset_after":)" << cfg.reset_after;
        if (decision>=0) {
            o << R"(,"observation":{"bits":)" << cfg.read_bits << R"(,"history":)" << (history | repeated);
            if (cfg.repeat_after)
                o << R"(,"repeat_after":)" << cfg.repeat_after << R"(,"first":)" << history
                  << R"(,"second":)" << repeated;
            o << R"(,"modulus":)" << (cfg.retry_table.size() >> cfg.read_bits)
              << R"(,"index":)" << decision << '}';
        }
        if (!cfg.retry_caps.empty()) {
            o << R"(,"retry_caps":[)";
            const auto& v = selected_caps();
            for (int i=0;i<int(v.size());++i) o << (i ? "," : "") << v[i];
            o << ']';
        }
        if (cfg.prepare_pair) {
            o << R"(,"prepared":{"base":)" << pair_base << R"(,"ready":)" << pair_ready
              << R"(,"rows":[)";
            for (int i=0; i<2; ++i) {
                const auto& row = pair[i];
                const auto& a = row.action;
                if (i) o << ',';
                o << '[' << a.slots << ',' << a.stage << ',' << a.wait;
                for (int cap : row.caps) o << ',' << cap;
                o << ']';
            }
            o << "]}";
        }
        if (retry_delay) o << R"(,"retry_wait":)" << retry_delay;
        if (!cfg.later_splits.empty()) {
            o << R"(,"switch_cost":)" << cfg.switch_cost << R"(,"splits":[)";
            for (int g=0;g<3;++g) {
                auto [slots,stage] = split(g);
                if (g) o << ',';
                o << '[' << slots << ',' << stage << ']';
            }
            o << ']';
        }
        if (cfg.audit_output) {
            o << R"(,"stores":[)";
            for (const auto& entry : stores) {
                if (&entry != &stores.front()) o << ',';
                o << '[' << entry.clock << ',' << entry.address << ',' << entry.value << ']';
            }
            o << ']';
#ifdef ARRAYSCOPE_STREAM_PINS
            o << R"(,"store_sources":[)";
            for (const auto& entry : stores) {
                if (&entry != &stores.front()) o << ',';
                const auto& s = entry.source;
                o << '[' << s.generation << ',' << s.clock << ',' << s.tile << ',' << s.offset << ']';
            }
            o << ']';
#endif
        }
        if (cfg.predict_from>=0)
            o << R"(,"predict_from":)" << cfg.predict_from << R"(,"probe_every":)" << cfg.probe_every;
        if (cfg.refresh_budget) o << R"(,"refresh_budget":)" << cfg.refresh_budget;
        if (cfg.max_age) o << R"(,"max_age":)" << cfg.max_age;
        if (cfg.sample_at!="accept") {
            o << R"(,"sample_at":")" << cfg.sample_at << R"(","training":[)";
            for (const auto& e : training) {
                if (&e!=&training.front()) o << ',';
                o << '[' << e.clock << ',' << e.issued << ',' << e.sample;
                if (e.high) o << ',' << e.high;
                o << ']';
            }
            o << ']';
        }
        const auto& holds = (policy || cfg.predict_from>=0) ? predicted : cfg.defer_issue;
        if (!holds.empty()) {
            o << R"(,"defer_issue":[)";
            for (std::size_t j=0;j<holds.size();++j)
                o << (j ? "," : "") << holds[j];
            o << ']';
        }
        if (cfg.audit_issue) {
            o << R"(,"issue_audit":[)";
            for (const auto& a : attempts) {
                if (&a!=&attempts.front()) o << ',';
                o << '[' << a.clock << ',' << a.generation << ',' << a.tile << ','
                  << a.diagonal << ',' << a.used << R"(,")" << a.decision << R"("])";
            }
            o << ']';
        }
        if (cfg.rotate_slots) o << R"(,"rotate_slots":true)";
        if (cfg.lifetime)
            o << R"(,"guard":{"lifetime":)" << cfg.lifetime
              << R"(,"bits":)" << cfg.sequence_bits << '}';
        if (cfg.echo) {
            o << R"(,"echo":{"index":)" << cfg.echo << R"(,"delay":)" << cfg.echo_delay
              << R"(,"saved":)" << saved_at << R"(,"offered":)" << offered_at
              << R"(,"discarded":)" << discarded_at;
            if (cfg.echo_count>1) {
                if (cfg.echo_policy=="reserve" || cfg.echo_policy=="paced")
                    o << R"(,"reset_budget":)" << cfg.reset_budget
                      << R"(,"resets_seen":)" << resets_seen;
                o << R"(,"count":)" << cfg.echo_count << R"(,"policy":")" << cfg.echo_policy
                  << R"(","max_wait":)" << max_wait << R"(,"windows":[)";
                for (std::size_t i=0;i<windows.size();++i) {
                    if (i) o << ',';
                    o << '[' << windows[i].first << ',' << windows[i].second << ']';
                }
                o << ']';
            }
            o << '}';
        }
        if (cfg.wire && cfg.trace) {
            o << R"(,"wire":[)";
            for (const auto& e : bus) {
                if (&e!=&bus.front()) o << ',';
                o << '[' << e.clock << ",\"" << e.kind << "\"," << e.reply.tag
                  << ',' << e.reply.slot;
                if (cfg.lifetime) o << ',' << e.reply.sequence;
                o << ",[";
                bool comma=false;
                for (auto [lane,value] : e.reply.lanes) {
                    if (comma) o << ',';
                    o << '[' << lane << ',' << value << ']';
                    comma=true;
                }
                o << "]]";
            }
            o << ']';
        }
        if (cfg.check_store) {
            o << R"(,"store_reference":)";
            store_reference.report(o,cfg.check_store);
            if (cfg.snapshot_extra >= 0) store_reference.snapshots(o,cfg.snapshot_extra);
        }
        if (cfg.watch_address) {
            o << R"(,"address_watch":)";
            address_watch.report(o);
        }
        if (cfg.watch_store) {
            o << R"(,"store_watch":)";
            store_watch.report(o);
        }
#ifdef ARRAYSCOPE_FLIGHT
        flight.report(o);
        if (cfg.check_advance==3)
            o << R"(,"skip_final_prefetch":)" << (cfg.skip_final_prefetch ? "true" : "false");
        if (cfg.check_advance) advance_watch.report(o);
        if (cfg.check_inputs) input_watch.report(o,s.cycles);
#endif
        if (cfg.inspect) inspection(o);
#ifdef ARRAYSCOPE_STREAM_PINS
        if (cfg.reader_start>=0) sink.report_reader(o,cfg);
        pin_trace.report(o);
        if (cfg.replace) {
            pin_trace.report_routes(o);
            if (cfg.pack_ahead) pin_trace.report_occupancy(o);
            if (!cfg.pack_banks.empty()) pin_trace.banks.report(o,cfg.bank_timing!=Config::BankTiming::Direct);
            if (cfg.pack_ports!=Config::PackPorts::Unlimited) pin_trace.report_collections(o);
            o << R"(,"offers":[)";
            for (const auto& a : offers) {
                if (&a!=&offers.front()) o << ',';
                o << '[' << a.now << ',' << a.generation << ',' << a.first
                  << ',' << a.tile << ',' << a.offset << ']';
            }
            o << ']';
        }
        // Samples precede publish(), which adds no clock in this mode.
        if (cfg.pin_bus) {
            o << R"(,"sink":{"discarded":)" << discarded
              << R"(,"boundary":)" << publication_boundary
              << R"(,"visible":)" << sink.visible()
              << R"(,"bytes":)" << sink.visible_bytes()
              << R"(,"pending":)" << sink.buffered() << '}';
        }
#endif
        o << R"(,"trace":[)";
        const char* digits = "0123456789abcdef";
        std::size_t move=0, grant=0, fragment=0, response=0, collect=0;
        int tick=0;
        for (const auto& f : log) {
            if (tick) o << ',';
            const auto& b = f.beat;
            o << R"({"cycle":)" << tick++ << R"(,"phase":")" << f.phase
              << R"(","tile":)" << f.tile << R"(,"step":)" << f.step
              << R"(,"fill":)" << f.fill << R"(,"valid":)" << b.valid()
              << R"(,"ready":)" << f.ready << R"(,"panel":")" << b.panel
              << R"(","target":)" << b.tile << R"(,"offset":)" << b.offset
              << R"(,"early":)" << b.early << R"(,"data":")";
            for (int x : b.bytes) o << digits[(x&255)>>4] << digits[x&15];
            o << '"';
#ifdef ARRAYSCOPE_FLIGHT
            if (f.sampled_read>=0)
                o << R"(,"sample_read":)" << bool(f.sampled_read);
            if (f.sampled_ready>=0)
                o << R"(,"sample_ready":)" << bool(f.sampled_ready);
#endif
            if (fragment<fragments.size() && fragments[fragment].clock==tick-1) {
                const auto& x = fragments[fragment++].beat;
                o << R"(,"fragment":{"panel":")" << x.panel << R"(","target":)" << x.tile
                  << R"(,"offset":)" << x.offset << R"(,"data":")";
                for (int byte : x.bytes) o << digits[(byte&255)>>4] << digits[byte&15];
                o << "\"}";
            }
            if (collect<collections.size() && collections[collect].first==tick-1)
                o << R"(,"collect":)" << collections[collect++].second;
            if (response<returns.size() && returns[response].clock==tick-1) {
                const auto& r = returns[response++];
                o << (r.obsolete ? R"(,"stale":{"issued":)" : R"(,"response":{"issued":)")
                  << r.packet.issued
                  << R"(,"ready":)" << r.ready << R"(,"lanes":[)";
                bool comma = false;
                for (const auto& item : r.packet.data) {
                    if (comma) o << ',';
                    comma = true;
                    o << '[' << item.first << ',' << item.second.value << ']';
                }
                o << "]}";
            }
            if (grant<grants.size() && grants[grant].clock==tick-1) {
                o << R"(,"grants":[)";
                bool first = true;
                while (grant<grants.size() && grants[grant].clock==tick-1) {
                    const auto& g = grants[grant++];
                    if (!first) o << ',';
                    first = false;
                    o << '[' << g.lane << ',' << g.bank << ',' << g.offset << ',' << g.value << ']';
                }
                o << ']';
            }
            if (move<moves.size() && moves[move].clock==tick-1) {
                const auto& m = moves[move++];
                o << R"(,"copy":{"offset":)" << m.offset << R"(,"data":")";
                for (std::uint8_t x : m.bytes) o << digits[x>>4] << digits[x&15];
                o << "\"}";
            }
            if (f.concurrent.valid()) {
                const auto& a = f.concurrent;
                o << R"(,"input":{"panel":")" << a.panel << R"(","target":)" << a.tile
                  << R"(,"offset":)" << a.offset << R"(,"ready":)" << f.read_ready;
                if (cfg.write_priority) {
                    const bool eligible = cfg.read_ready[(tick-1)%cfg.read_ready.size()]=='1';
                    o << R"(,"contended":)" << (f.ready && eligible);
#ifdef ARRAYSCOPE_STREAM_PINS
                    if (cfg.fair_bus) o << R"(,"owed":)" << f.owed;
#endif
                }
                o << R"(,"data":")";
                for (int x : a.bytes) o << digits[(x&255)>>4] << digits[x&15];
                o << "\"}";
            }
            if (cfg.retain) {
                const auto& u = usage.at(tick-1);
                o << R"(,"cache_bytes":)" << u.cache << R"(,"visible_bytes":)" << u.visible
                  << R"(,"reserved_bytes":)" << u.reserved << R"(,"live":)" << u.live;
#ifdef ARRAYSCOPE_STREAM_PINS
                if (cfg.producer_banks) o << R"(,"held_bytes":)" << u.held;
#endif
            }
#ifdef ARRAYSCOPE_STREAM_PINS
            if (cfg.commit_probe) {
                const bool slot = cfg.commit_ready[(tick-1)%cfg.commit_ready.size()]=='1';
                o << R"(,"commit_slot":)" << slot
                  << R"(,"commit_armed":)" << f.commit_armed
                  << R"(,"commit_fire":)" << (b.panel=='K' && f.ready);
            }
            if (cfg.pin_bus || cfg.replace)
#else
            if (cfg.replace)
#endif
                o << R"(,"generation":)" << f.generation
                  << R"(,"pending":)" << f.pending
                  << R"(,"visible":)" << f.visible;
            o << '}';
        }
        o << ']';
    }
};
} // namespace arrayscope
