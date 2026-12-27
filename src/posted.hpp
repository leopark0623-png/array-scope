#pragma once
#include "panel_queue.hpp"
#include <optional>

namespace arrayscope {

// Stores release the merge registers on grant. One response lane serves
// both reads and writes. Only bounded mode permits a read to pass ACKs.
class Posted {
public:
    enum class Probe { off, reset, full };
private:
    struct Entry {
        int due, id, pos, lanes;
        bool store, stale;
        std::array<int,2> data;
        bool forwarded=false;
        bool arrived=false;
        bool passed=false;  // Sticky until retirement, even across reset.
    };
    struct Receipt {
        int clock;
        Entry entry;
    };

    QueueConfig cfg;
    bool by_address=false, bypass=false, retain=false, keep_first=false, skip_used=false, prefer_wide=false, trace=false;
    bool guard_read=false, waiting_read=false;
    // A clean copy uses one of the unoccupied slots. It never delays allocation.
    std::optional<Entry> resident;
    // In spare mode both clean entries occupy existing issue slots.
    // Keep the oldest at the front. Any physical request takes priority.
    bool two_copies=false, evict_oldest=false;
    std::optional<Entry> younger;
    void compact() {
        if (!resident && younger) resident.swap(younger);
    }
    void release(int pos) {
        if (resident && resident->pos==pos) resident.reset();
        if (younger && younger->pos==pos) younger.reset();
        compact();
    }
    std::vector<Entry> pending;
    std::vector<Receipt> receipts;
    Probe observe=Probe::off;
    std::vector<std::array<int,3>> probes;

    // Sample after reset or live write retirement, before any new allocation.
    void sample(int t) {
        if (observe==Probe::full) probes.push_back({t,int(waiting_read),resident ? resident->id : -1});
    }
    // The external partial-sum address space is separate from tile scratch.
    static constexpr int bank_words=256;
#ifdef ARRAYSCOPE_SPILL_SOURCE
    // Keep the writer tag and lane attached to each external word.
    struct Word { int value=0, tag=-1, lane=-1; };
    std::vector<Word> memory;
    // Accepted reload edge, word address, issuing store tag, source lane.
    std::vector<std::array<int,4>> sources;
    std::vector<std::array<int,5>> occupancy_log;
#else
    std::vector<int> memory;
#endif
    // For the spare-policy probe, sample post-edge state at each reset,
    // hit, retirement or allocation. Later changes on this edge supersede it.
    void snapshot([[maybe_unused]] int t) {
#ifdef ARRAYSCOPE_SPILL_SOURCE
        if (!trace || !two_copies) return;
        if (!occupancy_log.empty() && occupancy_log.back()[0]==t) occupancy_log.pop_back();
        occupancy_log.push_back({t,int(pending.size()),resident ? resident->id : -1,
                                 younger ? younger->id : -1, cfg.slots});
#endif
    }
    int bank_offset=0;
    bool by_job=false, logical=false;
    std::size_t cursor=0;

    // Count potential reloads even when forwarding suppresses a request.
    // Physical tags remain dense and never rewind on a reset.
    void advance() {
        if (logical && ++cursor==cfg.delays.size()) cursor=0;
    }
    std::array<int,2> response{};
    int serial=0, peak=0, last_read=-1, completed=0, stale_count=0;
#ifdef ARRAYSCOPE_READ_STATE
    std::vector<std::array<int,5>> read_state;
#endif

    enum class Owner { idle, panel, spill };
    Owner priority=Owner::idle, held=Owner::idle;
    bool rotate=false, rotate_all=false;
    int reserved=-1, contests=0;
    std::vector<std::array<int,5>> decisions;

#ifdef ARRAYSCOPE_BUFFERED_READ
    // After ingress and any retirement, including wall clocks with no local step.
    std::vector<std::array<int,6>> buffered_reads;
    int written=-1;
#endif

    // Independent ingress writes a completion bit into the original reservation.
    // Entries stay fenced until retirement, including those cancelled by reset.
    int limit=-1, paused=0, occupancy=0;
    std::vector<std::array<int,2>> arrivals;
    std::vector<int> backlog;

    // Read tags point to payloads in the request table. Each store
    // already has an arrived bit and retains its address and data.
    bool split=false, bounded=false;
    std::vector<int> ready_reads;
    std::vector<std::array<int,3>> reply_state;

