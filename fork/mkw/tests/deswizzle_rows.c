#include "../third_party/d2r_gfx/gfx/tex/nvn_deswizzle.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void check_level(const nvn_texdesc *desc, unsigned level, unsigned layer) {
    nvn_texlayout layout;
    nvn_tex_layout(desc, &layout);
    uint32_t row_bytes, rows, slices, bpb;
    uint64_t base;
    unsigned th, td;
    assert(nvn_deswizzle_geom(desc, level, layer, &row_bytes, &rows, &slices, &base, &th, &td, &bpb) == 0);

    size_t pitch = row_bytes + 13, size = pitch * rows * slices;
    uint8_t *tiled = malloc(layout.size), *written = calloc(1, layout.size);
    uint8_t *reference = calloc(1, layout.size);
    uint8_t *actual = malloc(size), *expected = malloc(size);
    assert(tiled && written && reference && actual && expected);
    for (size_t i = 0; i < layout.size; i++) tiled[i] = (uint8_t)(i * 113 + i / 19);
    memset(actual, 0xa5, size);
    memset(expected, 0xa5, size);
    assert(nvn_deswizzle_part(desc, level, layer, tiled, 0, layout.size, expected, pitch) == 0);
    assert(nvn_deswizzle(desc, level, layer, tiled, actual, pitch) == 0);
    assert(memcmp(actual, expected, size) == 0);

    assert(nvn_swizzle(desc, level, layer, expected, pitch, written) == 0);
    uint32_t laid = nvn_tex_level_gobs(desc, level) * 64;
    for (uint32_t z = 0; z < slices; z++)
        for (uint32_t y = 0; y < rows; y++)
            for (uint32_t x = 0; x < row_bytes; x += 16) {
                uint64_t offset = base + nvn_bl_offset(x, y, z, laid, rows, th, td);
                uint32_t count = row_bytes - x < 16 ? row_bytes - x : 16;
                memcpy(reference + offset, tiled + offset, count);
            }
    assert(memcmp(written, reference, layout.size) == 0);
    free(tiled);
    free(written);
    free(reference);
    free(actual);
    free(expected);
}

int main(void) {
    const nvn_texdesc tile = {.target=1, .format=0x50, .width=256, .height=256,
                              .depth=1, .levels=1, .pkg_block_h=4};
    const nvn_texdesc array = {.target=4, .format=0x50, .flags=0x20, .width=1024, .height=768,
                               .depth=2, .levels=5};
    const nvn_texdesc volume = {.target=2, .format=0x01, .width=135, .height=37, .depth=5, .levels=3};
    check_level(&tile, 0, 0);
    check_level(&array, 0, 1);
    check_level(&array, 4, 1);
    check_level(&volume, 0, 0);
    check_level(&volume, 1, 0);
    puts("Block-linear row copies match the bounded decoder for BC6H tiles, sparse arrays and odd-width R8 volumes");
}
