#pragma once
#include <array>
#include <cstdint>
#include <stdexcept>

namespace arrayscope {

// A 64-job batch has already committed jobs 1 and 2 at construction.
class PairedPause {
    using Triple = std::array<std::uint8_t,3>;
    inline static constexpr Triple fixed{17,32,51};
#include "paired_plans.inc"
    Triple plan = fixed;
    std::uint8_t completed = 2;

    static constexpr int choose(int n, int k) {
        return k == 1 ? n : k == 2 ? n*(n-1)/2 : n*(n-1)*(n-2)/6;
    }

public:
    enum class Input { first, second, both };

    // Unrank a three-element subset of 0..60 in colexicographic order.
    static Triple decode(int code) {
        if (code < 0 || code >= choose(61,3)) throw std::out_of_range("pause code");
        Triple result{};
        int hi = 60;
        for (int k = 3; k; --k) {
            int lo = k-1;
            while (lo < hi) {
                int mid = (lo+hi+1)/2;
                if (choose(mid,k) <= code) lo = mid;
                else hi = mid-1;
            }
            result[k-1] = static_cast<std::uint8_t>(lo+3);
            code -= choose(lo,k);
            hi = lo-1;
        }
        return result;
    }

    PairedPause(Input input, int first, int second) {
        if (first < 1 || first > 65535 || second < 1 || second > 65535)
            throw std::out_of_range("reported duration");
        int x = first/8-109, y = second/8-110;
        if (input == Input::first) {
            if (0 <= x && x < 13) plan = firstPlans[x];
        } else if (input == Input::second) {
            if (0 <= y && y < 11) plan = secondPlans[y];
        } else if (input == Input::both) {
            if (x < 0 || x >= 13 || y < 0 || y >= 11) return;
            unsigned bit = 1u << y;
            if (!(masks[x] & bit)) return;
            int pos = offsets[x];
            for (unsigned m = masks[x] & (bit-1); m; m &= m-1) ++pos;
            plan = decode(codes[pos]);
        } else throw std::invalid_argument("observation mode");
    }

    int commit() {
        if (completed == 64) throw std::logic_error("finished batch");
        ++completed;
        for (auto j : plan) if (j == completed) return 2;
        return 0;
    }
};
static_assert(sizeof(PairedPause) == 4);
}
