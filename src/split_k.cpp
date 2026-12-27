// A single output tile. Keep the existing mesh's depth contract on every pass.
#include "model.hpp"
#include "spill_port.hpp"
#include "tagged_fetch.hpp"
#ifdef ARRAYSCOPE_COUPLED
#include "coupled.hpp"
#endif
#include <array>
#include <charconv>
#include <functional>
#include <iostream>
#include <limits>
#include <type_traits>

using namespace arrayscope;
static_assert(std::is_same_v<decltype(PE{}.sum), Residue22>);
static_assert(std::numeric_limits<int>::max() >= 4096*16384);

namespace {
int number(int lo, int hi) {
    int x;
    if (!(std::cin >> x) || x < lo || x > hi) throw std::invalid_argument("integer out of range");
    return x;
}

std::string mask(std::size_t limit=32) {
    std::string s;
    if (!(std::cin >> s) || s.size()>limit || s.find('1')==s.npos ||
        s.find_first_not_of("01")!=s.npos) throw std::invalid_argument("invalid readiness mask");
    return s;
}

// Absolute edge numbers persist across a replay. No counter wraps or
// sampling of reset only at command boundaries.
std::vector<int> reset_schedule() {
    std::string list;
    if (!(std::cin >> list)) throw std::invalid_argument("missing reset schedule");
    if (list=="-1") return {};
    std::vector<int> edges;
    const char* first=list.data();
    const char* end=first+list.size();
    for (;;) {
        int t=0;
        auto result=std::from_chars(first,end,t);
        if (result.ec!=std::errc{} || *first=='-' || t>100000000 ||
            edges.size()==256 || (!edges.empty() && edges.back()>=t))
            throw std::invalid_argument("expected increasing reset clocks");
        edges.push_back(t);
        if (result.ptr==end) return edges;
        if (*result.ptr!=',') throw std::invalid_argument("expected comma between resets");
        first=result.ptr+1;
    }
}

struct Restart {};
struct Clock {
    using Cancellation=Restart;
    std::string read, write, enable;
    std::vector<int> resets;
    bool trace;
    int cycle=0, waits=0, restarts=0;
    std::array<int,256> bytes{};

    SpillPort port{};
    std::function<void(int,int)> reset_sample{};

#ifdef ARRAYSCOPE_COUPLED
    trace_port::Coupled* capture=nullptr;
#endif

#ifdef ARRAYSCOPE_CELL_TRACE
    // local edge, output cell, absolute K, west, north, post-add panel sum
    std::vector<std::array<int,6>> updates{};
#endif

    bool resetting() const {
        return restarts < int(resets.size()) && cycle == resets[restarts];
    }

    void tick() {
#ifdef ARRAYSCOPE_READ_STATE
        port.posted.sample_read(cycle);
#endif
#ifdef ARRAYSCOPE_COUPLED
        port.posted.ingress(cycle,capture->tick(cycle));
#endif
        if (resetting()) {
            // Panel drain can consume several resets before throwing Restart.
            if (reset_sample) reset_sample(cycle,restarts+1);
            port.posted.cancel(cycle);
        }
        else port.tick(cycle);
#ifdef ARRAYSCOPE_COUPLED
        port.posted.sample_ingress();
#endif
        ++cycle;
    }

    void log(char op, int offset, int pos, int amount, bool fire, int x, int y) {
        if (trace) std::cout << (cycle ? ",[" : "[") << '"' << op << "\"," << offset
            << ',' << pos << ',' << amount << ',' << fire << ',' << x << ',' << y << ']';
        tick();
    }

    void check_reset() {
        if (!resetting()) return;
        log('X',0,0,0,true,0,0);
        ++restarts;
        throw Restart{};
    }

