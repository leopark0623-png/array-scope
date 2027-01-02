#pragma once
#include "grant_index.hpp"
#include "grant_stage.hpp"
#include "pulse_phase.hpp"
#include "clocked_grants.hpp"
#include <utility>
#include <vector>
#include <algorithm>
#include <stdexcept>
#include <string>

namespace arrayscope {

// One terminal job. Never revoke a slot already offered. A shifted
// opportunity returns to the 8-clock grid one clock per following grant.
class TailGate {
public:
    struct Shape {
        int m=0,k=0,n=0;
        bool single() const { return m<=2 && n<=2; }
        bool valid() const { return m>=1 && m<=4 && k>=1 && k<=5 && n>=1 && n<=5; }
    };
    // Absolute edges in the first stream. Negative timestamps mean absent.
    struct Window {
        int hint, start, allowance, ready=-1, target=-1, observed=-1, used=0;
    };
    struct Trial {
        int clock, probes=0, events=0, result=0; // -1 exhausted, 0 rejected, 1 accepted
    };
private:
    std::optional<Window> window;
    struct Exhausted {};

    bool legal(int clock,int advance) const {
        const int offset=(clock+advance)%32;
        // Keep the displaced opportunity in its frame and leave enough
        // nine-clock intervals to return to the original grid.
        return advance<=cap && advance<=offset && advance<=6-offset/8;
    }
    mutable std::vector<Trial> log;
    mutable int remaining=-1;
    bool charging=false, indexed=false, stopped=false;
    mutable std::array<std::shared_ptr<const GrantIndex>,3> tables;
    mutable std::array<int,3> population{};
    bool counted=false, lazy=false;
    mutable GrantCache::Setup deferred;
    mutable std::array<GrantPrefix,3> stages;
    mutable std::vector<unsigned char> distances;
    mutable std::array<int,3> offset{};
    mutable int reserved=-1;
    int late_bytes=-1;
    bool compact=false;
    std::array<int,3> prices{1,1,1};
    mutable std::array<int,3> answers{};
    mutable std::array<PulsePhase,3> phases;
    mutable PulsePhase::Counts phase_stats{};
    mutable std::optional<ClockedGrants> clocked;
    int phase_lanes=0;
    bool reuse_phase=false;
    mutable int decisions=0, hits=0, direct=0;

    // Population zero is an unknown mask. Never infer service from a prefix.
    void bind_layout() const {
        const std::array<int,3> width{int(next_reads.size()),int(writes.size()),int(reader.size())};
        int used=0;
        for (int c : {1,0,2}) {
            if (charging) {
                charge(true);
                ++decisions;
            }
            if (width[c]==1 || population[c]==width[c] || (compact && population[c]==1)) continue;
            if (c==0 && suffix[0].single() && suffix[1].single()) continue;
            if (c==2 && words==1) continue;
            if (width[c]>late_bytes-used) continue;
            offset[c]=used;
            used+=width[c];
            reserved|=1<<c;
            distances.resize(used);
        }
    }
    mutable int built_mask=0;

    void setup_probe() const {
        charge();
        ++deferred.construction;
    }

    const GrantIndex& index_for(const std::string& bits) const {
        const int ch=channel_for(bits);
        if (!tables[ch]) {
            auto table=std::make_shared<GrantIndex>();
            table->populate(bits,[&](){ setup_probe(); });
            tables[ch]=table;
            deferred.rebuilt|=1<<ch;
        }
        return *tables[ch];
    }

    void charge(bool event=false) const {
        if (!charging) return;
        if (!remaining) throw Exhausted{};
        --remaining;
        if (event) ++log.back().events;
        else ++log.back().probes;
    }

    int channel_for(const std::string& bits) const {
        if (&bits==&next_reads) return 0;
        if (&bits==&writes) return 1;
        if (&bits==&reader) return 2;
        throw std::logic_error("unknown service mask");
    }

    Shape suffix[2];
    int cap, elapsed=0;
    std::string next_reads;
    int pause=0;
    std::string writes,reader;
    int loads=0,wave=0,words=0;
    bool allow_drain=false, forecast_tiles=false;
    int fill_mode=0;
    mutable bool adjacent=false;

