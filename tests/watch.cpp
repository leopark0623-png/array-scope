#include "../src/stream.hpp"
#include <charconv>
#include <iostream>
#include <sstream>

using namespace arrayscope;

// Return, collect and issue events precede the clock delimiter.
// A negative classification is represented by the event name, never
// by an oracle issue number. Preserve every lane, even on a stalled edge.
struct Writer final : WireObserver {
    bool raw=false;
    void admit(const Reply& r) override { packet(r,"admit"); }
    void latency(int ordinal, int delay) override {
        std::cout<<"latency "<<ordinal<<' '<<delay<<'\n';
    }
    void ingress(int t, bool reset, bool ready, const Reply* r) override {
        if (!raw) return;
        int mask=0, data[4]={};
        if (r) for (auto [lane,value]:r->lanes) {
            if (lane<0 || lane>=4 || (mask & (1<<lane)))
                throw std::logic_error("invalid ingress lane");
            mask |= 1<<lane;
            data[lane]=value;
        }
        std::clog<<t<<','<<reset<<','<<(r!=nullptr)<<','<<ready<<','
                 <<(r?r->tag:0)<<','<<(r?r->slot:0)<<','<<(r?r->sequence:0)<<','<<mask;
        for (int x:data) std::clog<<','<<x;
        std::clog<<'\n';
    }
    void reply(const Reply& r, bool ready, bool dropped) override {
        packet(r,dropped ? (ready ? "drop" : "old") : (ready ? "take" : "hold"));
    }
    void duplicate(const Reply& r, bool ready) override {
        packet(r,ready ? "discard" : "hold-copy");
    }
    void grant(int tag,int slot,int seq) override {
        std::cout<<"grant "<<tag<<' '<<slot<<' '<<seq<<'\n';
    }
    void selection(int tag,int slot,int seq) override {
        std::cout<<"select "<<tag<<' '<<slot<<' '<<seq<<'\n';
    }
    void beat(int bytes,int occupancy) override {
        std::cout<<"beat "<<bytes<<' '<<occupancy<<'\n';
    }
    void blocked(IssueBlock reason) override {
        std::cout<<"wait "<<(reason==IssueBlock::Credit ? "credit" :
                             reason==IssueBlock::Queue ? "queue" :
                             reason==IssueBlock::Address ? "address" : "reuse")<<'\n';
    }
    void packet(const Reply& r, const char* name) {
        std::cout<<name<<' '<<r.tag<<' '<<r.slot<<' '<<r.sequence;
        for (auto [lane,value]:r.lanes) std::cout<<' '<<lane<<' '<<value;
        std::cout<<'\n';
    }
    void collect(int tag,int slot,int seq) override {
        std::cout<<"collect "<<tag<<' '<<slot<<' '<<seq<<'\n';
    }
    void issue(int tag,int slot,int seq) override {
        std::cout<<"issue "<<tag<<' '<<slot<<' '<<seq<<'\n';
    }
    void balance(int used,int free,int flight,int arrived) override {
        std::cout<<"balance "<<used<<' '<<free<<' '<<flight<<' '<<arrived<<'\n';
    }
    void tick(int clock,bool reset,bool tail) override {
        std::cout<<(reset ? "reset" : tail ? "tail" : "tick")<<' '<<clock<<'\n';
    }
};

struct Shape { int m=3,k=8,n=3; };

static Problem job(int g, bool mesh, Shape shape) {
    if (mesh) {
        const auto [m,k,n]=shape;
        Problem p{m,k,n,Matrix(m,std::vector<int>(k)),Matrix(k,std::vector<int>(n))};
        for (int q=0;q<k;++q) {
            for (int i=0;i<m;++i) p.a[i][q]=(37*q+53*i+g)%256-128;
            for (int j=0;j<n;++j) p.b[q][j]=127-(19*q+61*j+g)%256;
        }
        return p;
    }
    return {1,4,1,{{-128+g,-91+g,-54+g,-17+g}},{{127-g},{108-g},{89-g},{70-g}}};
}

static void require(bool ok) {
    if (!ok) throw std::invalid_argument("bad capture input or replay mismatch");
}

// Read all three generations before scheduling the first clock. Split on
// whitespace first so adjacent signs cannot hide a missing separator.
static void read_problem(std::istream& in, Problem& p) {
    for (Matrix* matrix : {&p.a,&p.b})
        for (auto& row : *matrix)
            for (auto& v : row) {
                std::string token;
                require(bool(in>>token));
                const char* end=token.data()+token.size();
                auto parsed=std::from_chars(token.data(),end,v);
                require(parsed.ec==std::errc{} && parsed.ptr==end && v>=-128 && v<=127);
            }
}

