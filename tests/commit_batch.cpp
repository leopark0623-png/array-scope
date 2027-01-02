// Run the actual traced three-job model without serializing idle frames.
#include "../src/stream.hpp"
#include <iostream>
#include <optional>
#ifdef ARRAYSCOPE_SLOT_ROM
#include "../src/arm_history.hpp"
#endif
using namespace arrayscope;

static Problem read_job() {
    Problem p{};
    if (!(std::cin >> p.m >> p.k >> p.n) || p.m<1 || p.m>4 || p.n<1 ||
        p.n>5 || p.k<1 || p.k>5) throw std::invalid_argument("shape");
    p.a.assign(p.m,std::vector<int>(p.k));
    p.b.assign(p.k,std::vector<int>(p.n));
    for (auto matrix : {&p.a,&p.b})
        for (auto& row : *matrix)
            for (int& v : row)
                if (!(std::cin >> v) || v < -128 || v > 127)
                    throw std::invalid_argument("operand");
    return p;
}

static void mask(const std::string& m) {
    if (m.size()>64 || m.find('1')==std::string::npos ||
        m.find_first_not_of("01")!=std::string::npos)
        throw std::invalid_argument("binary mask");
}

#ifdef ARRAYSCOPE_SLOT_ROM
// A descriptor is available before A starts. Check it against B's
// actual shape and unrotated masks before accepting the pair.
struct Contract {
    int m=0,k=0,n=0,mode=0;
    std::string reads,writes,reader;
    TailGate::Shape suffix[2];

    static int gap(const std::string& bits) {
        mask(bits);
        const int period=int(bits.size());
        int last=-period, shortest=period;
        for (int i=0;i<2*period;++i) {
            if (bits[i%period]=='0') continue;
            shortest=std::min(shortest,i-last);
            last=i;
        }
        return shortest;
    }

    int load(int idle) {
        if (!(std::cin >> mode >> m >> k >> n >> reads >> writes) || mode<0 || mode>7)
            throw std::invalid_argument("matrix descriptor");
        if (mode>=4) {
            if (!(std::cin >> reader)) throw std::invalid_argument("reader descriptor");
            mask(reader);
        }
        if (mode>=6) {
            for (auto& s : suffix)
                if (!(std::cin >> s.m >> s.k >> s.n) || !s.valid())
                    throw std::invalid_argument("suffix descriptor");
        }
        const int r=gap(reads), w=gap(writes);
        const int cap=TailGate::matrix_limit(idle,m,k,n,r,w);
        if (!mode) return 5;
        return mode==1 ? TailGate::scalar_limit(idle,r) : cap;
    }
};
#endif

