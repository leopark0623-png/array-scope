#pragma once
#include "model.hpp"
#include <map>
#include <ostream>

namespace arrayscope {

// Independent cursor over the requested output. It never reads the sink's
// Tile, offset, address arithmetic or payload to decide what comes next.
class AddressWatch {
    struct Fault {
        int clock = -1, generation, tile, offset, position, expected, actual;
        void emit(std::ostream& out) const {
            if (clock < 0) { out << "null"; return; }
            out << R"({"clock":)" << clock << R"(,"generation":)" << generation
                << R"(,"tile":)" << tile << R"(,"offset":)" << offset
                << R"(,"position":)" << position << R"(,"expected":)" << expected
                << R"(,"actual":)" << actual << '}';
        }
    };
    Fault first{}, current{};
    const Config& cfg;
    int generation = 0, rows = 0, cols = 0, tile = 0, offset = 0, position = 0;
    int left = 0, right = 0, bottom = 0, row = 0, col = 0;
    int writes = 0, compared = 0, wrong = 0;

    // Monitoring survives a job abort. Only an accepted beat advances a
    // local cursor. A short final beat must not disturb a full-width visit.
    std::map<std::pair<int,int>,int> phases;
    int beats = 0, selected = 0, first_beat = 0, job_first_beat = 0;

    void choose(int clock, int length) {
        int phase = 0;
        if (cfg.watch_address == 4) phase = clock % length;
        if (cfg.watch_address == 5) phase = beats % length;
        if (cfg.watch_address == 6 && length > 1) {
            int& next = phases[{offset,length}];
            phase = next;
            next = (next+1) % length;
        }
        selected = offset + phase;
        ++beats;
    }

    void start_tile() {
        const int d = cfg.size;
        const int across = (cols+d-1)/d, down = (rows+d-1)/d;
        int rank = cfg.order == "custom" ? cfg.path.at(tile) : tile;
        int y = rank/across, x = rank%across;
        if (cfg.order == "col") { x = rank/down; y = rank%down; }
        if (cfg.order == "snake" && y%2) x = across-1-x;
        row = y*d;
        col = left = x*d;
        right = std::min(cols,left+d);
        bottom = std::min(rows,row+d);
        offset = 0;
    }

public:
    explicit AddressWatch(const Config& config) : cfg(config) {}

    void begin(int gen, int m, int n) {
        current = Fault{};
        job_first_beat = 0;
        generation = gen;
        rows = m;
        cols = n;
        tile = position = 0;
        start_tile();
    }

    void observe(int clock, bool beat_start, int actual, int length) {
        if (beat_start && cfg.watch_address >= 4) choose(clock,length);
        const int lane = position%4;
        if (cfg.watch_address == 1 || (cfg.watch_address == 2 && beat_start) ||
            (cfg.watch_address == 3 && lane == 0) ||
            (cfg.watch_address >= 4 && offset == selected)) {
            ++compared;
            const int expected = 4*(row*cols+col)+lane;
            if (expected != actual) {
                ++wrong;
                if (current.clock < 0) {
                    current = {clock,generation,tile,offset,position,expected,actual};
                    job_first_beat = beats;
                }
                if (first.clock < 0) {
                    first = current;
                    first_beat = beats;
                }
            }
        }
        ++writes;
        ++position;
        ++offset;
        if (lane != 3 || position == 4*rows*cols) return;
        if (++col == right) {
            col = left;
            if (++row == bottom) {
                ++tile;
                start_tile();
            }
        }
    }

    void report(std::ostream& out) const {
        out << R"({"mode":)" << cfg.watch_address << R"(,"writes":)" << writes
            << R"(,"compared":)" << compared << R"(,"mismatches":)" << wrong
            << R"(,"first":)";
        first.emit(out);
        out << R"(,"final_job_first":)";
        current.emit(out);
        if (cfg.watch_address >= 4) {
            int bits = 0;
            for (const auto& entry : phases)
                for (int v=entry.first.second-1; v; v>>=1) ++bits;
            out << R"(,"accepted_beats":)" << beats
                << R"(,"first_beat":)" << first_beat
                << R"(,"final_job_first_beat":)" << job_first_beat
                << R"(,"local_counters":)" << phases.size()
                << R"(,"local_phase_bits":)" << bits;
        }
        out << '}';
    }
};
} // namespace arrayscope
