#pragma once
#include "model.hpp"
#include <cstdlib>
#include <ostream>

namespace arrayscope {

// A passive scoreboard downstream of the sink's sequence and range checks.
// Regenerate the expected bytes from the job, never from PE or sink state.
class StoreReference {
    struct Failure {
        int clock = -1, generation, tile, offset, row, col, expected, actual;
        void report(std::ostream& out) const {
            if (clock < 0) {
                out << "null";
                return;
            }
            out << R"({"clock":)" << clock << R"(,"generation":)" << generation
                << R"(,"tile":)" << tile << R"(,"offset":)" << offset
                << R"(,"row":)" << row << R"(,"col":)" << col
                << R"(,"expected":)" << expected << R"(,"actual":)" << actual << '}';
        }
    };
    Failure first{}, latest_job{};

    // One traversal of each publication. No pending bank or clock log is copied.
    struct Exception { std::uint16_t position; std::uint8_t value; };
    struct Publication {
        int clock, generation, words, accepted_wrong, saved;
        int visible_wrong = 0, known = 0, low = 0, high = 0;
        int position = -1, row = 0, col = 0, lane = 0, accepted = 0, visible = 0;
    };
    std::vector<Exception> extra;
    std::vector<Publication> reports;  // at most initial and final
    int start = 0, wrong_start = 0;

    static std::uint32_t reference(const Problem& p, int row, int col) {
        std::int64_t sum = 0;
        for (int q = 0; q < p.k; ++q)
            sum += std::int64_t(p.a[row][q])*p.b[q][col];
        return static_cast<std::uint32_t>(sum);
    }
    int partial = 0, peak = 0, discarded = 0, checked = 0, wrong = 0;
    std::uint32_t suffix = 0;
    std::int64_t dots = 0, products = 0;

    // Decode the ordinal directly, independently of schedule() and Tile.
    static std::pair<int,int> origin(const Problem& p, const Config& cfg, int id) {
        const int d = cfg.size, rows = (p.m-1)/d + 1, cols = (p.n-1)/d + 1;
        if (cfg.order == "col") return {d*(id%rows), d*(id/rows)};
        if (cfg.order == "custom") id = cfg.path.at(id);
        const int r = id/cols, c = id%cols;
        const bool backward = cfg.order == "snake" && r%2;
        return {d*r, d*(backward ? cols-1-c : c)};
    }

public:
    void begin() {
        discarded += partial;
        partial = 0;
        suffix = 0;
        latest_job = Failure{};
        extra.clear();
        start = checked;
        wrong_start = wrong;
    }

    void accept(const Problem& p, const Config& cfg, int clock, int generation,
                int tile, int offset, const std::vector<int>& bytes) {
        const auto [top,left] = origin(p,cfg,tile);
        const int width = std::min(cfg.size, p.n-left);
        // Mode 1 regenerates any unaligned first word. Mode 2 keeps its
        // unused high bytes. The sink guarantees contiguous acceptance.
        std::uint32_t word = suffix;
        for (std::size_t i = 0; i < bytes.size(); ++i) {
            const int x = offset+int(i), lane = x%4;
            const int row = top+(x/4)/width, col = left+(x/4)%width;
            if (lane == 0 || (i == 0 && cfg.check_store == 1)) {
                ++dots;
                products += p.k;
                word = reference(p,row,col) >> (8*lane);
            }
            const int expected = int(word & 255u);
            if (bytes[i] != expected) {
                ++wrong;
                if (latest_job.clock < 0)
                    latest_job = {clock,generation,tile,x,row,col,expected,bytes[i]};
                else if (int(extra.size()) < cfg.snapshot_extra) {
                    // At most 128 x 128 INT32 words per attempt.
                    extra.push_back({std::uint16_t(checked-start+int(i)),std::uint8_t(bytes[i])});
                }
                if (first.clock < 0) first = latest_job;
            }
            word >>= 8;
        }
        checked += int(bytes.size());
        partial = (offset+int(bytes.size()))%4;
        if (cfg.check_store == 2 && partial) {
            suffix = word;
            peak = std::max(peak,4-partial);
        } else suffix = 0;
    }

