// Reuse the repository's period-two Life filter. The command-line scanner
// isn't called here. Only bgolly and the separate verifier certify a seed.
#include "../pairs/scan.cpp"

extern "C" int impact(const int *coords, int n, int lane, int phase, int *out, int capacity) {
    Cells state, result;
    for (int i = 0; i < n; ++i)
        state.emplace_back(coords[2*i], coords[2*i+1]);
    if (!apply(state, lane, phase, result)) return 0;
    if (result.size() > static_cast<std::size_t>(capacity)) return -1;
    for (auto [x, y] : result) {
        *out++ = x;
        *out++ = y;
    }
    return static_cast<int>(result.size());
}