    bool no_credit(char op) const {
        if (!reserve_reply) return false;
        if (!split) return int(pending.size())>=limit;
        return op=='R' && std::count_if(pending.begin(),pending.end(),
            [](const Entry& e){ return !e.store; })>=limit;
    }

    void admit(int wall) {
        Entry* best=nullptr;
        for (auto& e:pending) {
            if (e.arrived || e.due>wall) continue;
            if (!best || std::tie(e.due,e.id)<std::tie(best->due,best->id)) best=&e;
        }
        if (best) {
            if (split && !best->store) {
                if (int(ready_reads.size())>=limit)
                    throw std::logic_error("unreserved read response");
                ready_reads.push_back(best->id);
            }
            best->arrived=true;
            arrivals.push_back({wall,best->id});
            ++occupancy;
        }
    }

    auto earliest() {
        return std::min_element(pending.begin(),pending.end(),[](const Entry& a,const Entry& b) {
            return std::tie(a.due,a.id)<std::tie(b.due,b.id);
        });
    }

    // Choose only on a granted edge. A live blocking read implies a J
    // edge outside panel arbitration. The FIFO head may be cancelled.
    auto select_reply(std::vector<Entry>::iterator first) {
        if (!bounded || !waiting_read || !first->store || ready_reads.empty()) return first;
        auto read=std::find_if(pending.begin(),pending.end(),[&](const Entry& e) {
            return e.id==ready_reads.front();
        });
        if (read==pending.end()) throw std::logic_error("missing read owner");
        if (read->stale) return first;
        auto older=[&](const Entry& e) {
            return std::tie(e.due,e.id)<std::tie(read->due,read->id);
        };
        // Spending only the front ACK's allowance could let a second
        // read pass another member of the same group twice.
        for (const auto& e:pending)
            if (older(e) && (!e.store || !e.arrived || e.passed || e.pos==read->pos))
                return first;
        for (auto& e:pending)
            if (older(e)) e.passed=true;
        return read;
    }

    bool reserve_reply=false, recycle=false;

    int hazard(char op, int pos, int local) const {
        if (int(pending.size())==cfg.slots) return 1;
        // An issue attempt is outside panel and installation windows. No
        // younger request can consume a credit while this offer is stalled.
        // Reset aborts the offer before it can use a predicted retirement.
        if (no_credit(op)) {
            if (!recycle || reserved==local || cfg.ready[local%cfg.ready.size()]!='1')
                return 4;
            if (std::none_of(pending.begin(),pending.end(),[&](const Entry& e) {
                    return e.due<=local+paused;
                })) return 4;
        }
        for (const auto& e:pending) {
            if (!e.store) continue;
            if (by_address) {
                if (e.pos==pos) return 2;
            } else if (op=='R' || e.stale) return 3;
        }
        return 0;
    }

public:
    void independent(int capacity, const std::string& policy) {
        limit=capacity;
        if (policy.empty()) return;
        bounded=policy=="bounded";
        split=bounded || policy=="split";
        if (limit<1 || (!split && policy!="strict" && policy!="recycle"))
            throw std::invalid_argument("expected --reserve strict|recycle|split|bounded and a positive return buffer");
        reserve_reply=true;
        recycle=policy=="recycle";
    }

    void sample_ingress() {
        if (limit<0) return;
        if (split) {
            const int acks=std::count_if(pending.begin(),pending.end(),
                [](const Entry& e){ return e.store && e.arrived; });
            if (acks+int(ready_reads.size())!=occupancy)
                throw std::logic_error("response accounting mismatch");
            reply_state.push_back({acks,int(ready_reads.size()),
                                   ready_reads.empty() ? -1 : ready_reads.front()});
        } else if (occupancy>limit)
            throw std::overflow_error("return buffer overflow at clock "+std::to_string(backlog.size()));
#ifdef ARRAYSCOPE_BUFFERED_READ
        if (trace) {
            int live=0, killed=0;
            for (const auto& e:pending)
                if (e.arrived && !e.store) {
                    if (e.stale) ++killed;
                    else ++live;
                }
            buffered_reads.push_back({live,killed,written,last_read,response[0],response[1]});
            written=-1;
        }
#endif
        backlog.push_back(occupancy);
    }

    void ingress(int local,int holds) {
        if (limit<0) return;
        for (int i=0;i<holds;++i) {
            admit(local+paused);
            ++paused;
            sample_ingress();
        }
        admit(local+paused);
    }

