#pragma once
#include <cstdint>
#include <stdexcept>
#include <vector>

namespace arrayscope {

// Byte port, one outstanding read. The codebook size is known at
// configuration time. Only the index bytes and the selected word are timed.
class SlotRom {
    const std::vector<unsigned char>& image;
    int width=0, shift=0, address=0, remaining=0;
    int latency, left, octet=0;
    int mode;
    bool decoding=true;
    std::uint32_t value=0;

    void start_word(unsigned index) {
        if (index>=image[0]) throw std::invalid_argument("schedule index");
        decoding=false;
        address=1+4*int(index);
        remaining=4;
        octet=0;
        value=0;
    }
public:
    int ready=-1, decision=-1;
    bool fallback=false;
    std::vector<int> reads, completions;

    SlotRom(const std::vector<unsigned char>& data, int count, int key, int clocks, int policy)
        :image(data),latency(clocks),left(clocks),mode(policy) {
        if (mode<0 || mode>2 || count<1 || count>65536 || key<0 || key>=count || clocks<1 || clocks>64 ||
                data.empty() || !data[0]) throw std::invalid_argument("table configuration");
        while ((1<<width)<data[0]) ++width;
        int offset=1+4*data[0];
        if (data.size()!=unsigned(offset+(width*count+7)/8))
            throw std::invalid_argument("table length");
        shift=key*width%8;
        address=offset+key*width/8;
        remaining=(shift+width+7)/8;
        if (!width) start_word(0);
    }

    bool allow_input() const { return mode!=1 || ready>=0; }

    void tick(int clock, bool reserved) {
        if (fallback || ready>=0 || (mode==2 && reserved) || --left) return;
        left=latency;
        reads.push_back(address);
        completions.push_back(clock);
        value |= std::uint32_t(image.at(address++)) << (8*octet++);
        if (--remaining) return;
        if (decoding) start_word((value>>shift)&((1u<<width)-1));
        else {
            int ones=0, closed=0;
            for (int i=0;i<64;++i) {
                if ((value>>(i%32))&1u) { ++ones; closed=0; }
                else if (++closed>8) throw std::invalid_argument("schedule spacing");
            }
            if (ones!=8) throw std::invalid_argument("schedule density");
            ready=clock+1;
        }
    }

    bool slot(int clock, bool armed) {
        if (!armed) return false;
        if (decision<0) {
            decision=clock;
            fallback=ready<0;
        }
        return fallback ? clock%8==2 : ((value>>(clock%32))&1u)!=0;
    }
    std::uint32_t selected() const {
        if (decision<0) throw std::logic_error("missing decision");
        return fallback ? 0x04040404u : value;
    }
};
}
