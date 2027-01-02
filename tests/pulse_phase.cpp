#include "../src/pulse_phase.hpp"
#include <climits>
#include <iostream>
using arrayscope::PulsePhase;

static void require(bool condition) {
    if (!condition) throw std::runtime_error("pulse mismatch");
}

template<class E,class F>
void rejects(F f) {
    try { f(); } catch (const E&) { return; }
    throw std::runtime_error("missing exception");
}

struct Stop {};

int main() {
    static_assert(INT_MAX==2147483647,"32-bit timestamp contract");
    long long tested=0;
    for (int lanes : {1,2,4,8}) for (bool reuse : {false,true}) {
        for (int width=2;width<=64;++width) for (int phase=0;phase<width;++phase) {
            PulsePhase engine;
            int last=-1;
            auto check=[&](int start,int count) {
                // Independent enumeration of a single period, then whole rotations.
                int answer=start;
                while (answer%width!=phase) ++answer;
                answer+=(count-1)*width;
                const bool mask=(width & (width-1))==0;
                const bool local=!mask && reuse && last>=0 &&
                    (answer-(count-1)*width==last ||
                     answer-(count-1)*width==std::int64_t(last)+width);
                const bool write=reuse && !mask && answer!=last;
                const int expected=mask ? 1 : (reuse ? 1 : 0)+(local ? 0 : 32/lanes)+int(write);
                int work=0;
                PulsePhase::Counts stats{};
                require(engine.nth(start,count,width,phase,lanes,reuse,stats,[&]{++work;})==answer);
                require(work==expected);
                require(stats==PulsePhase::Counts{mask,!mask && !local,local,write});
                if (write) last=answer;
                ++tested;
            };
            for (int i=0;i<width;++i) {
                check(i,1);
                check(i,16);
                check(i+17*width,2);
                check(i+width,1);
                check(INT_MAX-8192+i,64);
            }
            check(phase+3*width,1);
            check(phase+2*width,1);
            check(phase+width+1,1);
            check(phase+3*width,1);
        }
    }
    PulsePhase p;
    PulsePhase::Counts counts{};
    auto query=[&](int t,int n,int w,int f,int lanes,int limit=100) {
        return p.nth(t,n,w,f,lanes,true,counts,[&]{if (!limit--) throw Stop{};});
    };
    for (int i=0;i<6;++i) {
        rejects<Stop>([&]{query(0,1,7,2,8,i);});
        require(counts==PulsePhase::Counts{});
    }
    require(query(0,1,7,2,8,6)==2);
    rejects<Stop>([&]{query(3,1,7,2,8,1);});
    require(query(2,1,7,2,8,1)==2);
    require(counts==PulsePhase::Counts{0,1,1,1});
    rejects<std::logic_error>([&]{query(2,1,7,3,8);});
    rejects<std::overflow_error>([&]{query(INT_MAX,1,7,2,8);});
    rejects<std::overflow_error>([&]{query(0,INT_MAX,7,2,8);});
    require(query(2,1,7,2,8,1)==2);
    for (int lanes : {0,3,16}) rejects<std::invalid_argument>([&]{query(0,1,7,2,lanes);});
    for (int w : {0,1,65}) rejects<std::invalid_argument>([&]{query(0,1,w,0,8);});
    for (int phase : {-1,7}) rejects<std::invalid_argument>([&]{query(0,1,7,phase,8);});
    rejects<std::invalid_argument>([&]{query(-1,1,7,2,8);});
    rejects<std::invalid_argument>([&]{query(0,0,7,2,8);});
    PulsePhase edge;
    require(edge.nth(INT_MAX,1,64,63,8,true,counts,[]{})==INT_MAX);
    std::cout << tested << " pulse queries plus interruptions and invalid descriptors passed\n";
}