int main(int argc, char** argv) {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    try {
        bool edges = argc==2 && std::string(argv[1])=="--edges";
#ifdef ARRAYSCOPE_SLOT_ROM
        if (argc==2 && std::string(argv[1])=="--tail-grid") {
            for (int delay=-1;delay<=8;++delay)
                for (int arm=32;arm<64;++arm) {
                    TailGate gate(delay);
                    bool pending=true;
                    for (int t=0;t<160;++t) {
                        bool grant=gate.slot(t,pending && t>=arm);
                        if (grant && t>=arm) pending=false;
                        std::cout << int(grant);
                    }
                    std::cout << '\n';
                }
            return 0;
        }
        const bool reuse=argc==2 && std::string(argv[1])=="--reuse-pair";
        const bool lazy=argc==2 && std::string(argv[1])=="--lazy-pair";
        const bool handoff=argc==2 && std::string(argv[1])=="--handoff-pair";
        const bool capture=handoff || (argc==2 && std::string(argv[1])=="--capture-pair");
        const bool prune=capture || (argc==2 && std::string(argv[1])=="--pruned-pair");
        const bool search=prune || (argc==2 && std::string(argv[1])=="--search-pair");
        const bool online=search || (argc==2 && std::string(argv[1])=="--history-pair");
        const bool timed=online || (argc==2 && std::string(argv[1])=="--window-pair");
        const bool clocked=timed || (argc==2 && std::string(argv[1])=="--clocked-pair");
        const bool phase_mode=clocked || (argc==2 && std::string(argv[1])=="--phase-pair");
        const bool priced=phase_mode || (argc==2 && std::string(argv[1])=="--priced-pair");
        const bool late=priced || (argc==2 && std::string(argv[1])=="--late-pair");
        const bool pool=late || (argc==2 && std::string(argv[1])=="--pool-pair");
        const bool staged=pool || (argc==2 && std::string(argv[1])=="--staged-pair");
        int ahead=0;
        const bool work=staged || lazy || reuse || (argc==2 && std::string(argv[1])=="--work-pair");
        GrantCache cache;
        GrantCache::Setup setup;
        const bool drain=work || (argc==2 && std::string(argv[1])=="--drain-pair");
        const bool matrix=drain || (argc==2 && std::string(argv[1])=="--shape-pair");
        const bool pair=matrix || (argc==2 && std::string(argv[1])=="--pair");
        Contract contract;
        const bool tail=pair || (argc==2 && std::string(argv[1])=="--tail");
        if (tail) edges=true;
#endif
        if (argc!=1 && !edges) throw std::invalid_argument("expected --edges");
        Config c;
        c.size=2; c.order="snake"; c.cache=2; c.bandwidth=1; c.stage=128;
        c.trace=c.resume=c.replace=c.retain=c.pin_bus=c.fair_bus=true;
        c.write_priority=c.commit_probe=c.observe_commit=true;
        c.producer_banks=3; c.output_port=Config::OutputPort::Fair;
        c.tile_pins=TilePins::Carry;
        int count;
        if (!(std::cin >> count) || count<1 || count>50000)
            throw std::invalid_argument("count");
#ifdef ARRAYSCOPE_SLOT_ROM
        std::optional<TailGate> gate;
        std::optional<ArmHistory> history;
        ArmHistory::Lookup prediction;
        int candidates=5, reverse=0, fold=0;
        if (online) {
            int slots,policy;
            if (!(std::cin >> slots >> policy)) throw std::invalid_argument("history header");
            history.emplace(slots,policy);
            if (search && !(std::cin >> candidates >> reverse >> fold))
                throw std::invalid_argument("search header");
        }
        int pause=0, spacing=0;
        if (pair) count*=2;
        int entries=0, bytes=0;
        std::vector<unsigned char> image;
        if (!tail) {
            if (!edges || !(std::cin >> entries >> bytes) || bytes<1 || bytes>66557)
                throw std::invalid_argument("table header");
            image.resize(bytes);
            for (auto& b : image) {
                int v;
                if (!(std::cin >> v) || v<0 || v>255) throw std::invalid_argument("table byte");
                b=static_cast<unsigned char>(v);
            }
        }
#endif
        for (int i=0;i<count;++i) {
#ifdef ARRAYSCOPE_SLOT_ROM
            int key=0, latency=0, mode=0, boundary=0, delay=-1;
            std::optional<SlotRom> rom;
            const bool second=pair && i%2;
            int limit=5;
            if (pair) {
                boundary=1;
                if (!second) {
                    if (!(std::cin >> pause >> delay) || pause<0 || pause>64)
                        throw std::invalid_argument("pair policy");
                    if (matrix) limit=contract.load(pause);
                    else {
                        if (!(std::cin >> spacing) || spacing<0 || spacing>64)
                            throw std::invalid_argument("pair spacing");
                        if (spacing) limit=TailGate::scalar_limit(pause,spacing);
                    }
                } else {
                    for (int t=0;t<pause;++t) {
                        if (handoff) std::cout << gate->ticks() << ",pause,-1,-,-1,0,0,-1,-,-1,0,0,-1,-1,-1,-1,0,0,0;";
                        gate->slot(gate->ticks(),false);
                    }
                }
            } else if (tail) {
                if (!(std::cin >> boundary >> delay)) throw std::invalid_argument("tail request");
            } else {
                if (!(std::cin >> key >> latency >> mode))
                    throw std::invalid_argument("lookup request");
                rom.emplace(image,entries,key,latency,mode);
            }
            if (tail && !second) {
                gate.emplace(delay,limit);
                if (matrix && contract.mode>=3 && (contract.m>2 || contract.n>2))
                    gate->preserve_launch(pause,contract.reads);
                else if (matrix && contract.mode>=4) {
                    gate->align_suffix(pause,contract.m,contract.k,contract.n,contract.reads,
                                       contract.writes,contract.reader,contract.mode>=5);
                    if (contract.mode>=6)
                        gate->look_ahead(contract.suffix[0],contract.suffix[1],contract.mode==7);
                }
                if (work) {
                    int units,kind;
                    if (contract.mode!=7 || !(std::cin >> units >> kind))
                        throw std::invalid_argument("decision descriptor");
                    if (staged) {
                        int advance;
                        if (!(std::cin >> advance)) throw std::invalid_argument("staged descriptor");
                        if (pool) {
                            int bytes;
                            if (!(std::cin >> bytes)) throw std::invalid_argument("pool descriptor");
                            if (phase_mode) {
                                int lanes,reuse_anchor;
                                if (!(std::cin >> lanes >> reuse_anchor))
                                    throw std::invalid_argument("phase descriptor");
                                if (clocked) {
                                    std::string ready;
                                    if (!(std::cin >> ready)) throw std::invalid_argument("response pattern");
                                    if (timed) {
                                        int hint,release;
                                        if (!(std::cin >> hint >> release))
                                            throw std::invalid_argument("forecast window");
                                        if (online) {
                                            prediction=history->predict(hint); // wire field carries the tag
                                            if (release<0 || release>1000000-prediction.probes)
                                                throw std::invalid_argument("history release");
                                            hint=prediction.hint;
                                            release+=prediction.probes;
                                        }
                                        ahead=gate->prepare_window(units,advance,bytes,kind,lanes,
                                                                   reuse_anchor,ready,hint,release,
                                                                   candidates,reverse,fold,prune);
                                    } else ahead=gate->prepare_clocked(units,advance,bytes,kind,lanes,reuse_anchor,ready);
                                } else ahead=gate->prepare_phase(units,advance,bytes,kind,lanes,reuse_anchor);
                            } else if (priced) {
                                std::array<int,3> prices{};
                                for (int& p : prices)
                                    if (!(std::cin >> p)) throw std::invalid_argument("grant price");
                                ahead=gate->prepare_priced(units,advance,bytes,kind,prices);
                            } else ahead=late ? gate->prepare_late(units,advance,bytes,kind)
                                       : gate->prepare_pool(units,advance,bytes,kind);
                        } else ahead=gate->prepare_staged(units,advance,kind);
                    } else if (lazy ? (kind!=1 && kind!=2) : (kind<0 || kind>(reuse ? 3 : 1)))
                        throw std::invalid_argument("decision descriptor");
                    else if (lazy)
                        gate->prepare(units,kind==1 ? TailGate::Search::LazyPopulation
                                                    : TailGate::Search::LazyIndex);
                    else if (reuse)
                        setup=gate->prepare(units,static_cast<TailGate::Search>(kind),&cache);
                    else gate->limit_work(units,kind==1);
                }
            }
#endif
            if (!(std::cin >> c.read_ready >> c.write_ready >> c.reader_ready >> c.reader_start >> c.commit_ready)
                    || c.reader_start<0 || c.reader_start>=100000)
                throw std::invalid_argument("job header");
            for (const auto* s : {&c.read_ready,&c.write_ready,&c.reader_ready,&c.commit_ready}) mask(*s);
#ifdef ARRAYSCOPE_SLOT_ROM
            if (pair) {
                if (c.reader_start || (!(matrix && second) && c.reader_ready!="1"))
                    throw std::invalid_argument("pair expects an eager reader");
                if (second && matrix &&
                    (c.read_ready!=contract.reads || c.write_ready!=contract.writes ||
                     (contract.mode>=4 && c.reader_ready!=contract.reader)))
                    throw std::invalid_argument("mask mismatch");
                if (second && spacing) {
                    int previous=-128;
                    const int n=int(c.read_ready.size());
                    for (int t=0;t<2*n;++t) {
                        if (c.read_ready[t%n]!='1') continue;
                        if (t-previous<spacing)
                            throw std::invalid_argument("read spacing contract");
                        previous=t;
                    }
                }
                for (auto bits : {&c.read_ready,&c.write_ready,&c.reader_ready})
                    std::rotate(bits->begin(),bits->begin()+gate->ticks()%bits->size(),bits->end());
            }
#endif
            const auto first=read_job(), middle=read_job(), last=read_job();
#ifdef ARRAYSCOPE_SLOT_ROM
            if (second && matrix &&
                (first.m!=contract.m || first.k!=contract.k || first.n!=contract.n))
                throw std::invalid_argument("shape mismatch");
            if (second && matrix && contract.mode>=6) {
                auto matches=[](const Problem& p,TailGate::Shape s) {
                    return p.m==s.m && p.k==s.k && p.n==s.n;
                };
                if (!matches(middle,contract.suffix[0]) || !matches(last,contract.suffix[1]))
                    throw std::invalid_argument("suffix mismatch");
            }
            if (second && !matrix && (first.m!=1 || first.n!=1 || first.k!=1))
                throw std::invalid_argument("second batch must start with a scalar");
#endif
            Config base=c;
            base.stage=0; base.trace=false;
            auto plan=schedule(first,base);
            Stream stream(first,c,plan);
#ifdef ARRAYSCOPE_SLOT_ROM
            std::string later;
            if (pair) later=c.read_ready;
            else if (!(std::cin >> later)) throw std::invalid_argument("missing successor mask");
            if (tail) stream.attach_tail(*gate,later,boundary,!second);
            else stream.attach_schedule(*rom,later);
#endif
            stream.run(&last,&middle);
            stream.finish_reader();
            const auto& pubs=stream.snapshots();
            const auto& beats=stream.reader_samples();
            if (pubs.size()!=4 || beats.empty() || !beats.back().ready)
                throw std::logic_error("incomplete sequence");
#ifdef ARRAYSCOPE_SLOT_ROM
            if (pair) {
                if (online && !second) history->observe(gate->timing().observed);
                const int origin=gate->ticks()-int(stream.samples().size());
                if ((!(matrix && second) && beats.back().clock>=pubs[2].start) ||
                    pubs[3].start+1!=int(stream.samples().size()))
                    throw std::logic_error("pair must drain its reader before the middle publication");
                if (second && matrix && contract.mode==7 && contract.m<=2 && contract.n<=2) {
                    const auto& samples=stream.samples();
                    auto accepted=[](const Sample& e) {
                        const char p=e.beat.panel;
                        return (e.ready && (p=='A' || p=='B' || p=='C')) ||
                               (e.read_ready && e.concurrent.valid());
                    };
                    int pos=pubs[1].start+1;
                    auto check=[&](int t,bool store) {
                        while (pos<int(samples.size()) && !accepted(samples[pos])) ++pos;
                        if (pos>=int(samples.size()) || origin+pos!=t ||
                            store!=(samples[pos].ready && samples[pos].beat.panel=='C'))
                            throw std::logic_error("tile transfer mismatch at "+std::to_string(t));
                        ++pos;
                    };
                    const int done=gate->replay_tiles(origin+pubs[1].start,origin+pubs[2].start,
                                                      origin+pubs[3].start,check);
                    if (done!=origin+beats.back().clock ||
                        std::any_of(samples.begin()+pos,samples.end(),accepted))
                        throw std::logic_error("tile forecast incomplete");
                }
                // Absolute clocks for the live second stream, including
                // held requests and simultaneous output/input offers.
                if (capture && (second || handoff)) {
                    auto emit=[](const Beat& b,bool ready) {
                        if (b.bytes.size()>1) throw std::logic_error("expected byte bus");
                        std::cout << ',' << b.panel << ',' << b.tile << ',' << b.offset
                                  << ',' << int(ready) << ','
                                  << (b.bytes.empty() ? -1 : (b.bytes[0]&255));
                    };
                    const auto& samples=stream.samples();
                    int first=0, end=int(samples.size());
                    if (handoff && !second) {
                        first=end;
                        while (first && samples[first-1].beat.panel=='K') --first;
                    }
                    if (handoff && second) end=std::max(end,beats.back().clock+1);
                    auto reader=beats.begin();
                    for (int t=first;t<end;++t) {
                        const bool drain_only=t>=int(samples.size());
                        std::cout << origin+t << ',';
                        if (handoff) std::cout << (!second?"A":drain_only?"drain":"B") << ',';
                        if (drain_only) {
                            std::cout << "-1,-,-1,0,0,-1,-,-1,0,0,-1";
                        } else {
                            const auto& e=samples[t];
                            std::cout << e.generation;
                            emit(e.beat,e.ready);
                            emit(e.concurrent,e.read_ready);
                        }
                        if (handoff) {
                            if (second && reader!=beats.end() && reader->clock==t) {
                                const auto& r=*reader++;
                                if (r.words.size()!=1) throw std::logic_error("expected one word");
                                std::cout << ',' << r.source << ',' << r.visible << ',' << r.offset
                                          << ',' << r.words[0] << ',' << int(r.ready) << ',' << r.held_bytes;
                            } else std::cout << ",-1,-1,-1,0,0,0";
                        }
                        std::cout << ';';
                    }
                    if (handoff && second && reader!=beats.end())
                        throw std::logic_error("unconsumed reader samples");
                    std::cout << '#';
                }
                std::cout << origin << ' ';
            }
            if (!tail) {
                std::cout << rom->ready << ' ' << rom->decision << ' ' << rom->fallback << ' '
                          << rom->selected() << ' ' << rom->reads.size() << ' ';
                for (int addr : rom->reads) std::cout << addr << ' ';
                for (int t : rom->completions) std::cout << t << ' ';
            }
#endif
            for (int j=1;j<=3;++j) std::cout << pubs[j].start << ' ';
            std::cout << beats.back().clock << ' ' << beats.front().source;
            if (edges) {
                int first_read[3]={-1,-1,-1}, last_store[3]={-1,-1,-1};
                int clock=0;
                for (const auto& e : stream.samples()) {
                    const int g=e.generation;
                    if (g<0 || g>2) throw std::logic_error("generation");
                    if (e.ready && e.beat.panel=='C') last_store[g]=clock;
                    if (first_read[g]<0 && ((e.ready && (e.beat.panel=='A' || e.beat.panel=='B'))
                            || (e.read_ready && e.concurrent.valid()))) first_read[g]=clock;
                    ++clock;
                }
                for (int g=0;g<3;++g) {
                    if (first_read[g]<0 || last_store[g]<=first_read[g])
                        throw std::logic_error("missing transfer");
                    std::cout << ' ' << first_read[g] << ' ' << last_store[g];
                }
            }
            for (const auto& pub : pubs)
                for (const auto& row : pub.value)
                    for (int v : row) std::cout << ' ' << v;
            for (const auto& beat : beats)
                if (beat.ready)
                    for (int v : beat.words) std::cout << ' ' << v;
#ifdef ARRAYSCOPE_SLOT_ROM
            if (work && second) {
                if (lazy) setup=gate->lazy_setup();
                if (staged) {
                    auto info=gate->lazy_setup();
                    std::cout << " / " << ahead << ' ' << info.construction << ' '
                              << info.rebuilt << ' ' << gate->successor_mask();
                    if (pool) std::cout << ' ' << gate->reserved_mask() << ' ' << gate->payload();
                    if (late) std::cout << ' ' << gate->placements() << ' ' << gate->lookups()
                                        << ' ' << gate->shortcuts();
                    if (priced)
                        for (int n : gate->path_counts()) std::cout << ' ' << n;
                    if (clocked) {
                        if (timed) {
                            const auto& w=gate->timing();
                            std::cout << ' ' << w.hint << ' ' << w.start << ' ' << w.allowance
                                      << ' ' << w.ready << ' ' << w.target << ' ' << w.observed << ' ' << w.used;
                            if (online) std::cout << ' ' << prediction.probes << ' ' << prediction.victim;
                        }
                        for (const auto& q : gate->queries())
                            std::cout << ' ' << q.begin << ' ' << q.channel << ' ' << q.start
                                      << ' ' << q.count << ' ' << q.anchor << ' ' << q.offer
                                      << ' ' << q.stop << ' ' << q.result << ' ' << q.cancelled_stage;
                    } else if (phase_mode)
                        for (int n : gate->phase_counts()) std::cout << ' ' << n;
                } else if (reuse || lazy)
                    std::cout << " / " << setup.comparisons << ' ' << setup.copies
                              << ' ' << setup.construction << ' ' << setup.rebuilt;
                std::cout << " :";
                for (const auto& trial : gate->trials())
                    std::cout << ' ' << trial.clock << ' ' << trial.probes << ' '
                              << trial.events << ' ' << trial.result;
            }
            if (drain) {
                std::cout << " |";
                for (const auto& beat : beats) {
                    if (beat.source!=0) throw std::logic_error("reader owner changed");
                    if (c.reader_ready[beat.clock%c.reader_ready.size()]=='1')
                        std::cout << ' ' << beat.clock << ' ' << int(beat.ready);
                }
            }
#endif
            std::cout << '\n';
        }
        std::string extra;
        if (std::cin >> extra) throw std::invalid_argument("extra data");
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
