#pragma once
#include <array>
#include <cstdint>
#include <stdexcept>

namespace arrayscope {

// One instance per 64-job batch. The only timing input is job one's
// measured duration. Subsequent commits advance the job index.
class PauseFeedback {
    using Triple = std::array<std::uint8_t, 3>;
    inline static constexpr Triple fixed{17,32,51};
    inline static constexpr Triple exact[] = {
        {19,34,53}, {19,34,53}, {21,26,41}, {8,13,28},
        {13,36,49}, {12,35,48}, {12,35,48}, {15,33,37},
        {6,22,31}, {23,28,41}, {12,27,40}, {4,29,34}
    };
    inline static constexpr Triple tolerant[] = {
        {10,24,31}, {19,34,53}, {19,34,53}, {16,31,50},
        {8,13,28}, {18,33,52}, {12,35,48}, {12,35,48},
        {19,34,51}, {9,24,37}, {12,27,40}, {12,27,40}, {4,21,42}
    };
    Triple selected = fixed;
    std::uint8_t completed = 1;

public:
    // No pause after job one, leaving job two to perform the lookup.
    PauseFeedback(int measured, int error_bound) {
        if (measured < 1 || measured > 65535)
            throw std::invalid_argument("duration outside counter range");
        const int bin = measured / 8;
        if (error_bound == 0) {
            if (bin >= 110 && bin <= 121) selected = exact[bin-110];
        } else if (error_bound == 2) {
            if (bin >= 109 && bin <= 121) selected = tolerant[bin-109];
        } else {
            throw std::invalid_argument("unsupported error bound");
        }
    }

    int commit() {
        if (completed == 64) throw std::logic_error("batch complete");
        ++completed;
        for (auto j : selected)
            if (completed == j) return 2;
        return 0;
    }
};
static_assert(sizeof(PauseFeedback) == 4, "unexpected controller layout");

} // namespace arrayscope