    // Find the count-th grant at or after start. Skip complete periods,
    // then inspect at most one rotation, including the wrap.
    int nth(const std::string& bits, int start, int count) const {
        if (indexed && charging)
            return index_for(bits).nth(start,count,[&](){ charge(); });
        const int period=int(bits.size());
        int grants=0;
        if (counted && charging) {
            const int ch=channel_for(bits);
            if (reserved>=0) {
                auto& stage=stages[ch];
                auto probe=[&](){ setup_probe(); };
                if (!population[ch]) {
                    population[ch]=stage.complete(bits,probe);
                    deferred.rebuilt|=1<<ch;
                }
                if (late_bytes>=0 && count==1 && !decisions) {
                    if (deferred.rebuilt!=7) throw std::logic_error("incomplete calendars");
                    bind_layout();
                }
                if (compact && (population[ch]==period || population[ch]==1)) {
                    // Width one, fully open, and single-pulse modulo paths.
                    const int path=period==1 ? 0 : population[ch]==period ? 1 : 2;
                    if (path==2 && phase_lanes) {
                        const int end=clocked
                            ? clocked->nth(ch,start,count,period,stage.first,phase_lanes,
                                           reuse_phase,remaining,[&](){ charge(); })
                            : phases[ch].nth(start,count,period,stage.first,phase_lanes,
                                             reuse_phase,phase_stats,[&](){ charge(); });
                        ++answers[path];
                        ++direct;
                        return end;
                    }
                    for (int i=0;i<prices[path];++i) charge();
                    ++answers[path];
                    ++direct;
                    if (population[ch]==period) return start+count-1;
                    const int wait=(stage.first+period-start%period)%period;
                    return start+wait+(count-1)*period;
                }
                if (count==1 && (reserved & (1<<ch))) {
                    auto* slice=distances.data()+offset[ch];
                    stage.populate(bits,slice,probe);
                    built_mask|=1<<ch;
                    charge();
                    ++hits;
                    return stage.query(start,slice);
                }
            }
            // Every valid calendar grants at least once. Zero means cold.
            if (lazy && !population[ch]) {
                int total=0;
                for (char const& bit : bits) {
                    setup_probe();
                    total+=bit=='1';
                }
                population[ch]=total;
                deferred.rebuilt|=1<<ch;
            }
            grants=population[ch];
        } else {
            for (int i=0;i<period;++i) {
                charge();
                grants+=bits[i]=='1';
            }
        }
        start+=(count-1)/grants*period;
        count=(count-1)%grants+1;
        for (int t=start;t<start+period;++t) {
            charge();
            if (bits[t%period]=='1' && !--count) return t;
        }
        throw std::logic_error("missing grant");
    }

    int publication(int end) const {
        const int load=nth(next_reads,end+pause+1,loads);
        const int store=nth(writes,load+wave+1,4*words);
        const int arm=store+2;
        return arm+(10-arm%8)%8;
    }

    bool repeats(const std::string& bits,int shift) const {
        if (indexed && charging) {
            const auto& table=index_for(bits);
            charge();
            return table.repeats(shift);
        }
        for (int i=0;i<int(bits.size());++i) {
            charge();
            const char original=bits[i];
            charge();
            if (original!=bits[(i+shift)%bits.size()]) return false;
        }
        return true;
    }

    // Only the B1 reader survives across products. Jump directly to
    // eligible requests, retaining the fair arbiter debt between stores.
    struct Cursor {
        int pub,next,remaining;
        bool owed=false;
    };

    int first_store(const Cursor& c,Shape s) const {
        const int span=std::min(2,s.m)+std::min(2,s.n);
        const int load=nth(next_reads,c.pub+1,s.k*span);
        return nth(writes,load+s.k+span-1,1);
    }

    int release(const Cursor& c) const {
        return c.remaining ? nth(reader,c.next,c.remaining) : c.next;
    }

