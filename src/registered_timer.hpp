#pragma once
#include <array>
#include <cstdint>
#include <stdexcept>

namespace arrayscope {

// One client, one registered output, no fall-through. A cancelled word still
// has to drain. In move mode the register owns a distinct position (depth).
class RegisteredTimer {
    struct Word {
        std::uint16_t value = 0;
        bool tag = false;
    };
    std::array<Word,4> ring{};
    Word output{};
    int depth, head=0, count=0, owner=-1;
    bool move, tag=false, valid=false;

    void release() {
        head = (head+1)%depth;
        --count;
    }

public:
    RegisteredTimer(int slots,bool transfer) : depth(slots), move(transfer) {
        if (depth<1 || depth>4) throw std::invalid_argument("depth");
    }

    struct Edge {
        int tag, value;
        bool take, apply, stored;
        int occupancy; // distinct words, including the register
        bool loaded;   // register captured an existing FIFO entry
    };

    Edge tick(bool reset,bool ready,int sample,bool deadline) {
        if (sample < -1 || sample>65535 || (reset && (sample>=0 || deadline))
            || (sample>=0 && (deadline || owner>=0)))
            throw std::invalid_argument("invalid client event");
        Edge e{valid ? int(output.tag) : -1, valid ? int(output.value) : -1,
               false,false,false,0,false};
        if (reset) {
            tag = !tag;
            owner = -1;
        } else {
            if (valid && ready) {
                e.take = true;
                if (owner == (move ? depth : head)) {
                    e.apply = true;
                    owner = -1;
                }
                if (!move) release();
                valid = false;
            }
            // Only the old output may win a deadline tie.
            if (deadline) owner = -1;
            if (!valid && count) {
                output = ring[head];
                valid = e.loaded = true;
                if (move) {
                    if (owner==head) owner=depth;
                    release();
                }
            }
            if (sample>=0 && count<depth) {
                owner = (head+count)%depth;
                ring[owner] = {static_cast<std::uint16_t>(sample),tag};
                ++count;
                e.stored = true;
            }
        }
        e.occupancy = count + (move && valid);
        return e;
    }
};

}
