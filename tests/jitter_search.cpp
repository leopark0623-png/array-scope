// Exact reachability over reader resets and per-read peer latency choices.
#include "../src/trace_port.hpp"
#include <iostream>
#include <unordered_map>
#include <tuple>

namespace trace_port {
struct JitterSearch {
    struct Path {
        int a=-1,b=-1,slow=0,stall=-1,onset=-1;
        bool operator<(const Path& other) const {
            return std::tie(slow,stall,a,b,onset)<std::tie(other.slow,other.stall,other.a,other.b,other.onset);
        }
        void reset(int t) { (a<0 ? a : b)=t; }
        int resets() const { return (a>=0)+(b>=0); }
    };
    struct State {
        Reader port;
        int local=0,remaining=0;
        Path path;
        long long weight=1;
    };
    // The key is scoped to one clock, phase and start. All configurations
    // are constant. Cells contain a fixed sequence of nonzero words, so
    // written determines every cell and a slot's sequence determines data.
    // Samples and pre-edge outputs are never used by the next step.
    using Key=std::array<int,33>;
    // In split mode, a second hold can begin only after the first
    // held word transfers. A register can own it after slot release.
    static int allowance(const State& s,bool split) {
        const auto& p=s.port.ports;
        if (p.done()) return 0;
        const int code=s.path.stall;
        if (code<0) return 3;
        if (!split || code>=24) return 0;
        const int left=2-code/8;
        // A negative allowance marks a mandatory intervening acceptance.
        return p.completed-int(p.full)==code%8 ? -left : left;
    }
    static Key key(const State& s,bool split) {
        const auto& r=s.port;
        const auto& p=r.ports;
        Key k{s.local,s.path.resets(),r.written,r.sent,r.next,r.buffered,r.frontier,
              r.slots[0].seq,r.slots[1].seq,p.granted,p.returned,p.completed,p.held,
              p.request_turn,p.return_turn};
        int i=15;
        for (const auto& v:r.tags) {
            k.at(i++)=v.seq;
            k.at(i++)=v.due;
            k.at(i++)=v.due<0 ? v.issued : 0;
            k.at(i++)=v.latency;
            k.at(i++)=v.killed;
        }
        for (int j=0;j<2;++j) {
            const auto& v=p.slots[j];
            // Both slots can fill. Sequence order fixes their payloads.
            const int owner=p.completed+int(p.completed%2!=j);
            if (v.filled!=(owner<p.returned) ||
                (v.filled && v.data!=(0xa5000000u | (unsigned(owner)<<8) | unsigned(255-owner))))
                throw std::logic_error("held word lost ownership");
            k.at(i++)=v.filled;
            // Zero gap makes all retired slots reusable by the next
            // clock. Only outstanding requests have relevant due dates.
            const int pending=p.granted-p.completed;
            const bool active=pending==2 || (pending==1 && p.completed%2==j);
            k.at(i++)=active ? v.due : 0;
        }
        if (p.full && p.output!=(0xa5000000u | (unsigned(p.completed-1)<<8) |
                                   unsigned(256-p.completed)))
            throw std::logic_error("output ownership");
        k.at(i++)=p.full;
        k.at(i++)=s.remaining;
        k.at(i++)=allowance(s,split);
        return k;
    }
    struct Hash {
        std::size_t operator()(const Key& k) const {
            std::size_t h=0;
            for (int x:k) h=h*1000003u+unsigned(x);
            return h;
        }
    };
    struct Peak {
        int end=0;
        Path witness{};
        void update(int e,Path w) {
            if (e>end || (e==end && w<witness)) { end=e; witness=w; }
        }
        void print(bool pauses) const {
            std::cout<<end<<' '<<witness.a<<' '<<witness.b<<' '<<witness.slow<<' ';
            if (pauses) std::cout<<witness.stall<<' ';
        }
    };
    static void run(int start,int phase,int limit,bool pauses,bool burst,bool extra,bool split,int gap,bool unknown,bool audit) {
        PeerConfig peer{"rr",8,start,5,0,2,"1"};
        peer.output_buffer=extra;
        State initial{Reader(6,2,"commit","reserve",2,"eager",-1,-1,false,"101","1010",peer),0,0,{},1};
        std::unordered_map<Key,State,Hash> states,next;
        states.emplace(key(initial,split),initial);
        Peak joint,peer_end,late_joint,late_peer;
        long long histories=0,visits=0;
        int width=0;
        for (int t=0;!states.empty();++t) {
            if (t>=1000) throw std::logic_error("timeout");
            width=std::max(width,int(states.size()));
            visits+=states.size();
            next.clear();
            auto add=[&](const State& s) {
                auto k=key(s,split);
                // Under a restricted fault budget, remaining choices
                // depend on the number of slow reads already granted.
                if (limit==1) k.back()=s.path.slow!=0;
                // Unknown mode never uses the one-slow-read budget. Separate paths
                // before and after the launch for the prefix certificate.
                if (unknown && s.path.onset>=0)
                    k.back()=s.path.onset<start ? 1 : 2;
                auto result=next.try_emplace(k,s);
                if (!result.second) {
                    auto& saved=result.first->second;
                    saved.weight+=s.weight;
                    if (s.path<saved.path) saved.path=s.path;
                }
            };
            for (const auto& item:states) {
                const auto& prior=item.second;
                // Only a scheduled pulse can expose a slip. Shift that
                // pulse and all later ones, even if the sink has no offer.
                const bool fork=unknown && prior.path.onset<0 && t>0 && t%5==phase;
                for (int delay=0;delay<=int(fork);++delay)
                for (int reset=0;reset<=int(audit ? prior.path.a<0 : prior.path.b<0);++reset) {
                    // Re-run this edge with ready low only if it would
                    // otherwise transfer. Idle low edges have no effect.
                    auto advance=[&](int duration) {
                        State s=prior;
                        if (delay) s.path.onset=t;
                        if (duration) {
                            // Each base-24 digit encodes a word and length.
                            // Bias the second digit by one to reserve zero for absence.
                            const auto& peer=prior.port.ports;
                            int digit=peer.completed-int(peer.full)+8*(duration-1);
                            if (s.path.stall<0) s.path.stall=digit;
                            else s.path.stall+=24*(digit+1);
                            s.remaining=duration;
                        }
                        const bool ready=s.remaining==0;
                        if (!ready) --s.remaining;
                        if (reset) s.path.reset(t);
                        auto& r=s.port;
                        int i=r.appended();
                        bool offer=i<8 && s.local==5+7*i;
                        // Fixed runs share one waveform and need no extra state.
                        const int onset=gap>=0 ? gap : s.path.onset;
                        const int sink_time=(onset<0 || t<onset) ? t : (t==onset ? -1 : t-1);
                        const bool late=unknown && (onset<0 || onset>=start);
                        auto row=r.step(t,reset,sink_time%5==phase,offer ? i+1 : 0,12,32,true,ready);
                        if (row[11] || row[16] || (row[8]>prior.port.sent &&
                            (row[6]!=prior.port.sent || row[7]!=prior.port.sent+1)))
                            throw std::logic_error("delivery invariant");
                        if (s.local<92 && (!offer || row[12]>=0)) ++s.local;
                        auto& p=r.ports;
                        const auto& sink=p.sink_sample();
                        const auto& before=prior.port.ports;
                        const int seq=before.completed-int(before.full);
                        const bool valid=seq<p.returned;
                        const unsigned data=0xa5000000u | (unsigned(seq)<<8) | unsigned(255-seq);
                        if ((!ready && !valid) || sink[0]!=(valid ? seq : -1) ||
                            sink[1]!=(valid ? data : 0u) || sink[2]!=(valid && ready) ||
                            (p.sample()[1] && before.granted-before.completed>=2))
                            throw std::logic_error("sink protocol");
                        const bool accepted=sink[2];
                        if (accepted && p.done()) {
                            peer_end.update(t+1,s.path);
                            if (late) late_peer.update(t+1,s.path);
                        }
                        if (s.local==92 && r.drained()) {
                            if (r.sent!=8) throw std::logic_error("incomplete");
                            histories+=s.weight;
                            joint.update(t+1,s.path);
                            if (late) late_joint.update(t+1,s.path);
                        } else {
                            add(s);
                            if (p.sample()[1] && (limit==8 || (limit==1 && !s.path.slow))) {
                                // Fork immediately after grant, before the due
                                // date is first consulted. The other branch
                                // already holds the nominal five-clock reply.
                                const int seq=p.granted-1;
                                s.path.slow|=1<<seq;
                                ++p.slots[seq%2].due;
                                add(s);
                            }
                        }
                        return accepted;
                    };
                    if (advance(0) && pauses) {
                        int budget=allowance(prior,split);
                        if (!burst && budget>1) budget=1;
                        for (int length=1;length<=budget;++length) advance(length);
                    }
                }
            }
            states.swap(next);
        }
        if (unknown) {
            for (const auto& peak:{joint,peer_end,late_joint,late_peer}) {
                peak.print(true);
                std::cout<<peak.witness.onset<<' ';
            }
        } else {
            joint.print(pauses);
            peer_end.print(pauses);
        }
        std::cout<<histories<<' '<<visits<<' '<<width<<'\n';
    }
};
} // namespace trace_port