    void step(Cursor& c,Shape s) const {
        int store=first_store(c,s);
        int bytes=4*s.m*s.n;
        while (bytes) {
            charge(true);
            if (!c.remaining) {
                store=nth(writes,store,bytes);
                break;
            }
            const bool at_store=c.next>=store;
            const bool request=c.next<=store;
            const bool accepted=request && (c.next<store || c.owed);
            const bool written=c.next>store || (c.next==store && !c.owed);
            if (request) {
                c.owed=!accepted;
                if (accepted) --c.remaining;
                if (c.remaining) c.next=nth(reader,c.next+1,1);
            }
            // A protected reader consumes this grant even though no
            // byte was written. Never reuse the occupied clock.
            if (written) --bytes;
            if (at_store && bytes) store=nth(writes,store+1,1);
        }
        c.pub=store+2;
        c.pub+=(10-c.pub%8)%8;
    }

    // Cold 2x2 snake, byte-wide data paths. Retain the unchanged panel
    // at each step. A turn replaces A and a horizontal step replaces B.
    template<class Visit>
    void step_tiles(Cursor& c,Shape s,Visit visit) const {
        constexpr int idle=1<<29;
        const int cols=(s.n+1)/2, tiles=cols*((s.m+1)/2);
        auto height=[&](int i){ return std::min(2,s.m-2*(i/cols)); };
        auto width=[&](int i){
            const int col=(i/cols)%2 ? cols-1-i%cols : i%cols;
            return std::min(2,s.n-2*col);
        };
        int end=c.pub;
        // During initial fill there are no writes to contend with reads.
        // Only the forecast may skip intermediate grants. replay_tiles()
        // must still visit every byte for the independent stream check.
        const int fill=s.k*(height(0)+width(0));
        // For mixed masks one rank query scans at most one period.
        // Compare that plus one visit to fill single grants and visits.
        // Open and single-pulse calendars use dedicated query paths.
        const int period=int(next_reads.size());
        const bool direct=population[0]==1 || population[0]==period;
        if (charging && (fill_mode==1 || (fill_mode==2 && (direct || period+1<=2*fill)))) {
            end=nth(next_reads,end+1,fill);
            charge(true);
        } else for (int n=fill;n>0;--n) {
            end=nth(next_reads,end+1,1);
            charge(true);
            visit(end,false);
        }
        for (int i=0;i<tiles;++i) {
            const int h=height(i), w=width(i), start=end+1;
            int stores=4*h*w, need=0;
            if (i+1<tiles)
                need=s.k*((i+1)%cols ? width(i+1) : height(i+1));
            int load=need ? nth(next_reads,start,1) : idle;
            int store=nth(writes,start+s.k+h+w-2,1);
            bool reserved=false;
            while (stores || need) {
                charge(true);
                const int t=std::min({load,store,c.remaining ? c.next : idle});
                const bool input=t==load, output=c.remaining && t==c.next;
                // A write must win both arbiters. Either protected read
                // can block it, in which case both reads may transfer.
                const bool fire=t==store && !(input && reserved) && !(output && c.owed);
                if (fire || input) visit(t,fire);
                if (input) {
                    reserved=fire;
                    if (!fire) --need;
                    load=need ? nth(next_reads,t+1,1) : idle;
                }
                if (output) {
                    c.owed=fire;
                    if (!fire) --c.remaining;
                    if (c.remaining) c.next=nth(reader,t+1,1);
                }
                if (t==store) {
                    if (fire) --stores;
                    store=stores ? nth(writes,t+1,1) : idle;
                }
                end=t;
            }
        }
        c.pub=end+2;
        c.pub+=(10-c.pub%8)%8;
    }

    bool finite(int early,int normal) const {
        Cursor a{early,nth(reader,early,1),words};
        Cursor b{normal,nth(reader,normal,1),words};
        for (Shape s : suffix) {
            if (forecast_tiles && !s.single()) {
                auto skip=[](int,bool){};
                step_tiles(a,s,skip);
                step_tiles(b,s,skip);
                continue;
            }
            if (!s.single()) {
                // Stop before overlapping tile traffic. Require the same
                // first load (up to a whole calendar shift) and no reader
                // by the earliest possible store in either execution.
                const int delta=nth(next_reads,b.pub+1,1)-nth(next_reads,a.pub+1,1);
                return delta>=0 && delta%8==0 && repeats(next_reads,delta) &&
                       repeats(writes,delta) && release(a)<=release(b) &&
                       release(a)<first_store(a,s) && release(b)<first_store(b,s);
            }
            step(a,s);
            step(b,s);
        }
        return a.pub<=b.pub && release(a)<=release(b);
    }

