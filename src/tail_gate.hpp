#pragma once
#include <stdexcept>
#include <string>

namespace arrayscope {

// One terminal job. Never revoke a slot already offered. A shifted
// opportunity returns to the 8-clock grid one clock per following grant.
class TailGate {
    int cap, elapsed=0;
    std::string next_reads;
    int pause=0;
    int delay, armed_at=-1, recovery=-1, early=0;
public:
    explicit TailGate(int clocks, int limit=5) : cap(limit), delay(clocks) {
        if (cap<0 || cap>5) throw std::invalid_argument("advance limit");
        if (delay < -1 || delay > 8) throw std::invalid_argument("tail delay");
    }

    // Earliest scalar eligibility after advancing by d is t+idle+8+spacing.
    // Its first request must miss the last displaced fixed slot at t+9d-8.
    static int scalar_limit(int idle, int spacing) {
        if (idle<0 || idle>64 || spacing<1 || spacing>64)
            throw std::invalid_argument("scalar service contract");
        const int limit=(idle+15+spacing)/9;
        return limit<5 ? limit : 5;
    }

    // Cold 2x2 mesh. All stores follow the first tile's operand loads
    // and wave. Additional tiles or blocked ports can only add time.
    static int matrix_limit(int idle, int m, int k, int n, int read_gap, int write_gap) {
        if (idle<0 || idle>64 || m<1 || m>4 || k<1 || k>5 || n<1 || n>5 ||
            read_gap<1 || read_gap>64 || write_gap<1 || write_gap>64)
            throw std::invalid_argument("matrix service contract");
        const int span=(m<2 ? m : 2)+(n<2 ? n : 2);
        const int reads=k*span, wave=k+span-2, writes=4*m*n;
        const int earliest=idle+4+(reads-1)*read_gap+wave+(writes-1)*write_gap;
        const int limit=(earliest+7)/9;
        return limit<5 ? limit : 5;
    }

    void preserve_launch(int idle, const std::string& bits) {
        if (elapsed || idle<0 || idle>64 || bits.empty() || bits.size()>64 ||
            bits.find_first_not_of("01")!=std::string::npos || bits.find('1')==std::string::npos)
            throw std::invalid_argument("invalid read calendar");
        pause=idle;
        next_reads=bits;
    }

    int ticks() const { return elapsed; }
    bool slot(int clock, bool terminal_armed) {
        if (clock!=elapsed) throw std::logic_error("nonconsecutive gate clock");
        ++elapsed;
        if (recovery>=0) {
            if (clock!=recovery) return false;
            recovery = --early ? clock+9 : -1;
            return true;
        }
        if (clock%8==2) return true;
        if (!terminal_armed || delay<0) return false;
        if (armed_at<0) armed_at=clock;
        if (clock-armed_at<delay) return false;
        const int advance=(10-clock%8)%8;
        const int offset=(clock+advance)%32;
        // Cannot move before the frame, or leave too few 9-clock
        // intervals to reach the next frame starting at offset zero.
        if (advance>cap || advance>offset || advance>6-offset/8) return false;
        // An advance exposes these extra clocks before the baseline launch.
        // A cold stream cannot make progress there without an input grant.
        if (!next_reads.empty()) {
            for (int j=1;j<=advance;++j)
                if (next_reads[(clock+pause+j)%next_reads.size()]=='1') return false;
        }
        early=advance;
        recovery=clock+9;
        return true;
    }
};
}
