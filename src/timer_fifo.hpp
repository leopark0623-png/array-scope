#pragma once
#include <array>
#include <cstdint>
#include <stdexcept>

namespace arrayscope {

// A soft reset only resets the client. The transport must keep an offered
// word stable. At most one read per client attempt can affect the schedule.
class TimerFifo {
    struct Word {
        std::uint16_t value = 0;
        bool tag = false;
    };
    std::array<Word,4> slots{};
    int depth, head = 0, used = 0, owner = -1;
    bool tag = false;

public:
    explicit TimerFifo(int capacity) : depth(capacity) {
        if (depth < 1 || depth > 4) throw std::invalid_argument("depth");
    }

    struct Edge {
        int tag, value;             // pre-edge offer, -1 when invalid
        bool take, apply, stored;   // transfer, delivery to client, admission
        int occupancy;             // post-edge count
    };

    Edge tick(bool reset, bool ready, int sample, bool deadline) {
        if (sample < -1 || sample > 65535 || (reset && (sample >= 0 || deadline))
            || (sample >= 0 && (deadline || owner >= 0)))
            throw std::invalid_argument("invalid client event");

        Edge e{used ? int(slots[head].tag) : -1,
               used ? int(slots[head].value) : -1, false, false, false, 0};
        if (reset) {
            tag = !tag;
            owner = -1;
        } else {
            if (used && ready) {
                e.take = true;
                // Compare before recycling the slot. A wrapped tag by
                // itself does not identify the current transaction.
                if (owner == head) {
                    e.apply = true;
                    owner = -1;
                }
                head = (head + 1) % depth;
                --used;
            }
            if (deadline) owner = -1;
            if (sample >= 0 && used < depth) {
                owner = (head + used) % depth;
                slots[owner] = {static_cast<std::uint16_t>(sample),tag};
                ++used;
                e.stored = true;
            }
        }
        e.occupancy = used;
        return e;
    }
};
}