    bool aligned(int end,int advance) const {
        const int early_pub=publication(end);
        const int normal_pub=publication(end+advance);
        const int gain=normal_pub-early_pub;
        adjacent=gain==8;
        if (!gain) return true;
        if (gain<0) return false;
        const bool buses=repeats(next_reads,gain) && repeats(writes,gain);
        if (suffix[0].m && !(buses && repeats(reader,gain)))
            return finite(early_pub,normal_pub);
        if (!buses) return false;
        if (repeats(reader,gain)) return true;
        // Even a scalar successor needs two input bytes and one wave
        // before its first store. Both readers must finish before then.
        return allow_drain && nth(reader,early_pub,words)<early_pub+4 &&
               nth(reader,normal_pub,words)<normal_pub+4;
    }

    bool safe(int clock,int advance) const {
        if (loads) return aligned(clock,advance);
        if (!next_reads.empty()) {
            for (int j=1;j<=advance;++j) {
                charge();
                if (next_reads[(clock+pause+j)%next_reads.size()]=='1') return false;
            }
        }
        return true;
    }

    bool attempt(int clock,int advance) {
        if (remaining<0) return safe(clock,advance);
        if (stopped) return false;
        log.push_back({clock});
        charging=true;
        try {
            log.back().result=int(safe(clock,advance));
        } catch (const Exhausted&) {
            log.back().result=-1;
            stopped=true;
        }
        charging=false;
        return log.back().result==1;
    }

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
        if (elapsed || remaining>=0 || idle<0 || idle>64 || bits.empty() || bits.size()>64 ||
            bits.find_first_not_of("01")!=std::string::npos || bits.find('1')==std::string::npos)
            throw std::invalid_argument("invalid read calendar");
        pause=idle;
        next_reads=bits;
    }

    // Single tile only. Retain the recovery bound so both publication
    // predictions can use the original eight-clock grid.
    void align_suffix(int idle,int m,int k,int n,const std::string& r,
                      const std::string& w,const std::string& u,bool drain) {
        if (m>2 || n>2 || m<1 || n<1 || k<1 || k>5)
            throw std::invalid_argument("single tile required");
        for (const auto* bits : {&w,&u})
            if (bits->size()>64 || bits->find('1')==std::string::npos ||
                bits->find_first_not_of("01")!=std::string::npos)
                throw std::invalid_argument("invalid output calendar");
        preserve_launch(idle,r);
        loads=k*(m+n);
        wave=k+m+n-2;
        words=m*n;
        writes=w;
        reader=u;
        allow_drain=drain;
    }

    void look_ahead(Shape middle,Shape last,bool tiles=false) {
        if (elapsed || remaining>=0 || !loads || !middle.valid() || !last.valid())
            throw std::invalid_argument("suffix descriptor");
        forecast_tiles=tiles;
        suffix[0]=middle;
        suffix[1]=last;
    }

    // Post-run audit including cases that took the phase shortcut.
    // The visitor receives every accepted operand byte and store in order.
    template<class Visit>
    int replay_tiles(int first,int middle,int last,Visit visit) const {
        if (!forecast_tiles) throw std::logic_error("tile forecast disabled");
        Cursor c{first,nth(reader,first,1),words};
        for (int i=0;i<2;++i) {
            step_tiles(c,suffix[i],visit);
            if (c.pub!=(i ? last : middle))
                throw std::logic_error("tile publication mismatch");
        }
        return release(c);
    }

