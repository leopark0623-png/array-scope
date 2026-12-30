#pragma once
#include <stdexcept>
#include <tuple>

namespace arrayscope {

// One input per clock. A high load output releases the scheduler and
// stays high until reset. It is not an accepted memory transaction.
class LaunchGate {
public:
    enum class Phase { reset, read, sample, lookup, decide, load };
    struct State {
        Phase phase;
        int node, left;
        bool operator<(const State& b) const {
            return std::tie(phase,node,left)<std::tie(b.phase,b.node,b.left);
        }
    };
    struct Edge {
        State next;
        Phase phase;
        bool read_sample;
    };
private:
    const int mask, delay, gaps[2];
    const bool bypass, registered;
    State decision() const {
        return {delay ? Phase::decide : Phase::load,0,delay};
    }
    State root() const {
        return mask ? State{Phase::sample,0,0} : decision();
    }
public:
    LaunchGate(int m,int d,int first,int second,bool gate,bool reg)
        : mask(m), delay(d), gaps{first,second}, bypass(gate), registered(reg) {
        if (m<0 || m>127 || d<0 || d>64 || first<0 || first>8 || second<0 || second>8 ||
            (gate && !d) || (reg && !gate))
            throw std::invalid_argument("bad launch configuration");
        for (int n=1;n<7;++n)
            if ((m>>n & 1) && !(m>>((n-1)/2) & 1))
                throw std::invalid_argument("unreachable start mask bit");
    }

    State initial() const {
        return bypass ? State{Phase::read,0,0} : root();
    }

    Edge step(State s,bool reset,bool read,bool response) const {
        if (reset) return {initial(),Phase::reset,false};
        const bool observe = s.phase==Phase::read;
        if (observe) {
            if (registered)
                return {read ? State{Phase::decide,0,1} : root(),Phase::read,true};
            if (read) return {{Phase::load,0,0},Phase::decide,true};
            s = root();  // Parallel read and first ordinary action.
        }
        const Phase action = s.phase;
        if (action==Phase::sample) {
            int child = 2*s.node+1+int(response);
            if (child>=7 || !(mask>>child & 1)) {
                s = decision();
            } else {
                int wait = gaps[s.node==0 ? 0 : 1];
                s = {wait ? Phase::lookup : Phase::sample,child,wait};
            }
        } else if (action==Phase::lookup && --s.left==0) {
            s.phase = Phase::sample;
        } else if (action==Phase::decide && --s.left==0) {
            s.phase = Phase::load;
        }
        return {s,action,observe};
    }
};
}
