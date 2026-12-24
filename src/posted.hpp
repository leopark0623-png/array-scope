#pragma once
#include "panel_queue.hpp"
#include <optional>

namespace arrayscope {

// Stores release the merge registers on grant. One response lane serves
// both reads and writes in due-time order, with issue order breaking ties.
class Posted {
    struct Entry {
        int due, id, pos, lanes;
        bool store, stale;
        std::array<int,2> data;
    };
    struct Receipt {
        int clock;
        Entry entry;
    };

    QueueConfig cfg;
    bool by_address=false, bypass=false, retain=false, trace=false;
    // A clean copy uses one of the unoccupied slots. It never delays allocation.
    std::optional<Entry> resident;
    std::vector<Entry> pending;
    std::vector<Receipt> receipts;
    std::array<int,256> memory{};
    std::array<int,2> response{};
    int serial=0, peak=0, last_read=-1, completed=0, stale_count=0;

    int hazard(char op, int pos) const {
        if (int(pending.size())==cfg.slots) return 1;
        for (const auto& e:pending) {
            if (!e.store) continue;
            if (by_address) {
                if (e.pos==pos) return 2;
            } else if (op=='R' || e.stale) return 3;
        }
        return 0;
    }

public:
    void configure(std::string policy, const char* slots, const char* delays,
                   const char* ready) {
        if (policy!="address" && policy!="global" && policy!="forward" && policy!="retain")
            throw std::invalid_argument("expected address, global, forward or retain");
        cfg.parse(slots,delays,ready);
        by_address=policy!="global";
        retain=policy=="retain";
        bypass=retain || policy=="forward";
        pending.reserve(cfg.slots);
    }

    void capture(bool value) { trace=value; }
    int bytes() const { return 8*cfg.slots; }

    void cancel() {
        resident.reset();
        for (auto& e:pending) e.stale=true;
    }

    void tick(int t) {
        if (pending.empty() || cfg.ready[t%cfg.ready.size()]!='1') return;
        auto it=std::min_element(pending.begin(),pending.end(),[](const Entry& a,const Entry& b) {
            return std::tie(a.due,a.id)<std::tie(b.due,b.id);
        });
        if (it->due>t) return;
        if (it->store) {
            std::copy_n(it->data.begin(),it->lanes,memory.begin()+it->pos);
            if (retain && !it->stale) resident=*it;
        } else if (!it->stale) {
            response=it->data;
            last_read=it->id;
        }
        ++completed;
        if (it->stale) ++stale_count;
        if (trace) receipts.push_back({t,*it});
        pending.erase(it);
    }

    template<class Timer>
    void transfer(Timer& clk, char op, int base, int pos, int lanes, int (&pair)[2]) {
        // Sample the pre-edge payload even when this edge retires the store.
        if (bypass && op=='R') {
            clk.check_reset();
            auto hit=std::find_if(pending.begin(),pending.end(),[pos](const Entry& e) {
                return e.store && !e.stale && e.pos==pos;
            });
            bool live=hit!=pending.end();
            if (live || (resident && resident->pos==pos)) {
                auto data=live ? hit->data : resident->data;
                std::copy_n(data.begin(),lanes,pair);
                clk.log(live?'Y':'K',base,pos,4*lanes,true,pair[0],pair[1]);
                return;
            }
        }
        while (int reason=hazard(op,pos)) {
            clk.check_reset();
            clk.log('H',base,pos,4*lanes,false,reason,int(pending.size()));
            ++clk.waits;
        }
        bool store=op=='W';
        clk.issue(op,base,pos,4*lanes,store?pair[0]:0,store?pair[1]:0);
        int id=serial++;
        int due=clk.cycle-1+cfg.delays[id%cfg.delays.size()];
        Entry entry{due,id,pos,lanes,store,false,{pair[0],pair[1]}};
        if (!store) std::copy_n(memory.begin()+pos,lanes,entry.data.begin());
        // A concurrent completion has already been applied by clk.issue.
        if (resident && ((store && resident->pos==pos) || int(pending.size())+1==cfg.slots))
            resident.reset();
        pending.push_back(entry);
        if (int(pending.size())+int(resident.has_value())>cfg.slots)
            throw std::logic_error("spill storage exceeded");
        peak=std::max(peak,int(pending.size()));
        if (store) return;
        do {
            clk.check_reset();
            // J identifies the read being awaited. Its data is on the return lane.
            clk.log('J',base,pos,4*lanes,false,id,0);
            if (last_read!=id) ++clk.waits;
        } while (last_read!=id);
        std::copy_n(response.begin(),lanes,pair);
    }

    template<class Timer>
    void finish(Timer& clk) {
        // Forwarded stores and cancelled reads must retire before publication.
        while (!pending.empty()) {
            clk.check_reset();
            clk.log('Z',0,0,0,false,0,int(pending.size()));
            ++clk.waits;
        }
        if (serial!=completed) throw std::logic_error("missing spill response");
    }

    void report() const {
        std::cout << ",\"peak\":" << peak << ",\"completed\":" << completed
                  << ",\"stale\":" << stale_count << ",\"returns\":[";
        bool first=true;
        for (const auto& r:receipts) {
            const auto& e=r.entry;
            if (!first) std::cout << ',';
            first=false;
            std::cout << '[' << r.clock << ',' << e.id << ",\"" << (e.store?'W':'R')
                      << "\"," << e.pos << ',' << e.stale << ',' << e.data[0]
                      << ',' << e.data[1] << ']';
        }
        std::cout << ']';
    }
};
} // namespace arrayscope