    enum class Search { Scan, Population, Fresh, Reuse, LazyPopulation, LazyIndex };
    GrantCache::Setup prepare(int units,Search method,GrantCache* cache=nullptr) {
        if (method==Search::Reuse && !cache) throw std::invalid_argument("missing grant cache");
        if (elapsed || units<0 || remaining>=0 || next_reads.empty() || (loads && !forecast_tiles))
            throw std::invalid_argument("decision budget");
        lazy=method==Search::LazyPopulation || method==Search::LazyIndex;
        indexed=method==Search::Fresh || method==Search::Reuse || method==Search::LazyIndex;
        counted=method==Search::Population || method==Search::LazyPopulation;
        remaining=units;
        GrantCache::Setup setup;
        if (!loads || lazy) return setup;
        int ch=0;
        for (const auto* mask : {&next_reads,&writes,&reader}) {
            if (counted) {
                population[ch]=int(std::count(mask->begin(),mask->end(),'1'));
                setup.construction+=int(mask->size());
            } else if (indexed) {
                tables[ch]=method==Search::Reuse ? cache->acquire(*mask,ch,setup)
                                                 : GrantCache::fresh(*mask,ch,setup);
            }
            ++ch;
        }
        return setup;
    }

    // Advance and terminal allowances never borrow from each other.
    // A multi-tile first product uses only the launch guard.
    int prepare_staged(int units,int advance,int channels) {
        if (advance<0 || (channels!=0 && channels!=2 && channels!=3))
            throw std::invalid_argument("staged descriptor");
        return prepare_pool(units,advance,192,(1<<channels)-1);
    }

    // Policies 0..7 request specific tables, 8..10 use a fixed order,
    // and 11 skips known low-use channels using only advance information.
    int prepare_pool(int units,int advance,int bytes,int policy) {
        if (advance<0 || bytes<0 || bytes>192 || policy<0 || policy>11)
            throw std::invalid_argument("pool descriptor");
        prepare(units,Search::LazyPopulation);
        reserved=0;
        if (!loads) return 0;
        int spent=0,ch=0;
        for (const auto* bits : {&next_reads,&writes,&reader}) {
            const int n=stages[ch].prime(*bits,advance-spent);
            spent+=n;
            if (n==int(bits->size())) {
                population[ch]=stages[ch].complete(*bits,[](){ throw std::logic_error("prefix mismatch"); });
                deferred.rebuilt|=1<<ch;
            }
            ++ch;
        }
        const std::array<int,3> widths{int(next_reads.size()),int(writes.size()),int(reader.size())};
        std::array<int,3> order{0,1,2};
        if (policy==9 || policy==11) order={1,0,2};
        if (policy==10) order={2,1,0};
        int used=0;
        for (int c : order) {
            const int width=widths[c];
            if (width==1 || (policy<8 && !(policy & (1<<c)))) continue;
            if (policy==11) {
                if (population[c]==width) continue;
                if (c==0 && suffix[0].single() && suffix[1].single()) continue;
                if (c==2 && words==1) continue;
            }
            if (width>bytes-used) continue;
            offset[c]=used;
            used+=width;
            reserved|=1<<c;
        }
        distances.resize(used);
        return spent;
    }
    int prepare_late(int units,int advance,int bytes,int policy) {
        if (policy<0 || policy>1) throw std::invalid_argument("late descriptor");
        const int spent=prepare_pool(units,advance,bytes,0);
        late_bytes=bytes;
        compact=policy==1;
        return spent;
    }
    // 0 always waits, 1 waits only for incomplete counts, 2 locks
    // the layout now. Unknown masks remain eligible in a locked layout.
    int prepare_priced(int units,int advance,int bytes,int policy,std::array<int,3> costs) {
        if (policy<0 || policy>2) throw std::invalid_argument("placement policy");
        for (int price : costs)
            if (price<1 || price>16) throw std::invalid_argument("grant price");
        const int spent=prepare_late(units,advance,bytes,1);
        prices=costs;
        if (loads && (policy==2 || (policy==1 && deferred.rebuilt==7))) {
            // Same descriptor-time allocation convention as prepare_pool.
            // Count terminal checks only when placement is deferred.
            bind_layout();
            late_bytes=-1;
        }
        return spent;
    }
    int prepare_phase(int units,int advance,int bytes,int policy,int lanes,int reuse) {
        if ((lanes!=1 && lanes!=2 && lanes!=4 && lanes!=8) || (reuse!=0 && reuse!=1))
            throw std::invalid_argument("phase descriptor");
        const int spent=prepare_priced(units,advance,bytes,policy,{1,1,1});
        phase_lanes=lanes;
        reuse_phase=reuse!=0;
        return spent;
    }
    int prepare_clocked(int units,int advance,int bytes,int policy,int lanes,int reuse,
                        const std::string& ready) {
        ClockedGrants driver(units,ready);
        const int spent=prepare_phase(units,advance,bytes,policy,lanes,reuse);
        clocked.emplace(std::move(driver));
        return spent;
    }
    // Event simulation of an independent controller. Its only timing input
    // from the first stream is a hint supplied before that stream runs.
    int prepare_window(int units,int advance,int bytes,int policy,int lanes,int reuse,
                       std::string ready,int hint,int release,
                       int candidates=5,int reverse=0,int fold=0,bool prune=false) {
        if (prune && (reverse || !forecast_tiles || !loads))
            throw std::invalid_argument("pruning requires forward tile forecast");
        if (candidates<1 || candidates>5 || reverse<0 || reverse>1 || fold<0 || fold>2)
            throw std::invalid_argument("search configuration");
        fill_mode=fold;
        if (delay!=0 || hint < -1 || hint>1000000 || release<0 || release>1000000 ||
            units<0 || advance<0 || advance>192 || ready.empty())
            throw std::invalid_argument("forecast window");
        const int start=release+advance;
        // Reserve one final register edge. Decision edge zero is absolute
        // edge start, including for the periodic response channel.
        const int allowance=std::min(units,std::max(0,hint-start-1));
        std::rotate(ready.begin(),ready.begin()+start%ready.size(),ready.end());
        const int spent=prepare_clocked(allowance,advance,bytes,policy,lanes,reuse,ready);
        window.emplace(Window{hint,start,allowance});
        if (allowance==0) return spent;
        const int fixed=hint+(10-hint%8)%8;
        for (int i=0;i<fixed-hint && candidates && !stopped;++i) {
            const int t=reverse ? fixed-1-i : hint+i;
            const int advance_by=fixed-t;
            if (!legal(t,advance_by)) continue;
            --candidates;
            if (attempt(t,advance_by)) {
                window->target=t;
                window->ready=start+(allowance-remaining)+1;
                break;
            }
            // First-product publication is nondecreasing in launch time.
            // After a rejection one grid slot ahead, later trials either
            // repeat the rejected suffix or match the fixed-grid finish.
            // This optimizes pair finish only. A itself may publish later.
            if (prune && !stopped && adjacent) break;
        }
        return spent;
    }
    const Window& timing() const { return window.value(); }
    const std::vector<ClockedGrants::Query>& queries() const { return clocked.value().trace; }
    const PulsePhase::Counts& phase_counts() const { return phase_stats; }
    const std::array<int,3>& path_counts() const { return answers; }
    int placements() const { return decisions; }
    int lookups() const { return hits; }
    int shortcuts() const { return direct; }
    int reserved_mask() const { return reserved; }
    int payload() const { return int(distances.size()); }
    int successor_mask() const { return built_mask; }

