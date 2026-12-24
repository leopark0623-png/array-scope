#pragma once
#include <algorithm>
#include <array>
#include <charconv>
#include <iostream>
#include <string>
#include <tuple>
#include <vector>
#include "model.hpp"

namespace arrayscope {
struct QueueConfig {
    int slots=0;
    std::vector<int> delays;
    std::string ready;

    static int positive(const std::string& token, int limit) {
        int x=0;
        auto end=token.data()+token.size();
        auto result=std::from_chars(token.data(),end,x);
        if (result.ec!=std::errc{} || result.ptr!=end || x<1 || x>limit)
            throw std::invalid_argument("invalid queue parameter");
        return x;
    }

    void parse(const char* count, std::string list, const char* pattern) {
        slots=positive(count,32);
        ready=pattern;
        if (ready.size()>32 || ready.find('1')==ready.npos ||
            ready.find_first_not_of("01")!=ready.npos)
            throw std::invalid_argument("invalid response mask");
        for (;;) {
            auto split=list.find(',');
            delays.push_back(positive(list.substr(0,split),64));
            if (delays.size()>32) throw std::invalid_argument("too many delays");
            if (split==list.npos) break;
            list.erase(0,split+1);
        }
    }
};

// Each slot owns a unique eight-byte reservation from issue through installation.
// Ordinals in the trace identify beats within one panel pair. Slots are reusable.
struct PanelSlot {
    int id=-1, due=0, pos=0, count=0, last=-1;
    bool left=false, buffered=false;
    std::array<std::int8_t,8> data{};
};

class PanelQueue {
    const QueueConfig& cfg;
    std::vector<PanelSlot> slots;
public:
    explicit PanelQueue(const QueueConfig& config) : cfg(config), slots(config.slots) {}

    int free_slot() const {
        for (int i=0;i<int(slots.size());++i)
            if (slots[i].id<0) return i;
        return -1;
    }

    int response(int clock) const {
        int chosen=-1;
        for (int i=0;i<int(slots.size());++i) {
            const auto& s=slots[i];
            if (s.id<0 || s.buffered || s.due>clock) continue;
            if (chosen<0 || std::tie(s.due,s.id)<std::tie(slots[chosen].due,slots[chosen].id))
                chosen=i;
        }
        return chosen;
    }

    int installable(int step, bool shared_read, int depth, const Problem& p) const {
        int chosen=-1;
        for (int i=0;i<int(slots.size());++i) {
            const auto& s=slots[i];
            if (!s.buffered || step<=s.last) continue;
            if (shared_read && step<depth+(s.left?p.m:p.n)-1) continue;
            if (chosen<0 || s.id<slots[chosen].id) chosen=i;
        }
        return chosen;
    }

    void issue(int tag, int id, int now, const Problem& p, int target, int width, int depth) {
        auto& s=slots.at(tag);
        s=PanelSlot{};
        s.id=id;
        s.due=now+cfg.delays[id%cfg.delays.size()];
        const int first=((target?p.n:p.m)*width+7)/8;
        s.left=target ? id>=first : id<first;
        s.pos=8*(id<first?id:id-first);
        s.count=std::min(8,(s.left?p.m:p.n)*width-s.pos);
        int stride=s.left?depth:p.n;
        for (int i=s.pos;i<s.pos+s.count;++i) {
            if (target) s.last=std::max(s.last,i/stride+i%stride);
            s.data[i-s.pos]=s.left ? p.a[i/width][target+i%width] : p.b[target+i/p.n][i%p.n];
        }
    }

    // A reset consumes one edge. Discard buffered beats and drain the remaining
    // responses with no write enables before allowing any slot to be reused.
    template<class Timer>
    void run(const Problem& p, int target, int width, int depth, const Tile& tile,
             Mesh& mesh, Panels& panel, Timer& clk, bool shared) {
        int issued=0, used=0, step=0;
        const int total=(width*p.m+7)/8+(width*p.n+7)/8;
        const int steps=target ? depth+p.m+p.n-2 : 0;
        bool drain=false;
        while (drain ? used>0 : (step<steps || issued<total || used>0)) {
            if (clk.cycle==clk.reset) {
                clk.log('X',0,0,0,true,0,0);
                ++clk.restarts;
                drain=true;
                for (auto& slot:slots) if (slot.buffered) {
                    slot=PanelSlot{};
                    --used;
                }
                continue;
            }
            const int now=clk.cycle;
            const bool advance=!drain && step<steps && clk.enable[now%clk.enable.size()]=='1';
            const int free=free_slot(), resp=response(now);
            const int put=drain ? -1 : installable(step,shared && advance,depth,p);
            const int offer=(!drain && issued<total && free>=0) ? issued : -1;
            const bool send=offer>=0 && clk.read[now%clk.read.size()]=='1';
            const bool accept=clk.port.posted.panel_grant(
                now,resp<0 ? -1 : slots[resp].id,cfg.ready[now%cfg.ready.size()]=='1');
            if (clk.trace) {
                std::cout << (now?",[":"[") << (drain?"\"D\",":"\"Q\",") << target << ','
                          << step << ',' << advance << ',' << offer << ',' << send << ','
                          << (resp<0?-1:slots[resp].id) << ',' << accept << ','
                          << (put<0?-1:slots[put].id) << ',' << used << ",[";
                if (resp>=0) for (int j=0;j<slots[resp].count;++j)
                    std::cout << (j?",":"") << int(slots[resp].data[j]);
                std::cout << "]]";
            }
            if (!advance && !send && !accept && put<0) ++clk.waits;
            clk.tick();
            if (advance) mesh.tick_cached(depth,tile,step++,panel);
            if (put>=0) {
                auto& s=slots[put];
                auto& dst=s.left?panel.a:panel.b;
                std::copy_n(s.data.begin(),s.count,dst.begin()+s.pos);
                s=PanelSlot{};
                --used;
            }
            if (accept) {
                auto& s=slots[resp];
                clk.bytes[s.left?'A':'B']+=s.count;
                if (drain) { s=PanelSlot{}; --used; }
                else s.buffered=true;
            }
            if (send) {
                issue(free,issued++,now,p,target,width,depth);
                ++used;
            }
        }
        if (drain) throw typename Timer::Cancellation{};
        panel.a.resize(width*p.m);
        panel.b.resize(width*p.n);
    }
};
} // namespace arrayscope