    void configure(std::string policy, const char* slots, const char* delays,
                   const char* ready) {
        if (policy!="address" && policy!="global" && policy!="forward" && policy!="retain" && policy!="first" && policy!="unused" && policy!="wide" && policy!="guarded" && policy!="spare" && policy!="recent" && policy!="alternate")
            throw std::invalid_argument("expected address, global, forward, retain, first, unused, wide, guarded, spare, recent or alternate");
        // Each job owns one write/read delay pair, including skipped jobs.
        const std::string list(delays);
        by_job=list.rfind("jobs:",0)==0;
        logical=list.rfind("logical:",0)==0;
        cfg.parse(slots,list.substr(by_job ? 5 : logical ? 8 : 0),ready);
        memory.resize(policy=="alternate" ? 2*bank_words : bank_words);
        by_address=policy!="global";
        guard_read=policy=="guarded";
        prefer_wide=guard_read || policy=="wide";
        evict_oldest=policy=="recent";
        two_copies=policy=="spare" || evict_oldest;
        skip_used=two_copies || prefer_wide || policy=="unused";
        keep_first=skip_used || policy=="first";
        retain=keep_first || policy=="retain";
        bypass=retain || policy=="forward";
        pending.reserve(cfg.slots);
    }

    void validate_jobs(std::size_t jobs) const {
        if (by_job && cfg.delays.size()!=2*jobs)
            throw std::invalid_argument("expected one write/read delay pair per job");
    }

    void share(std::string policy, const QueueConfig& panel) {
        if (!cfg.slots || !panel.slots || panel.ready!=cfg.ready)
            throw std::invalid_argument("--lane requires --queue and --posted with identical masks");
        if (policy!="rr" && policy!="rr-all" && policy!="panel" && policy!="spill")
            throw std::invalid_argument("expected rr, rr-all, panel or spill");
        rotate_all=policy=="rr-all";
        rotate=policy=="rr" || rotate_all;
        priority=policy=="spill" ? Owner::spill : Owner::panel;
    }

    // Called before tick on every queue and drain edge. The earliest (due,id)
    // in each bank cannot change while stalled since all new delays are positive.
    bool panel_grant(int t, int panel, bool ready) {
        if (priority==Owner::idle) return panel>=0 && ready;
        auto it=earliest();
        int spill=it!=pending.end() && it->due<=t+paused ? it->id : -1;
        if (panel<0 && spill<0) return false;
        bool both=panel>=0 && spill>=0;
        Owner winner=held;
        if (winner==Owner::idle)
            winner=both ? priority : (panel>=0 ? Owner::panel : Owner::spill);
        bool input=winner==Owner::panel;
        if (trace) decisions.push_back({t,panel,spill,int(input),int(ready)});
        held=ready ? Owner::idle : winner;
        if (both && ready) ++contests;
        if (ready && rotate && (both || rotate_all))
            priority=input ? Owner::spill : Owner::panel;
        if (ready && input) reserved=t;
        return ready && input;
    }

    // Setup runs outside panel windows. By default an already due spill has
    // priority on each enabled edge, even if its owner was cancelled.
    const std::string& return_mask() const { return cfg.ready; }

    // No new spill issues during tagged setup. The oldest due ID stays
    // stable until accepted, including on closed edges.
    int spill_offer(int local) {
        auto it=earliest();
        return it!=pending.end() && it->due<=local+paused ? it->id : -1;
    }

    void book_descriptor(int local) { reserved=local; }

    bool descriptor_grant(int local) {
        auto it=earliest();
        const int t=local+paused;
        return cfg.ready.at(local%cfg.ready.size())=='1' &&
               (it==pending.end() || it->due>t);
    }

    void capture(bool value, Probe enable_probes=Probe::off) {
        if (enable_probes!=Probe::off && !(value && guard_read))
            throw std::invalid_argument("observation requires a traced guarded run");
        trace=value;
        observe=enable_probes;
    }
    int bytes() const { return 8*cfg.slots; }

#ifdef ARRAYSCOPE_READ_STATE
    // Sample before reset or retirement. A grant on t first appears on t+1.
    void sample_read(int t) {
        if (trace) read_state.push_back({t,int(waiting_read),last_read,response[0],response[1]});
    }
#endif

    void cancel(int t) {
        cursor=0;
        waiting_read=false;
        // Old writes still retire to their captured physical addresses.
        // A second reset may wrap before retirement, so keep the store fence.
        if (memory.size()==2*bank_words) bank_offset ^= bank_words;
        held=Owner::idle;
        if (rotate) priority=Owner::panel;
        resident.reset();
        younger.reset();
        snapshot(t);
        for (auto& e:pending) e.stale=true;
        if (observe==Probe::reset) probes.push_back({t,int(waiting_read),-1});
        else sample(t);
    }