    // Construction is a subset of trial probes, including interrupted builds.
    GrantCache::Setup lazy_setup() const { return deferred; }

    void limit_work(int units,bool use_index) {
        prepare(units,use_index ? Search::Fresh : Search::Scan);
    }
    const std::vector<Trial>& trials() const { return log; }

    int ticks() const { return elapsed; }
    bool slot(int clock, bool terminal_armed) {
        if (clock!=elapsed) throw std::logic_error("nonconsecutive gate clock");
        ++elapsed;
        if (recovery>=0) {
            if (clock!=recovery) return false;
            recovery = --early ? clock+9 : -1;
            return true;
        }
        if (window && terminal_armed && window->observed<0) window->observed=clock;
        if (clock%8==2) return true;
        if (!terminal_armed || delay<0) return false;
        if (armed_at<0) armed_at=clock;
        if (clock-armed_at<delay) return false;
        const int advance=(10-clock%8)%8;
        if (!legal(clock,advance)) return false;
        if (window) {
            // A stale hint is safe only while this exact opportunity is
            // still ahead of the first fixed slot for the live request.
            if (clock!=window->target || window->ready>clock ||
                clock+advance!=armed_at+(10-armed_at%8)%8) return false;
            window->used=1;
        } else if (!attempt(clock,advance)) return false;
        early=advance;
        recovery=clock+9;
        return true;
    }
};
}