    // A transfer occupies the same slot with stable payload until accepted.
    void issue(char op, int offset, int pos, int amount, int x=0, int y=0) {
        const auto& ready = op=='T' ? enable : (op=='W'||op=='C') ? write : read;
        for (;;) {
            check_reset();
            bool fire = op=='M' || ready[cycle%ready.size()]=='1';
            log(op,offset,pos,amount,fire,x,y);
            if (fire) break;
            ++waits;
        }
        if (op!='M' && op!='T') bytes.at(static_cast<unsigned char>(op)) += amount;
    }
};

// One descriptor request slot, external to matrix scratch. The slot
// survives Restart. Its caller's local shadow does not.
struct Fetch {
    int delay, owner=-1, pos=0, due=0, dropped=0;
    std::array<int,2> data{};

    void receive(Clock& clk) {
        while (owner>=0) {
            clk.check_reset();
            const bool stale=owner!=clk.restarts;
            const bool valid=clk.cycle>=due;
            const bool take=valid && clk.port.posted.descriptor_grant(clk.cycle);
            clk.log(stale?'O':'U',owner,pos,8,take,valid?data[0]:0,valid?data[1]:0);
            if (take) {
                dropped+=stale;
                owner=-1;
            } else ++clk.waits;
        }
    }

    std::array<int,2> read(Clock& clk, int offset, int x, int y) {
        if (owner>=0) throw std::logic_error("descriptor slot still occupied");
        clk.issue('L',clk.restarts,offset,8,delay?0:x,delay?0:y);
        data={x,y};
        if (delay) {
            owner=clk.restarts;
            pos=offset;
            due=clk.cycle-1+delay;
            receive(clk);
        }
        return data;
    }
};

// The next pass may have a shorter row stride. Use the old stride for
// liveness and the new stride only to address immutable backing memory.
enum class Mode { serial, shared, dual, a_first, ping };

void refill(const Problem& p, int base, int d, const Tile& tile, Mesh& mesh,
            Panels& current, Clock& clk, Mode mode) {
    const int next=base+d, width=std::min(d,p.k-next);
    const int steps=d+p.m+p.n-2;
    Panels spare;
    if (mode==Mode::ping) {
        spare.a.resize(p.m*width);
        spare.b.resize(p.n*width);
    }
    Panels& dst=mode==Mode::ping ? spare : current;
    int a=0, b=0, t=0;
    while (t<steps || a<p.m*width || b<p.n*width) {
        clk.check_reset();
        const bool advance=t<steps && clk.enable[clk.cycle%clk.enable.size()]=='1';
        const bool left=mode==Mode::a_first ? a<p.m*width : b==p.n*width;
        int& pos=left ? a : b;
        const int lanes=left ? p.m : p.n;
        const int amount=std::min(8,lanes*width-pos);
        const char op=amount ? (left?'A':'B') : '-';
        const int stride=left ? d : p.n;
        int last=-1;
        if (mode!=Mode::ping)
            for (int i=pos;i<pos+amount;++i) last=std::max(last,i/stride+i%stride);
        // Even dual ports may not overwrite a byte on its last read edge.
        const bool busy=mode==Mode::shared && advance && t<d+lanes-1;
        const bool take=amount && last<t && !busy && clk.read[clk.cycle%clk.read.size()]=='1';
        const char* status=!amount ? "done" : last>=t ? "live" : busy ? "port" :
                           take ? "take" : "wait";
        if (clk.trace)
            std::cout << ",[\"P\"," << base << ',' << t << ",\"" << op << "\","
                      << (amount?pos:0) << ',' << amount << ',' << advance
                      << ",\"" << status << "\"]";
        clk.tick();
        if (!advance && !take) ++clk.waits;
        if (advance) mesh.tick_cached(d,tile,t++,current);
        if (take) {
            for (int i=pos;i<pos+amount;++i) {
                if (left) dst.a[i]=p.a[i/width][next+i%width];
                else dst.b[i]=p.b[next+i/p.n][i%p.n];
            }
            pos+=amount;
            clk.bytes[op]+=amount;
        }
    }
    if (mode==Mode::ping) current=std::move(spare);
    current.a.resize(p.m*width);
    current.b.resize(p.n*width);
}

#ifdef ARRAYSCOPE_ORIGINS
// Probe metadata travels with the value through staging and publication.
// The production model still stores just a signed output word.
struct OutputWord {
    int value=0, generation=-1, edge=-1, cell=-1;
};
#else
using OutputWord=int;
#endif

std::vector<OutputWord> execute_tile(const Problem& p, int depth, int kept, Clock& clk, Mode mode, const QueueConfig& cfg) {
    const int count=p.m*p.n, size=std::max(p.m,p.n);
#ifdef ARRAYSCOPE_CELL_TRACE
    if (mode!=Mode::serial || cfg.slots)
        throw std::invalid_argument("cell trace requires serial panel loads");
#endif
    Mesh mesh(size);
    Tile tile{};
    tile.h=p.m;
    tile.w=p.n;
    tile.early_a=tile.early_b=true;
    std::vector<int> local(kept), external(count-kept);
    std::vector<OutputWord> output(count);
    Panels panels;
    for (int base=0; base<p.k; base+=depth) {
        int d=std::min(depth,p.k-base);
        bool last=base+d==p.k;
        if (cfg.slots && !base) {
            panels.a.resize(p.m*d);
            panels.b.resize(p.n*d);
            PanelQueue(cfg).run(p,0,d,d,tile,mesh,panels,clk,false);
        } else if (mode==Mode::serial || !base) {
            panels=Panels{};
            // Packed source panels in backing memory. Only accepted bytes enter SRAM.
            Problem part{p.m,d,p.n,{},Matrix(p.b.begin()+base,p.b.begin()+base+d)};
            for (const auto& row:p.a) part.a.emplace_back(row.begin()+base,row.begin()+base+d);
            for (char op : {'A','B'}) {
                int bytes=(op=='A'?p.m:p.n)*d;
                for (int pos=0; pos<bytes; pos+=8) {
                    clk.issue(op,base,pos,std::min(8,bytes-pos));
                    panels.beat(part,tile,8);
                }
            }
            panels.ready(part,tile);
        }
        mesh.clear();
        if (cfg.slots && !last) {
            PanelQueue(cfg).run(p,base+d,std::min(d,p.k-base-d),d,tile,mesh,panels,clk,
                                mode==Mode::shared);
        } else if (mode!=Mode::serial && !last) {
            refill(p,base,d,tile,mesh,panels,clk,mode);
        } else {
            for (int t=0; t<d+p.m+p.n-2; ++t) {
                clk.issue('T',base,t,0);
                mesh.tick_cached(d,tile,t,panels);
#ifdef ARRAYSCOPE_CELL_TRACE
                for (int cell=0;cell<count;++cell) {
                    const auto& pe=mesh.cells()[(cell/p.n)*size+cell%p.n];
                    if (pe.east.q<0) continue;
                    if (clk.updates.size()>=100000)
                        throw std::invalid_argument("cell trace exceeds 100000 updates");
                    clk.updates.push_back({clk.cycle-1,cell,base+pe.east.q,
                                           pe.east.value,pe.south.value,int(pe.sum)});
                }
#endif
            }
        }
        // One pair of signed 32-bit staging registers. First pass ignores stale SRAM.
        for (int j=0; j<count; j+=2) {
            int lanes=std::min(2,count-j);
            bool spill=j>=kept;
            int pair[2]{};
            if (base && spill) {
                if (clk.port.enabled()) clk.port.transfer(clk,'R',base,j,lanes,pair);
                else {
                    for (int i=0;i<lanes;++i) pair[i]=external[j+i-kept];
                    clk.issue('R',base,j,4*lanes,pair[0],pair[1]);
                }
            }
            for (int i=0;i<lanes;++i) {
                const int cell=j+i;
                const auto& pe=mesh.cells()[(cell/p.n)*size+cell%p.n];
                if (pe.count!=d) throw std::logic_error("incomplete pass");
                if (base && !spill) pair[i]=local[cell];
                pair[i]+=static_cast<int>(pe.sum);
            }
            clk.issue('M',base,j,lanes,pair[0],pair[1]);
            if (last) clk.issue('C',base,j,4*lanes,pair[0],pair[1]);
            else if (spill && clk.port.enabled()) clk.port.transfer(clk,'W',base,j,lanes,pair);
            else if (spill) clk.issue('W',base,j,4*lanes,pair[0],pair[1]);
            for (int i=0;i<lanes;++i) {
#ifdef ARRAYSCOPE_ORIGINS
                if (last) output[j+i]=OutputWord{pair[i],clk.restarts,clk.cycle-1,j+i};
#else
                if (last) output[j+i]=pair[i];
#endif
                else if (!spill) local[j+i]=pair[i];
                else if (!clk.port.enabled()) external[j+i-kept]=pair[i];
            }
        }
    }
    clk.port.posted.finish(clk);
    return output;
}
} // namespace

