#pragma once
#include "model.hpp"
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
                std::int64_t sum = 0;
                for (int q = 0; q < p.k; ++q)
                    sum += std::int64_t(p.a[row][q])*p.b[q][col];
                ++dots;
                products += p.k;
                word = static_cast<std::uint32_t>(sum) >> (8*lane);
            }
            const int expected = int(word & 255u);
            if (bytes[i] != expected) {
                ++wrong;
                if (latest_job.clock < 0)
                    latest_job = {clock,generation,tile,x,row,col,expected,bytes[i]};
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