int main(int argc, char** argv) {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    try {
        bool raw=false, protect=false, packed=false;
        int slow=-1;
        for (int i=1;i<argc;++i) {
            const std::string flag=argv[i];
            if (flag=="--ingress" && !raw) raw=true;
            else if (flag=="--slow-read" && slow<0 && i+1<argc) {
                const std::string arg=argv[++i];
                const auto end=arg.data()+arg.size();
                auto parsed=std::from_chars(arg.data(),end,slow);
                require(arg.find_first_not_of("0123456789")==std::string::npos &&
                        parsed.ec==std::errc{} && parsed.ptr==end && slow>=0 && slow<65536);
            }
            else if (!protect && (flag=="--sideband" || flag=="--packed")) {
                protect=true;
                packed=flag=="--packed";
            } else require(false);
        }
        std::string line;
        while (std::getline(std::cin,line)) {
            Config c;
            c.size=c.copy_width=1;
            c.banks=c.bandwidth=4;
            c.response="elastic";
            c.return_path="tagged";
            c.order="snake";
            c.credits=2;
            c.resume=c.replace=c.recycle=c.split_words=c.wire=true;
            std::istringstream in(line);
            bool earliest=false, mesh=false, oldest=false;
            Shape shape;
            bool shaped=false, separate=false;
            LinkTiming timing=LinkTiming::direct;
            Sharing sharing=Sharing::reserve;
            int shift=0,depth=0,width=0;
            int extra=0,cap_a=-1,cap_b=-1;
            bool elastic=false, combined=false, rotate=false;
            int feedback=-1;
            int delay,second,lag_a=0,lag_b=0,stalls=-1,resets=0;
            require(bool(in>>c.tags>>delay>>c.response_ready>>c.reset_at>>second));
            in>>std::ws;
            std::string policy="cyclic", pattern="single";
            if (!in.eof()) {
                require(bool(in>>policy>>pattern));
                in>>std::ws;
            }
            if (!in.eof()) {
                require(bool(in>>c.lifetime>>c.sequence_bits>>c.echo_delay));
                require(c.tags==2 && policy!="whole" && c.lifetime>=1 && c.lifetime<=64 &&
                        c.sequence_bits>=0 && c.sequence_bits<=3 &&
                        c.echo_delay>=0 && c.echo_delay<=c.lifetime);
                c.echo=c.echo_delay ? 1 : 0;
                in>>std::ws;
            }
            if (!in.eof()) {
                require(bool(in>>lag_b) && lag_b>=1 && lag_b<=c.lifetime &&
                        c.echo_delay && policy=="pool");
                lag_a=c.echo_delay;
                c.echo=c.echo_delay=0;
                in>>std::ws;
            }
            if (!in.eof()) {
                std::string mode;
                require(bool(in>>mode>>stalls>>resets));
                auto strip=[&](const std::string& suffix) {
                    if (mode.size()<=suffix.size() ||
                        mode.compare(mode.size()-suffix.size(),suffix.size(),suffix)!=0)
                        return false;
                    mode.resize(mode.size()-suffix.size());
                    return true;
                };
                if (strip("_fb0")) feedback=0;
                else if (strip("_fb1")) feedback=1;
                rotate=strip("_rr");
                combined=strip("_cap");
                elastic=mode=="rolling_buf" || mode=="lend_buf";
                require(!combined || elastic);
                if (elastic) mode.resize(mode.size()-4);
                require((!rotate && feedback<0) || mode=="rolling" || mode=="lend");
                require((mode=="bound" || mode=="early" ||
                        mode=="fill" || mode=="greedy" || mode=="credit" || mode=="rolling" || mode=="lend") &&
                        stalls>=0 && stalls<=64 && resets>=0 && resets<=64);
                earliest=mode!="bound";
                if (mode=="fill") sharing=Sharing::fill;
                if (mode=="greedy") sharing=Sharing::greedy;
                if (mode=="credit") sharing=Sharing::credit;
                if (mode=="rolling") sharing=Sharing::rolling;
                if (mode=="lend") sharing=Sharing::lend;
                in>>std::ws;
                if (!in.eof()) {
                    std::string control;
                    require(bool(in>>control));
                    if (control=="extra")
                        require(bool(in>>extra) && extra>=1 && extra<=15 && c.sequence_bits==1);
                    else
                        require(control=="cap" && bool(in>>cap_a>>cap_b) &&
                                cap_a>=0 && cap_a<=4 && cap_b>=0 && cap_b<=4);
                }
                in>>std::ws;
                if (!in.eof()) {
                    std::string layout;
                    require(extra && earliest && bool(in>>layout) && layout=="mesh");
                    mesh=true;
                    c.size=2;
                    c.copy_width=0;
                    c.recycle=false;
                    in>>std::ws;
                    if (!in.eof()) {
                        std::string key;
                        require(pattern=="double" && bool(in>>key>>shift) &&
                                key=="shift" && shift>=-4 && shift<=4);
                        in>>std::ws;
                        if (!in.eof()) {
                            require(bool(in>>key>>depth>>width) &&
                                    (key=="fifo" || key=="oldest" || key=="serial" || key=="overlap") &&
                                    depth>=1 && depth<=4 && width>=1 && width<=4);
                            oldest=key!="fifo";
                            if (key=="serial") timing=LinkTiming::serial;
                            if (key=="overlap") timing=LinkTiming::overlap;
                            in>>std::ws;
                            if (!in.eof()) {
                                std::string layout_id;
                                require(bool(in>>key>>shape.m>>shape.k>>shape.n>>layout_id) &&
                                        key=="shape" && shape.m>=1 && shape.m<=6 &&
                                        shape.k>=2 && shape.k<=32 && shape.n>=1 && shape.n<=6 &&
                                        (layout_id=="auto" || (layout_id.size()==1 &&
                                         layout_id[0]>='0' && layout_id[0]<='3')));
                                separate=layout_id=="auto";
                                if (!separate) c.skew_a=layout_id[0]-'0';
                                shaped=true;
                                in>>std::ws;
                            }
                        }
                    }
                }
            }
            auto first=job(0,mesh,shape);
            std::vector<Problem> retries{job(1,mesh,shape),job(2,mesh,shape)};
            int capacity=1, refunds=1;
            std::string enable="1";
            std::vector<int> bursts;
            if (shaped && !in.eof()) {
                std::string key;
                require(bool(in>>key));
                if (key=="sink") {
                    require(feedback==1 && bool(in>>capacity>>refunds>>enable));
                    in>>std::ws;
                    key.clear();
                    if (!in.eof()) require(bool(in>>key));
                    if (key=="burst") {
                        int count;
                        require(bool(in>>count) && count>=1 && count<=256);
                        bursts.resize(count);
                        for (auto& edge : bursts) require(bool(in>>edge));
                        in>>std::ws;
                        key.clear();
                        if (!in.eof()) require(bool(in>>key));
                    }
                }
                if (!key.empty()) {
                    require(key=="data");
                    read_problem(in,first);
                    for (auto& p : retries) read_problem(in,p);
                    in>>std::ws;
                }
            }
            require(policy=="cyclic" || policy=="whole" || policy=="pool");
            require(pattern=="single" || pattern=="double");
            const auto mode=policy=="pool" ? Allocation::pool :
                            policy=="whole" ? Allocation::whole : Allocation::cyclic;
            require(in.eof() && c.tags>=1 && c.tags<=4 && delay>=2 && delay<=64 &&
                    c.response_ready.size()<=64 && c.response_ready.find('1')!=std::string::npos &&
                    c.response_ready.find_first_not_of("01")==std::string::npos &&
                    c.reset_at>=0 && second>c.reset_at && second<=63);
            c.resets={c.reset_at,second};
            // Shift the slow windows with the longer panel loads.
            c.latency.assign(shaped ? 65536 : 4096,1);
            c.latency[mesh ? 9 : 3]=delay;
            c.latency[mesh ? 10 : 4]=delay-1;
            if (pattern=="double") {
                c.latency[mesh ? 20+shift : 8]=delay;
                c.latency[mesh ? 21+shift : 9]=delay-1;
            }
            const auto plan=schedule(first,c);
            Writer writer;
            writer.raw=raw;
            if (writer.raw)
                std::clog<<"edge,reset,valid,ready,tag,slot,seq,mask,d0,d1,d2,d3\n";
            Stream watched(first,c,plan,mode,extra), bare(first,c,plan,mode,extra);
            if (lag_b) {
                watched.replay_pair(lag_a,lag_b,stalls,resets,earliest,sharing);
                bare.replay_pair(lag_a,lag_b,stalls,resets,earliest,sharing);
            }
            if (depth) {
                watched.limit_link(depth,width,oldest,timing);
                bare.limit_link(depth,width,oldest,timing);
                if (separate) {
                    watched.separate_rows();
                    bare.separate_rows();
                }
            }
            if (slow>=0) {
                require(shaped);
                watched.delay_read(slow,delay);
                bare.delay_read(slow,delay);
            }
            if (protect) {
                watched.protect_link(packed);
                bare.protect_link(packed);
            }
            if (cap_a>=0) {
                watched.cap_interrupted_jobs(cap_a,cap_b);
                bare.cap_interrupted_jobs(cap_a,cap_b);
            }
            if (elastic || rotate) require(shaped);
            if (elastic) {
                watched.buffer_reply(combined);
                bare.buffer_reply(combined);
            }
            if (rotate) {
                watched.alternate_tags();
                bare.alternate_tags();
            }
            if (feedback>=0) {
                require(shaped);
                watched.feedback(feedback,capacity,refunds,enable,bursts);
                bare.feedback(feedback,capacity,refunds,enable,bursts);
            }
            watched.observe_wire(writer);
            Matrix out;
            try {
                out=watched.series(retries);
            } catch (const NoGuarantee&) {
                try { bare.series(retries); }
                catch (const NoGuarantee&) {
                    std::cout<<"unproven\n";
                    continue;
                }
                throw std::logic_error("guarantee changed under observation");
            } catch (const PairConflict&) {
                try { bare.series(retries); }
                catch (const PairConflict&) {
                    std::cout<<"impossible\n";
                    continue;
                }
                throw std::logic_error("pair feasibility changed under observation");
            }
            require(out==bare.series(retries) && watched.stats().cycles==bare.stats().cycles);
            std::cout<<"end "<<watched.stats().cycles;
            for (const auto& row:out) for (int value:row) std::cout<<' '<<value;
            std::cout<<'\n';
        }
    } catch (const std::exception& e) {
        std::clog.flush();
        std::cerr<<e.what()<<'\n';
        return 2;
    }
}