    void tick(int t) {
        if (reserved==t || pending.empty() || cfg.ready[t%cfg.ready.size()]!='1') return;
        auto it=earliest();
        if (it->due>t+paused) return;
        if (limit>=0) {
            if (!it->arrived) throw std::logic_error("retirement before arrival");
            it=select_reply(it);
            if (split && !it->store) {
                if (ready_reads.empty() || ready_reads.front()!=it->id)
                    throw std::logic_error("wrong read at retirement");
                ready_reads.erase(ready_reads.begin());
            }
            --occupancy;
        }
        held=Owner::idle;  // A stalled spill can retire outside the panel window.
        // Spill replies can also retire between panel windows.
        if (rotate_all) priority=Owner::panel;
        if (it->store) {
#ifdef ARRAYSCOPE_SPILL_SOURCE
            for (int lane=0;lane<it->lanes;++lane)
                memory.at(it->pos+lane)=Word{it->data[lane],it->id,lane};
#else
            std::copy_n(it->data.begin(),it->lanes,memory.begin()+it->pos);
#endif
            // A full pair can displace a clipped tail. Ties keep the older copy.
            const bool upgrade=prefer_wide && resident && it->lanes>resident->lanes
                               && !(guard_read && waiting_read);
            if (retain && !it->stale && !it->forwarded && (!keep_first || !resident || upgrade))
                resident=*it;
            else if (two_copies && !it->stale && !it->forwarded && !younger)
                younger=*it;
            // This response frees its own physical slot on the same edge.
            if (int(pending.size())-1+int(bool(resident))+int(bool(younger))>cfg.slots)
                throw std::logic_error("retirement exceeds spill storage");
            if (!it->stale) sample(t);
        } else if (!it->stale) {
            waiting_read=false;
            response=it->data;
            last_read=it->id;
#ifdef ARRAYSCOPE_BUFFERED_READ
            written=it->id;
#endif
        }
        ++completed;
        if (it->stale) ++stale_count;
        if (trace) receipts.push_back({t,*it});
        pending.erase(it);
        snapshot(t);
    }