int main(int argc,char** argv) {
    const std::string mode=argc==2 ? argv[1] : "";
    // The audit configuration fixes latency and readiness and permits one reset.
    const bool audit=mode=="--unknown-audit" || mode=="--fixed-audit";
    const bool unknown=mode=="--unknown-audit" || mode=="--unknown-slip";
    const bool fixed=mode=="--fixed-pulse" || mode=="--fixed-audit";
    const bool slip=fixed || mode=="--phase-slip";
    const bool split=unknown || slip || mode=="--split" || mode=="--split-buffer";
    const bool extra=unknown || slip || mode=="--buffer" || mode=="--split-buffer";
    const bool burst=split || extra || mode=="--burst";
    const bool pauses=burst || (argc==2 && std::string(argv[1])=="--stall");
    if (!pauses && argc!=1) return 2;
    int start,phase,limit,count=0;
    while ((std::cin>>std::ws).peek()!=std::char_traits<char>::eof()) {
        if (!(std::cin>>start>>phase>>limit) || start<0 || start>94 || phase<0 || phase>=5
            || ((unknown || fixed) && limit!=(audit ? 0 : 8)) || (limit!=0 && limit!=1 && limit!=8)) return 2;
        int gap=slip ? 41 : -1;
        // An earlier missing pulse identifies a branch that was observable
        // at launch. The unknown search already covers later onsets.
        if (fixed && (!(std::cin>>gap) || gap<=0 || gap>=start || gap%5!=phase)) return 2;
        trace_port::JitterSearch::run(start,phase,limit,pauses && !audit,burst,extra,split,gap,unknown,audit);
        ++count;
    }
    return count && std::cout ? 0 : 2;
}