int main(int argc, char** argv) try {
    const std::string last=argc>=2 ? argv[argc-1] : "";
    auto observe=Posted::Probe::off;
    const bool data=last=="--observe-data";
    if (data || last=="--observe") observe=Posted::Probe::full;
    if (last=="--observe-reset") observe=Posted::Probe::reset;
    if (observe!=Posted::Probe::off) --argc;
#ifdef ARRAYSCOPE_COUPLED
    trace_port::PeerConfig peer;
    if (argc>=7 && std::string(argv[argc-6])=="--peer") {
        auto natural=[](const std::string& token,int limit) {
            return token=="0" ? 0 : QueueConfig::positive(token,limit);
        };
        peer={argv[argc-5],QueueConfig::positive(argv[argc-4],128),
              natural(argv[argc-3],512),QueueConfig::positive(argv[argc-2],256),
              natural(argv[argc-1],128)};
        argc-=6;
    }
    if (argc>=4 && (std::string(argv[argc-3])=="--peer-window" ||
                    std::string(argv[argc-3])=="--peer-buffered-window")) {
        peer.output_buffer=std::string(argv[argc-3])=="--peer-buffered-window";
        peer.depth=QueueConfig::positive(argv[argc-2],8);
        peer.ready=argv[argc-1];
        if (!peer.count || peer.ready.empty()) throw std::invalid_argument("invalid peer window");
        argc-=3;
    }
    if (argc>=4 && std::string(argv[argc-3])=="--peer-order") {
        const std::string mode=argv[argc-2], pattern=argv[argc-1];
        using Order=trace_port::PeerConfig::Order;
        if (peer.ready.empty()) throw std::invalid_argument("peer order requires a window");
        if (mode=="tagged") peer.order=Order::tagged;
        else if (mode=="oldest") peer.order=Order::oldest;
        else if (mode!="ordered") throw std::invalid_argument("invalid peer order");
        for (std::size_t pos=0;;) {
            const auto end=pattern.find(',',pos);
            if (peer.delays.size()==32) throw std::invalid_argument("peer pattern too long");
            peer.delays.push_back(QueueConfig::positive(pattern.substr(pos,end-pos),256));
            if (end==pattern.npos) break;
            pos=end+1;
        }
        argc-=3;
    }
    std::string req_mask,ret_mask;
    if (argc>=4 && std::string(argv[argc-3])=="--service") {
        req_mask=argv[argc-2];
        ret_mask=argv[argc-1];
        if (req_mask.empty() || ret_mask.empty()) throw std::invalid_argument("empty service mask");
        argc-=3;
    }
    const bool keep_slots=argc>=2 && std::string(argv[argc-1])=="--keep-slots";
    if (keep_slots) --argc;
    const bool keep_head=argc>=2 && std::string(argv[argc-1])=="--keep-head";
    if (keep_head) --argc;
    int sink_bits=0;
    if (argc>=3 && std::string(argv[argc-2])=="--sink-bits") {
        sink_bits=QueueConfig::positive(argv[argc-1],32);
        argc-=2;
    }
    // Diagnostic intervention. Change only retry admission at an absolute
    // reader edge. Outstanding requests retain their original due dates.
    int guard_until=-1,allow_edge=-1;
    if (argc>=3 && std::string(argv[argc-2])=="--guard-until") {
        const std::string limit=argv[argc-1];
        guard_until=limit=="0" ? 0 : QueueConfig::positive(limit,100000);
        argc-=2;
    } else if (argc>=3 && std::string(argv[argc-2])=="--allow-edge") {
        const std::string edge=argv[argc-1];
        allow_edge=edge=="0" ? 0 : QueueConfig::positive(edge,99999);
        argc-=2;
    }
    std::string recovery="eager";
    if (argc>=3 && std::string(argv[argc-2])=="--recovery") {
        recovery=argv[argc-1];
        argc-=2;
    }
    if ((guard_until>=0 || allow_edge>=0) && recovery=="eager")
        throw std::invalid_argument("guard experiment requires head, spare or cooldown");
    int reader_tags=2;
    if (argc>=3 && std::string(argv[argc-2])=="--reader-tags") {
        reader_tags=QueueConfig::positive(argv[argc-1],4);
        if (reader_tags<2) throw std::invalid_argument("expected 2 to 4 reader tags");
        argc-=2;
    }
    int returns=-1;
    std::string reservation;
    if (argc>=3 && std::string(argv[argc-2])=="--return-buffer") {
        const std::string value=argv[argc-1];
        returns=value=="0" ? 0 : QueueConfig::positive(value,32);
        argc-=2;
        if (argc>=3 && std::string(argv[argc-2])=="--reserve") {
            reservation=argv[argc-1];
            if (reservation.empty()) throw std::invalid_argument("empty reservation policy");
            argc-=2;
        }
    }
#endif
    TaggedFetch bank;
    if (argc>=3 && std::string(argv[argc-2])=="--reply-burst") {
        bank.reply_burst=QueueConfig::positive(argv[argc-1],2);
        argc-=2;
    }
    if (argc>=2 && std::string(argv[argc-1])=="--dedicated-replies") {
        bank.dedicated=true;
        --argc;
    }
    const bool setup_port=argc>=4 && std::string(argv[argc-3])=="--setup-port";
    if (setup_port) {
        bank.share(argv[argc-2],argv[argc-1]);
        argc-=3;
    }
    // Only one issue policy may follow the two latency parameters.
    std::string forecast;
    int feedback=0;
    if (argc>=3 && std::string(argv[argc-2])=="--forecast") {
        forecast=argv[argc-1];
        if (forecast.size()>32 || forecast.find('1')==forecast.npos ||
            forecast.find_first_not_of("01")!=forecast.npos)
            throw std::invalid_argument("invalid forecast mask");
        argc-=2;
    } else if (argc>=3 && std::string(argv[argc-2])=="--feedback") {
        feedback=QueueConfig::positive(argv[argc-1],32);
        argc-=2;
    }
    const bool defer=argc>=2 && std::string(argv[argc-1])=="--defer";
    if (defer) --argc;
    const bool tagged=argc>=5 && std::string(argv[argc-4])=="--tags";
    if ((feedback || !forecast.empty()) && (!tagged || defer))
        throw std::invalid_argument("expected one issue policy after --tags 2");
    if (defer && !tagged) throw std::invalid_argument("--defer requires --tags 2");
    if (data && !tagged) throw std::invalid_argument("--observe-data requires --tags");
    if (tagged) {
        bank.configure(QueueConfig::positive(argv[argc-3],2),
                       QueueConfig::positive(argv[argc-2],64),
                       QueueConfig::positive(argv[argc-1],64),defer,forecast,feedback);
        argc-=4;
    }
    const bool timed=argc>=3 && std::string(argv[argc-2])=="--fetch";
    Fetch fetch{timed ? QueueConfig::positive(argv[argc-1],64) : 0};
    if (timed) argc-=2;
    const bool descriptor=argc>=2 && std::string(argv[argc-1])=="--descriptor";
    if (tagged && (!descriptor || timed))
        throw std::invalid_argument("--tags requires --descriptor without --fetch");
    if (timed && !descriptor) throw std::invalid_argument("--fetch requires --descriptor");
    if (descriptor) --argc;
    const bool reshape=argc>=4 && std::string(argv[argc-3])=="--reshape";
    if (descriptor && !reshape) throw std::invalid_argument("--descriptor requires --reshape");
    const bool replace=reshape || (argc>=4 && std::string(argv[argc-3])=="--replace");
    bool drain=false;
    std::string publish;
    if (replace) {
        std::string policy=argv[argc-2];
        drain=policy=="drain";
        publish=argv[argc-1];
        if ((!drain && policy!="overlap") || publish.size()>32 ||
            publish.find('1')==publish.npos || publish.find_first_not_of("01")!=publish.npos)
            throw std::invalid_argument("expected --replace drain|overlap ready");
        argc-=3;
    }
    if (bank.reply_burst && (!tagged || setup_port || bank.dedicated))
        throw std::invalid_argument("--reply-burst requires --tags and one ordinary reply port");
    if (bank.dedicated && (!tagged || setup_port))
        throw std::invalid_argument("--dedicated-replies requires --tags without --setup-port");
    if (setup_port && (!tagged || !drain || defer || !forecast.empty()))
        throw std::invalid_argument("--setup-port requires tagged drain and eager or feedback issue");
    const bool lane=argc>=3 && std::string(argv[argc-2])=="--lane";
    if (lane) argc-=2;
    const bool posted=argc>=6 && std::string(argv[argc-5])=="--posted";
    if (replace && !posted) throw std::invalid_argument("--replace requires --posted");
    const bool delayed=!posted && argc>=5 && std::string(argv[argc-4])=="--spill";
    const int options=argc-(posted?5:delayed?4:0);
    Mode mode=Mode::serial;
    if (options!=1) {
        if ((options!=3 && options!=7) || std::string(argv[1])!="--refill")
            throw std::invalid_argument("expected --refill shared|dual|a-first|ping");
        const std::string name=argv[2];
        if (name=="shared") mode=Mode::shared;
        else if (name=="dual") mode=Mode::dual;
        else if (name=="a-first") mode=Mode::a_first;
        else if (name=="ping") mode=Mode::ping;
        else throw std::invalid_argument("unknown refill mode");
    }
    QueueConfig cfg;
    if (options==7) {
        if (std::string(argv[3])!="--queue" || (mode!=Mode::shared && mode!=Mode::dual))
            throw std::invalid_argument("expected --refill shared|dual --queue slots delays ready");
        cfg.parse(argv[4],argv[5],argv[6]);
    }
#ifdef ARRAYSCOPE_COUPLED
    if (!data) throw std::invalid_argument("coupled capture requires --observe-data");
    const int capacity=number(1,256),stage=number(0,1);
    const int first_latency=number(1,256),retry_latency=number(1,256);
#ifdef ARRAYSCOPE_LONG_TRACE_MASK
    // Replay a finite trace-ready stimulus. Other masks retain their limits.
    const auto trace_ready=mask(256);
#else
    const auto trace_ready=mask();
#endif
    const auto trace_resets=reset_schedule();
    trace_port::Coupled capture(capacity,stage,first_latency,retry_latency,trace_ready,trace_resets,reader_tags,recovery,
                                 guard_until,allow_edge,sink_bits,keep_head,keep_slots,req_mask,ret_mask,peer);
#endif
    int m=number(1,16), k=number(1,4096), n=number(1,16);
    int d=number(1,std::min(k,128));
    Posted buffer;
    if (posted) buffer.configure(argv[options+1],argv[options+2],argv[options+3],argv[options+4]);
    if (lane) buffer.share(argv[argc+1],cfg);
    const int buffers=buffer.bytes()+8*cfg.slots;
    int budget=number(1,65536);
    Clock clk{mask(),mask(),mask(),reset_schedule(),bool(number(0,1))};
#ifdef ARRAYSCOPE_COUPLED
    if (!clk.trace || clk.resets.size()>255) throw std::invalid_argument("expected trace and 1-256 jobs");
    clk.capture=&capture;
#endif
    if (posted) {
        buffer.validate_jobs(clk.resets.size()+1);
        clk.port.posted=std::move(buffer);
    }
#ifdef ARRAYSCOPE_COUPLED
    if (returns>=0) clk.port.posted.independent(returns,reservation);
#endif
    clk.port.posted.capture(clk.trace,observe);
    if (delayed) clk.port.configure(argv[options+1],argv[options+2],argv[options+3]);
    // Validate even records whose reset edge may occur after publication.
    struct Layout { int depth, kept, scratch; };
    // Validate every record up front, but derive the live layout only from
    // accepted fields in descriptor mode. Queue reservations never move.
    auto plan=[&](int rows, int inner, int cols, int depth) {
        int reservation=buffers+depth*(rows+cols)*(mode==Mode::ping && inner>depth ? 2 : 1);
        if (reservation>budget) throw std::invalid_argument("insufficient scratch for job");
        int room=(budget-reservation)/4;
        int keep=depth==inner ? 0 : room>=rows*cols ? rows*cols : 2*(room/2);
        return Layout{depth,keep,reservation+4*keep};
    };
    std::vector<Layout> layouts;
    int staging=0, peak_scratch=0;
    std::vector<Problem> jobs;
    const auto count=replace ? clk.resets.size()+1 : 1;
    jobs.reserve(count);
    while (jobs.size()<count) {
        if (reshape && !jobs.empty()) {
            m=number(1,16);
            k=number(1,4096);
            n=number(1,16);
            d=number(1,std::min(k,128));
        }
        layouts.push_back(plan(m,k,n,d));
        staging=std::max(staging,4*m*n);
        peak_scratch=std::max(peak_scratch,layouts.back().scratch);
        Problem p{m,k,n,Matrix(m,std::vector<int>(k)),Matrix(k,std::vector<int>(n))};
        for (auto* matrix : {&p.a,&p.b})
            for (auto& row : *matrix)
                for (int& x : row) x=number(-128,127);
        jobs.push_back(std::move(p));
    }
    std::string extra;
    if (std::cin>>extra) throw std::invalid_argument("unexpected input");
    std::cout << "{\"events\":[";
    std::vector<OutputWord> result;
    struct Active { int generation; Layout layout; std::array<int,4> fields{}; };
    Active active{-1,{}};
    if (data) clk.reset_sample=[&bank,&active](int t,int generation) {
        bank.sample(t,generation,0,{},active.generation,active.fields);
    };
    int activations=0;
    for (;;) {
        try {
            // Draining a blocking request can itself be interrupted.
            clk.port.begin(clk);
            fetch.receive(clk);  // discard any cancelled response before slot reuse
            if (drain) clk.port.posted.finish(clk);
            const int owner=replace ? clk.restarts : 0;
            if (descriptor) {
                // No panel requests until both beats and an activation edge.
                // Restart unwinds the shadow, leaving the old selection idle.
                const auto& record=jobs.at(owner);
                const int depth=layouts.at(owner).depth;
                std::array<int,4> fields{};
                if (tagged) {
                    fields=bank.load(clk,{record.m,record.k,record.n,depth},
                                     observe==Posted::Probe::full,data,active.generation,active.fields);
                } else {
                    const auto first=fetch.read(clk,0,record.m,record.k);
                    const auto second=fetch.read(clk,8,record.n,depth);
                    fields={first[0],first[1],second[0],second[1]};
                }
                const auto [rows,inner,cols,pass]=fields;
                if (rows!=record.m || inner!=record.k || cols!=record.n || pass!=depth)
                    throw std::logic_error("misrouted descriptor");
                const Layout shadow=plan(rows,inner,cols,pass);
                clk.check_reset();
#ifdef ARRAYSCOPE_COUPLED
                capture.present(owner,fields,owner+1==int(jobs.size()));
#endif
                clk.log('I',owner,active.generation,0,true,shadow.kept,shadow.scratch);
                active={owner,shadow,fields};
                if (data) bank.sample(clk.cycle-1,owner,3,fields,active.generation,active.fields);
                ++activations;
            } else {
                active={owner,layouts.at(owner)};
            }
            const auto& job=jobs.at(active.generation);
            const auto& layout=active.layout;
            auto staged=execute_tile(job,layout.depth,layout.kept,clk,mode,cfg);
            if (replace) {
                // Only a V handshake makes the entire staged vector visible.
                // X unwinds this scope even on the first ready edge.
                for (;;) {
                    clk.check_reset();
                    bool fire=publish[clk.cycle%publish.size()]=='1';
                    clk.log('V',owner,0,4*job.m*job.n,fire,0,0);
                    if (fire) break;
                    ++clk.waits;
                }
            }
            result=std::move(staged);
            break;
        } catch (Restart&) {
            if (tagged) bank.cancel();
            clk.port.restart();
        }
    }
    std::cout << ']';
#ifdef ARRAYSCOPE_COUPLED
    capture.finish(clk.cycle,int(jobs.size()));
#ifdef ARRAYSCOPE_CELL_TRACE
    std::cout << ",\"updates\":[";
    bool first_update=true;
    for (const auto& u:clk.updates) {
        if (!first_update) std::cout << ',';
        first_update=false;
        std::cout << '[' << u[0];
        for (int j=1;j<6;++j) std::cout << ',' << u[j];
        std::cout << ']';
    }
    std::cout << ']';
#endif
#endif
    const auto& final_layout=active.layout;
    if (tagged) std::cout << ",\"stale_fetch\":" << bank.dropped
                          << ",\"fetch_peak\":" << bank.peak;
    bank.report(tagged && observe==Posted::Probe::full);
    if (timed) std::cout << ",\"stale_fetch\":" << fetch.dropped;
    if (descriptor)
        std::cout << ",\"descriptor_bytes\":" << clk.bytes['L']
                  << ",\"aborted_bytes\":" << clk.bytes['L']-16*activations
                  << ",\"activations\":" << activations;
    const int words=static_cast<int>(result.size());
    if (reshape)
        std::cout << ",\"peak_scratch\":" << peak_scratch << ",\"staging\":" << staging;
    if (replace) {
        std::cout << ",\"commit\":[" << clk.restarts << ',' << clk.cycle-1
                  << "],\"discarded_bytes\":" << clk.bytes['C']-4*words;
    }
    if (posted) clk.port.posted.report();
    if (delayed) std::cout << ",\"stale_completion\":" << clk.port.stale_completion();
    std::cout << ",\"cycles\":" << clk.cycle << ",\"waits\":" << clk.waits
        << ",\"resets\":" << clk.restarts << ",\"kept\":" << final_layout.kept
        << ",\"scratch\":" << final_layout.scratch << ",\"bytes\":{";
    for (char op : std::string("ABRWC"))
        std::cout << (op=='A'?"":",") << '"' << op << "\":" << clk.bytes[op];
    std::cout << "},\"c\":[";
#ifdef ARRAYSCOPE_ORIGINS
    for (int j=0;j<words;++j) std::cout << (j?",":"") << result[j].value;
    std::cout << "],\"origins\":[";
    for (int j=0;j<words;++j) {
        const auto& w=result[j];
        std::cout << (j?",[":"[") << w.generation << ',' << w.edge << ',' << w.cell << ']';
    }
#else
    for (int j=0;j<words;++j) std::cout << (j?",":"") << result[j];
#endif
    std::cout << "]}\n";
} catch (const std::overflow_error& e) {
    std::cerr << e.what() << '\n';
    return 3;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 2;
}