    template<class Timer>
    void transfer(Timer& clk, char op, int base, int pos, int lanes, int (&pair)[2]) {
        pos += bank_offset;
        // Sample the pre-edge payload even when this edge retires the store.
        if (bypass && op=='R') {
            clk.check_reset();
            auto hit=std::find_if(pending.begin(),pending.end(),[pos](const Entry& e) {
                return e.store && !e.stale && e.pos==pos;
            });
            bool live=hit!=pending.end();
            if (!live && younger && younger->pos==pos) younger.swap(resident);
            if (live || (resident && resident->pos==pos)) {
                auto data=live ? hit->data : resident->data;
                std::copy_n(data.begin(),lanes,pair);
#ifdef ARRAYSCOPE_SPILL_SOURCE
                if (trace) for (int lane=0;lane<lanes;++lane)
                    sources.push_back({clk.cycle,pos+lane,live ? hit->id : resident->id,lane});
#endif
                // Release on consumption before this edge can install a reply.
                if (skip_used && live) hit->forwarded=true;
                if (keep_first && !live) release(pos);
                snapshot(clk.cycle);
                advance();
                clk.log(live?'Y':'K',base,pos,4*lanes,true,pair[0],pair[1]);
                return;
            }
        }
        while (int reason=hazard(op,pos,clk.cycle)) {
            clk.check_reset();
            clk.log('H',base,pos,4*lanes,false,reason,int(pending.size()));
            ++clk.waits;
        }
        bool store=op=='W';
        clk.issue(op,base,pos,4*lanes,store?pair[0]:0,store?pair[1]:0);
        int id=serial++;
        // Bind at issue so later resets cannot retime outstanding traffic.
        const auto index=by_job ? 2*clk.restarts + (store ? 0 : 1)
                                : logical ? cursor : id%cfg.delays.size();
        int due=clk.cycle-1+paused+cfg.delays.at(index);
        advance();
        Entry entry{due,id,pos,lanes,store,false,{pair[0],pair[1]}};
#ifdef ARRAYSCOPE_SPILL_SOURCE
        if (!store) for (int lane=0;lane<lanes;++lane) {
            const auto& word=memory.at(pos+lane);
            entry.data[lane]=word.value;
            if (trace) sources.push_back({clk.cycle-1,pos+lane,word.tag,word.lane});
        }
#else
        if (!store) std::copy_n(memory.begin()+pos,lanes,entry.data.begin());
#endif
        // A concurrent completion has already been applied by clk.issue.
        if (store) release(pos);
        int free_after=cfg.slots-int(pending.size())-1;
        // Both policies reject a third clean return. Only a physical
        // allocation displacing one of two saved entries changes victim.
        if (free_after==1 && younger && evict_oldest)
            resident.swap(younger);
        if (free_after<2) younger.reset();
        if (free_after<1) resident.reset();
        if (no_credit(op))
            throw std::logic_error("no reserved reply slot");
        pending.push_back(entry);
        snapshot(clk.cycle-1);
        if (int(pending.size())+int(resident.has_value())+int(younger.has_value())>cfg.slots)
            throw std::logic_error("spill storage exceeded");
        peak=std::max(peak,int(pending.size()));
        if (store) return;
        // One blocking read at a time. Same-edge retirement precedes issue.
        waiting_read=true;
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
#ifdef ARRAYSCOPE_BUFFERED_READ
        std::cout << ",\"buffered_reads\":[";
        for (std::size_t i=0;i<buffered_reads.size();++i) {
            const auto& row=buffered_reads[i];
            std::cout << (i ? ",[" : "[") << row[0];
            for (std::size_t k=1;k<row.size();++k) std::cout << ',' << row[k];
            std::cout << ']';
        }
        std::cout << ']';
#endif
#ifdef ARRAYSCOPE_READ_STATE
        std::cout << ",\"read_state\":[";
        bool first_sample=true;
        for (const auto& row:read_state) {
            std::cout << (first_sample?"[":",[") << row[0];
            for (int i=1;i<5;++i) std::cout << ',' << row[i];
            std::cout << ']';
            first_sample=false;
        }
        std::cout << ']';
#endif
#ifdef ARRAYSCOPE_SPILL_SOURCE
        if (two_copies) {
            std::cout << ",\"occupancy_log\":[";
            bool comma=false;
            for (const auto& s:occupancy_log) {
                std::cout << (comma?",[":"[") << s[0] << ',' << s[1] << ',' << s[2]
                          << ',' << s[3] << ',' << s[4] << ']';
                comma=true;
            }
            std::cout << ']';
        }
        std::cout << ",\"sources\":[";
        bool separate=false;
        for (const auto& s:sources) {
            std::cout << (separate?",[":"[") << s[0] << ',' << s[1] << ',' << s[2] << ',' << s[3] << ']';
            separate=true;
        }
        std::cout << ']';
#endif
        if (limit>=0) {
            if (occupancy || int(arrivals.size())!=completed)
                throw std::logic_error("undrained ingress");
            std::cout << ",\"arrivals\":[";
            bool comma=false;
            for (auto [t,id]:arrivals) {
                if (comma) std::cout << ',';
                std::cout << '[' << t << ',' << id << ']';
                comma=true;
            }
            std::cout << "],\"backlog\":[";
            comma=false;
            for (int count:backlog) {
                if (comma) std::cout << ',';
                std::cout << count;
                comma=true;
            }
            std::cout << ']';
        }
        if (split) {
            std::cout << ",\"reply_state\":[";
            bool comma=false;
            for (auto row:reply_state) {
                if (comma) std::cout << ',';
                std::cout << '[' << row[0] << ',' << row[1] << ',' << row[2] << ']';
                comma=true;
            }
            std::cout << ']';
        }
        if (observe!=Probe::off) {
            std::cout << ",\"probes\":[";
            bool first=true;
            for (const auto& p:probes) {
                if (!first) std::cout << ',';
                first=false;
                std::cout << '[' << p[0] << ',' << p[1];
                if (observe==Probe::full) std::cout << ',' << p[2];
                std::cout << ']';
            }
            std::cout << ']';
        }
        if (priority!=Owner::idle) {
            std::cout << ",\"contests\":" << contests << ",\"lane\":[";
            bool first=true;
            for (const auto& d:decisions) {
                if (!first) std::cout << ',';
                first=false;
                std::cout << '[' << d[0] << ',' << d[1] << ',' << d[2]
                          << ',' << d[3] << ',' << d[4] << ']';
            }
            std::cout << ']';
        }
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
