// Fast local filter for slow-salvo pairs. bgolly independently replays hits.
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <map>
#include <set>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

using Word = std::uint64_t;
using Cells = std::vector<std::pair<int, int>>;
constexpr int ticks = 800;
constexpr int size = 4096;
constexpr int center = size / 2;
constexpr int stride = size / 64;
using Grid = Word[size][stride];
static Grid grids[2];

struct Box {
    int left = stride, right = -1, top = size, bottom = -1;
    void include(int x, int y) {
        left = std::min(left, x);
        right = std::max(right, x);
        top = std::min(top, y);
        bottom = std::max(bottom, y);
    }
};

// Add three single-bit counts in parallel at each bit position.
struct Count { Word low, high; };
inline Count three(Word a, Word b, Word c) {
    return {a ^ b ^ c, (a & b) | ((a ^ b) & c)};
}

inline Count row(const Word* r, int k, bool middle) {
    const Word c = r[k];
    const Word l = (c << 1) | (k ? r[k-1] >> 63 : 0);
    const Word h = (c >> 1) | (k+1 < stride ? r[k+1] << 63 : 0);
    return three(l, middle ? 0 : c, h);
}

inline Word life(const Grid& g, int y, int k) {
    const Count a = row(g[y-1], k, false);
    const Count b = row(g[y],   k, true);
    const Count c = row(g[y+1], k, false);
    const Count units = three(a.low, b.low, c.low);
    // Two or three neighbors means exactly one of the four carries is set.
    const Word one = (a.high ^ b.high ^ c.high ^ units.high)
                     & ~(a.high & b.high) & ~(c.high & units.high);
    return one & (units.low | g[y][k]);
}

// Return the phase at tick 800 only if it recurs two ticks later.
// Outside the changed region the matching parity plane is already correct.
bool apply(const Cells& state, int lane, int phase, Cells& result) {
    static Box dirty;
    for (auto& plane : grids)
        for (int y = dirty.top; y <= dirty.bottom; ++y)
            std::fill(plane[y]+dirty.left, plane[y]+dirty.right+1, 0);
    dirty = {};
    auto add = [](int x, int y) {
        x += center; y += center;
        if (std::min({x, y, size-1-x, size-1-y}) < ticks+3)
            throw std::runtime_error("Light cone exceeds grid");
        grids[0][y][x/64] |= Word(1) << (x%64);
        dirty.include(x/64, y);
    };
    for (auto [x,y] : state) add(x,y);
    int x = state.back().first + 45;
    int y = lane-x;
    add(x,y); add(x+1,y+1); add(x+2,y+1);
    if (phase) { add(x,y+1); add(x+1,y-1); }
    else { add(x+1,y); add(x+2,y-1); }

    Box active = dirty;
    // At t=1 a birth may cross a 64-bit word boundary. From then on the
    // edge bits of the change mask tell us which neighbors to include.
    --active.left;
    ++active.right;
    for (int t = 1; t <= ticks+2; ++t) {
        const auto& src = grids[1-t%2];
        auto& dst = grids[t%2];
        Box next;
        for (int j = active.top-1; j <= active.bottom+1; ++j) {
            for (int k = active.left; k <= active.right; ++k) {
                Word value = life(src, j, k);
                Word diff = value ^ dst[j][k];
                if (!diff) continue;
                dst[j][k] = value;
                dirty.include(k, j);
                next.include(k, j);
                if ((diff & 1) && k) next.left = std::min(next.left, k-1);
                if ((diff >> 63) && k+1 < stride) next.right = std::max(next.right, k+1);
            }
        }
        if (t == 1) {
            // The first pass has no earlier odd phase for comparison.
            next.include(active.left, active.top);
            next.include(active.right, active.bottom);
        } else if (next.right < 0) {
            result.clear();
            for (int k = dirty.left; k <= dirty.right; ++k)
                for (int j = dirty.top; j <= dirty.bottom; ++j)
                    for (Word bits = grids[0][j][k]; bits; bits &= bits-1)
                        result.emplace_back(k*64+__builtin_ctzll(bits)-center, j-center);
            std::sort(result.begin(), result.end());
            return true;
        }
        active = next;
    }
    return false;
}

struct Step {
    int lane, phase;
    Cells before;
};

int main() {
    int section, n, radius;
    while (std::cin >> section >> n >> radius) {
        if (n < 1 || n > 548 || radius < 0 || radius > 48)
            throw std::runtime_error("Invalid search limits");
        std::vector<Step> steps(n+1);
        for (Step& s : steps) {
            int count;
            std::cin >> s.lane >> s.phase >> count;
            if (!std::cin || count < 1 || count > 10000)
                throw std::runtime_error("Invalid reference size");
            s.before.resize(count);
            for (auto& [x,y] : s.before) std::cin >> x >> y;
            if (!std::cin || s.before.empty() || !std::is_sorted(s.before.begin(), s.before.end()))
                throw std::runtime_error("Invalid reference");
        }
        long first = 0, distinct = 0, second = 0;
        for (int i = 0; i < n; ++i) {
            const Step& s = steps[i];
            Cells mid, end;
            if (!apply(s.before,s.lane,s.phase,mid) || mid != steps[i+1].before)
                throw std::runtime_error("Reference mismatch at " + std::to_string(i));
            if (i+1==n) continue;
            std::set<int> lanes;
            for (int j = i+1; j <= std::min(n-1,i+2); ++j)
                for (int d = -radius; d <= radius; ++d) lanes.insert(steps[j].lane+d);
            std::map<Cells, std::vector<std::pair<int,int>>> viable;
            for (int d = -radius; d <= radius; ++d)
                for (int p = 0; p < 2; ++p) {
                    ++first;
                    if (apply(s.before,s.lane+d,p,mid) && !mid.empty() && mid!=steps[i+1].before)
                        viable[mid].emplace_back(s.lane+d,p);
                }
            distinct += viable.size();
            for (const auto& [state, choices] : viable) {
                for (int lane : lanes)
                    for (int p = 0; p < 2; ++p) {
                        ++second;
                        if (!apply(state,lane,p,end)) continue;
                        for (int j = i+2; j <= std::min(n,i+3); ++j)
                            if (end == steps[j].before)
                                for (auto [a,b] : choices)
                                    std::cout << "hit " << section << ' ' << i << ' ' << j << ' '
                                              << a << ' ' << b << ' ' << lane << ' ' << p << '\n';
                    }
            }
        }
        std::cout << "counts " << section << ' ' << first << ' ' << distinct << ' ' << second << std::endl;
    }
}
