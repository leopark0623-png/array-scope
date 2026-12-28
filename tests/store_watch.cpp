// Replay an audited wait/wait/accept window, changing only the middle offer.
#include "stream.hpp"
#include <array>
#include <iostream>

using namespace arrayscope;

static void check(bool ok) {
    if (!ok) throw std::logic_error("store monitor regression");
}

static void controls(const Beat& original, bool indexed) {
    StoreWatch held(indexed);
    held.sample(0, false, original, false);
    const auto reject = [&](Beat changed, const char* field) {
        auto copy = held;
        copy.sample(1, false, changed, true);
        check(copy.first.clock == 1 && std::string(copy.first.field) == field);
        copy.sample(2, true, {}, false);
        check(copy.first.clock == 1);
    };
    auto b = original;
    b.panel = 'A';
    reject(b, "valid");
    b = original;
    ++b.generation;
    reject(b, "generation");
    b = original;
    ++b.tile;
    reject(b, "tile");
    b = original;
    ++b.offset;
    reject(b, "offset");
    b = original;
    b.bytes.push_back(0);
    reject(b, "length");
    b = original;
    b.bytes.back() ^= 128;
    reject(b, indexed ? "signature" : "data");

    // Reuse the same tile and offset after cancellation, with different data.
    auto retry = held;
    retry.sample(1, true, {}, false);
    ++b.generation;
    retry.sample(2, false, b, false);
    retry.sample(3, false, b, true);
    check(retry.cancelled == 1 && retry.comparisons == 1 && retry.first.clock == -1);
    // An incorrect but stable first offer is invisible to a stability check.
    StoreWatch stable(indexed);
    stable.sample(0, false, b, false);
    stable.sample(1, false, b, true);
    check(stable.first.clock == -1);
}

struct Sweep {
    int clock;
    Beat clean, changed;
    std::array<int,5> total{}, missed{};
    void visit(int start, int depth) {
        if (depth) {
            StoreWatch exact, compact(true);
            for (auto* monitor : {&exact, &compact}) {
                monitor->sample(clock, false, clean, false);
                monitor->sample(clock+1, false, changed, false);
                monitor->sample(clock+2, false, clean, true);
                check(monitor->comparisons == 2);
            }
            check(exact.first.clock == clock+1 && exact.first.lane >= 0);
            check(compact.first.clock == -1 || compact.first.clock == clock+1);
            ++total[depth];
            missed[depth] += compact.first.clock < 0;
        }
        if (depth == 4) return;
        for (int i = start; i < int(clean.bytes.size())*8; ++i) {
            changed.bytes[i/8] ^= 1 << (i%8);
            visit(i+1, depth+1);
            changed.bytes[i/8] ^= 1 << (i%8);
        }
    }
};

int main() {
    int clock, tile, offset, length;
    while (std::cin >> clock >> tile >> offset >> length) {
        check(length >= 1 && length <= 9);
        Beat b{'C',tile,offset,false,{},0};
        for (int i=0; i<length; ++i) {
            int byte;
            check(bool(std::cin >> byte) && byte >= 0 && byte <= 255);
            b.bytes.push_back(byte);
        }
        controls(b, false);
        controls(b, true);
        Sweep sweep{clock,b,b};
        sweep.visit(0,0);
        for (int k=1; k<=4; ++k)
            std::cout << sweep.total[k] << ' ' << sweep.missed[k] << '\n';
    }
}