    void inspect_snapshot(const Problem& p, const Config& cfg, int clock,
                          int generation, const Matrix& visible) {
        const int words = p.m*p.n, bad = wrong-wrong_start;
        if (checked-start != 4*words || int(visible.size()) != p.m)
            throw std::logic_error("incomplete snapshot");
        const int saved = int(extra.size()) + (bad != 0);
        Publication result{clock,generation,words,bad,saved};
        const int d = cfg.size, tiles = ((p.m+d-1)/d)*((p.n+d-1)/d);
        int pos = 0, found = 0, mismatch = 0, tail_wrong = 0;
        for (int id=0; id<tiles; ++id) {
            const auto [top,left] = origin(p,cfg,id);
            int offset = 0;
            for (int r=top; r<std::min(p.m,top+d); ++r) {
                if (int(visible[r].size()) != p.n)
                    throw std::logic_error("invalid snapshot width");
                for (int c=left; c<std::min(p.n,left+d); ++c) {
                    auto ref = reference(p,r,c);
                    auto word = std::uint32_t(visible[r][c]);
                    for (int lane=0; lane<4; ++lane, ++pos, ++offset, ref>>=8, word>>=8) {
                        const int expected = int(ref & 255u), actual = int(word & 255u);
                        result.visible_wrong += actual != expected;
                        // Once the last retained exception has been consumed,
                        // the remaining errors have unknown positions.
                        if (found == saved && saved < bad) {
                            tail_wrong += actual != expected;
                            continue;
                        }
                        int input = expected;
                        if (!found && bad && id == latest_job.tile && offset == latest_job.offset) {
                            input = latest_job.actual;
                            ++found;
                        } else if (found && found < saved && pos == extra[found-1].position) {
                            input = extra[found-1].value;
                            ++found;
                        }
                        ++result.known;
                        if (input == actual) continue;
                        if (++mismatch == 1) {
                            result.position = pos;
                            result.row = r;
                            result.col = c;
                            result.lane = lane;
                            result.accepted = input;
                            result.visible = actual;
                        }
                    }
                }
            }
        }
        const int missing = bad-saved, tail = pos-result.known;
        if (found != saved || pos != words*4 || missing > tail)
            throw std::logic_error("invalid exception log");
        // Triangle bounds on byte distance from the common arithmetic reference.
        result.low = mismatch + std::abs(missing-tail_wrong);
        result.high = mismatch + std::min(tail,missing+tail_wrong);
        reports.push_back(result);
    }

    void snapshots(std::ostream& out, int budget) const {
        out << R"(,"snapshot_check":{"extra_budget":)" << budget << R"(,"publications":[)";
        for (const auto& v : reports) {
            if (&v != &reports.front()) out << ',';
            out << R"({"clock":)" << v.clock << R"(,"generation":)" << v.generation
                << R"(,"dot_products":)" << v.words << R"(,"accepted_wrong":)" << v.accepted_wrong
                << R"(,"visible_wrong":)" << v.visible_wrong << R"(,"saved":)" << v.saved
                << R"(,"known_prefix":)" << v.known << R"(,"changed_min":)" << v.low
                << R"(,"changed_max":)" << v.high << R"(,"first_in_prefix":)";
            if (v.position < 0) out << "null";
            else out << R"({"position":)" << v.position << R"(,"row":)" << v.row
                     << R"(,"col":)" << v.col << R"(,"lane":)" << v.lane
                     << R"(,"accepted":)" << v.accepted << R"(,"visible":)" << v.visible << '}';
            out << '}';
        }
        out << "]}";
    }

    void report(std::ostream& out, int mode) const {
        out << R"({"mode":)" << mode << R"(,"checked_bytes":)" << checked
            << R"(,"wrong_bytes":)" << wrong << R"(,"dot_products":)" << dots
            << R"(,"products":)" << products << R"(,"peak_suffix_bytes":)" << peak
            << R"(,"discarded_prefix_bytes":)" << discarded << R"(,"first":)";
        first.report(out);
        out << R"(,"final_job_first":)";
        latest_job.report(out);
        out << '}';
    }
};
} // namespace arrayscope
